"""Raydium's packed pool-fee and tick-price arithmetic, source bound by caller."""
from arb.raydium_clmm import SIZE,DISC

Q=1<<64
U64=(1<<64)-1
U128=(1<<128)-1
FEE_DENOM=1_000_000
MAX_TICK=443636
MIN_SQRT=4295048016
MAX_SQRT=79226673521066979257578248091
MAX_DYNAMIC_FEE=100000
VOLATILITY_SCALE=10000
CONTROL_DENOM=100000
# Raydium get_sqrt_price_at_tick uses distinct fixed-point constants from Orca.
FACTORS=(0xfffcb933bd6fb800,0xfff97272373d4000,0xfff2e50f5f657000,
    0xffe5caca7e10f000,0xffcb9843d60f7000,0xff973b41fa98e800,
    0xff2ea16466c9b000,0xfe5dee046a9a3800,0xfcbe86c7900bb000,
    0xf987a7253ac65800,0xf3392b0822bb6000,0xe7159475a2caf000,
    0xd097f3bdfd2f2000,0xa9f746462d9f8000,0x70d869a156f31c00,
    0x31be135f97ed3200,0x9aa508b5b85a500,0x5d6af8dedc582c,0x2216e584f5fa)

def ceil_div(n,d):
    if type(n) is not int or type(d) is not int or n<0 or d<=0:
        raise ValueError("invalid CLMM ceiling operands")
    return (n+d-1)//d

def sqrt_price_at_tick(tick):
    if type(tick) is not int or not -MAX_TICK<=tick<=MAX_TICK:
        raise ValueError("Raydium native tick outside range")
    ratio=Q
    for i,factor in enumerate(FACTORS):
        if abs(tick)&(1<<i):
            ratio=ratio*factor>>64
    if tick>0:
        ratio=U128//ratio
    if not MIN_SQRT<=ratio<=MAX_SQRT:
        raise ValueError("Raydium native sqrt outside range")
    return ratio

def price_at_sqrt(sqrt,round_up):
    if type(sqrt) is not int or not MIN_SQRT<=sqrt<=MAX_SQRT or type(round_up) is not bool:
        raise ValueError("invalid CLMM limit order sqrt")
    price=ceil_div(sqrt*sqrt,Q) if round_up else sqrt*sqrt//Q
    if not 0<price<=U128:
        raise ValueError("CLMM order price overflows or rounds to zero")
    return price

def dynamic_fee_info_from_pool(raw,spacing):
    if (type(raw) is not bytes or len(raw)!=SIZE or raw[:8]!=DISC
            or type(spacing) is not int or not 0<spacing<2**16
            or int.from_bytes(raw[235:237],"little")!=spacing):
        raise ValueError("CLMM dynamic fee requires exact pool layout")
    b=raw[1096:1176]
    if not any(b):
        return None
    if len(b)!=80 or any(b[34:]):
        raise ValueError("unsupported CLMM dynamic fee reserved bytes")
    def le(a,n,signed=False):
        return int.from_bytes(b[a:a+n],"little",signed=signed)
    info={"filter_period":le(0,2),"decay_period":le(2,2),
        "reduction_factor":le(4,2),"dynamic_fee_control":le(6,4),
        "max_volatility_accumulator":le(10,4),"tick_spacing_index_reference":le(14,4,True),
        "volatility_reference":le(18,4),"volatility_accumulator":le(22,4),
        "last_update_timestamp":le(26,8)}
    validate_dynamic_info(info,spacing)
    return info

def validate_dynamic_info(info,spacing):
    keys=("filter_period","decay_period","reduction_factor","dynamic_fee_control",
          "max_volatility_accumulator","tick_spacing_index_reference","volatility_reference",
          "volatility_accumulator","last_update_timestamp")
    if (not isinstance(info,dict) or any(type(info.get(k)) is not int for k in keys)
            or type(spacing) is not int or not 0<spacing<2**16
            or not 0<info["filter_period"]<info["decay_period"]<2**16
            or not 0<info["reduction_factor"]<10000
            or not 0<info["dynamic_fee_control"]<CONTROL_DENOM
            or not 0<=info["max_volatility_accumulator"]*spacing<2**32
            or not -(1<<31)<=info["tick_spacing_index_reference"]<1<<31
            or not 0<=info["volatility_reference"]<=info["max_volatility_accumulator"]
            or not 0<=info["volatility_accumulator"]<=info["max_volatility_accumulator"]
            or not 0<=info["last_update_timestamp"]<=U64):
        raise ValueError("invalid CLMM source dynamic fee parameters")

