"""Source-account-bound indicative exact-input chaining for signed research leads.

An indicative native quote is useful for sizing/rejection even when protocol
rounding or execution parity is unverified. It is never net profitable or
execution-ready. Reuses existing all-seven signed native quote dispatcher.
"""
from arb.fixture_quote_execution_pipeline import extract_pool_states
from arb.fixture_all_venue_signed_quotes import quote_leg
SAFE={"actionable":False,"live_execution_approved":False,"broadcast":False}
def source_model_output(fixture,row,index,current,observed_unix,result,*,
                        allow_modeled_dlmm=False,allow_modeled_pumpswap=False,
                        allow_non_wsol_flat_pumpswap=False):
    """Resolve only the existing source-selected research models, never exactness.

    Shared by route chaining and same-fixture fee conversion. Callers still
    validate the quote's outer pool, venue and source-slot identity.
    """
    if not isinstance(result,dict) or any(result.get(k) is not False for k in SAFE):
        raise ValueError("unsafe or malformed native leg quote")
    mints=fixture["route_mints"]
    status=result.get("quote_status")
    next_amount=result.get("predicted_output_base_units")
    modeled=False
    if (allow_modeled_dlmm and row["venue"]=="meteora_dlmm"
            and status=="NATIVE_QUOTE_SOURCE_DERIVED_NOT_EXACT"):
        envelope=result.get("native_fee_envelope")
        if not isinstance(envelope,dict):
            raise ValueError("missing source DLMM fee envelope")
        effective=envelope.get("source_derived_dynamic_fee_quote")
        if (envelope.get("pool")!=row["address"] or
                envelope.get("input_mint")!=mints[index] or
                envelope.get("output_mint")!=mints[index+1] or
                envelope.get("input_base_units")!=current or
                envelope.get("source_slot")!=fixture["state_accounts_observed_slot"] or
                not isinstance(effective,dict) or
                effective.get("status")!="SOURCE_VOLATILITY_DYNAMIC_FEE_MODELED" or
                effective.get("source_clock")!=observed_unix or
                effective.get("protocol_exact_verified") is not False or
                any(effective.get(k) is not False for k in SAFE)):
            raise ValueError("source DLMM modeled quote identity mismatch")
        next_amount=effective.get("amount_out")
        modeled=True
    if (allow_modeled_pumpswap and row["venue"]=="pumpswap"
            and status=="NATIVE_QUOTE_SELECTED_FEE_MODE_NOT_EXACT"):
        from arb.pumpswap_source_fee_envelope import selected_directional_model
        chosen=selected_directional_model(result.get("native_fee_envelope"),
            allow_non_wsol_flat=allow_non_wsol_flat_pumpswap)
        if chosen is not None:
            if (chosen["pool"]!=row["address"] or chosen["source_slot"]!=fixture["state_accounts_observed_slot"]
                    or chosen["input_mint"]!=mints[index] or chosen["output_mint"]!=mints[index+1]
                    or chosen["amount_in"]!=current or any(chosen.get(k) is not False for k in SAFE)):
                raise ValueError("PumpSwap modeled quote source identity mismatch")
            next_amount=chosen["amount_out"]
            modeled=True
    return status,next_amount,modeled

def research_chain(fixture, *, amount_in, observed_unix, allow_modeled_dlmm=False,
                   allow_modeled_pumpswap=False,pricing_clock_slot=None,
                   allow_non_wsol_flat_pumpswap=False):
    if pricing_clock_slot is not None and (type(pricing_clock_slot) is not int
            or not 0<pricing_clock_slot<2**64):
        raise ValueError("invalid explicit native pricing slot")
    if (type(allow_modeled_dlmm) is not bool or type(allow_modeled_pumpswap) is not bool
            or type(allow_non_wsol_flat_pumpswap) is not bool
            or (allow_non_wsol_flat_pumpswap and not allow_modeled_pumpswap)):
        raise ValueError("explicit modeled quote opt-in required")
    rows=extract_pool_states(fixture)
    if any(fixture.get(k) is not False for k in SAFE):
        raise ValueError("unsafe native route fixture")
    if not 2<=len(rows)<=6 or type(amount_in)is not int or not 0<amount_in<2**64:
        raise ValueError("valid source-bound route and initial input required")
    if type(observed_unix)is not int or observed_unix<0:
        raise ValueError("valid observation timestamp required")
    mints=fixture.get("route_mints")
    if not isinstance(mints,list) or len(mints)!=len(rows)+1 or mints[0]!=mints[-1]:
        raise ValueError("closed authenticated route mint topology required")
    if any(mints[i] not in row["mints"] or mints[i+1] not in row["mints"]
           for i,row in enumerate(rows)):
        raise ValueError("source account mint topology differs from route")
    current=amount_in
    trace=[]
    modeled_legs=0
    for index,row in enumerate(rows):
        clock_options=({"pricing_clock_slot":pricing_clock_slot}
                       if row["venue"] in ("meteora_damm_v2","meteora_dlmm")
                       and pricing_clock_slot is not None else {})
        result=quote_leg(fixture,leg_index=index,amount_in=current,
                         observed_unix=observed_unix,**clock_options)
        if not isinstance(result,dict) or any(result.get(k) is not False for k in SAFE):
            raise ValueError("unsafe or malformed native leg quote")
        status,next_amount,modeled=source_model_output(
            fixture,row,index,current,observed_unix,result,
            allow_modeled_dlmm=allow_modeled_dlmm,
            allow_modeled_pumpswap=allow_modeled_pumpswap,
            allow_non_wsol_flat_pumpswap=allow_non_wsol_flat_pumpswap)
        modeled_legs+=int(modeled)
        if status!="SOURCE_BOUND_INDICATIVE" and not modeled:
            return {"status":"NATIVE_ROUTE_INDICATIVE_BLOCKED",
                    "blocked_leg_index":index,"blocked_venue":row["venue"],
                    "reason":result.get("reason","source native quote missing")[:240],
                    "quoted_legs":trace,"full_route_quoted":False,
                    "signed_simulation_verified":False,"net_profit_verified":False,**SAFE}
        if (result.get("pool") not in (None,row["address"]) or
                result.get("venue") not in (None,row["venue"]) or
                result.get("source_slot")!=fixture.get("state_accounts_observed_slot")):
            raise ValueError("native quote source slot mismatch")
        if type(next_amount)is not int or not 0<next_amount<2**64:
            raise ValueError("invalid native predicted amount")
        trace.append({"index":index,"venue":row["venue"],"pool":row["address"],
                      "input_base_units":current,"output_base_units":next_amount,
                      "source_slot":result["source_slot"],"quote_status":status,
                      "uses_unverified_dynamic_fee_model":modeled})
        if allow_non_wsol_flat_pumpswap and modeled and row["venue"]=="pumpswap":
            from arb.pumpswap_source_fee_envelope import selected_directional_model
            chosen=selected_directional_model(result.get("native_fee_envelope"),allow_non_wsol_flat=True)
            if chosen is not None and chosen.get("experimental_non_wsol_flat_model") is True:
                trace[-1]["experimental_non_wsol_flat_model"]=chosen
        if row["venue"]=="orca" and "orca_directional_coverage" in result:
            trace[-1]["orca_directional_coverage"]=result["orca_directional_coverage"]
        if row["venue"]=="orca" and "orca_sparse_source_coverage" in result:
            trace[-1]["orca_sparse_source_coverage"]=result["orca_sparse_source_coverage"]
        if row["venue"]=="raydium_clmm":
            for key in ("clmm_native_order_matches","clmm_dynamic_fee_walk"):
                if key in result:
                    trace[-1][key]=result[key]
        current=next_amount
    return {"status":("SOURCE_BOUND_MODELED_CHAIN_NOT_EXECUTION_VERIFIED" if modeled_legs
                      else "SOURCE_BOUND_INDICATIVE_CHAIN_NOT_EXECUTION_VERIFIED"),
            "hops":len(rows),"input_base_units":amount_in,"output_base_units":current,
            "gross_delta_start_mint_base_units":current-amount_in,
            "estimated_cost_start_mint_base_units":None,
            "net_delta_start_mint_base_units":None,
            "net_economics_status":"UNCONVERTED_NETWORK_AND_PRIORITY_COSTS",
            "full_route_quoted":False,"indicative_all_legs":not bool(modeled_legs),
            "modeled_all_legs":bool(modeled_legs),"modeled_leg_count":modeled_legs,
            "protocol_exact_verified":False,
            "quoted_legs":trace,"signed_simulation_verified":False,
            "net_profit_verified":False,**SAFE}

