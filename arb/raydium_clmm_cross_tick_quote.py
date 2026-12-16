"""Integer exact-input traversal across authenticated Raydium CLMM initialized ticks.

This is a venue-owned Q64.64 swap model, not a quote supplied by a routing
heuristic. Every crossing consumes a fully authenticated TickArrayState tick.
No virtual ticks, guessed tick liquidity, extrapolated arrays, or floating point.
Source prices/fee and tick-array PDA binding are validated by the caller.
"""
Q=1<<64
DEN=1_000_000
SAFE={"actionable":False,"broadcast":False,"live_execution_approved":False}

def ceil_div(x,y):
    if type(x)is not int or type(y)is not int or x<0 or y<=0:
        raise ValueError("invalid CLMM integer ceiling operands")
    return (x+y-1)//y

def delta_input(liquidity,at,limit,zero_for_one):
    if zero_for_one:
        return ceil_div(liquidity*Q*(at-limit),at*limit)
    return ceil_div(liquidity*(limit-at),Q)

def delta_output(liquidity,at,limit,zero_for_one):
    if zero_for_one:
        return liquidity*(at-limit)//Q
    return liquidity*Q*(limit-at)//(at*limit)

def advance_sqrt(liquidity,at,net,zero_for_one):
    if zero_for_one:
        return ceil_div(liquidity*Q*at,liquidity*Q+net*at)
    return at+net*Q//liquidity