class DynamicFeeWalk:
    """Integer per-spacing-group fee state, not persistent pool mutation."""
    def __init__(self,info,spacing,tick,observed_unix):
        validate_dynamic_info(info,spacing)
        if type(observed_unix) is not int or not 0<=observed_unix<=U64:
            raise ValueError("CLMM dynamic fee requires observed Clock timestamp")
        self.spacing=spacing
        self.group=tick//spacing
        self.maximum=info["max_volatility_accumulator"]
        self.control=info["dynamic_fee_control"]
        self.reference_index=info["tick_spacing_index_reference"]
        self.reference=info["volatility_reference"]
        self.accumulator=info["volatility_accumulator"]
        self.timestamp=observed_unix
        elapsed=max(0,observed_unix-info["last_update_timestamp"])
        if elapsed>=info["filter_period"]:
            self.reference_index=self.group
            self.reference=(self.accumulator*info["reduction_factor"]//10000
                            if elapsed<info["decay_period"] else 0)

    def update(self):
        self.accumulator=min(self.maximum,self.reference+
            abs(self.reference_index-self.group)*VOLATILITY_SCALE)

    def rate(self,base):
        self.update()
        crossed=self.accumulator*self.spacing
        variable=ceil_div(self.control*crossed*crossed,
                          CONTROL_DENOM*VOLATILITY_SCALE*VOLATILITY_SCALE)
        return min(MAX_DYNAMIC_FEE,base+variable)

    def bounded(self,target,liquidity,zero):
        if liquidity==0 or self.accumulator==self.maximum:
            return target,None,True
        tick=max(-MAX_TICK,min(MAX_TICK,(self.group+(0 if zero else 1))*self.spacing))
        bound=sqrt_price_at_tick(tick)
        if (target>bound if zero else target<bound):
            return target,None,False
        return bound,tick,False

    def advance(self,zero,skipped,actual_tick):
        if skipped:
            self.group=actual_tick//self.spacing
            if not zero and actual_tick%self.spacing==0:
                self.group-=1
            if self.accumulator!=self.maximum:
                self.update()
        self.group+=-1 if zero else 1

    def evidence(self):
        return {"reference_group":self.reference_index,"volatility_reference":self.reference,
            "final_group":self.group,"volatility_accumulator":self.accumulator,
            "observed_unix":self.timestamp,"source_derived":True,"protocol_exact_verified":False}

def limit_order_exact_input(amount,sqrt,zero,fee,fee_on_input,open_amount,partial_amount):
    """Native boundary match: aggregate price rounding, partial cohort first."""
    if (any(type(x) is not int for x in (amount,fee,open_amount,partial_amount))
            or not 0<=amount<=U64 or not 0<=fee<FEE_DENOM
            or not 0<=open_amount<=U64 or not 0<=partial_amount<=U64
            or open_amount+partial_amount>U64
            or type(zero) is not bool or type(fee_on_input) is not bool):
        raise ValueError("invalid CLMM boundary order inputs")
    capacity=open_amount+partial_amount
    price=price_at_sqrt(sqrt,not zero)
    trade_fee=ceil_div(amount*fee,FEE_DENOM) if fee_on_input else 0
    net=amount-trade_fee
    matched=net*price//Q if zero else net*Q//price
    if matched>capacity:
        matched=capacity
        net=ceil_div(capacity*Q,price) if zero else ceil_div(capacity*price,Q)
        trade_fee=ceil_div(net*fee,FEE_DENOM-fee) if fee_on_input else 0
    output_fee=ceil_div(matched*fee,FEE_DENOM) if not fee_on_input else 0
    spent=net+trade_fee
    if not 0<=spent<=amount or not 0<=matched<=capacity or matched<output_fee:
        raise ValueError("CLMM boundary order amount continuity invalid")
    from_partial=min(partial_amount,matched)
    from_open=matched-from_partial
    return {"gross_input_base_units":spent,"net_input_base_units":net,
        "fee_input_base_units":trade_fee,"gross_output_base_units":matched,
        "fee_output_base_units":output_fee,"output_base_units":matched-output_fee,
        "partial_order_output":from_partial,"open_order_output":from_open,
        "remaining_order_output":capacity-matched,"price_x64":price}