def compare_signed_time_models(fixture,receipt,core,source_model,*,allow_non_wsol_flat_pumpswap=False):
    """Reprice actual signed leg inputs at both retained timestamps.

    Caller must already have independently audited the positive and negative
    packets and recorded CPI/SPL amounts. This is a time-only sensitivity
    comparison on original source state, not a re-execution or proof that
    the source pool and execution bank share a slot.
    """
    from arb.meteora_dlmm_signed_event_audit import stable_execution_timestamp,stable_execution_clock
    from arb.source_snapshot_manifest import verify
    verify(fixture)
    if (type(allow_non_wsol_flat_pumpswap) is not bool
            or source_model.get("experimental_non_wsol_flat_pumpswap",False) is not allow_non_wsol_flat_pumpswap):
        raise ValueError("signed comparison experimental quote policy differs")
    slot=fixture["state_accounts_observed_slot"]
    clock=source_model.get("pricing_clock")
    mints=fixture["route_mints"];venues=fixture["route_venues"];pools=fixture["route_pool_addresses"]
    amounts=core["planned_inputs"];post=core["positive_post_balances"]
    if (any(any(r.get(k) is not False for k in SAFE) for r in (fixture,receipt,core,source_model))
            or source_model.get("source_slot")!=slot
            or receipt.get("state_accounts_observed_slot")!=slot
            or source_model.get("manifest_sha256")!=fixture["state_account_manifest_sha256"]
            or receipt.get("state_account_manifest_sha256")!=fixture["state_account_manifest_sha256"]
            or receipt.get("signed_atomic_simulation_verified") is not True
            or receipt.get("rollback_failure_case_verified") is not True
            or receipt.get("route_mints")!=mints or receipt.get("route_venues")!=venues
            or receipt.get("route_pool_addresses")!=pools
            or amounts!=receipt.get("planned_inputs") or post!=receipt.get("positive_post_balances_base_units")
            or len(amounts)!=len(venues) or len(post)!=len(venues)+1
            or source_model.get("input_base_units")!=amounts[0]
            or any(type(a) is not int or not 0<a<2**64 for a in [*amounts,post[-1]])):
        raise ValueError("signed time comparison source or amount binding differs")
    evidence=receipt["recorded_n_leg_audit_evidence"]
    unix=stable_execution_timestamp(evidence)
    base={"source_slot":slot,"manifest_sha256":fixture["state_account_manifest_sha256"],
        **({"experimental_non_wsol_flat_pumpswap":True} if allow_non_wsol_flat_pumpswap else {}),
        "source_pricing_clock":clock,"execution_clock_before":evidence.get("positive_execution_clock_before"),
        "execution_clock_after":evidence.get("positive_execution_clock_after"),
        "execution_unix":unix,"signed_terminal":post[-1],"source_terminal":source_model.get("output_base_units"),
        "execution_time_only":True,"same_bank_attested":False,"independent_svm_replay":False,
        "net_profit_verified":False,**SAFE}
    if clock is None or unix is None:
        return {**base,"status":"SIGNED_TIME_MODEL_CLOCK_UNAVAILABLE","legs":[],"all_execution_leg_outputs_match":None}
    source_unix=clock["clock"]["unix_timestamp"]
    execution_clock=stable_execution_clock(evidence)
    rows=extract_pool_states(fixture);samples=[]
    actual_outputs=amounts[1:]+[post[-1]]
    for i,(row,amount,actual) in enumerate(zip(rows,amounts,actual_outputs)):
        sample={"index":i,"pool":pools[i],"venue":venues[i],"input":amount,"signed_output":actual}
        for label,t in (("source",source_unix),("execution",unix)):
            try:
                options={}
                if venues[i]=="meteora_damm_v2":
                    # Slot-activated fee schedules must not be evaluated at
                    # the captured source slot while calling it execution time.
                    observed_slot=clock["clock"]["slot"] if label=="source" else (
                        execution_clock["slot"] if execution_clock is not None else None)
                    if observed_slot is None and row["decoded_pool_state"]["activation_type"]==0:
                        sample[label]={"status":"EXECUTION_SLOT_NOT_STABLE","output":None,
                                       "delta":None,"modeled":False}
                        continue
                    if observed_slot is not None and observed_slot>0:
                        options["pricing_clock_slot"]=observed_slot
                    elif row["decoded_pool_state"]["activation_type"]==0:
                        sample[label]={"status":"EXECUTION_SLOT_NOT_USABLE","output":None,
                                       "delta":None,"modeled":False}
                        continue
                elif venues[i]=="meteora_dlmm":
                    # Keep legacy timestamp-only replay semantics when no
                    # stable slot was retained; do not invent execution slots.
                    observed_slot=clock["clock"]["slot"] if label=="source" else (
                        execution_clock["slot"] if execution_clock is not None else None)
                    if observed_slot is not None and observed_slot>0:
                        options["pricing_clock_slot"]=observed_slot
                q=quote_leg(fixture,leg_index=i,amount_in=amount,observed_unix=t,**options)
            except (RuntimeError,OSError) as exc:
                sample[label]={"status":"NATIVE_RUNTIME_UNAVAILABLE","output":None,"error_class":type(exc).__name__}
                continue
            if (q.get("pool")!=pools[i] or q.get("venue")!=venues[i] or q.get("source_slot")!=slot):
                raise ValueError("signed time model quote source differs")
            status,output,modeled=source_model_output(fixture,row,i,amount,t,q,
                allow_modeled_dlmm=True,allow_modeled_pumpswap=True,
                allow_non_wsol_flat_pumpswap=allow_non_wsol_flat_pumpswap)
            if status!="SOURCE_BOUND_INDICATIVE" and not modeled:
                output=None
            elif type(output) is not int or not 0<output<2**64:
                raise ValueError("signed time model output invalid")
            sample[label]={"status":status,"output":output,
                "delta":None if output is None else output-actual,
                "modeled":modeled}
        samples.append(sample)
    complete=all(s["execution"]["output"] is not None for s in samples)
    return {**base,"status":"SIGNED_TIME_ONLY_NATIVE_LEG_COMPARISON",
        "source_unix":source_unix,"timestamp_delta_seconds":unix-source_unix,
        "legs":samples,"all_execution_leg_outputs_match":all(s["execution"]["delta"]==0 for s in samples)
            if complete else None,
        "execution_pricing_uses_original_source_accounts":True}


class _GridFeeScenario:
    """Lazy, grid-local fee quote; never reuse it across fixtures or audits.

    Each size is still independently priced with the original venue-native
    engines. Only the fixed message-fee scenario is shared, since the same
    source clock, mint, fee lamports and directional source bytes are used.
    This is an estimated conversion, not a paid network fee.
    """
    def __init__(self,fixture):
        self.fixture=fixture
        self.identity=None
        self.result=None

    def quote(self,fixture,*,start_mint,source_slot,fee_lamports,observed_unix):
        from copy import deepcopy
        from arb.m5_signed_start_mint_economics import source_native_fee_conversion
        if fixture is not self.fixture:
            raise ValueError("fee scenario belongs to a different source fixture")
        binding=(start_mint,source_slot,fixture["state_account_manifest_sha256"],
                 fee_lamports,observed_unix)
        if self.identity is not None and binding!=self.identity:
            raise ValueError("fee scenario source or clock differs")
        self.identity=binding
        if self.result is not None:
            return deepcopy(self.result)
        result=source_native_fee_conversion(fixture,start_mint=start_mint,
            source_slot=source_slot,fee_lamports=fee_lamports,observed_unix=observed_unix)
        # A runtime-unavailable conversion can be transient. Do not freeze
        # that failure for the remaining independent amount observations.
        if result[0] is not None or not result[2].startswith("source-native fee conversion runtime unavailable"):
            self.result=deepcopy(result)
        return result


def contextual_economic_model(fixture,*,amount_in,_fee_scenario=None,
                             allow_non_wsol_flat_pumpswap=False):
    """Bound the pre-sign estimate to the original, nonhydrated Clock bytes.

    A missing SDK, blocked venue or divergent Clock must not prevent a
    separate genuine signed control attempt. Never promote modeled net.
    """
    from arb.next_ten_fork_pool_probe import contextual_pricing_clock
    from arb.source_snapshot_manifest import verify
    from arb.m5_signed_start_mint_economics import WSOL,source_native_fee_conversion
    verify(fixture)
    if type(allow_non_wsol_flat_pumpswap) is not bool:
        raise ValueError("explicit experimental quote policy required")
    if (_fee_scenario is not None and (type(_fee_scenario) is not _GridFeeScenario
            or _fee_scenario.fixture is not fixture)):
        raise ValueError("invalid grid-local fee scenario")
    if (any(fixture.get(k) is not False for k in SAFE)
            or type(amount_in) is not int or not 0<amount_in<2**64):
        raise ValueError("safe source fixture and integer research amount required")
    mints=fixture["route_mints"]
    if not isinstance(mints,list) or not 3<=len(mints)<=7 or mints[0]!=mints[-1]:
        raise ValueError("closed source economic route required")
    clock=contextual_pricing_clock(fixture)
    base={"status":"PRIMARY_SOURCE_ECONOMICS_UNAVAILABLE","input_base_units":amount_in,
        **({"experimental_non_wsol_flat_pumpswap":True,"ordinary_economic_ranking_allowed":False}
           if allow_non_wsol_flat_pumpswap else {}),
        "source_slot":fixture["state_accounts_observed_slot"],
        "manifest_sha256":fixture["state_account_manifest_sha256"],"start_mint":mints[0],
        "pricing_clock":clock,"output_base_units":None,"gross_delta":None,
        "estimated_message_fee_base_units":None,"estimated_net_delta":None,
        "message_fee_scenario_lamports":None,"source_native_fee_conversion":None,
        "priority_cost_included":False,"account_funding_included":False,
        "net_profit_verified":False,**SAFE}
    if clock is None:
        return {**base,"reason":"CONTEXTUAL_CLOCK_MODEL_UNAVAILABLE"}
    try:
        chain=research_chain(fixture,amount_in=amount_in,
            observed_unix=clock["clock"]["unix_timestamp"],
            allow_modeled_dlmm=True,allow_modeled_pumpswap=True,
            pricing_clock_slot=clock["clock"]["slot"],
            allow_non_wsol_flat_pumpswap=allow_non_wsol_flat_pumpswap)
    except (ValueError,RuntimeError,KeyError,TypeError,ArithmeticError,OSError) as exc:
        return {**base,"reason":"NATIVE_ROUTE_MODEL_UNAVAILABLE","error_class":type(exc).__name__}
    if not isinstance(chain,dict) or any(chain.get(k) is not False for k in SAFE):
        raise ValueError("unsafe contextual native economic model")
    if chain.get("status") not in ("SOURCE_BOUND_MODELED_CHAIN_NOT_EXECUTION_VERIFIED",
                                   "SOURCE_BOUND_INDICATIVE_CHAIN_NOT_EXECUTION_VERIFIED"):
        return {**base,"reason":"NATIVE_ROUTE_MODEL_BLOCKED","blocked_leg":chain.get("blocked_leg_index"),
                "blocked_venue":chain.get("blocked_venue"),"native_chain":chain}
    output=chain.get("output_base_units")
    if (type(output) is not int or not 0<output<2**64
            or chain.get("input_base_units")!=amount_in
            or chain.get("gross_delta_start_mint_base_units")!=output-amount_in
            or chain.get("signed_simulation_verified") is not False
            or chain.get("net_profit_verified") is not False):
        raise ValueError("invalid contextual native economic output")
    # Same explicit research fee assumption as existing Blockzilla grid.
    from arb.blockzilla_size_plan import MESSAGE_FEE_SCENARIO
    fee=MESSAGE_FEE_SCENARIO if mints[0]==WSOL else None
    conversion=None
    cost_reason="native wrapped SOL fee scenario" if fee is not None else "no forward source WSOL conversion"
    if mints[0]!=WSOL and (WSOL in mints[1:-1] or
            fixture.get("fee_conversion_source",{}).get("status")=="FEE_ONLY_CONTEXTUAL_SOURCE_CAPTURED"):
        converter=source_native_fee_conversion if _fee_scenario is None else _fee_scenario.quote
        fee,conversion,cost_reason=converter(fixture,start_mint=mints[0],
            source_slot=base["source_slot"],fee_lamports=MESSAGE_FEE_SCENARIO,
            observed_unix=clock["clock"]["unix_timestamp"])
    return {**base,"status":"PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY",
        "message_fee_scenario_lamports":MESSAGE_FEE_SCENARIO,
        "source_native_fee_conversion":conversion,
        "cost_reason":cost_reason,
        "native_chain":chain,"output_base_units":output,"gross_delta":output-amount_in,
        "estimated_message_fee_base_units":fee,
        "estimated_net_delta":output-amount_in-fee if fee is not None else None}


