"""Venue-owned source-informed CPMM creator-fee research calculations.

All amounts are integer SPL base units. This is an indicative price study,
not a transaction proposal or signed-output verification.
"""
DEN=1000000

def calculate(reserve_in,reserve_out,amount_in,trade_ppm,creator_ppm,mode,input_index,enabled=True):
    if any(type(x) is not int for x in (reserve_in,reserve_out,amount_in,trade_ppm,creator_ppm,mode,input_index)):
        raise ValueError("integer inputs required")
    if min(reserve_in,reserve_out,amount_in)<=0 or not 0<amount_in<2**64:
        raise ValueError("invalid vault amounts or input")
    if not (0<=trade_ppm<DEN and 0<=creator_ppm<DEN and mode in (0,1,2)
            and input_index in (0,1) and type(enabled) is bool):
        raise ValueError("invalid fee config")
    side_input=(mode==0 or mode==input_index+1)
    rate=creator_ppm if enabled else 0
    ceiling=lambda amount,ppm:(amount*ppm+DEN-1)//DEN
    # Deployed cp-swap CurveCalculator::swap_base_input charges one
    # ceiling-rounded combined input fee and then allocates the creator
    # portion with floor(total_fee * creator_rate / combined_rate).
    # Independently ceiling-rounding the two rates overcharges dust swaps.
    if side_input:
        combined_rate=trade_ppm+rate
        if not 0<combined_rate<DEN:
            raise ValueError("combined fee outside supported native creator split")
        total_fee=ceiling(amount_in,combined_rate)
        creator_input=total_fee*rate//combined_rate
        trading=total_fee-creator_input
    else:
        trading=ceiling(amount_in,trade_ppm)
        creator_input=0
    remaining=amount_in-trading-creator_input
    if remaining<=0:raise ValueError("fee exceeds swap input")
    curve=reserve_out*remaining//(reserve_in+remaining)
    creator_output=ceiling(curve,rate) if not side_input else 0
    received=curve-creator_output
    if not 0<received<reserve_out:raise ValueError("no swap output")
    return {"estimated_output_base_units":received,
            "trade_fee_input_base_units":trading,
            "creator_fee_base_units":creator_input+creator_output,
            "creator_fee_mint_side":"input" if side_input else "output",
            "protocol_exact_verified":False,"simulation_only":True}

def effective_reserves(pool_state,vault_amounts):
    """PoolState.vault_amount_without_fee: exclude accrued fee liabilities."""
    if not isinstance(vault_amounts,list) or len(vault_amounts)!=2:
        raise ValueError("two source vault amounts required")
    out=[]
    for i in (0,1):
        vault=vault_amounts[i]
        keys=[f"protocol_fees_token_{i}",f"fund_fees_token_{i}",
              f"creator_fees_token_{i}"]
        fees=[pool_state.get(k) for k in keys]
        if type(vault)is not int or vault<=0 or any(type(n)is not int or n<0 for n in fees):
            raise ValueError("accrued CPMM fee liabilities not authenticated")
        net=vault-sum(fees)
        if net<=0:raise ValueError("CPMM fees exhaust vault reserves")
        out.append(net)
    return out


def minimum_input_for_output(reserve_in,reserve_out,target_out,trade_ppm,creator_ppm,mode,input_index,enabled=True):
    """Invert the existing integer source model, not the deployed transaction.

    For ceil-rounded fees, gross-ceil(gross*rate/DEN) equals
    floor(gross*(DEN-rate)/DEN). Invert both that operation and the
    constant-product floor exactly. Reprice the boundary and predecessor
    with the original model; never infer a positive amount beyond reserves.
    """
    if (any(type(x) is not int for x in (reserve_in,reserve_out,target_out,trade_ppm,creator_ppm,mode,input_index))
            or not 0<reserve_in<2**64 or not 0<target_out<reserve_out<2**64
            or not 0<=trade_ppm<DEN or not 0<=creator_ppm<DEN
            or mode not in (0,1,2) or input_index not in (0,1) or type(enabled) is not bool):
        raise ValueError("invalid CPMM inverse source parameters")
    creator_rate=creator_ppm if enabled else 0
    input_fee=mode==0 or mode==input_index+1
    rate=trade_ppm+(creator_rate if input_fee else 0)
    if rate>=DEN or (input_fee and rate==0):
        raise ValueError("unsupported CPMM inverse fee mode")
    def ceildiv(a,b):
        return (a+b-1)//b
    curve_target=target_out if input_fee else ceildiv(target_out*DEN,DEN-creator_rate)
    if curve_target>=reserve_out:
        raise ValueError("CPMM target exhausts effective reserve")
    net=ceildiv(reserve_in*curve_target,reserve_out-curve_target)
    gross=ceildiv(net*DEN,DEN-rate)
    if not 0<gross<2**64:
        raise ValueError("CPMM inverse input outside u64")
    def forward(amount):
        return calculate(reserve_in,reserve_out,amount,trade_ppm,creator_ppm,mode,input_index,enabled)
    result=forward(gross)
    if result["estimated_output_base_units"]<target_out:
        raise ValueError("CPMM inverse output reconciliation failed")
    prior=0
    if gross>1:
        try:
            prior=forward(gross-1)["estimated_output_base_units"]
        except ValueError as exc:
            if str(exc) not in ("fee exceeds swap input","no swap output"):
                raise
    if prior>=target_out:
        raise ValueError("CPMM inverse boundary predecessor still meets target")
    return {"input_base_units":gross,"target_output_base_units":target_out,
        "modeled_output_base_units":result["estimated_output_base_units"],
        "predecessor_modeled_output_base_units":prior,"curve_target_base_units":curve_target,
        "net_curve_input_base_units":net,"creator_fee_mint_side":result["creator_fee_mint_side"],
        "protocol_exact_verified":False,"actionable":False,"broadcast":False,
        "live_execution_approved":False}
