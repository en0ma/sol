"""Conservative integer exact-input Whirlpool multi-tick quote prototype.

All tick sqrt prices and signed liquidity deltas must come from separately
validated, slot-consistent accounts. This pure model does not prove those inputs,
match all Whirlpool fee rounding, build swaps or authorize execution.
"""

Q = 1 << 64
FEE_DENOM = 1_000_000

from contextlib import contextmanager
from contextvars import ContextVar
ZERO_LIQUIDITY_POLICY="WHIRLPOOL_FIXED_FEE_AUTHENTICATED_ZERO_LIQUIDITY_CROSSING_V1"
_zero_liquidity=ContextVar("orca_zero_liquidity",default=False)


def active_zero_liquidity_policy():
    return ZERO_LIQUIDITY_POLICY if _zero_liquidity.get() else None


@contextmanager
def zero_liquidity_scope(enabled=True):
    if type(enabled) is not bool:
        raise ValueError("explicit Whirlpool zero liquidity policy required")
    token=_zero_liquidity.set(enabled)
    try:
        yield
    finally:
        _zero_liquidity.reset(token)


def _ceil(n, d):
    return (n + d - 1) // d


def quote_multitick(state, mint_in, amount_in, ticks, *, max_crossings=12,
                    terminal_boundary=None):
    """Consume exact input across ordered initialized ticks, failing closed.

    ticks: [{'tick_index': int, 'sqrt_price_x64': int,
             'liquidity_net': int}, ...] in swap traversal order. All values
    must be decoded and externally verified before use.
    """
    if type(amount_in) is not int or not 0 < amount_in < (1 << 64):
        raise ValueError('invalid exact input amount')
    if type(max_crossings) is not int or not 0 <= max_crossings <= 64:
        raise ValueError('invalid crossing budget')
    if not isinstance(ticks, list) or len(ticks) > 64:
        raise ValueError('invalid tick budget')
    a, b = state['token_mint_a'], state['token_mint_b']
    if mint_in not in (a, b):
        raise ValueError('mint not in pool')
    down = mint_in == a
    p, liquidity, fee = int(state['sqrt_price_x64']), int(state['liquidity']), state['fee_rate_hundredths_bps']
    allow_empty=_zero_liquidity.get()
    minimum_liquidity=0 if allow_empty else 1
    if not 0 < p < (1 << 128) or not minimum_liquidity <= liquidity < (1 << 128):
        raise ValueError('invalid price or liquidity')
    if type(fee) is not int or not 0 <= fee < FEE_DENOM:
        raise ValueError('invalid fee')
    previous = p
    previous_index = state.get("tick_current_index")
    if type(previous_index) is not int:
        raise ValueError("missing current tick index")
    prepared = []
    for t in ticks:
        if not isinstance(t, dict) or type(t.get('sqrt_price_x64')) is not int or type(t.get('liquidity_net')) is not int or type(t.get('tick_index')) is not int:
            raise ValueError('incomplete tick metadata')
        target, net = t['sqrt_price_x64'], t['liquidity_net']
        index = t["tick_index"]
        if not (index <= previous_index if down else index > previous_index):
            raise ValueError("unordered or wrong-direction tick index")
        previous_index = index
        if not 0 < target < (1 << 128) or not (-1 << 127) <= net < (1 << 127):
            raise ValueError('invalid tick price or liquidity net')
        at_current_boundary=(not prepared and down and index==state["tick_current_index"]
                             and target==p)
        if not at_current_boundary and not (target < previous if down else target > previous):
            raise ValueError('unordered or wrong-direction tick price')
        previous = target
        prepared.append((target, net, t['tick_index']))
    if terminal_boundary is not None:
        if (not isinstance(terminal_boundary,dict)
                or type(terminal_boundary.get("tick_index")) is not int
                or type(terminal_boundary.get("sqrt_price_x64")) is not int):
            raise ValueError("invalid authenticated terminal price boundary")
        boundary_tick=terminal_boundary["tick_index"]
        boundary_price=terminal_boundary["sqrt_price_x64"]
        if (not 0<boundary_price<1<<128
                or not (boundary_tick<previous_index and boundary_price<previous if down
                        else boundary_tick>previous_index and boundary_price>previous)):
            raise ValueError("terminal price boundary must follow initialized ticks")
        # A stop bound is not a synthetic initialized tick. It cannot change
        # liquidity, be crossed or consume input beyond observed coverage.
        prepared.append((boundary_price,None,boundary_tick))
    if not prepared:
        raise ValueError('missing initialized tick coverage')
    remaining, output, crosses, steps = amount_in, 0, 0, []
    for target, net, tick_index in prepared:
        stop_only=net is None
        if allow_empty and liquidity==0:
            # SDK compute_swap reaches the next price with zero input/output
            # when active liquidity is zero. Only an actual initialized tick
            # may reintroduce liquidity; never move beyond a source stop bound.
            if stop_only:
                raise ValueError("zero liquidity reaches authenticated terminal price boundary")
            if crosses>=max_crossings:
                raise ValueError("crossing budget exceeded")
            next_liquidity=-net if down else net
            if not 0<=next_liquidity<1<<128:
                raise ValueError("invalid zero-liquidity initialized crossing")
            crosses+=1
            steps.append({"kind":"cross","tick_index":tick_index,"input":0,"output":0,
                "liquidity_after":str(next_liquidity),"zero_liquidity_interval":True})
            liquidity,p=next_liquidity,target
            continue
        required_net = (_ceil(liquidity * Q * (p - target), p * target)
                        if down else _ceil(liquidity * (target - p), Q))
        if required_net == 0:
            if not down or crosses!=0 or tick_index!=state["tick_current_index"] or target!=p:
                raise ValueError('invalid zero-input crossing')
            if crosses>=max_crossings:
                raise ValueError("crossing budget exceeded")
            next_liquidity=liquidity-net
            if not minimum_liquidity<=next_liquidity<1<<128:
                raise ValueError('invalid liquidity following tick crossing')
            liquidity=next_liquidity
            crosses+=1
            steps.append({'kind':'cross','tick_index':tick_index,'input':0,'output':0,
                          'liquidity_after':str(liquidity)})
            continue
        if required_net < 0:
            raise ValueError('invalid negative-input crossing')
        required_gross = _ceil(required_net * FEE_DENOM, FEE_DENOM - fee)
        if remaining < required_gross:
            effective = remaining - _ceil(remaining * fee, FEE_DENOM)
            if effective <= 0:
                raise ValueError('input consumed by fees')
            if down:
                next_p = _ceil(liquidity * Q * p, liquidity * Q + effective * p)
                step_out = liquidity * (p - next_p) // Q
            else:
                next_p = p + effective * Q // liquidity
                step_out = liquidity * Q * (next_p - p) // (p * next_p)
            if not (target < next_p < p if down else p < next_p < target):
                raise ValueError('partial step reached tick unexpectedly')
            if step_out <= 0:
                raise ValueError('dust output')
            output += step_out
            steps.append({'kind': 'partial', 'input': remaining, 'output': step_out,
                          'post_sqrt_price_x64': str(next_p)})
            remaining = 0
            p = next_p
            break
        if stop_only:
            raise ValueError("input reaches authenticated terminal price boundary")
        if crosses >= max_crossings:
            raise ValueError("crossing budget exceeded")
        if down:
            step_out = liquidity * (p - target) // Q
        else:
            step_out = liquidity * Q * (target - p) // (p * target)
        if step_out <= 0:
            raise ValueError('dust at tick crossing')
        next_liquidity = liquidity - net if down else liquidity + net
        if not minimum_liquidity <= next_liquidity < (1 << 128):
            raise ValueError('invalid liquidity following tick crossing')
        remaining -= required_gross
        output += step_out
        crosses += 1
        steps.append({'kind': 'cross', 'tick_index': tick_index,
                      'input': required_gross, 'output': step_out,
                      'liquidity_after': str(next_liquidity)})
        liquidity, p = next_liquidity, target
        if remaining == 0:
            break
    if remaining != 0:
        raise ValueError('missing tick coverage for remaining input')
    if allow_empty and output<=0:
        raise ValueError('zero liquidity traversal lacks positive aggregate output')
    return {'status': 'INDICATIVE_MULTITICK_ONLY', 'mint_in': mint_in,
            'mint_out': b if down else a, 'amount_in': amount_in,
            'estimated_output_base_units': output, 'ticks_crossed': crosses,
            'post_sqrt_price_x64': str(p), 'post_liquidity': str(liquidity),
            'steps': steps, 'actionable': False, 'executable_quote': False,
            'simulation_verified': False}