FRESH_PUMP_FLAT_NATIVE_POLICY="SOURCE_AUTHENTICATED_NON_WSOL_FLAT_RESEARCH_V1"


def campaign_contextual_economic_model(fixture,*,amount_in,native_pricing_policy=None,_fee_scenario=None):
    """Preserve archived models; permit the empirically sampled flat mode in fresh research.

    Use the existing model first. Only a PumpSwap native-chain blocker can
    invoke the wider source-selected model. Unknown costs remain unknown,
    and a complete model still needs genuine signed acceptance.
    """
    if native_pricing_policy not in (None,FRESH_PUMP_FLAT_NATIVE_POLICY):
        raise ValueError("unknown campaign native pricing policy")
    options={} if _fee_scenario is None else {"_fee_scenario":_fee_scenario}
    original=contextual_economic_model(fixture,amount_in=amount_in,**options)
    if (native_pricing_policy is None
            or original.get("status")!="PRIMARY_SOURCE_ECONOMICS_UNAVAILABLE"
            or original.get("blocked_venue")!="pumpswap"):
        return original
    alternate=contextual_economic_model(fixture,amount_in=amount_in,
        allow_non_wsol_flat_pumpswap=True,**options)
    trace=(alternate.get("native_chain") or {}).get("quoted_legs",[])
    if (alternate.get("status")!="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
            or not any(isinstance(l.get("experimental_non_wsol_flat_model"),dict) for l in trace)):
        return original
    if (any(alternate.get(k)!=original.get(k) for k in ("source_slot","manifest_sha256","start_mint",
                "input_base_units","pricing_clock"))
            or any(alternate.get(k) is not False for k in (*SAFE,"net_profit_verified"))
            or alternate.get("ordinary_economic_ranking_allowed") is not False):
        raise ValueError("extended campaign source model identity differs")
    if (alternate.get("estimated_message_fee_base_units") is None
            and type(alternate.get("gross_delta")) is int
            and type(alternate.get("message_fee_scenario_lamports")) is int
            and alternate["start_mint"]!="So11111111111111111111111111111111111111112"):
        from arb.m5_signed_start_mint_economics import campaign_source_native_fee_conversion
        cost,conversion,reason=campaign_source_native_fee_conversion(fixture,
            start_mint=alternate["start_mint"],source_slot=alternate["source_slot"],
            fee_lamports=alternate["message_fee_scenario_lamports"],
            observed_unix=alternate["pricing_clock"]["clock"]["unix_timestamp"],
            native_pricing_policy=native_pricing_policy)
        if cost is not None:
            alternate={**alternate,"source_native_fee_conversion":conversion,
                "cost_reason":reason,"estimated_message_fee_base_units":cost,
                "estimated_net_delta":alternate["gross_delta"]-cost}
    return {**alternate,"campaign_native_pricing_policy":native_pricing_policy,
        "ordinary_economic_ranking_allowed":True,
        "sample_parity_evidence_run":46530746687,"protocol_exact_verified":False}


def compare_campaign_signed_time_models(fixture,receipt,core,model):
    """Bind the same opt-in source policy in signed amount comparison."""
    if model.get("campaign_native_pricing_policy") is None:
        return compare_signed_time_models(fixture,receipt,core,model)
    if (model.get("campaign_native_pricing_policy")!=FRESH_PUMP_FLAT_NATIVE_POLICY
            or model.get("experimental_non_wsol_flat_pumpswap") is not True
            or model.get("ordinary_economic_ranking_allowed") is not True):
        raise ValueError("invalid extended signed native model policy")
    return compare_signed_time_models(fixture,receipt,core,model,
        allow_non_wsol_flat_pumpswap=True)


