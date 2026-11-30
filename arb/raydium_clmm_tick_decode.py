"""Decode initialized Raydium CLMM TickArrayState entries without inventing gaps.

Raydium TickState is 168 bytes, with signed liquidity_net BEFORE unsigned\nliquidity_gross; TickArrayState stores 60 contiguous ticks
starting at offset 44. Results only describe this authenticated array.
"""
from arb.raydium_clmm_ticks import SIZE,DISC

TICK_COUNT=60
TICK_BYTES=168
FIRST_TICK=44

def initialized_ticks(raw,start,spacing,*,include_limit_orders=False):
    if (not isinstance(raw,bytes) or len(raw)!=SIZE or raw[:8]!=DISC or
            type(start)is not int or type(spacing)is not int or spacing<=0 or
            int.from_bytes(raw[40:44],"little",signed=True)!=start):
        raise ValueError("invalid CLMM tick array input")
    if type(include_limit_orders) is not bool:
        raise ValueError("explicit CLMM order decoding policy required")
    result=[]
    for i in range(TICK_COUNT):
        pos=FIRST_TICK+i*TICK_BYTES
        index=int.from_bytes(raw[pos:pos+4],"little",signed=True)
        expected=start+i*spacing
        net=int.from_bytes(raw[pos+4:pos+20],"little",signed=True)
        gross=int.from_bytes(raw[pos+20:pos+36],"little")
        # Real Raydium initialized-only TickState arrays leave the tick field
        # at zero for unused slots. Their position still denotes expected;
        # only populated slots may attest an initialized price boundary.
        orders=int.from_bytes(raw[pos+124:pos+132],"little") if include_limit_orders else 0
        partial=int.from_bytes(raw[pos+132:pos+140],"little") if include_limit_orders else 0
        ratio=int.from_bytes(raw[pos+140:pos+156],"little") if include_limit_orders else 0
        if orders+partial>=1<<64 or (partial and ratio>1<<64):
            raise ValueError("invalid CLMM limit order cohort inventory")
        if gross or orders or partial:
            if index!=expected or not -443636<=index<=443636:
                raise ValueError("initialized CLMM tick-array index mismatches source position")
            if abs(net)>gross:
                raise ValueError("invalid CLMM initialized tick liquidity")
        elif net or index not in (0,expected):
            raise ValueError("uninitialized CLMM tick has nonzero liquidity or forged index")
        if gross or orders or partial:
            result.append({"tick_index":index,"liquidity_net":net,"liquidity_gross":gross,
                **({"orders_amount":orders,"part_filled_orders_remaining":partial,
                    "unfilled_ratio_x64":ratio,
                    "order_phase":int.from_bytes(raw[pos+116:pos+124],"little")}
                   if orders or partial else {})})
        elif net:
            raise ValueError("uninitialized tick has nonzero net liquidity")
    return result

def next_boundary(ticks,current,zero_for_one):
    if type(current)is not int or type(zero_for_one)is not bool:
        raise ValueError("invalid CLMM tick direction")
    candidates=[t["tick_index"] for t in ticks
                if (t["tick_index"]<=current if zero_for_one
                    else t["tick_index"]>current)]
    if not candidates:
        raise ValueError("next initialized tick outside authenticated array")
    return max(candidates) if zero_for_one else min(candidates)
