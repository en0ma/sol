"""Meteora DLMM source-account-backed fee-envelope exact-input quotation.

This is a usable bounded economic primitive, not a guessed effective fee.
Both endpoints consume real decoded liquidity in directional bins at two
authenticated static/maximum-fee boundaries. Conservative minimum output
is only valid for the supplied bounded bin inventory and fee envelope; no
protocol-exact, executable, or profitability assertions are made.
"""
from arb.meteora_dlmm_source_bin_decoder import decode_from_fixture,directional_bins
from arb.meteora_dlmm_source_fee_decoder import fee_bounds_from_fixture,FEE_PRECISION,static_parameters,limit_order_supported
from arb.meteora_dlmm_bin_preflight import active_bin_array_index
from arb.meteora_dlmm_bin_quote import quote_bins
from arb.fixture_quote_execution_pipeline import extract_pool_states
SAFE={"actionable":False,"broadcast":False,"live_execution_approved":False}

def quote_fee_envelope(fixture, *, pool, mint_in, amount_in, observed_unix,
                       maximum_arrays=None):
    if type(amount_in)is not int or not 0<amount_in<2**64:
        raise ValueError("positive DLMM integer input required")
    from arb.meteora_dlmm_bitmap_path import valid_bitmap_budget,EXTENDED_BITMAP_ARRAY_BUDGET,EXTENDED_BITMAP_POLICY
    if maximum_arrays is not None and not valid_bitmap_budget(maximum_arrays):
        raise ValueError("bounded DLMM array traversal required")
    rows=extract_pool_states(fixture)
    row=next((x for x in rows if x["venue"]=="meteora_dlmm"
              and x["address"]==pool),None)
    if row is None or any(fixture.get(k)is not False for k in SAFE):
        raise ValueError("source-owned DLMM pool fixture required")
    state=row["decoded_pool_state"]
    x=state["token_x_mint"];y=state["token_y_mint"]
    if mint_in not in (x,y):
        raise ValueError("DLMM source input mint mismatch")
    direction=mint_in==x
    # A quote may not silently use an extension claim that diverges from
    # captured original bytes. The existing contiguous-bin model is unchanged.
    extension_evidence=None
    directional_proof=None
    for proof in fixture.get("leg_evidence_by_index",[]):
        if proof.get("venue")=="meteora_dlmm" and proof.get("pool")==pool:
            aux=proof.get("auxiliary") or {}
            if aux.get("bitmap_extension_source") is not None:
                from arb.meteora_dlmm_bin_preflight import verified_bitmap_extension_address
                verified_bitmap_extension_address(pool,aux,fixture)
                extension_evidence=aux["bitmap_extension_source"]
                if aux.get("directional_bin_source") is not None:
                    directional_proof=aux
    claim=(directional_proof or {}).get("directional_bin_source",{})
    extended=claim.get("extended_bitmap_policy")==EXTENDED_BITMAP_POLICY
    maximum_arrays=maximum_arrays if maximum_arrays is not None else (
        EXTENDED_BITMAP_ARRAY_BUDGET if extended else 8 if directional_proof else 3)
    if maximum_arrays>8 and not extended:
        raise ValueError("extended DLMM quote requires explicit captured path")
    if maximum_arrays>3 and directional_proof is None:
        raise ValueError("extended DLMM traversal requires contextual bitmap coverage")
    from arb.meteora_dlmm_bitmap_path import research_array_limit
    maximum_arrays=research_array_limit(maximum_arrays)
    active=state["active_id"]
    center=active_bin_array_index(active)
    indices=[center+(-i if direction else i) for i in range(maximum_arrays)]
    arrays=[]
    missing=[]
    bitmap_walk=None
    skipped=[]
    if directional_proof is not None:
        from arb.meteora_dlmm_source_bin_decoder import bitmap_directional_bins
        bitmap_walk=bitmap_directional_bins(fixture,pool=pool,active_id=active,
            x_to_y=direction,proof=directional_proof,maximum_arrays=maximum_arrays)
        arrays=bitmap_walk["arrays"]
        missing=bitmap_walk["missing_arrays"]
        skipped=bitmap_walk["verified_empty_arrays"]
    else:
        for index in indices:
            try:
                arrays.append(decode_from_fixture(fixture,pool=pool,array_index=index))
            except ValueError as exc:
                missing.append({"array_index":index,"reason":str(exc)[:160]})
                if index==center:break
    if not arrays:
        return {"status":"SOURCE_NATIVE_DLMM_BIN_ARRAY_BLOCKED",
                "pool":pool,"source_slot":fixture["state_accounts_observed_slot"],
                "missing_arrays":missing,"protocol_exact_verified":False,**SAFE}
    selection=bitmap_walk if bitmap_walk is not None else directional_bins(
        arrays,active_id=active,x_to_y=direction,maximum_bins=maximum_arrays*70)
    bins=selection["bins"]
    rates=fee_bounds_from_fixture(fixture,pool=pool,observed_unix=observed_unix)
    mode=rates["static"]["collect_fee_mode"]
    if mode not in (0,1):
        raise ValueError("unsupported DLMM fee collection mode")
    fee_on_input=(mode==0 or not direction)
    import base64
    encoded=fixture["accounts"][pool].get("data")
    if not isinstance(encoded,list) or len(encoded)!=2 or encoded[1]!="base64":
        raise ValueError("source DLMM pool bytes missing for dynamic fee calculation")
    raw=base64.b64decode(encoded[0],validate=True)
    static=static_parameters(raw)
    if (rates["static"].get("function_type")!=static["function_type"]
            or mode!=static["collect_fee_mode"]):
        raise ValueError("DLMM source fee mode differs from decoded pool bytes")
    limit_order_support=limit_order_supported(raw)
    order_options={"model_limit_orders":True,"protocol_share":static["protocol_share"]} if limit_order_support else {}
    if limit_order_support:
        order_options.update(source_bin_step=state["bin_step"],
            source_bin_range=(max(-443636,static["min_bin_id"]),min(443636,static["max_bin_id"])))
    outcomes=[]
    for name,rate in (("minimum_effective_fee",rates["minimum_total_fee_rate_numerator"]),
                      ("maximum_effective_fee",rates["maximum_total_fee_rate_numerator"])):
        try:
            priced=quote_bins(amount_in=amount_in,swap_x_for_y=direction,bins=bins,
                              total_fee_rate=rate,max_bins=maximum_arrays*70,fee_on_input=fee_on_input,
                              limit_order_support=limit_order_support,**order_options)
            outcomes.append({"fee_bound":name,"fee_rate_numerator":rate,
                             "amount_out":priced["amount_out"],
                             "fee_input_base_units":priced["fee_input_base_units"],
                             "fee_output_base_units":priced["fee_output_base_units"],
                             "bins_consumed":priced["bins_traversed"],
                             **({"limit_order_liquidity_modeled":True} if priced.get("limit_order_liquidity_modeled") else {}),
                             "complete_fill":True})
        except ValueError as exc:
            outcomes.append({"fee_bound":name,"fee_rate_numerator":rate,
                             "complete_fill":False,"blocker":str(exc)[:160]})
    # Actual LbPair volatility fields drive an independent integer
    # fee trajectory, rather than substituting a static guessed tier.
    from arb.meteora_dlmm_source_fee_decoder import dynamic_fee_rate_by_bin
    effective=None
    if bins:
        try:
            from arb.meteora_dlmm_source_bin_decoder import bitmap_gap_fee_options
            schedule=dynamic_fee_rate_by_bin(raw,bin_step=state["bin_step"],
                observed_unix=observed_unix,active_bin_id=active,
                visited_bin_ids=[b["bin_id"] for b in bins],
                swap_x_for_y=direction,allow_output_fee=True,verified_empty_arrays=skipped,
                **bitmap_gap_fee_options(fixture,pool,bins,active,skipped))
            if schedule["fee_on_input"] is not fee_on_input:
                raise ValueError("source fee denomination mismatch")
            enriched=[{**b,"effective_fee_rate":rate["effective_fee_rate"]}
                      for b,rate in zip(bins,schedule["rates"])]
            native=quote_bins(amount_in=amount_in,swap_x_for_y=direction,
                bins=enriched,total_fee_rate=rates["base_fee_rate_numerator"],max_bins=maximum_arrays*70,
                fee_on_input=fee_on_input,limit_order_support=limit_order_support,**order_options)
            effective={"status":"SOURCE_VOLATILITY_DYNAMIC_FEE_MODELED",
                "amount_out":native["amount_out"],
                "fee_input_base_units":native["fee_input_base_units"],
                "fee_output_base_units":native["fee_output_base_units"],
                "fee_on_input":fee_on_input,
                "liquidity_scope":native.get("liquidity_scope","MARKET_MAKER_BINS_ONLY"),
                **({"limit_order_liquidity_modeled":True} if native.get("limit_order_liquidity_modeled") else {}),
                "fee_collect_mode":schedule["fee_collect_mode"],
                "bins_consumed":native["bins_traversed"],
                "bin_fee_rates":schedule["rates"],
                "source_clock":schedule["observed_unix"],
                **({"authenticated_bitmap_gap_walk":schedule["authenticated_bitmap_gap_walk"]}
                   if "authenticated_bitmap_gap_walk" in schedule else {}),
                "protocol_exact_verified":False,**SAFE}
        except ValueError as exc:
            effective={"status":"SOURCE_VOLATILITY_DYNAMIC_FEE_NOT_SUPPORTED",
                "reason":str(exc)[:180],"protocol_exact_verified":False,**SAFE}
    full=all(x["complete_fill"] for x in outcomes)
    orders_modeled=any(x.get("limit_order_liquidity_modeled") is True for x in [*outcomes,effective or {}])
    result={"status":"SOURCE_NATIVE_DLMM_FEE_ENVELOPE_NOT_PROTOCOL_EXACT"
                       if full else "SOURCE_NATIVE_DLMM_ENVELOPE_CAPACITY_BLOCKED",
            "pool":pool,"input_mint":mint_in,
            "output_mint":y if direction else x,
            "input_base_units":amount_in,
            "source_slot":fixture["state_accounts_observed_slot"],
            "array_indices":[x["array_index"] for x in arrays],
            "decoded_bin_count":sum(x["bin_count"] for x in arrays),
            "walked_bin_count":len(bins),
            "missing_arrays":missing,
            "bitmap_extension_source":extension_evidence,
            "bitmap_verified_empty_arrays":skipped,
            "bitmap_coverage_status":bitmap_walk["coverage_status"] if bitmap_walk else None,
            "fee_bounds":outcomes,
            "source_derived_dynamic_fee_quote":effective,
            "fee_precision":FEE_PRECISION,"fee_on_input":fee_on_input,
            "liquidity_scope":"MARKET_MAKER_AND_MATCHING_LIMIT_ORDERS" if orders_modeled else "MARKET_MAKER_BINS_ONLY",
            "limit_order_liquidity_modeled":orders_modeled,
            "source_limit_order_support":limit_order_support,
            "effective_fee_verified":False,
            "full_route_quoted":False,
            "protocol_exact_verified":False,
            "net_profit_verified":False,**SAFE}
    if full:
        result["lower_output_bound"]=min(x["amount_out"] for x in outcomes)
        result["upper_output_bound"]=max(x["amount_out"] for x in outcomes)
    return result