def source_dust_route_size_plan(fixture,*,amount_in,failed_leg,excluded):
    """Search larger, source-denominated amounts for a confirmed dust failure.

    Only a complete native route chain justifies these extra signed trials.
    Preserve ordinary bounded retry sizes; the extra grid is not a claim
    of monotonic pricing, minimum executable amount or vault liquidity.
    """
    from arb.m5_economic_campaign import source_size_grid
    from arb.next_ten_fork_pool_probe import contextual_pricing_clock
    from arb.source_snapshot_manifest import verify
    verify(fixture)
    venues=fixture["route_venues"];pools=fixture["route_pool_addresses"]
    if (any(fixture.get(k) is not False for k in SAFE)
            or type(amount_in) is not int or not 0<amount_in<2**64
            or type(failed_leg) is not int or not 0<=failed_leg<len(venues)
            or not isinstance(excluded,list) or len(set(excluded))!=len(excluded)
            or any(type(a) is not int or not 0<a<2**64 for a in excluded)):
        raise ValueError("invalid source-native dust sizing request")
    clock=contextual_pricing_clock(fixture)
    if clock is None:
        return None
    sizing=source_size_grid(fixture)
    # Limit new probes to 0.01% of the first input vault and 10,000 times
    # the original control. Existing ordinary retries are unchanged.
    upper=min(sizing["input_vault_base_units"]//10000,amount_in*10000,2**64-1)
    amounts={*sizing["amounts"],*(amount_in*f for f in (100,300,1000,3000,10000))}
    boundary=None
    if venues[0]=="raydium_cpmm" and upper>amount_in:
        from arb.fixture_config_quote_projection import source_cpmm_output_boundaries
        try:
            boundary=source_cpmm_output_boundaries(fixture,leg_index=0,
                observed_unix=clock["clock"]["unix_timestamp"],targets=(1,16,32,128,1024),
                maximum_input=upper)
        except (ValueError,KeyError,TypeError,ArithmeticError):
            # Ordinary size-grid research is still valid without this hint.
            pass
        if boundary is not None:
            amounts.update(boundary["candidate_amounts"])
    amounts=sorted(amounts-set(excluded))
    samples=[];eligible=[]
    for amount in amounts:
        if not amount_in<amount<=upper:
            continue
        model=contextual_economic_model(fixture,amount_in=amount)
        status=model["status"]
        output=model.get("output_base_units")
        if (model.get("source_slot")!=fixture["state_accounts_observed_slot"]
                or model.get("manifest_sha256")!=fixture["state_account_manifest_sha256"]
                or model.get("input_base_units")!=amount or model.get("pricing_clock")!=clock
                or any(model.get(k) is not False for k in (*SAFE,"net_profit_verified"))):
            raise ValueError("dust model source identity mismatch")
        sample={"amount":amount,"status":status,"output":output,
                "blocked_leg":model.get("blocked_leg"),"blocked_venue":model.get("blocked_venue")}
        if status=="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY":
            trace=model.get("native_chain",{}).get("quoted_legs")
            if not isinstance(trace,list) or len(trace)!=len(venues):
                raise ValueError("dust model route trace missing")
            current=amount
            for i,leg in enumerate(trace):
                out=leg.get("output_base_units")
                if (leg.get("index")!=i or leg.get("pool")!=pools[i] or leg.get("venue")!=venues[i]
                        or leg.get("source_slot")!=fixture["state_accounts_observed_slot"]
                        or leg.get("input_base_units")!=current
                        or type(out) is not int or not 0<out<2**64):
                    raise ValueError("dust model amount continuity mismatch")
                current=out
            if current!=output or model.get("gross_delta")!=current-amount:
                raise ValueError("dust model terminal mismatch")
            sample["failed_leg_input"]=trace[failed_leg]["input_base_units"]
            sample["failed_leg_output"]=trace[failed_leg]["output_base_units"]
            sample["estimated_net_delta"]=model.get("estimated_net_delta")
            eligible.append(amount)
        elif output is not None:
            raise ValueError("blocked dust model claims terminal output")
        samples.append(sample)
    return {"status":"SOURCE_NATIVE_DUST_ROUTE_SIZE_HINT_ONLY",
        "source_slot":fixture["state_accounts_observed_slot"],
        "manifest_sha256":fixture["state_account_manifest_sha256"],
        "start_mint":fixture["route_mints"][0],"failed_leg_index":failed_leg,
        "input_base_units":amount_in,"excluded_amounts":excluded,"size_grid":sizing,
        "additional_input_bound_base_units":upper,"samples":samples,
        "first_leg_cpmm_boundaries":boundary,
        "candidate_amounts":eligible[:3],"net_profit_verified":False,**SAFE}


def source_control_prefix_after_capacity_failure(fixture,chain,*,amount,failed_leg):
    """Bind a native prefix that prices past the originally rejected leg.

    This is a bounded signed CONTROL retry, never a full-route model or a
    positive economics candidate. A downstream model blocker is retained;
    actual subsequent signed prefix/CPI/rollback checks remain mandatory.
    """
    venues=fixture["route_venues"];pools=fixture["route_pool_addresses"]
    blocked=chain.get("blocked_leg_index")
    if (chain.get("status")!="NATIVE_ROUTE_INDICATIVE_BLOCKED"
            or type(blocked) is not int or not failed_leg<blocked<len(venues)):
        return None
    trace=chain.get("quoted_legs")
    if (not isinstance(trace,list) or len(trace)!=blocked
            or chain.get("blocked_venue")!=venues[blocked]
            or any(chain.get(k) is not False for k in (*SAFE,"signed_simulation_verified",
                "net_profit_verified","full_route_quoted"))):
        raise ValueError("capacity retry prefix model identity differs")
    current=amount
    for i,leg in enumerate(trace):
        if not isinstance(leg,dict):
            raise ValueError("capacity retry prefix native trace malformed")
        out=leg.get("output_base_units")
        if (leg.get("index")!=i or leg.get("venue")!=venues[i]
                or leg.get("pool")!=pools[i]
                or leg.get("source_slot")!=fixture["state_accounts_observed_slot"]
                or leg.get("input_base_units")!=current
                or type(out) is not int or not 0<out<2**64):
            raise ValueError("capacity retry prefix native amount continuity differs")
        current=out
    return {"amount":amount,"source_slot":fixture["state_accounts_observed_slot"],
        "manifest_sha256":fixture["state_account_manifest_sha256"],
        "failed_leg_index":failed_leg,"failed_leg_input":trace[failed_leg]["input_base_units"],
        "failed_leg_output":trace[failed_leg]["output_base_units"],
        "downstream_blocked_leg":blocked,"downstream_blocked_venue":venues[blocked],
        "native_prefix":trace,"full_route_quoted":False,"eligible_for_economic_signing":False,
        "signed_simulation_verified":False,"net_profit_verified":False,**SAFE}


def bounded_native_prefix_target_probes(seeds,*,target,upper,measure,max_probes=20,
                                      probe_unknown_edges=False):
    """Search a sampled prefix-input crossing without interpolating prices.

    All observations come from measure(), the native quote chain. A missing
    or nonmonotone local bracket stops that branch; no global monotonicity
    or exhaustive executable-size claim is made. Only actual sampled
    integers are returned for subsequent complete-chain validation.
    """
    if (type(target) is not int or not 0<target<2**64
            or type(upper) is not int or not 1<upper<2**64
            or type(max_probes) is not int or not 1<=max_probes<=32
            or type(probe_unknown_edges) is not bool
            or not callable(measure) or not isinstance(seeds,list)
            or any(type(n) is not int or not 0<n<=upper for n in seeds)):
        raise ValueError("invalid bounded native prefix target")
    values={}
    def sample(n):
        v=measure(n)
        if v is not None and (type(v) is not int or not 0<v<2**64):
            raise ValueError("invalid native prefix input observation")
        values[n]=v
        return v
    for n in sorted(set(seeds+[upper])):
        sample(n)
    extra=[]
    while len(extra)<max_probes:
        pairs=[]
        ordered=sorted(values)
        for lo,hi in zip(ordered,ordered[1:]):
            a,b=values[lo],values[hi]
            if hi-lo<=1:
                continue
            if a is not None and b is not None and a<target<b:
                pairs.append((0,hi-lo,lo,hi))
            elif probe_unknown_edges and ((a is None and b is not None and target<b)
                    or (b is None and a is not None and a<target)):
                # Missing prefix quotes are not zero or infinite. Probe the
                # actual adjacent unknown edge only, without asserting a
                # crossing. Known brackets retain priority.
                pairs.append((1,hi-lo,lo,hi))
        if not pairs:
            break
        _,_,lo,hi=min(pairs)
        mid=lo+(hi-lo)//2
        actual=sample(mid)
        extra.append(mid)
        if actual==target:
            break
        # A blocked prefix or a nonmonotone observation is retained but
        # never used to fabricate a crossing through the unknown interval.
    return {"target_leg_input":target,"upper_start_input":upper,
        "observations":[{"start_input":n,"leg_input":v} for n,v in sorted(values.items())],
        "additional_amounts":extra,
        "target_matching_amounts":[n for n,v in sorted(values.items()) if v==target and n<upper],
        **({"unknown_edges_probed":True} if probe_unknown_edges else {}),
        "interpolated_prices_used":False,"exhaustive_search":False,**SAFE}


DLMM_CAPACITY_REFINEMENT_POLICY="SOURCE_CLOCK_DLMM_MEASURED_CAPACITY_TARGETS_V1"
DLMM_OBSERVED_CAPACITY_POLICY="SOURCE_CLOCK_DLMM_OBSERVED_LAYER_TARGETS_V2"


def source_dlmm_capacity_refinement(fixture,samples,*,upper,native_pricing_policy=None,observed_targets=False):
    """Map captured per-leg native fill targets to bounded start-mint probes.

    Do not invert a price ratio or assume a monotone full route. A new
    amount must have a full, actual native chain at the retained Clock.
    Unknown capacity, unsupported fees, and discontinuities remain blocked.
    """
    from arb.next_ten_fork_pool_probe import contextual_pricing_clock
    from arb.meteora_dlmm_source_bin_decoder import source_contextual_capacity_probe_targets
    from arb.source_snapshot_manifest import verify
    verify(fixture)
    if (type(upper) is not int or not 0<=upper<2**64 or not isinstance(samples,list)
            or type(observed_targets) is not bool or not 1<=len(samples)<=24 or native_pricing_policy not in (None,FRESH_PUMP_FLAT_NATIVE_POLICY)
            or any(fixture.get(k) is not False for k in SAFE)):
        raise ValueError("invalid DLMM route capacity refinement request")
    existing=[s["amount"] for s in samples]
    if existing!=sorted(set(existing)) or any(type(n) is not int or not 0<n<2**64 for n in existing):
        raise ValueError("invalid DLMM refinement sample grid")
    venues=fixture["route_venues"];pools=fixture["route_pool_addresses"];mints=fixture["route_mints"]
    groups={};observed_inputs={}
    for sample in samples:
        prefix=sample.get("blocked_native_prefix")
        if not isinstance(prefix,dict) or prefix.get("blocked_venue")!="meteora_dlmm":
            continue
        i=prefix.get("completed_legs")
        if (type(i) is not int or not 0<=i<len(venues) or venues[i]!="meteora_dlmm"
                or prefix.get("blocked_pool")!=pools[i] or prefix.get("blocked_leg_input_mint")!=mints[i]
                or type(prefix.get("blocked_leg_input")) is not int
                or not 0<prefix["blocked_leg_input"]<2**64
                or any(prefix.get(k) is not False for k in (*SAFE,"full_route_quoted"))):
            raise ValueError("DLMM refinement blocked sample identity differs")
        groups.setdefault(i,[]).append(sample["amount"])
        observed_inputs.setdefault(i,[]).append(prefix["blocked_leg_input"])
    clock=contextual_pricing_clock(fixture)
    result={"policy":DLMM_OBSERVED_CAPACITY_POLICY if observed_targets else DLMM_CAPACITY_REFINEMENT_POLICY,"upper_start_input":upper,
        "source_slot":fixture["state_accounts_observed_slot"],
        "manifest_sha256":fixture["state_account_manifest_sha256"],"pricing_clock":clock,
        "eligible_blocked_legs":sorted(groups),"legs":[],"additional_amounts":[],
        "interpolated_prices_used":False,"net_profit_verified":False,**SAFE}
    if clock is None or upper<2 or not groups:
        return result
    cache={}
    def model(amount):
        if amount not in cache:
            try:
                c=research_chain(fixture,amount_in=amount,observed_unix=clock["clock"]["unix_timestamp"],
                    pricing_clock_slot=clock["clock"]["slot"],allow_modeled_dlmm=True,
                    allow_modeled_pumpswap=True,
                    allow_non_wsol_flat_pumpswap=native_pricing_policy==FRESH_PUMP_FLAT_NATIVE_POLICY)
            except (ValueError,RuntimeError,KeyError,TypeError,ArithmeticError,OSError):
                cache[amount]=None
                return None
            if (not isinstance(c,dict) or any(c.get(k) is not False for k in (*SAFE,"net_profit_verified",
                    "signed_simulation_verified"))):
                raise ValueError("unsafe DLMM refinement chain")
            trace=c.get("quoted_legs")
            if not isinstance(trace,list) or len(trace)>len(venues):
                raise ValueError("DLMM refinement chain trace length differs")
            current=amount
            for j,leg in enumerate(trace):
                out=leg.get("output_base_units")
                if (leg.get("index")!=j or leg.get("pool")!=pools[j] or leg.get("venue")!=venues[j]
                        or leg.get("source_slot")!=result["source_slot"] or leg.get("input_base_units")!=current
                        or type(out) is not int or not 0<out<2**64):
                    raise ValueError("DLMM refinement chain continuity differs")
                current=out
            complete=c.get("status") in ("SOURCE_BOUND_MODELED_CHAIN_NOT_EXECUTION_VERIFIED",
                                         "SOURCE_BOUND_INDICATIVE_CHAIN_NOT_EXECUTION_VERIFIED")
            if complete and (len(trace)!=len(venues) or c.get("output_base_units")!=current
                    or c.get("gross_delta_start_mint_base_units")!=current-amount):
                raise ValueError("DLMM refinement native terminal differs")
            cache[amount]=(trace,complete,current if complete else None)
        return cache[amount]
    selected=set()
    for i in sorted(groups,key=lambda i:(-len(groups[i]),i))[:2]:
        try:
            capacity=source_contextual_capacity_probe_targets(fixture,i,
                **({"observed_inputs":observed_inputs[i]} if observed_targets else {}))
        except (ValueError,RuntimeError,KeyError,TypeError,ArithmeticError,OSError) as exc:
            result["legs"].append({"leg_index":i,"status":"SOURCE_CAPACITY_UNAVAILABLE","error_class":type(exc).__name__})
            continue
        if (capacity.get("pool")!=pools[i] or capacity.get("leg_index")!=i
                or capacity.get("input_mint")!=mints[i] or capacity.get("source_slot")!=result["source_slot"]
                or capacity.get("manifest_sha256")!=result["manifest_sha256"]
                or capacity.get("pricing_clock")!=clock or capacity.get("retained_window_only") is not True
                or any(capacity.get(k) is not False for k in (*SAFE,"protocol_exact_verified"))):
            raise ValueError("DLMM refinement source capacity identity differs")
        targets=capacity["targets"]
        if not isinstance(targets,list) or len(targets)>(6 if observed_targets else 3):
            raise ValueError("invalid DLMM native target count")
        row={"leg_index":i,"pool":pools[i],"capacity":capacity,"searches":[],"selected_amounts":[]}
        result["legs"].append(row)
        if observed_targets and targets and capacity.get("observed_blocked_leg_inputs")!=sorted(set(observed_inputs[i])):
            raise ValueError("DLMM observed target source binding differs")
        for target in targets:
            if len(row["selected_amounts"])>=3:break
            n=target.get("input")
            if (type(n) is not int or not 0<n<2**64 or type(target.get("output")) is not int
                    or target["output"]<=0 or any(target.get(k) is not False for k in SAFE)):
                raise ValueError("invalid DLMM measured target")
            if i==0:
                candidates=[n] if n<=upper else []
            else:
                def measure(amount):
                    observation=model(amount)
                    if observation is None or len(observation[0])<i:
                        return None
                    return observation[0][i-1]["output_base_units"]
                # Include small integer seeds even when all original probes
                # are too large. No fabricated zero endpoint.
                seeds=sorted({1,*[a for a in existing if a<=upper],upper})
                search=bounded_native_prefix_target_probes(seeds,target=n,upper=upper,
                    measure=measure,max_probes=10,probe_unknown_edges=True)
                row["searches"].append(search)
                observations=[o for o in search["observations"] if o["leg_input"] is not None
                    and o["start_input"] not in existing and o["start_input"] not in selected]
                observations.sort(key=lambda o:(abs(o["leg_input"]-n),o["start_input"]))
                candidates=[o["start_input"] for o in observations[:(6 if observed_targets else 3)]]
            for amount in candidates:
                if amount in existing or amount in selected:
                    continue
                obs=model(amount)
                if obs is None or not obs[1]:
                    continue
                row["selected_amounts"].append({"amount":amount,"measured_leg_input":obs[0][i]["input_base_units"],
                    "native_terminal":obs[2],"target_leg_input":n,**SAFE})
                selected.add(amount)
                break
    result["additional_amounts"]=sorted(selected)
    return result



DUST_CAPACITY_REFINEMENT_POLICY="SOURCE_CLOCK_DLMM_AND_NATIVE_DUST_BOUNDARIES_V2"
RANGE_CAPACITY_REFINEMENT_POLICY="SOURCE_CLOCK_DLMM_DUST_AND_NATIVE_RANGE_BOUNDARIES_V3"
EXACT_BOUNDARY_REFINEMENT_POLICY="SOURCE_CLOCK_NATIVE_INTEGER_BOUNDARY_TARGETS_V4"
OBSERVED_BOUNDARY_REFINEMENT_POLICY="SOURCE_CLOCK_OBSERVED_NATIVE_BOUNDARY_TARGETS_V5"
DOWNSTREAM_BOUNDARY_REFINEMENT_POLICY="SOURCE_CLOCK_DOWNSTREAM_NATIVE_BOUNDARY_TARGETS_V6"
RANGE_REASONS={
    "orca":("Orca adaptive fee source model could not fully fill",
            "Orca source arrays exhausted before exact input"),
    "raydium_clmm":("CLMM source arrays cannot fully fill positive exact input",
                    "CLMM next initialized tick missing from source account inventory"),
    "meteora_damm_v2":("official Meteora SDK returned invalid amount",),
}


def native_range_blocked(venue,reason):
    """Classify only known amount/retained-range failures; do not repair identity faults."""
    if not isinstance(reason,str):
        return False
    return (reason in RANGE_REASONS.get(venue,()) or
        (venue=="meteora_damm_v2" and reason.startswith(
            "official Meteora SDK rejected source pool: official Meteora quote blocked: official Meteora quote rejected pool:")
         and 'error_name: "PriceRangeViolation", error_code_number: 6015' in reason))


def native_range_probe_amounts(observed,upper,*,ambiguous_dust=False):
    """Probe the retained native window with integer sizes, not inferred depth."""
    if (type(observed) is not int or type(upper) is not int
            or not 0<observed<2**64 or not 0<upper<2**64
            or type(ambiguous_dust) is not bool):
        raise ValueError("invalid native range probe bounds")
    seeds={min(upper,max(1,observed//f)) for f in (2,3,4,8,16,64,256,1024)}
    if ambiguous_dust:
        seeds.update(min(upper,observed*f) for f in (2,4,16,64,256))
    return sorted(seeds-{observed})
DUST_REASONS={
    "raydium_cpmm":("no swap output","fee exceeds swap input"),
    "raydium_amm_v4":("AMM v4 native quote dust/empty pool","AMM v4 rounded swap fee leaves no output"),
    "orca":("dust at tick crossing","dust output","input consumed by fees","all adaptive exact input consumed by fees"),
    "raydium_clmm":("CLMM input entirely exhausted by swap fees","CLMM zero price movement or unverified tick crossing"),
}


def native_dust_probe_amounts(observed,upper):
    """Bounded integers, not an inferred price or minimum fill."""
    if (type(observed) is not int or type(upper) is not int
            or not 0<observed<=upper<2**64):
        raise ValueError("invalid native dust probe bounds")
    return sorted({min(upper,observed*f) for f in (2,4,16,64,256,1024)
                   if min(upper,observed*f)>observed})


def observed_downstream_output_targets(samples,*,leg_index,venues,pools,mints):
    """Use only same-mint measured next-leg inputs as inverse-quote targets.

    A downstream failure is evidence that the previous output reached a
    particular integer amount, not that the next leg can execute it.
    """
    if (type(leg_index) is not int or not 0<=leg_index<len(venues)
            or len(pools)!=len(venues) or len(mints)!=len(venues)+1):
        raise ValueError("invalid downstream target topology")
    values=set()
    for sample in samples:
        prefix=sample.get("blocked_native_prefix")
        if not isinstance(prefix,dict) or prefix.get("completed_legs")!=leg_index+1:
            continue
        j=leg_index+1
        if j>=len(venues):
            raise ValueError("invalid downstream blocked leg")
        n=prefix.get("blocked_leg_input")
        if (sample.get("status")!="PRIMARY_SOURCE_ECONOMICS_UNAVAILABLE"
                or prefix.get("blocked_pool")!=pools[j] or prefix.get("blocked_venue")!=venues[j]
                or prefix.get("blocked_leg_input_mint")!=mints[j]
                or type(n) is not int or not 0<n<2**64
                or any(prefix.get(k) is not False for k in (*SAFE,"full_route_quoted"))):
            raise ValueError("downstream measured input identity differs")
        values.add(n)
    ordered=sorted(values)
    if not ordered:
        return []
    anchors=sorted({ordered[0],ordered[len(ordered)//2],ordered[-1]})
    # Nearby smaller integer targets probe around the observed next-leg
    # limit; do not interpret a blocked amount as capacity or minimum.
    return list(dict.fromkeys(n for x in anchors for n in (x//2,x-1,x) if n>0))[:5]


def source_native_dust_refinement(fixture,samples,*,upper,native_pricing_policy=None,
                                  range_only=False,exact_boundaries=False,downstream_targets=False):
    """Reprice native dust failures on the retained Clock, then the full route.

    CPMM's existing integer inverse model provides direct per-leg targets.
    Other supported venues provide measured nonzero-output probes using their
    existing quote adapters. No interpolation or monotonic route assumption.
    Preserve all original samples; only complete native chains add candidates.
    """
    from arb.next_ten_fork_pool_probe import contextual_pricing_clock
    from arb.source_snapshot_manifest import verify
    verify(fixture)
    if (type(upper) is not int or not 0<=upper<2**64
            or not isinstance(samples,list) or not 1<=len(samples)<=40
            or type(range_only) is not bool or type(exact_boundaries) is not bool
            or type(downstream_targets) is not bool or (downstream_targets and not exact_boundaries)
            or native_pricing_policy not in (None,FRESH_PUMP_FLAT_NATIVE_POLICY)
            or any(fixture.get(k) is not False for k in SAFE)):
        raise ValueError("invalid native dust refinement request")
    existing=[s["amount"] for s in samples]
    if existing!=sorted(set(existing)) or any(type(a) is not int or not 0<a<2**64 for a in existing):
        raise ValueError("native dust refinement original grid differs")
    venues=fixture["route_venues"];pools=fixture["route_pool_addresses"];mints=fixture["route_mints"]
    slot=fixture["state_accounts_observed_slot"];manifest=fixture["state_account_manifest_sha256"]
    groups={}
    for sample in samples:
        prefix=sample.get("blocked_native_prefix")
        if not isinstance(prefix,dict):
            continue
        venue=prefix.get("blocked_venue")
        reason=prefix.get("native_reason")
        if not (native_range_blocked(venue,reason) if range_only else
                reason in DUST_REASONS.get(venue,())):
            continue
        i=prefix.get("completed_legs")
        if (sample.get("status")!="PRIMARY_SOURCE_ECONOMICS_UNAVAILABLE"
                or type(i) is not int or not 0<=i<len(venues) or venues[i]!=venue
                or prefix.get("blocked_pool")!=pools[i] or prefix.get("blocked_leg_input_mint")!=mints[i]
                or type(prefix.get("blocked_leg_input")) is not int
                or not 0<prefix["blocked_leg_input"]<2**64
                or any(prefix.get(k) is not False for k in (*SAFE,"full_route_quoted"))):
            raise ValueError("native dust blocked sample source identity differs")
        groups.setdefault(i,[]).append((sample["amount"],prefix["blocked_leg_input"]))
    clock=contextual_pricing_clock(fixture)
    result={"policy":(DOWNSTREAM_BOUNDARY_REFINEMENT_POLICY if downstream_targets else
        EXACT_BOUNDARY_REFINEMENT_POLICY if exact_boundaries else
        RANGE_CAPACITY_REFINEMENT_POLICY if range_only else DUST_CAPACITY_REFINEMENT_POLICY),
        "source_slot":slot,"manifest_sha256":manifest,
        "pricing_clock":clock,"upper_start_input":upper,"eligible_blocked_legs":sorted(groups),
        "legs":[],"additional_amounts":[],"interpolated_prices_used":False,
        "net_profit_verified":False,**SAFE}
    if clock is None or upper<2 or not groups:
        return result
    unix=clock["clock"]["unix_timestamp"];clock_slot=clock["clock"]["slot"]
    rows=extract_pool_states(fixture)
    if len(rows)!=len(venues):
        raise ValueError("native dust route pool inventory differs")
    cache={};chosen=set()
    def chain(amount):
        if amount in cache:
            return cache[amount]
        try:
            c=research_chain(fixture,amount_in=amount,observed_unix=unix,
                pricing_clock_slot=clock_slot,allow_modeled_dlmm=True,allow_modeled_pumpswap=True,
                allow_non_wsol_flat_pumpswap=native_pricing_policy==FRESH_PUMP_FLAT_NATIVE_POLICY)
        except (ValueError,RuntimeError,KeyError,TypeError,ArithmeticError,OSError):
            cache[amount]=None
            return None
        if any(c.get(k) is not False for k in (*SAFE,"net_profit_verified","signed_simulation_verified")):
            raise ValueError("unsafe native dust chain")
        trace=c.get("quoted_legs")
        if not isinstance(trace,list) or len(trace)>len(venues):
            raise ValueError("native dust trace inventory differs")
        current=amount
        for j,leg in enumerate(trace):
            out=leg.get("output_base_units")
            if (leg.get("index")!=j or leg.get("pool")!=pools[j] or leg.get("venue")!=venues[j]
                    or leg.get("source_slot")!=slot or leg.get("input_base_units")!=current
                    or type(out) is not int or not 0<out<2**64):
                raise ValueError("native dust chain continuity differs")
            current=out
        complete=c.get("status") in ("SOURCE_BOUND_MODELED_CHAIN_NOT_EXECUTION_VERIFIED",
                                      "SOURCE_BOUND_INDICATIVE_CHAIN_NOT_EXECUTION_VERIFIED")
        if complete and (len(trace)!=len(venues) or c.get("output_base_units")!=current
                or c.get("gross_delta_start_mint_base_units")!=current-amount):
            raise ValueError("native dust chain terminal differs")
        cache[amount]=(trace,current if complete else None)
        return cache[amount]
    for i in sorted(groups,key=lambda j:(-len(groups[j]),j))[:2]:
        venue=venues[i];source_row=rows[i]
        if (source_row["venue"]!=venue or source_row["address"]!=pools[i]
                or source_row["snapshot_slot"]!=slot):
            raise ValueError("native dust leg source differs")
        # For later legs the observed input is in a different mint. Never
        # impose a start-mint bound directly on that amount.
        low=min(v for _,v in groups[i]);high=max(v for _,v in groups[i])
        leg_upper=upper if i==0 else min(2**64-1,high*1024)
        row={"leg_index":i,"venue":venue,"pool":pools[i],"observed_leg_inputs":sorted({v for _,v in groups[i]}),
             "native_probes":[],"target_searches":[],"selected_amounts":[]}
        result["legs"].append(row)
        if range_only:
            ambiguous=venue=="meteora_damm_v2"
            proposed=set(native_range_probe_amounts(low,leg_upper,ambiguous_dust=ambiguous))
            proposed.update(native_range_probe_amounts(high,leg_upper,ambiguous_dust=ambiguous))
            # Retain existing full-fill observations as measured target anchors;
            # they are not newly priced samples or a proof of a continuous range.
            anchors=[s["amount"] for s in samples if s.get("status")=="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"]
            anchor_sizes=sorted({anchors[0],anchors[-1],min(anchors,key=lambda a:abs(a-groups[i][0][0]))}) if anchors else []
            for anchor in anchor_sizes:
                obs=chain(anchor)
                if obs is not None and len(obs[0])>i:
                    target=obs[0][i]["input_base_units"]
                    if 0<target<=leg_upper:
                        proposed.add(target)
            # Try closest lower samples first, alternating with upward probes
            # for the ambiguous DAMM SDK zero-output failure.
            lower=sorted((n for n in proposed if n<low),reverse=True)
            upper_side=sorted(n for n in proposed if n>=low)
            proposed_order=[]
            for j in range(max(len(lower),len(upper_side))):
                if j<len(lower):
                    proposed_order.append(lower[j])
                if j<len(upper_side):
                    proposed_order.append(upper_side[j])
        else:
            if leg_upper<=low:
                continue
            proposed=set(native_dust_probe_amounts(low,leg_upper))
            if high<leg_upper:
                proposed.update(native_dust_probe_amounts(high,leg_upper))
            proposed_order=None
        extra_targets=[]
        if downstream_targets and not range_only and venue in ("raydium_cpmm","raydium_amm_v4"):
            extra_targets=observed_downstream_output_targets(samples,leg_index=i,
                venues=venues,pools=pools,mints=mints)
            row["measured_downstream_output_targets"]=extra_targets
        target_outputs=tuple(dict.fromkeys((1,16,128,*extra_targets)))
        boundary_candidates=[]
        if venue=="raydium_cpmm":
            from arb.fixture_config_quote_projection import source_cpmm_output_boundaries
            try:
                boundaries=source_cpmm_output_boundaries(fixture,leg_index=i,observed_unix=unix,
                    targets=target_outputs,maximum_input=leg_upper)
            except (ValueError,RuntimeError,KeyError,TypeError,ArithmeticError,OSError):
                boundaries=None
            if boundaries is not None:
                if (boundaries.get("pool")!=pools[i] or boundaries.get("source_slot")!=slot
                        or boundaries.get("manifest_sha256")!=manifest or boundaries.get("leg_index")!=i
                        or boundaries.get("input_mint")!=mints[i] or boundaries.get("output_mint")!=mints[i+1]
                        or any(boundaries.get(k) is not False for k in (*SAFE,"protocol_exact_verified"))):
                    raise ValueError("native CPMM dust boundary identity differs")
                row["cpmm_boundaries"]=boundaries
                proposed.update(boundaries["candidate_amounts"])
                if extra_targets:
                    boundary_candidates.extend(r["input_base_units"] for r in boundaries["samples"]
                        if r.get("status")=="SOURCE_MODEL_ONLY" and r["target_output_base_units"] in extra_targets)
        if exact_boundaries and not range_only and venue=="raydium_amm_v4":
            from arb.raydium_amm_v4_fixture_quote import source_amm_v4_output_boundaries
            try:
                boundaries=source_amm_v4_output_boundaries(fixture,leg_index=i,
                    targets=target_outputs,maximum_input=leg_upper)
            except (ValueError,RuntimeError,KeyError,TypeError,ArithmeticError,OSError):
                boundaries=None
            if boundaries is not None:
                if (boundaries["pool"]!=pools[i] or boundaries["source_slot"]!=slot
                        or boundaries["manifest_sha256"]!=manifest or boundaries["leg_index"]!=i
                        or boundaries["input_mint"]!=mints[i] or boundaries["output_mint"]!=mints[i+1]
                        or any(boundaries.get(k) is not False for k in (*SAFE,"protocol_exact_verified","net_profit_verified"))):
                    raise ValueError("native AMM v4 dust boundary identity differs")
                row["amm_v4_boundaries"]=boundaries
                if extra_targets:
                    boundary_candidates.extend(r["minimum_input"] for r in boundaries["boundaries"]
                        if r["target_output"] in extra_targets)
                boundary_candidates.extend(boundaries["candidate_amounts"])
        if exact_boundaries and range_only and venue=="meteora_damm_v2":
            from arb.meteora_damm_v2 import source_directional_range_capacity
            try:
                boundary=source_directional_range_capacity(fixture,i)
            except (ValueError,RuntimeError,KeyError,TypeError,ArithmeticError,OSError):
                boundary=None
            if boundary is not None:
                if (boundary["pool"]!=pools[i] or boundary["source_slot"]!=slot
                        or boundary["manifest_sha256"]!=manifest or boundary["leg_index"]!=i
                        or boundary["input_mint"]!=mints[i] or boundary["output_mint"]!=mints[i+1]
                        or any(boundary.get(k) is not False for k in (*SAFE,"protocol_exact_verified"))):
                    raise ValueError("native DAMM range boundary identity differs")
                row["damm_range_boundary"]=boundary
                cap=int(boundary["gross_output_capacity"])
                edge=int(boundary["fee_excluded_boundary_input_rounded_up"])
                if cap==0:
                    # The captured concentrated curve has zero gross output;
                    # no positive SDK quote can exist at this source price.
                    row["zero_gross_range_output"]=True
                    continue
                # These are merely probes, not gross-input capacity. Fee mode
                # and activation remain the pinned SDK's responsibility.
                boundary_candidates.extend(n for n in (edge-1,edge,edge//2,edge//4,edge+1)
                    if 0<n<=leg_upper)
        if exact_boundaries and range_only and venue=="meteora_damm_v2":
            from arb.meteora_damm_v2_sdk_boundaries import active_boundary_policy,source_targets
            if active_boundary_policy() is not None:
                desired=observed_downstream_output_targets(samples,leg_index=i,venues=venues,pools=pools,mints=mints)
                measured=source_targets(fixture,i,observed=row["observed_leg_inputs"],upper=leg_upper,
                    output_targets=desired[:12])
                if (measured["pool"]!=pools[i] or measured["source_slot"]!=slot
                        or measured["manifest_sha256"]!=manifest or measured["leg_index"]!=i
                        or measured["input_mint"]!=mints[i] or measured["output_mint"]!=mints[i+1]
                        or measured["pricing_clock"]!=clock or any(measured.get(k) is not False for k in SAFE)):
                    raise ValueError("native DAMM SDK boundary source identity differs")
                row["damm_sdk_boundaries"]=measured
                boundary_candidates=measured["candidate_amounts"]+boundary_candidates
        if boundary_candidates:
            remainder=proposed_order if range_only else sorted(proposed)
            proposed_order=list(dict.fromkeys(boundary_candidates+remainder))
        # At most three actual positive per-leg measurements, sampled in
        # ascending integer order. No assumed minimum or exact executable size.
        targets=[]
        for amount in (proposed_order if proposed_order is not None else sorted(proposed)):
            if type(amount) is not int or not 0<amount<=leg_upper:
                raise ValueError("invalid native dust target input")
            try:
                options={"pricing_clock_slot":clock_slot} if range_only and venue=="meteora_damm_v2" else {}
                quote=quote_leg(fixture,leg_index=i,amount_in=amount,observed_unix=unix,**options)
                status,out,modeled=source_model_output(fixture,source_row,i,amount,unix,quote)
            except (ValueError,RuntimeError,KeyError,TypeError,ArithmeticError,OSError):
                row["native_probes"].append({"input":amount,"output":None,"status":"NATIVE_PROBE_BLOCKED"})
                continue
            if (quote.get("pool") not in (None,pools[i]) or quote.get("venue") not in (None,venue)
                    or quote.get("source_slot")!=slot):
                raise ValueError("native dust probe quote identity differs")
            if status!="SOURCE_BOUND_INDICATIVE" or modeled or type(out) is not int or not 0<out<2**64:
                row["native_probes"].append({"input":amount,"output":None,"status":"NATIVE_PROBE_BLOCKED"})
                continue
            row["native_probes"].append({"input":amount,"output":out,"status":"SOURCE_NATIVE_LEG_MODELED"})
            targets.append(amount)
            if len(targets)==3:
                break
        for target in targets:
            if i==0:
                candidates=[target]
            else:
                def measure(amount):
                    obs=chain(amount)
                    return obs[0][i-1]["output_base_units"] if obs is not None and len(obs[0])>=i else None
                seeds=sorted({1,upper,*[a for a in existing if a<=upper]})
                search=bounded_native_prefix_target_probes(seeds,target=target,upper=upper,
                    measure=measure,max_probes=8,probe_unknown_edges=True)
                row["target_searches"].append(search)
                measured=[o for o in search["observations"] if o["leg_input"] is not None
                    and o["start_input"] not in existing and o["start_input"] not in chosen]
                measured.sort(key=lambda o:(abs(o["leg_input"]-target),o["start_input"]))
                candidates=[o["start_input"] for o in measured[:3]]
            for amount in candidates:
                if amount in existing or amount in chosen or not 0<amount<=upper:
                    continue
                obs=chain(amount)
                if obs is None or obs[1] is None:
                    continue
                trace,terminal=obs
                chosen.add(amount)
                row["selected_amounts"].append({"amount":amount,"target_leg_input":target,
                    "measured_leg_input":trace[i]["input_base_units"],
                    "measured_leg_output":trace[i]["output_base_units"],"native_terminal":terminal,**SAFE})
                break
    result["additional_amounts"]=sorted(chosen)
    return result


def source_range_route_size_plan(fixture,*,amount_in,failed_leg,failed_venue="meteora_damm_v2"):
    """Reprice the whole closed route for a later-leg native capacity rejection.

    Prefer complete native chains. For a DLMM control whose failed leg
    now prices but a later native model blocks, retain a bounded prefix-only
    fallback for genuine isolated signed verification. It cannot enter
    economic ranking and is never a liquidity guarantee or paid fee.
    """
    from arb.source_snapshot_manifest import verify
    from arb.next_ten_fork_pool_probe import contextual_pricing_clock
    verify(fixture)
    venues=fixture["route_venues"];pools=fixture["route_pool_addresses"]
    if (any(fixture.get(k) is not False for k in SAFE)
            or type(amount_in) is not int or not 0<amount_in<2**64
            or type(failed_leg) is not int or not 0<failed_leg<len(venues)
            or failed_venue not in ("meteora_damm_v2","meteora_dlmm")
            or venues[failed_leg]!=failed_venue):
        raise ValueError("invalid later-leg native range sizing route")
    clock=contextual_pricing_clock(fixture)
    if clock is None:
        raise ValueError("later-leg native range sizing requires source Clock")
    timestamp=clock["clock"]["unix_timestamp"]
    samples=[];candidates=[];prefix_candidates=[]
    capacity=None
    order_capacity=None
    divisors=(10,100,1000,10000)
    if failed_venue=="meteora_dlmm":
        from arb.meteora_dlmm_source_bin_decoder import source_directional_mm_coverage
        capacity,_=source_directional_mm_coverage(fixture,failed_leg)
        if (capacity.get("pool")!=pools[failed_leg]
                or capacity.get("source_slot")!=fixture["state_accounts_observed_slot"]
                or capacity.get("manifest_sha256")!=fixture["state_account_manifest_sha256"]
                or capacity.get("input_mint")!=fixture["route_mints"][failed_leg]
                or any(capacity.get(k) is not False for k in SAFE)):
            raise ValueError("later-leg DLMM capacity source binding differs")
        # No invented depth. Even a complete smaller-route model must not
        # override a known empty/matching-order-blocked captured MM window.
        if capacity["matching_orders_blocked"]:
            from arb.meteora_dlmm_source_bin_decoder import source_directional_order_capacity
            order_capacity=source_directional_order_capacity(fixture,failed_leg,amount_in=amount_in)
        has_depth=(capacity["funded_bins"]>0 and not capacity["matching_orders_blocked"])
        if order_capacity is not None:
            if any(order_capacity.get(k)!=capacity.get(k) for k in ("pool","source_slot","manifest_sha256","input_mint")):
                raise ValueError("later-leg order capacity source identity differs")
            has_depth=order_capacity["capacity"]["funded_bins"]>0
        divisors=(2,3,5,10,30,100,300,1000,3000,10000) if has_depth else ()
    probes=list(dict.fromkeys(amount_in//f for f in divisors))
    # A funded singleton may require just one net input unit. Dividing a
    # 100k control by powers of ten stops at 10, missing that discontinuity.
    # For this narrowly authenticated case, enumerate the tiny integer
    # interval only; each candidate must still price the complete route.
    micro_probes=[]
    if (capacity is not None and divisors and capacity["funded_bins"]==1
            and "1" in (capacity.get("zero_fee_input_capacity"),capacity.get("gross_output_capacity"))):
        micro_probes=[a for a in range(1,min(17,amount_in)) if a not in probes]
    boundary_search=None
    singleton_boundary=None
    chain_cache={}
    def native_chain(amount):
        if amount not in chain_cache:
            chain_cache[amount]=research_chain(fixture,amount_in=amount,observed_unix=timestamp,
                allow_modeled_dlmm=True,allow_modeled_pumpswap=True,
                pricing_clock_slot=clock["clock"].get("slot"))
        return chain_cache[amount]
    if capacity is not None and divisors and capacity["funded_bins"]==1 and not capacity["matching_orders_blocked"] and "1" in (
            capacity.get("zero_fee_input_capacity"),capacity.get("gross_output_capacity")):
        from arb.meteora_dlmm_source_bin_decoder import source_single_output_boundary
        try:
            fresh,bins=source_directional_mm_coverage(fixture,failed_leg)
            if fresh!=capacity:
                raise ValueError("singleton target source capacity differs")
            singleton_boundary=source_single_output_boundary(fixture,fresh,bins,amount_in=2**64-1)
        except (ValueError,RuntimeError,KeyError,TypeError,ArithmeticError,OSError):
            singleton_boundary=None
        if singleton_boundary is not None:
            def measure(amount):
                try:
                    chain=native_chain(amount)
                except (ValueError,RuntimeError,KeyError,TypeError,ArithmeticError,OSError):
                    return None
                if not isinstance(chain,dict) or any(chain.get(k) is not False for k in SAFE):
                    raise ValueError("unsafe singleton prefix chain")
                trace=chain.get("quoted_legs")
                if not isinstance(trace,list) or len(trace)<failed_leg:
                    return None
                current=amount
                for i,leg in enumerate(trace[:failed_leg]):
                    out=leg.get("output_base_units")
                    if (leg.get("index")!=i or leg.get("pool")!=pools[i] or leg.get("venue")!=venues[i]
                            or leg.get("source_slot")!=fixture["state_accounts_observed_slot"]
                            or leg.get("input_base_units")!=current or type(out) is not int or not 0<out<2**64):
                        raise ValueError("singleton native prefix identity differs")
                    current=out
                return current
            boundary_search=bounded_native_prefix_target_probes(
                [a for a in probes+micro_probes if 0<a<amount_in],
                target=singleton_boundary["amount"],upper=amount_in,measure=measure)
    targeted=[] if boundary_search is None else boundary_search["target_matching_amounts"]
    for amount in dict.fromkeys(targeted+probes+micro_probes):
        if not 0<amount<amount_in:
            continue
        # Do not add extra native trials if the ordinary grid already
        # produced the maximum number of complete route candidates.
        if amount in micro_probes and len(candidates)>=3:
            break
        try:
            chain=native_chain(amount)
        except (ValueError,RuntimeError,KeyError,TypeError,ArithmeticError,OSError) as exc:
            samples.append({"amount":amount,"status":"NATIVE_ROUTE_MODEL_UNAVAILABLE",
                "error_class":type(exc).__name__,"output":None,"failed_leg_input":None})
            continue
        if not isinstance(chain,dict) or any(chain.get(k) is not False for k in SAFE):
            raise ValueError("unsafe later-leg range model")
        if chain.get("status") not in ("SOURCE_BOUND_INDICATIVE_CHAIN_NOT_EXECUTION_VERIFIED",
                "SOURCE_BOUND_MODELED_CHAIN_NOT_EXECUTION_VERIFIED"):
            samples.append({"amount":amount,"status":"NATIVE_ROUTE_MODEL_BLOCKED",
                "blocked_leg":chain.get("blocked_leg_index"),"blocked_venue":chain.get("blocked_venue"),
                "output":None,"failed_leg_input":None})
            if capacity is not None and divisors:
                prefix=source_control_prefix_after_capacity_failure(fixture,chain,
                    amount=amount,failed_leg=failed_leg)
                if prefix is not None:
                    prefix_candidates.append(prefix)
            continue
        trace=chain.get("quoted_legs")
        if (not isinstance(trace,list) or len(trace)!=len(venues)
                or chain.get("input_base_units")!=amount
                or chain.get("signed_simulation_verified") is not False
                or chain.get("net_profit_verified") is not False):
            raise ValueError("later-leg range model identity mismatch")
        current=amount
        for i,leg in enumerate(trace):
            out=leg.get("output_base_units")
            if (leg.get("index")!=i or leg.get("venue")!=venues[i] or leg.get("pool")!=pools[i]
                    or leg.get("source_slot")!=fixture["state_accounts_observed_slot"]
                    or leg.get("input_base_units")!=current or type(out) is not int or not 0<out<2**64):
                raise ValueError("later-leg range model amount continuity mismatch")
            current=out
        if chain.get("output_base_units")!=current or chain.get("gross_delta_start_mint_base_units")!=current-amount:
            raise ValueError("later-leg range model terminal mismatch")
        samples.append({"amount":amount,"status":"COMPLETE_SOURCE_NATIVE_MODEL_ONLY",
            "output":current,"failed_leg_input":trace[failed_leg]["input_base_units"]})
        candidates.append(amount)
    # Never replace a complete route candidate with a prefix. Prefer the
    # longest authenticated prefix, then smallest failing-leg input and
    # starting amount to avoid repeating the original capacity exhaustion.
    prefix_candidates.sort(key=lambda r:(-r["downstream_blocked_leg"],
        r["failed_leg_input"],r["amount"]))
    selected_prefix=prefix_candidates[:2] if not candidates else []
    return {"status":"SOURCE_DAMM_LATER_LEG_RANGE_SIZE_HINT_ONLY" if failed_venue=="meteora_damm_v2"
                     else "SOURCE_DLMM_LATER_LEG_CAPACITY_SIZE_HINT_ONLY",
        **({"directional_capacity":capacity,"singleton_micro_input_grid":micro_probes}
           if capacity is not None else {}),
        **({"directional_order_capacity":order_capacity} if order_capacity is not None else {}),
        **({"singleton_source_boundary":singleton_boundary,"singleton_route_target_search":boundary_search}
           if boundary_search is not None else {}),
        "pool":pools[failed_leg],"failed_leg_index":failed_leg,
        "source_slot":fixture["state_accounts_observed_slot"],
        "manifest_sha256":fixture["state_account_manifest_sha256"],
        "input_mint":fixture["route_mints"][0],"input_base_units":amount_in,
        "pricing_clock":clock,"samples":samples,
        "candidate_amounts":candidates[:3] if candidates else [r["amount"] for r in selected_prefix],
        **({"signed_control_prefix_candidates":selected_prefix,
            "prefix_candidates_are_not_economic_models":True} if selected_prefix else {}),
        "protocol_exact_verified":False,"net_profit_verified":False,**SAFE}


def source_blocked_prefix_summary(fixture,model,amount):
    """Authenticate partial native progress without inventing terminal economics."""
    if model.get("reason")!="NATIVE_ROUTE_MODEL_BLOCKED":
        return None
    chain=model.get("native_chain")
    if not isinstance(chain,dict):
        raise ValueError("missing native blocked prefix")
    venues=fixture["route_venues"];pools=fixture["route_pool_addresses"]
    blocked=chain.get("blocked_leg_index")
    trace=chain.get("quoted_legs")
    if (chain.get("status")!="NATIVE_ROUTE_INDICATIVE_BLOCKED"
            or type(blocked) is not int or not 0<=blocked<len(venues)
            or chain.get("blocked_venue")!=venues[blocked]
            or model.get("blocked_leg")!=blocked or model.get("blocked_venue")!=venues[blocked]
            or not isinstance(trace,list) or len(trace)!=blocked
            or any(chain.get(k) is not False for k in (*SAFE,"full_route_quoted",
                "signed_simulation_verified","net_profit_verified"))):
        raise ValueError("native blocked prefix identity differs")
    current=amount
    for i,leg in enumerate(trace):
        if not isinstance(leg,dict):
            raise ValueError("native blocked prefix trace malformed")
        out=leg.get("output_base_units")
        if (leg.get("index")!=i or leg.get("venue")!=venues[i] or leg.get("pool")!=pools[i]
                or leg.get("source_slot")!=fixture["state_accounts_observed_slot"]
                or leg.get("input_base_units")!=current or type(out) is not int or not 0<out<2**64):
            raise ValueError("native blocked prefix amount continuity differs")
        current=out
    return {"completed_legs":blocked,"blocked_venue":venues[blocked],
            "blocked_pool":pools[blocked],"blocked_leg_input":current,
            "blocked_leg_input_mint":fixture["route_mints"][blocked],
            "native_reason":chain.get("reason"),
            "full_route_quoted":False,**SAFE}


def primary_economic_size_plan(fixture,*,amount_in,amounts=None,retain_blocked_prefix=False,
                               native_pricing_policy=None):
    """Compare three sizes for one route, before any signed simulation.

    Only a positive estimated message-fee net can displace the requested
    control. Gross-only, blocked and unknown-cost models never do so.
    No cross-mint ranking or assertion of paid fees, priority costs or profit.
    """
    from arb.source_snapshot_manifest import verify
    verify(fixture)
    if (any(fixture.get(k) is not False for k in SAFE)
            or type(amount_in) is not int or not 0<amount_in<2**64):
        raise ValueError("invalid primary economic size plan")
    mints=fixture["route_mints"]
    if not isinstance(mints,list) or not 3<=len(mints)<=7 or mints[0]!=mints[-1]:
        raise ValueError("closed primary economic size route required")
    if amounts is None:
        grid=sorted({v for v in (amount_in//10,amount_in,amount_in*10) if 0<v<2**64})
    else:
        if (not isinstance(amounts,(list,tuple)) or not 1<=len(amounts)<=16
                or any(type(v) is not int or not 0<v<2**64 for v in amounts)
                or len(set(amounts))!=len(amounts) or amount_in not in amounts):
            raise ValueError("invalid explicit contextual research grid")
        grid=sorted(amounts)
    if native_pricing_policy not in (None,FRESH_PUMP_FLAT_NATIVE_POLICY):
        raise ValueError("unknown source size plan native pricing policy")
    samples=[]
    clock=None
    clock_bound=False
    fee_scenario=_GridFeeScenario(fixture)
    for size in grid:
        try:
            model=campaign_contextual_economic_model(fixture,amount_in=size,
                _fee_scenario=fee_scenario,native_pricing_policy=native_pricing_policy)
        except (ValueError,RuntimeError,KeyError,TypeError,ArithmeticError,OSError) as exc:
            if size==amount_in:
                raise
            # Optional sizes must not prevent the requested control. A
            # failed model supplies no result or cost, even if gross is known.
            samples.append({"amount":size,"status":"PRIMARY_SOURCE_ECONOMICS_UNAVAILABLE",
                "output":None,"gross":None,"estimated_message_fee":None,"estimated_net":None,
                "reason":"OPTIONAL_SIZE_MODEL_UNAVAILABLE:"+type(exc).__name__,
                "net_profit_verified":False,**SAFE})
            continue
        if (not isinstance(model,dict) or any(model.get(k) is not False for k in SAFE)
                or model.get("net_profit_verified") is not False
                or model.get("input_base_units")!=size
                or model.get("start_mint")!=mints[0]
                or model.get("source_slot")!=fixture["state_accounts_observed_slot"]
                or model.get("manifest_sha256")!=fixture["state_account_manifest_sha256"]):
            raise ValueError("primary size model identity mismatch")
        if not clock_bound:
            clock=model.get("pricing_clock")
            clock_bound=True
        elif model.get("pricing_clock")!=clock:
            raise ValueError("primary size grid clock mismatch")
        output=model.get("output_base_units")
        gross=model.get("gross_delta")
        cost=model.get("estimated_message_fee_base_units")
        net=model.get("estimated_net_delta")
        status=model.get("status")
        if status=="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY":
            if (type(output) is not int or not 0<output<2**64
                    or type(gross) is not int or gross!=output-size
                    or (cost is None and net is not None)
                    or (cost is not None and (type(cost) is not int or cost<0
                        or type(net) is not int or net!=gross-cost))):
                raise ValueError("primary size model arithmetic mismatch")
        elif (status!="PRIMARY_SOURCE_ECONOMICS_UNAVAILABLE"
                or any(v is not None for v in (output,gross,cost,net))):
            raise ValueError("blocked primary size model contains economic results")
        prefix=source_blocked_prefix_summary(fixture,model,size) if retain_blocked_prefix else None
        samples.append({"amount":size,"status":status,"output":output,
            "gross":gross,"estimated_message_fee":cost,"estimated_net":net,
            "reason":model.get("reason"),
            **({"blocked_native_prefix":prefix} if prefix is not None else {}),
            **({"campaign_native_pricing_policy":model["campaign_native_pricing_policy"]}
               if model.get("campaign_native_pricing_policy") is not None else {}),
            "net_profit_verified":False,**SAFE})
    positive=[row for row in samples if type(row["estimated_net"]) is int
              and row["estimated_net"]>0]
    best=max(positive,key=lambda row:(row["estimated_net"],
             row["amount"]==amount_in,-row["amount"])) if positive else None
    return {"status":"PRIMARY_CONTEXTUAL_SIZE_RESEARCH_ONLY",
        **({"native_pricing_policy":native_pricing_policy} if native_pricing_policy is not None else {}),
        "source_slot":fixture["state_accounts_observed_slot"],
        "manifest_sha256":fixture["state_account_manifest_sha256"],
        "start_mint":mints[0],"pricing_clock":clock,
        "requested_input":amount_in,"grid":grid,"samples":samples,
        "initial_signed_input":best["amount"] if best is not None else amount_in,
        "selection_reason":"POSITIVE_MODELED_MESSAGE_FEE_NET" if best else "REQUESTED_CONTROL",
        "positive_estimated_net_samples":len(positive),"signed_results_used":False,
        "priority_cost_included":False,"account_funding_included":False,
        "net_profit_verified":False,**SAFE}


def main():
    import argparse,json
    from pathlib import Path
    p=argparse.ArgumentParser()
    p.add_argument("--fixture",required=True)
    p.add_argument("--output",required=True)
    p.add_argument("--amount",type=int,default=100000)
    p.add_argument("--observed-unix",type=int,required=True)
    a=p.parse_args()
    fixture=json.loads(Path(a.fixture).read_text())
    result=research_chain(fixture,amount_in=a.amount,observed_unix=a.observed_unix)
    Path(a.output).write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print(json.dumps({"status":result["status"],"hops":result.get("hops"),
                      "blocked_leg":result.get("blocked_leg_index"),
                      "signed_simulation_verified":False,"net_profit_verified":False,**SAFE}))
if __name__=="__main__":main()