def bitmap_coverage(starts,spacing,current_tick,bitmap_bytes,extension_raw=None):
    """Check the default PoolState bitmap; never infer absence from a missing PDA.

    The bytes must originate from the same authenticated pool snapshot as
    current_tick and the decoded tick arrays. Extension range is deliberately
    unsupported here. A set bit requires a captured array, while an unset
    bit proves that the pool's default bitmap contains no initialized array
    at that position. Missing accounts are not manufactured or hydrated.
    """
    if not isinstance(bitmap_bytes,bytes) or len(bitmap_bytes)!=128:
        raise ValueError("CLMM default bitmap bytes missing or malformed")
    span=60*spacing
    anchor=current_tick//span*span
    from arb.raydium_clmm_ticks import bitmap_bit
    def initialized(start):
        if start%span:
            raise ValueError("CLMM bitmap array start misaligned")
        return bitmap_bit(bitmap_bytes,start//span,extension_raw)
    if any(not initialized(start) for start in starts):
        raise ValueError("CLMM captured array contradicts source bitmap")
    if initialized(anchor) and anchor not in starts:
        raise ValueError("CLMM active initialized array missing from authenticated range")
    def cover(target):
        empty=[]
        for start in range(min(anchor,target),max(anchor,target)+span,span):
            bit=initialized(start)
            if bit and start not in starts:
                raise ValueError("CLMM initialized array missing across source bitmap range")
            if not bit:
                empty.append(start)
        return empty
    return cover


def quote_across_initialized_ticks(state,mint_in,amount_in,fee_rate_ppm,ticks,
                                  *,max_crossings=32,fee_on_input=True,
                                  default_bitmap_bytes=None,extension_bitmap_bytes=None,
                                  native_protocol_math=False,dynamic_fee_info=None,observed_unix=None):
    """Simulate crossing source-initialized ticks, respecting per-tick liquidity net.

    Fee rounding is per swap step. A limit-cross requires enough gross input to
    cover its net input plus the fee (ceil), with any unspent amount conserved.
    If the active liquidity becomes zero or a next tick is missing, reject.
    """
    if type(fee_on_input)is not bool or type(native_protocol_math) is not bool:
        raise ValueError("CLMM source fee collection mode must be explicit")
    if dynamic_fee_info is not None and not native_protocol_math:
        raise ValueError("CLMM dynamic fee requires native protocol tick arithmetic")
    if type(amount_in)is not int or not 0<amount_in<2**64:
        raise ValueError("CLMM exact input must fit u64")
    if type(fee_rate_ppm)is not int or not 0<=fee_rate_ppm<DEN:
        raise ValueError("CLMM authenticated fee ppm required")
    if type(max_crossings)is not int or not 0<=max_crossings<=256:
        raise ValueError("CLMM crossing limit invalid")
    m0,m1=state["token_mint_0"],state["token_mint_1"]
    if mint_in not in (m0,m1) or m0==m1:
        raise ValueError("CLMM source mint direction mismatch")
    zero=mint_in==m0
    price=state.get("sqrt_price_x64")
    liq=state.get("liquidity")
    tick=state.get("tick_current")
    if (any(type(x)is not int for x in (price,liq,tick))
            or not 0<price<1<<128 or not 0<liq<1<<128):
        raise ValueError("CLMM current price or liquidity absent")
    if not isinstance(ticks,list) or not 1<=len(ticks)<=300:
        raise ValueError("source initialized tick inventory empty or unbounded")
    # Nonadjacent on-chain arrays can conceal intervening initialized
    # liquidity. Require explicit positional range coverage when supplied.
    # The caller performs same-slot PDA and program ownership authentication.
    starts=state.get("authenticated_tick_array_starts")
    coverage=None
    proven_empty=set()
    if default_bitmap_bytes is not None and starts is None:
        raise ValueError("CLMM bitmap proof requires captured array starts")
    if starts is not None:
        spacing=state.get("tick_spacing")
        if (not isinstance(starts,list) or not starts or
                any(type(v)is not int for v in starts) or len(set(starts))!=len(starts)
                or type(spacing)is not int or spacing<=0):
            raise ValueError("CLMM authenticated tick array range malformed")
        span=60*spacing
        anchor=tick//span*span
        for start in starts:
            if start%span:
                raise ValueError("CLMM tick array range not aligned")
        if default_bitmap_bytes is not None:
            coverage=bitmap_coverage(starts,spacing,tick,default_bitmap_bytes,extension_bitmap_bytes)
        elif anchor not in starts:
            raise ValueError("CLMM active tick array missing from authenticated range")
    by_index={}
    for row in ticks:
        if not isinstance(row,dict):
            raise ValueError("malformed CLMM source initialized tick")
        i,net,gross=(row.get(k) for k in ("tick_index","liquidity_net","liquidity_gross"))
        opened=row.get("orders_amount",0);partial=row.get("part_filled_orders_remaining",0)
        if (any(type(x)is not int for x in (i,net,gross,opened,partial)) or
                i in by_index or not -443636<=i<=443636 or
                gross<0 or abs(net)>gross or not 0<=opened<=((1<<64)-1)
                or not 0<=partial<=((1<<64)-1) or opened+partial>=1<<64
                or (not gross and not (native_protocol_math and opened+partial))
                or (not native_protocol_math and (opened or partial))):
            raise ValueError("source CLMM tick index, liquidity or uniqueness invalid")
        if starts is not None and (i%spacing or i//span*span not in starts):
            raise ValueError("CLMM initialized tick not in authenticated array")
        by_index[i]=row
    from arb.orca_tick_math import sqrt_price_from_tick_index
    from arb.raydium_clmm_native_math import sqrt_price_at_tick,DynamicFeeWalk,limit_order_exact_input
    tick_price=sqrt_price_at_tick if native_protocol_math else sqrt_price_from_tick_index
    dynamic=DynamicFeeWalk(dynamic_fee_info,state["tick_spacing"],tick,observed_unix) if dynamic_fee_info is not None else None
    order_steps=[]
    remaining=amount_in
    fee_total=out=0
    fee_input_total=0
    fee_output_total=0
    current_tick=tick
    crossed=[]
    steps=[]
    while remaining:
        candidates=([i for i in by_index if i<=current_tick] if zero
                    else [i for i in by_index if i>current_tick])
        if not candidates:
            raise ValueError("CLMM next initialized tick missing from source account inventory")
        target_index=max(candidates) if zero else min(candidates)
        if starts is not None:
            target_start=target_index//span*span
            if coverage is not None:
                proven_empty.update(coverage(target_start))
            else:
                first=min(anchor,target_start)
                last=max(anchor,target_start)
                for array_start in range(first,last+span,span):
                    if array_start not in starts:
                        raise ValueError("CLMM source tick array range has an unobserved gap")
        actual_target=tick_price(target_index)
        rate=dynamic.rate(fee_rate_ppm) if dynamic is not None else fee_rate_ppm
        target,group_tick,skipped=dynamic.bounded(actual_target,liq,zero) if dynamic is not None else (actual_target,None,True)
        if zero and target>price:
            raise ValueError("CLMM downwards initialized tick above active price")
        if not zero and target<price:
            raise ValueError("CLMM upwards initialized tick below active price")
        # A source tick at the current exact price must still apply its signed
        # liquidity delta; the zero-delta crossing does not spend swap input.
        needed=delta_input(liq,price,target,zero)
        gross_to_limit=(ceil_div(needed*DEN,DEN-rate)
                        if fee_on_input else needed)
        if remaining>=gross_to_limit:
            spent=gross_to_limit
            next_price=target
            reached=True
            net_in=needed
        else:
            spent=remaining
            fee=ceil_div(spent*rate,DEN) if fee_on_input else 0
            net_in=spent-fee
            if net_in<=0:
                raise ValueError("CLMM input entirely exhausted by swap fees")
            next_price=advance_sqrt(liq,price,net_in,zero)
            if next_price==price or (next_price<=target if zero else next_price>=target):
                raise ValueError("CLMM zero price movement or unverified tick crossing")
            reached=False
            if native_protocol_math and fee_on_input:
                net_in=delta_input(liq,price,next_price,zero)
        if spent<0 or spent>remaining or not 0<=net_in<=spent:
            raise ValueError("CLMM swap input accounting underflow")
        fee=spent-net_in
        gross_out=delta_output(liq,price,next_price,zero)
        output_fee=ceil_div(gross_out*rate,DEN) if not fee_on_input else 0
        got=gross_out-output_fee
        if got<0:
            raise ValueError("CLMM output calculation negative")
        remaining-=spent
        fee_total+=fee+output_fee
        fee_input_total+=fee
        fee_output_total+=output_fee
        out+=got
        steps.append({"from_sqrt_x64":price,"to_sqrt_x64":next_price,
                      "source_next_tick":target_index,"gross_input_base_units":spent,
                      "net_input_base_units":net_in,"fee_input_base_units":fee,
                      "output_base_units":got,
                      "gross_output_base_units":gross_out,
                      "fee_output_base_units":output_fee,
                      "liquidity_before":liq,
                      "initialized_tick_crossed":reached and target==actual_target,
                      **({"effective_fee_rate_ppm":rate,"dynamic_tick_group":dynamic.group,
                          "dynamic_group_boundary":group_tick} if dynamic is not None else {})})
        price=next_price
        if len(steps)>1024:
            raise ValueError("CLMM native dynamic step budget exhausted")
        if not reached:
            break
        if target!=actual_target:
            if dynamic is None or group_tick is None:
                raise ValueError("CLMM synthetic group boundary without dynamic fee state")
            dynamic.advance(zero,False,group_tick)
            continue
        record=by_index[target_index]
        opened=record.get("orders_amount",0);partial=record.get("part_filled_orders_remaining",0)
        if native_protocol_math and opened+partial:
            order=limit_order_exact_input(remaining,price,zero,rate,fee_on_input,opened,partial) if remaining else None
            if order is not None:
                remaining-=order["gross_input_base_units"]
                out+=order["output_base_units"]
                fee_input_total+=order["fee_input_base_units"]
                fee_output_total+=order["fee_output_base_units"]
                order_steps.append({"tick_index":target_index,"effective_fee_rate_ppm":rate,
                    "source_open_order_amount":opened,"source_partial_order_amount":partial,**order})
                steps.append({"from_sqrt_x64":price,"to_sqrt_x64":price,
                    "source_next_tick":target_index,"liquidity_before":liq,
                    "initialized_tick_crossed":False,"step_kind":"LIMIT_ORDER_MATCH",**order})
            # Liquidity is crossed only after the unfilled order cohort clears.
            if order is None or order["remaining_order_output"]:
                steps[-1]["initialized_tick_crossed"]=False
                if remaining:
                    raise ValueError("CLMM limit-order remainder with unconsumed input")
                break
        if len(crossed)>=max_crossings:
            if remaining:raise ValueError("CLMM authenticated crossing budget exhausted")
            break
        change=by_index[target_index]["liquidity_net"]
        after=liq-change if zero else liq+change
        if not (0<=after<1<<128 if native_protocol_math else 0<after<1<<128):
            if remaining or native_protocol_math:raise ValueError("CLMM crossing has zero or invalid next liquidity")
        liq=after
        crossed.append({"tick_index":target_index,
                        "source_liquidity_net":change,
                        "liquidity_after_crossing":liq})
        current_tick=target_index-1 if zero else target_index
        if dynamic is not None:
            dynamic.advance(zero,skipped,target_index)
        elif not native_protocol_math and len(steps)>max_crossings+1:
            raise ValueError("CLMM crossing iteration bound")
    if remaining or not 0<out<2**64:
        raise ValueError("CLMM source arrays cannot fully fill positive exact input")
    return {"status":"SOURCE_AUTHENTICATED_CLMM_CROSS_TICK_MODEL",
            "amount_in":amount_in,"amount_out":out,
            "input_mint":mint_in,"output_mint":m1 if zero else m0,
            "fee_input_base_units":fee_input_total,
            "fee_output_base_units":fee_output_total,
            "fee_collection_mode":"INPUT" if fee_on_input else "OUTPUT",
            "source_fee_collection_mode_verified":False,
            "final_sqrt_price_x64":price,
            "crossed_ticks":len(crossed),"crossed_source_liquidity":crossed,
            "steps":steps,"exact_input_filled":True,
            "default_pool_bitmap_coverage_used":coverage is not None,
            "bitmap_proven_empty_array_starts":sorted(proven_empty),
            "tick_array_liquidity_source_verified":True,
            **({"native_tick_math":"RAYDIUM_Q64_RECIPROCAL"} if native_protocol_math else {}),
            **({"limit_order_matches":order_steps} if order_steps else {}),
            **({"dynamic_fee_walk":dynamic.evidence()} if dynamic is not None else {}),
            "protocol_exact_verified":False,"signed_simulation_verified":False,**SAFE}
