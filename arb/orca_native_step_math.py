"""Whirlpool integer exact-input step arithmetic, scoped for retained research.

Reference: orca-so/whirlpools 044d08286c12eff1948b78f8cb692bb9e05ebdcd,
programs/whirlpool/src/math/swap_math.rs and manager/swap_manager.rs.
Reuse authenticated tick boundaries and fee-rate manager from existing adapters.
A zero-output step is not a zero-output completed quote.
"""
from contextlib import contextmanager
from contextvars import ContextVar

POLICY="ORCA_AUTHENTICATED_EXACT_INPUT_ZERO_OUTPUT_STEPS_V1"
Q=1<<64
DEN=1_000_000
MAX_U64=(1<<64)-1
_scope=ContextVar("orca_native_zero_output_step_policy",default=False)


def active_native_step_policy():
    return POLICY if _scope.get() else None


@contextmanager
def native_step_scope(enabled=True):
    if type(enabled) is not bool:
        raise ValueError("explicit Whirlpool native step policy required")
    token=_scope.set(enabled)
    try:
        yield
    finally:
        _scope.reset(token)


def ceil_div(n,d):
    if n<0 or d<=0:
        raise ValueError("invalid Whirlpool integer division")
    return (n+d-1)//d


def amount_delta(liquidity,price,target,down):
    """Input rounded up, output rounded down, matching the program's deltas."""
    diff=abs(price-target)
    if down:
        return ceil_div(liquidity*Q*diff,price*target),liquidity*diff//Q
    return ceil_div(liquidity*diff,Q),liquidity*Q*diff//(price*target)


def exact_input_step(remaining,rate,liquidity,price,target,down):
    """Compute one bounded step, including rounding-only and fee-only inputs.

    Do not permit zero liquidity, invented tick coverage, partial route
    completion, or unknown adaptive-fee behavior. The caller owns crossings
    and the final positive full-input requirement.
    """
    if (any(type(v) is not int for v in (remaining,rate,liquidity,price,target))
            or type(down) is not bool or not 0<remaining<=MAX_U64
            or not 0<=rate<DEN or not 0<liquidity<1<<128
            or not 0<price<1<<128 or not 0<target<1<<128
            or not (target<=price if down else target>=price)):
        raise ValueError("invalid Whirlpool native step input")
    needed,_=amount_delta(liquidity,price,target,down)
    effective=remaining*(DEN-rate)//DEN
    if needed<=effective:
        next_price=target
    elif down:
        next_price=ceil_div(liquidity*Q*price,liquidity*Q+effective*price)
    else:
        next_price=price+effective*Q//liquidity
    if not (target<=next_price<=price if down else price<=next_price<=target):
        raise ValueError("Whirlpool computed step exceeds observed target")
    net,out=amount_delta(liquidity,price,next_price,down)
    reached=next_price==target
    fee=ceil_div(net*rate,DEN-rate) if reached else remaining-net
    spent=net+fee
    if (not 0<=net<=effective or not 0<=out<=MAX_U64
            or not 0<=fee<=remaining or not 0<=spent<=remaining
            or (not reached and spent!=remaining)
            or (not reached and spent==0)):
        raise ValueError("Whirlpool exact-input step accounting differs")
    return {"net_input":net,"fee":fee,"gross_input":spent,"output":out,
            "next_price":next_price,"reached":reached}


def checked_output(total,step):
    if (type(total) is not int or type(step) is not int
            or not 0<=total<=MAX_U64 or not 0<=step<=MAX_U64
            or total+step>MAX_U64):
        raise ValueError("Whirlpool accumulated output overflows u64")
    return total+step