def quote_from_decoded_arrays(state, mint_in, amount_in, arrays, sqrt_price_at_tick=None,
                              *, max_crossings=12,canonical_sequence=False):
    """Bridge validated tick observations to the indicative multi-tick model.

    The price converter is an injected, independently verified tick-math
    implementation. Missing or unsupported arrays, unaligned tick indexes,
    and gaps in the array traversal fail closed. No on-chain validation is
    implied by providing a callback, and the result is never executable.
    """
    from arb.whirlpool_ticks import ARRAY_TICKS,start_tick,MAX_TICK,canonical_swap_array_starts,valid_quote_array_status
    if type(canonical_sequence) is not bool:
        raise ValueError("explicit Whirlpool quote array policy required")
    if sqrt_price_at_tick is None:
        from arb.orca_tick_math import sqrt_price_from_tick_index
        sqrt_price_at_tick = sqrt_price_from_tick_index
    if not callable(sqrt_price_at_tick):
        raise ValueError("missing tick price converter")
    if not isinstance(arrays, list) or not 1 <= len(arrays) <= 9:
        raise ValueError("invalid array coverage")
    spacing = state.get("tick_spacing")
    current = state.get("tick_current_index")
    if type(spacing) is not int or spacing <= 0 or type(current) is not int:
        raise ValueError("invalid Whirlpool tick metadata")
    if mint_in not in (state["token_mint_a"], state["token_mint_b"]):
        raise ValueError("mint not in pool")
    down = mint_in == state["token_mint_a"]
    span = ARRAY_TICKS * spacing
    indexed = {}
    for entry in arrays:
        if not isinstance(entry, dict) or type(entry.get("start_tick")) is not int:
            raise ValueError("invalid decoded tick array")
        start = entry["start_tick"]
        if start % span or start in indexed:
            raise ValueError("duplicate or unaligned tick array")
        indexed[start] = entry
    first=canonical_swap_array_starts(current,spacing,down)[0] if canonical_sequence else start_tick(current,spacing)
    start=first
    step = -span if down else span
    ticks = []
    covered = 0
    first_gap = None
    while covered < len(indexed):
        entry = indexed.get(start)
        if entry is None or not valid_quote_array_status(entry):
            if covered == 0:
                raise ValueError("missing or unsupported tick array")
            first_gap = start
            break
        records = entry.get("ticks")
        if not isinstance(records, list):
            raise ValueError("missing decoded ticks")
        local = []
        seen = set()
        for record in records:
            if not isinstance(record, dict):
                raise ValueError("invalid tick record")
            ix, net = record.get("tick_index"), record.get("liquidity_net")
            if (type(ix) is not int or ix in seen or not start <= ix < start + span
                    or (ix-start) % spacing):
                raise ValueError("invalid initialized tick index")
            seen.add(ix)
            if type(net) is not str or not net.lstrip("-").isdigit():
                raise ValueError("invalid tick liquidity")
            if (ix <= current if down else ix > current):
                price = sqrt_price_at_tick(ix)
                if type(price) is not int:
                    raise ValueError("invalid converted tick price")
                local.append({"tick_index": ix, "sqrt_price_x64": price,
                              "liquidity_net": int(net)})
        ticks.extend(sorted(local, key=lambda t: t["tick_index"], reverse=down))
        covered += 1
        start += step
    # Bound the nearest observed initialized ticks, preserving trade order.
    # Missing farther liquidity is never silently synthesized.
    truncated_ticks=len(ticks)>64
    ticks=ticks[:64]
    if canonical_sequence and not truncated_ticks and covered:
        # All records in the contiguous authenticated prefix were checked.
        # The last usable initializable tick is a conservative stop bound:
        # no extrapolation into unobserved or null arrays.
        last_start=first+(covered-1)*step
        edge=max(-MAX_TICK,min(MAX_TICK,last_start if down else last_start+span-spacing))
        last_tick=ticks[-1]["tick_index"] if ticks else current
        if edge<last_tick if down else edge>last_tick:
            boundary_price=sqrt_price_at_tick(edge)
            result=quote_multitick(state,mint_in,amount_in,ticks,
                max_crossings=max_crossings,terminal_boundary={
                    "tick_index":edge,"sqrt_price_x64":boundary_price})
            return {**result,"tick_arrays_examined":covered,
                "first_unavailable_array_start":first_gap,
                "source":"CANONICAL_AUTHENTICATED_TICK_PREFIX_AND_TERMINAL_BOUND",
                "directional_boundary_tick":edge,
                "directional_boundary_sqrt_price_x64":str(boundary_price),
                "terminal_boundary_crossed":False,
                "actionable":False,"executable_quote":False}
    if not ticks:
        # An authenticated current array with no initialized ticks in the
        # direction still proves a finite no-crossing price interval. Use its
        # edge only as a STOP boundary, never as a liquidity event. Larger
        # trades must fail closed rather than crossing a fabricated tick.
        current_array=indexed.get(first)
        if current_array is None or not valid_quote_array_status(current_array):
            raise ValueError("missing authenticated current tick array")
        edge=(first if down else first+span-spacing)
        if canonical_sequence:
            edge=max(-MAX_TICK,min(MAX_TICK,edge))
        if not (edge<current if down else edge>current):
            raise ValueError("no within-array price interval")
        records=current_array.get("ticks")
        if not isinstance(records,list):
            raise ValueError("unverified current tick array records")
        # The contiguous traversal above validated every current-array record.
        # Whirlpool A->B includes the current tick; B->A excludes it.
        # Opposite-side initialized ticks cannot affect this partial step.
        if any((r["tick_index"]<=current if down else r["tick_index"]>current)
               for r in records):
            raise ValueError("directional initialized tick cannot be ignored")
        edge_price=sqrt_price_at_tick(edge)
        ticks=[{"tick_index":edge,"sqrt_price_x64":edge_price,
                "liquidity_net":0}]
        result=quote_multitick(state,mint_in,amount_in,ticks,max_crossings=0)
        if result["ticks_crossed"]!=0:
            raise ValueError("synthetic boundary cannot be crossed")
        return {**result,"tick_arrays_examined":1,
                "first_unavailable_array_start":first_gap,
                "source":("VERIFIED_CURRENT_ARRAY_NO_DIRECTIONAL_INITIALIZED_TICKS"
                          if records else "VERIFIED_CURRENT_ARRAY_NO_INITIALIZED_TICKS"),
                "source_array_layout":current_array["status"],
                "directional_boundary_tick":edge,
                "directional_boundary_sqrt_price_x64":str(edge_price),
                "source_current_array_start":current_array["start_tick"],
                "source_current_array_initialized_tick_count":len(records),
                "actionable":False,"executable_quote":False}
    result = quote_multitick(state, mint_in, amount_in, ticks,
                             max_crossings=max_crossings)
    return {**result, "tick_arrays_examined": covered,
            "first_unavailable_array_start": first_gap,
            "source": "SUPPLIED_ARRAYS_AND_REFERENCE_TICK_MATH",
            "actionable": False, "executable_quote": False}
