"""Compute source-mint net SOL economics from actual signed local-fork results.

Transaction fee remains a signed-message RPC estimate, not a paid mainnet fee.
Only wrapped native SOL starting mint admits a direct lamport conversion. SPL
start-mint costs require an independently authenticated conversion quote.
"""
SAFE={"actionable":False,"broadcast":False,"live_execution_approved":False}
WSOL="So11111111111111111111111111111111111111112"

def source_fee_acquisition_prefix(fixture,*,start_mint,source_slot,fee_lamports,observed_unix):
    """Use the retained forward route prefix to acquire WSOL in research.

    Exact integer input flows through distinct authenticated pools. This is
    a separate modeled transaction, not a reverse quote, guaranteed fee cost,
    or a claim that the arbitrage sees unchanged pool state afterwards.
    """
    from arb.source_snapshot_manifest import verify
    from arb.fixture_quote_execution_pipeline import extract_pool_states,fixture_decode_scope
    from arb.fixture_all_venue_signed_quotes import quote_leg
    from arb.m5_source_indicative_route_chain import source_model_output
    from arb.m5_economic_campaign import source_size_grid
    from arb.next_ten_fork_pool_probe import contextual_pricing_clock
    verify(fixture)
    mints=fixture["route_mints"];pools=fixture["route_pool_addresses"]
    venues=fixture["route_venues"]
    if (any(fixture.get(k) is not False for k in SAFE)
            or start_mint==WSOL or mints[0]!=start_mint or mints[-1]!=start_mint
            or WSOL not in mints[1:-1] or len(mints)!=len(pools)+1
            or len(venues)!=len(pools) or len(set(pools))!=len(pools)
            or not 2<=len(pools)<=6 or fixture["state_accounts_observed_slot"]!=source_slot
            or type(fee_lamports) is not int or not 0<fee_lamports<2**64):
        raise ValueError("invalid source fee acquisition prefix identity")
    stop=mints.index(WSOL)
    if stop<2:
        raise ValueError("multileg fee acquisition requires at least two directed legs")
    clock=contextual_pricing_clock(fixture)
    if clock is None or clock["clock"]["unix_timestamp"]!=observed_unix:
        return None
    with fixture_decode_scope(fixture):
        rows=extract_pool_states(fixture)
        if len(rows)!=len(pools):
            raise ValueError("fee acquisition prefix decoded pool count differs")
        for i,row in enumerate(rows[:stop]):
            if (row["address"]!=pools[i] or row["venue"]!=venues[i]
                    or set(row["mints"])!={mints[i],mints[i+1]}):
                raise ValueError("fee acquisition prefix source topology differs")
        upper=source_size_grid(fixture)["additional_size_bound_base_units"]
        if type(upper) is not int or not 0<=upper<2**64:
            raise ValueError("fee acquisition prefix input bound invalid")
        if upper==0:
            return None
        samples={}
        def price(amount):
            current=amount;trace=[]
            for i,row in enumerate(rows[:stop]):
                try:
                    q=quote_leg(fixture,leg_index=i,amount_in=current,observed_unix=observed_unix,
                        **fee_conversion_clock_options(fixture,row["venue"],observed_unix))
                except (RuntimeError,OSError) as exc:
                    return {"amount":amount,"status":"NATIVE_RUNTIME_UNAVAILABLE",
                        "error_class":type(exc).__name__,"blocked_leg":i,
                        "output_lamports":None,"quoted_legs":trace}
                if (not isinstance(q,dict) or any(q.get(k) is not False for k in SAFE)
                        or q.get("source_slot")!=source_slot or q.get("venue")!=venues[i]
                        or q.get("pool")!=pools[i]):
                    raise ValueError("fee acquisition prefix native quote identity differs")
                status,output,modeled=source_model_output(fixture,row,i,current,observed_unix,q,
                    allow_modeled_dlmm=True,allow_modeled_pumpswap=True)
                if status!="SOURCE_BOUND_INDICATIVE" and not modeled:
                    return {"amount":amount,"status":"SOURCE_NATIVE_QUOTE_BLOCKED",
                        "blocked_leg":i,"output_lamports":None,"quoted_legs":trace}
                if type(output) is not int or not 0<output<2**64:
                    raise ValueError("fee acquisition prefix native output invalid")
                trace.append({"leg_index":i,"pool":pools[i],"venue":venues[i],
                    "input_mint":mints[i],"output_mint":mints[i+1],
                    "input_base_units":current,"output_base_units":output,
                    "source_slot":source_slot,"quote_status":status,
                    "uses_unverified_dynamic_fee_model":modeled})
                current=output
            return {"amount":amount,"status":"SOURCE_NATIVE_FEE_ACQUISITION_MODEL_ONLY",
                "output_lamports":current,"quoted_legs":trace}
        def probe(amount):
            if amount not in samples:
                samples[amount]=price(amount)
            return samples[amount]
        best=None
        for amount in sorted({min(upper,10**i) for i in range(19)}|{upper}):
            s=probe(amount)
            if type(s["output_lamports"]) is int and s["output_lamports"]>=fee_lamports:
                best=s
                break
        if best is None:
            return None
        # Refine only sampled brackets. Blocked samples do not prove output
        # is below target; stop rather than treating missing quotes as zero.
        previous=[s for s in samples.values() if s["amount"]<best["amount"]
                  and type(s["output_lamports"]) is int and s["output_lamports"]<fee_lamports]
        if previous:
            lo=max(s["amount"] for s in previous);hi=best["amount"]
            for _ in range(8):
                if hi-lo<=1:
                    break
                mid=(lo+hi)//2
                s=probe(mid)
                out=s["output_lamports"]
                if type(out) is not int:
                    break
                if out>=fee_lamports:
                    best=s;hi=mid
                else:
                    lo=mid
    return {"status":"SOURCE_NATIVE_START_MINT_FEE_ACQUISITION_SCENARIO_ONLY",
        "acquisition_policy":"FORWARD_MULTILEG_PREFIX_NATIVE_INTEGER_PROBES_V1",
        "source_slot":source_slot,"manifest_sha256":fixture["state_account_manifest_sha256"],
        "start_mint":start_mint,"leg_count":stop,"conversion_legs":best["quoted_legs"],
        "pricing_clock":clock,"source_fee_lamports":fee_lamports,
        "modeled_start_mint_fee_units":best["amount"],"modeled_acquired_lamports":best["output_lamports"],
        "extra_lamports_not_credited":best["output_lamports"]-fee_lamports,
        "input_bound_base_units":upper,"samples":[samples[a] for a in sorted(samples)],
        "minimum_cost_verified":False,"additional_swap_cost_included":False,
        "conversion_is_guaranteed_upper_bound":False,"protocol_exact_verified":False,
        "paid_fee_verified":False,**SAFE}


def source_fee_acquisition_scenario(fixture,*,start_mint,source_slot,fee_lamports,observed_unix):
    """Quote retained forward start-mint -> WSOL for a separate fee scenario.

    A successful probe pays whole start-mint units for at least the
    requested WSOL. Never rescale a dust quote, assume a reciprocal rate,
    claim minimum cost, or attach extra swaps to the arbitrage packet.
    """
    from arb.source_snapshot_manifest import verify
    from arb.fixture_quote_execution_pipeline import extract_pool_states
    from arb.fixture_all_venue_signed_quotes import quote_leg
    from arb.m5_source_indicative_route_chain import source_model_output
    from arb.m5_economic_campaign import source_size_grid
    from arb.next_ten_fork_pool_probe import contextual_pricing_clock
    verify(fixture)
    if (any(fixture.get(k) is not False for k in SAFE)
            or type(fee_lamports) is not int or not 0<fee_lamports<2**64
            or fixture.get("state_accounts_observed_slot")!=source_slot
            or fixture.get("route_mints",[])[:2]!=[start_mint,WSOL]
            or start_mint==WSOL):
        raise ValueError("invalid direct source fee acquisition identity")
    clock=contextual_pricing_clock(fixture)
    if clock is None or clock["clock"]["unix_timestamp"]!=observed_unix:
        return None
    row=extract_pool_states(fixture)[0]
    sizing=source_size_grid(fixture)
    upper=sizing["additional_size_bound_base_units"]
    if upper<1:
        return None
    amounts=sorted({min(upper,10**i) for i in range(9)}|{upper})
    samples=[]
    for amount in amounts:
        try:
            q=quote_leg(fixture,leg_index=0,amount_in=amount,observed_unix=observed_unix,
                        **fee_conversion_clock_options(fixture,row["venue"],observed_unix))
        except (RuntimeError,OSError) as exc:
            samples.append({"amount":amount,"status":"NATIVE_RUNTIME_UNAVAILABLE",
                "error_class":type(exc).__name__,"output_lamports":None})
            continue
        if (not isinstance(q,dict) or any(q.get(k) is not False for k in SAFE)
                or q.get("source_slot")!=source_slot or q.get("venue")!=row["venue"]
                or q.get("pool")!=row["address"]):
            raise ValueError("fee acquisition native quote identity differs")
        status,output,modeled=source_model_output(fixture,row,0,amount,observed_unix,q,
            allow_modeled_dlmm=True,allow_modeled_pumpswap=True)
        if status!="SOURCE_BOUND_INDICATIVE" and not modeled:
            samples.append({"amount":amount,"status":"SOURCE_NATIVE_QUOTE_BLOCKED",
                "output_lamports":None})
            continue
        if type(output) is not int or not 0<output<2**64:
            raise ValueError("fee acquisition native amount invalid")
        samples.append({"amount":amount,"status":"SOURCE_NATIVE_FEE_ACQUISITION_MODEL_ONLY",
            "output_lamports":output,"quote_status":status,
            "uses_unverified_dynamic_fee_model":modeled})
        if output>=fee_lamports:
            return {"status":"SOURCE_NATIVE_START_MINT_FEE_ACQUISITION_SCENARIO_ONLY",
                "source_slot":source_slot,"manifest_sha256":fixture["state_account_manifest_sha256"],
                "start_mint":start_mint,"leg_index":0,"venue":row["venue"],"pool":row["address"],
                "pricing_clock":clock,"source_fee_lamports":fee_lamports,
                "modeled_start_mint_fee_units":amount,"modeled_acquired_lamports":output,
                "extra_lamports_not_credited":output-fee_lamports,
                "input_bound_base_units":upper,"samples":samples,
                "minimum_cost_verified":False,"additional_swap_cost_included":False,
                "conversion_is_guaranteed_upper_bound":False,
                "protocol_exact_verified":False,"paid_fee_verified":False,**SAFE}
    return None


def fee_conversion_clock_options(parent,venue,observed_unix):
    """Use retained Clock.slot for DAMM and DLMM, including fee-only paths.

    Historical fixtures lacking contextual Clock retain their old scenario.
    A present divergent or different-timestamp observation never becomes
    a claimed slot-attested fee valuation.
    """
    if venue not in ("meteora_damm_v2","meteora_dlmm") or parent.get("contextual_source_clock") is None:
        return {}
    from arb.next_ten_fork_pool_probe import contextual_pricing_clock
    clock=contextual_pricing_clock(parent)
    if clock is None or clock["clock"]["unix_timestamp"]!=observed_unix:
        if venue=="meteora_dlmm":
            # A historical nonaligned signed timestamp is not a retained
            # source slot. Preserve that existing valuation scenario.
            return {}
        raise ValueError("DAMM fee valuation requires matching retained Clock")
    return {"pricing_clock_slot":clock["clock"]["slot"]}


def source_native_fee_conversion(fixture,*,start_mint,source_slot,fee_lamports,observed_unix,
                                 supplemental_only=False,allow_non_wsol_flat_pumpswap=False):
    """Model a fee-denominated exact-input conversion on the captured forward path.

    This common implementation serves assumed pre-sign costs and recorded
    signed-message estimates. Neither use represents a paid fee or a guaranteed
    acquisition cost; no reverse or different-slot pool is inferred.
    """
    if (type(supplemental_only) is not bool or type(allow_non_wsol_flat_pumpswap) is not bool
            or not isinstance(fixture,dict) or type(start_mint) is not str
            or type(source_slot) is not int or source_slot<0
            or type(fee_lamports) is not int or not 0<fee_lamports<2**64
            or type(observed_unix) is not int or observed_unix<0):
        raise ValueError("invalid source-native fee conversion inputs")
    conversion=cost=None
    reason="no supported same-source forward WSOL conversion"
    from arb.fixture_quote_execution_pipeline import extract_pool_states
    from arb.fixture_all_venue_signed_quotes import quote_leg
    if (fixture.get("state_accounts_observed_slot")!=source_slot or
            any(fixture.get(k)is not False for k in SAFE) or
            fixture.get("route_mints",[None])[0]!=start_mint):
        raise ValueError("fee conversion source manifest or starting mint mismatch")
    alternatives=[]
    if fixture.get("fee_conversion_portfolio") is not None:
        from arb.m5_fee_path_portfolio import verify_portfolio
        alternatives=verify_portfolio(fixture,fixture["fee_conversion_portfolio"])
    rows=extract_pool_states(fixture)
    mints=fixture.get("route_mints")
    if not isinstance(mints,list) or len(mints)!=len(rows)+1:
        raise ValueError("fee conversion source mint topology invalid")
    from arb.m5_source_indicative_route_chain import source_model_output
    supported=frozenset(("orca","raydium_clmm","raydium_cpmm",
                         "raydium_amm_v4","meteora_damm_v2","meteora_dlmm",
                         "pumpswap"))

    def conversion_output(index,amount,q):
        row=rows[index]
        if (not isinstance(q,dict) or
                any(q.get(k) is not False for k in SAFE) or
                q.get("source_slot")!=source_slot or
                q.get("venue")!=row["venue"] or q.get("pool")!=row["address"]):
            raise ValueError("non-authenticated fee conversion quote")
        status,output,modeled=source_model_output(
            fixture,row,index,amount,observed_unix,q,
            allow_modeled_dlmm=True,allow_modeled_pumpswap=True,
            **({"allow_non_wsol_flat_pumpswap":True} if allow_non_wsol_flat_pumpswap else {}))
        if ((status!="SOURCE_BOUND_INDICATIVE" and not modeled)
                or type(output) is not int or not 0<output<2**64):
            return None,status,False
        return output,status,modeled
    unavailable_legs=[]
    def quote_conversion_leg(index,amount):
        try:
            quote=quote_leg(fixture,leg_index=index,amount_in=amount,
                            observed_unix=observed_unix,
                            **fee_conversion_clock_options(fixture,rows[index]["venue"],observed_unix))
        except (RuntimeError,OSError) as exc:
            # Native SDK/process/transport unavailable is not a zero fee.
            # Identity and malformed model ValueErrors remain fail-closed.
            unavailable_legs.append((index,type(exc).__name__))
            return None,None,False
        return conversion_output(index,amount,quote)
    for i,row in (() if supplemental_only else enumerate(rows)):
        if (row["venue"] not in supported or
                mints[i]!=WSOL or mints[i+1]!=start_mint):
            continue
        amount,status,modeled=quote_conversion_leg(i,fee_lamports)
        if amount is None:
            continue
        conversion={"status":"SOURCE_NATIVE_START_MINT_FEE_MODEL_ONLY",
                    "leg_index":i,"venue":row["venue"],
                    "pool":row["address"],"source_slot":source_slot,
                    "source_fee_lamports":fee_lamports,
                    "modeled_start_mint_fee_units":amount,
                    "quote_status":status,
                    "uses_unverified_dynamic_fee_model":modeled,
                    "protocol_exact_verified":False,
                    "conversion_is_guaranteed_upper_bound":False,
                    "paid_fee_verified":False,**SAFE}
        cost=amount
        reason=("source-native same-slot WSOL conversion MODEL; "
                "fee and exchange rate are not paid or execution verified")
        break
    if not supplemental_only and conversion is None and mints[-1]==start_mint:
        # Only use the forward suffix of the same captured directed route.
        # Reversing a leg would lack its directional account evidence.
        for first in range(len(rows)-2,-1,-1):
            if mints[first]!=WSOL or len(rows)-first>5:
                continue
            if any(r["venue"] not in supported for r in rows[first:]):
                continue
            current=fee_lamports
            trace=[]
            for i in range(first,len(rows)):
                row=rows[i]
                output,status,modeled=quote_conversion_leg(i,current)
                if output is None:
                    break
                trace.append({"leg_index":i,"venue":row["venue"],"pool":row["address"],
                    "input_mint":mints[i],"output_mint":mints[i+1],
                    "input_base_units":current,"output_base_units":output,"source_slot":source_slot,
                    "quote_status":status,"uses_unverified_dynamic_fee_model":modeled})
                current=output
            if len(trace)!=len(rows)-first:
                continue
            conversion={"status":"SOURCE_NATIVE_MULTILEG_START_MINT_FEE_MODEL_ONLY",
                "source_slot":source_slot,"source_fee_lamports":fee_lamports,
                "modeled_start_mint_fee_units":current,"conversion_legs":trace,
                "uses_unverified_dynamic_fee_model":any(
                    leg["uses_unverified_dynamic_fee_model"] for leg in trace),
                "protocol_exact_verified":False,"conversion_is_guaranteed_upper_bound":False,
                "paid_fee_verified":False,**SAFE}
            cost=current
            reason="same-source forward WSOL conversion chain MODEL; fee and exchange rate not paid or execution verified"
            break
    if cost is None and fixture.get("fee_conversion_source",{}).get("status")=="FEE_ONLY_CONTEXTUAL_SOURCE_CAPTURED":
        from arb.m5_fee_conversion_source import verify_fee_capture
        envelope=fixture["fee_conversion_source"]
        fee_fixture=verify_fee_capture(fixture,envelope)
        fee_rows=extract_pool_states(fee_fixture)
        fee_mints=fee_fixture["route_mints"]
        current=fee_lamports
        trace=[]
        for i,row in enumerate(fee_rows):
            try:
                q=quote_leg(fee_fixture,leg_index=i,amount_in=current,
                            observed_unix=observed_unix,
                            **fee_conversion_clock_options(fixture,row["venue"],observed_unix))
            except (RuntimeError,OSError) as exc:
                unavailable_legs.append((i,type(exc).__name__))
                break
            if (not isinstance(q,dict) or any(q.get(k) is not False for k in SAFE)
                    or q.get("source_slot")!=source_slot or q.get("venue")!=row["venue"]
                    or q.get("pool")!=row["address"]):
                raise ValueError("non-authenticated supplemental fee conversion quote")
            status,output,modeled=source_model_output(fee_fixture,row,i,current,observed_unix,q,
                allow_modeled_dlmm=True,allow_modeled_pumpswap=True,
                **({"allow_non_wsol_flat_pumpswap":True} if allow_non_wsol_flat_pumpswap else {}))
            if ((status!="SOURCE_BOUND_INDICATIVE" and not modeled)
                    or type(output) is not int or not 0<output<2**64):
                break
            trace.append({"leg_index":i,"venue":row["venue"],"pool":row["address"],
                "input_mint":fee_mints[i],"output_mint":fee_mints[i+1],
                "input_base_units":current,"output_base_units":output,
                "source_slot":source_slot,"quote_status":status,
                "uses_unverified_dynamic_fee_model":modeled})
            current=output
        if len(trace)==len(fee_rows):
            cost=current
            conversion={"status":"SOURCE_NATIVE_SUPPLEMENTAL_START_MINT_FEE_MODEL_ONLY",
                "source_slot":source_slot,"source_fee_lamports":fee_lamports,
                "modeled_start_mint_fee_units":cost,"conversion_legs":trace,
                "fee_manifest_sha256":fee_fixture["state_account_manifest_sha256"],
                "combined_manifest_sha256":envelope["combined_manifest_sha256"],
                "uses_unverified_dynamic_fee_model":any(
                    leg["uses_unverified_dynamic_fee_model"] for leg in trace),
                "protocol_exact_verified":False,"paid_fee_verified":False,
                "conversion_is_guaranteed_upper_bound":False,**SAFE}
            reason="same-context supplemental WSOL conversion MODEL; no paid fee or execution guarantee"
    if cost is None and not supplemental_only and fixture.get("fee_conversion_portfolio") is not None:
        from arb.m5_fee_path_portfolio import isolated_parent
        # Preserve existing forward/supplemental precedence. Requote each
        # additional authenticated directional path in manifest order.
        for envelope in alternatives[1:]:
            other,proof,why=source_native_fee_conversion(isolated_parent(fixture,envelope),
                start_mint=start_mint,source_slot=source_slot,fee_lamports=fee_lamports,
                observed_unix=observed_unix,supplemental_only=True,
                allow_non_wsol_flat_pumpswap=allow_non_wsol_flat_pumpswap)
            if other is not None:
                return other,proof,why
    if cost is None and unavailable_legs:
        reason="source-native fee conversion runtime unavailable: "+",".join(
            str(index)+":"+kind for index,kind in sorted(set(unavailable_legs)))
    return cost,conversion,reason


def campaign_source_native_fee_conversion(fixture,*,start_mint,source_slot,fee_lamports,observed_unix,
                                          native_pricing_policy=None):
    """Retain ordinary costs; widen only an unpriced authenticated fee path."""
    from arb.m5_source_indicative_route_chain import FRESH_PUMP_FLAT_NATIVE_POLICY
    if native_pricing_policy not in (None,FRESH_PUMP_FLAT_NATIVE_POLICY):
        raise ValueError("unknown campaign fee pricing policy")
    args={"start_mint":start_mint,"source_slot":source_slot,
          "fee_lamports":fee_lamports,"observed_unix":observed_unix}
    cost,conversion,reason=source_native_fee_conversion(fixture,**args)
    if cost is not None or native_pricing_policy is None:
        return cost,conversion,reason
    expanded,proof,expanded_reason=source_native_fee_conversion(fixture,
        allow_non_wsol_flat_pumpswap=True,**args)
    if expanded is None:
        return cost,conversion,reason
    if (type(expanded) is not int or not 0<expanded<2**64 or not isinstance(proof,dict)
            or proof.get("modeled_start_mint_fee_units")!=expanded
            or proof.get("source_fee_lamports")!=fee_lamports or proof.get("source_slot")!=source_slot
            or any(proof.get(k) is not False for k in (*SAFE,"protocol_exact_verified",
                "paid_fee_verified","conversion_is_guaranteed_upper_bound"))):
        raise ValueError("extended native fee scenario source binding differs")
    return expanded,{**proof,"campaign_native_pricing_policy":native_pricing_policy},expanded_reason


def signed_net_economics(receipt, *, start_mint, source_slot,
                         fixture=None, observed_unix=None,native_pricing_policy=None):
    if not isinstance(receipt,dict) or any(receipt.get(k)is not False for k in SAFE):
        raise ValueError("safe genuine signed simulation receipt required")
    if (type(start_mint)is not str or
            type(source_slot)is not int or source_slot<0 or
            receipt.get("state_accounts_observed_slot")!=source_slot):
        raise ValueError("signed receipt source identity mismatch")
    amounts=receipt.get("planned_inputs")
    after=receipt.get("positive_post_balances_base_units")
    if (not isinstance(amounts,list) or not amounts or
            type(amounts[0])is not int or amounts[0]<=0 or
            not isinstance(after,list) or len(after)!=len(amounts)+1 or
            any(type(v)is not int or v<0 for v in after)):
        raise ValueError("actual signed token accounting missing")
    gross=after[-1]-amounts[0]
    fee=receipt.get("signed_message_fee_estimate")
    cost=None
    reason="starting mint is not authenticated wrapped SOL; conversion remains unavailable"
    if (start_mint==WSOL and
            isinstance(fee,dict) and
            all(fee.get(k)is False for k in SAFE) and
            fee.get("status")=="SIGNED_MESSAGE_FEE_ESTIMATE_ONLY" and
            fee.get("fee_payer_asset")=="SOL" and
            type(fee.get("estimated_fee_lamports"))is int and
            fee["estimated_fee_lamports"]>=0):
        cost=fee["estimated_fee_lamports"]
        reason="estimated fee priced natively in wrapped SOL; not a fee-paid or profitability receipt"
    conversion=None
    if (cost is None and start_mint!=WSOL and fixture is not None and
            type(observed_unix)is int and observed_unix>=0 and
            isinstance(fee,dict) and all(fee.get(k)is False for k in SAFE) and
            fee.get("status")=="SIGNED_MESSAGE_FEE_ESTIMATE_ONLY" and
            fee.get("fee_payer_asset")=="SOL" and
            type(fee.get("estimated_fee_lamports"))is int and
            fee["estimated_fee_lamports"]>0):
        convert=campaign_source_native_fee_conversion if native_pricing_policy is not None else source_native_fee_conversion
        cost,conversion,reason=convert(fixture,start_mint=start_mint,
            source_slot=source_slot,fee_lamports=fee["estimated_fee_lamports"],
            observed_unix=observed_unix,
            **({"native_pricing_policy":native_pricing_policy} if native_pricing_policy is not None else {}))
    return {"status":"SIGNED_LOCAL_SIMULATION_ESTIMATED_NET_NOT_PROFIT_VERIFIED"
                      if cost is not None else "SIGNED_LOCAL_SIMULATION_START_MINT_COST_UNCONVERTED",
            "start_mint":start_mint,"source_slot":source_slot,
            "observed_local_fork_gross_delta_start_mint_base_units":gross,
            "estimated_cost_start_mint_base_units":cost,
            "estimated_net_delta_start_mint_base_units":gross-cost if cost is not None else None,
            "cost_reason":reason,
            "source_native_fee_conversion":conversion,
            "cost_conversion_protocol_exact_verified":False,
            "signed_local_simulation_succeeded":receipt.get("signed_atomic_simulation_verified") is True,
            "paid_network_fee_verified":False,"net_profit_verified":False,
            "protocol_exact_quote_verified":False,**SAFE}


PRIORITY_SENSITIVITY_MICROLAMPORTS=(0,1000,10000,100000,1000000)


SHADOW_HYPOTHETICAL_COMPUTE_LIMIT=400000


def modeled_priority_fee_sensitivity(fixture,*,sample,pricing_clock,compute_limit=SHADOW_HYPOTHETICAL_COMPUTE_LIMIT):
    """Research-only total-fee repricing for a complete native size sample.

    A hypothetical requested CU budget is not observed consumption or a
    quote from a validator. Reuse source-native fee conversion at the
    original contextual Clock for every distinct total lamport amount.
    """
    from arb.source_snapshot_manifest import verify
    from arb.next_ten_fork_pool_probe import contextual_pricing_clock
    from arb.blockzilla_size_plan import MESSAGE_FEE_SCENARIO
    from arb.m5_source_indicative_route_chain import FRESH_PUMP_FLAT_NATIVE_POLICY
    verify(fixture)
    clock=contextual_pricing_clock(fixture)
    if (clock is None or pricing_clock!=clock
            or any(fixture.get(k) is not False for k in SAFE)
            or any(sample.get(k) is not False for k in (*SAFE,"net_profit_verified"))
            or sample.get("status")!="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
            or type(compute_limit) is not int or not 0<compute_limit<=1400000):
        raise ValueError("invalid shadow priority fee source identity")
    amount=sample["amount"];output=sample["output"];gross=sample["gross"]
    fee=sample["estimated_message_fee"];net=sample["estimated_net"]
    policy=sample.get("campaign_native_pricing_policy")
    if (type(amount) is not int or not 0<amount<2**64
            or type(output) is not int or not 0<output<2**64
            or type(gross) is not int or gross!=output-amount
            or type(fee) is not int or not 0<=fee<2**64
            or type(net) is not int or net!=gross-fee or net<=0
            or policy not in (None,FRESH_PUMP_FLAT_NATIVE_POLICY)):
        raise ValueError("invalid positive native fee scenario sample")
    mint=fixture["route_mints"][0];slot=fixture["state_accounts_observed_slot"]
    scenarios=[]
    for rate in PRIORITY_SENSITIVITY_MICROLAMPORTS:
        priority=(compute_limit*rate+999999)//1000000
        total=MESSAGE_FEE_SCENARIO+priority
        cost=None;conversion=None
        if mint==WSOL:
            cost=total;reason="native WSOL valuation"
        else:
            convert=campaign_source_native_fee_conversion if policy is not None else source_native_fee_conversion
            cost,conversion,reason=convert(fixture,start_mint=mint,source_slot=slot,
                fee_lamports=total,observed_unix=clock["clock"]["unix_timestamp"],
                **({"native_pricing_policy":policy} if policy is not None else {}))
        if cost is not None and (type(cost) is not int or not 0<cost<2**64):
            raise ValueError("invalid shadow native priority cost")
        if cost is not None and mint!=WSOL and (not isinstance(conversion,dict)
                or conversion.get("source_fee_lamports")!=total
                or conversion.get("modeled_start_mint_fee_units")!=cost
                or conversion.get("source_slot")!=slot or any(conversion.get(k) is not False for k in SAFE)):
            raise ValueError("shadow priority fee conversion source differs")
        if rate==0 and cost!=fee:
            raise ValueError("shadow base message fee repricing differs")
        scenarios.append({"micro_lamports_per_cu":rate,"hypothetical_priority_fee_lamports":priority,
            "total_estimated_fee_lamports":total,"modeled_fee_start_mint":cost,
            "modeled_net":gross-cost if cost is not None else None,
            "conversion":conversion,"cost_reason":reason,**SAFE})
    return {"status":"UNSIGNED_NATIVE_PRIORITY_FEE_SENSITIVITY_RESEARCH_ONLY","source_slot":slot,
        "manifest_sha256":fixture["state_account_manifest_sha256"],"start_mint":mint,
        "input_base_units":amount,"native_gross":gross,"base_message_estimate_lamports":MESSAGE_FEE_SCENARIO,
        "pricing_clock":clock,"hypothetical_requested_compute_limit":compute_limit,
        "observed_compute_units":None,"scenarios":scenarios,"live_fee_quote_verified":False,
        "priority_cost_paid_verified":False,"account_funding_included":False,
        "net_profit_verified":False,**SAFE}


def signed_priority_fee_sensitivity(fixture,receipt,core,*,native_pricing_policy=None):
    """Reprice actual signed gross under explicit hypothetical priority fees.

    This does not add compute-budget instructions or change the signed packet.
    The fee estimates are independently message-bound by the caller. The
    hypothetical requested CU limit is based on the observed successful CU
    consumption, not a claim about a live scheduler or guaranteed headroom.
    Every non-WSOL fee scenario is independently re-quoted in integer units;
    never multiply a dust quote or assume a linear exchange rate.
    """
    from arb.source_snapshot_manifest import verify
    from arb.next_ten_fork_pool_probe import contextual_pricing_clock
    verify(fixture)
    slot=fixture["state_accounts_observed_slot"]
    mint=fixture["route_mints"][0]
    before=core["planned_inputs"]
    after=core["positive_post_balances"]
    fee_audit=core["signed_message_fee_estimate_audit"]
    metadata=core["receipt_metadata"]
    if (any(any(r.get(k) is not False for k in SAFE) for r in (fixture,receipt,core,fee_audit,metadata))
            or core.get("status")!="N_LEG_PACKET_AND_RECORDED_RESPONSE_RECHECKED"
            or receipt.get("signed_atomic_simulation_verified") is not True
            or receipt.get("rollback_failure_case_verified") is not True
            or receipt.get("state_accounts_observed_slot")!=slot
            or receipt.get("state_account_manifest_sha256")!=fixture["state_account_manifest_sha256"]
            or receipt.get("route_mints")!=fixture["route_mints"]
            or before!=receipt.get("planned_inputs") or after!=receipt.get("positive_post_balances_base_units")
            or not before or len(after)!=len(before)+1
            or any(type(v) is not int or not 0<v<2**64 for v in (before[0],after[-1]))
            or fee_audit.get("status")!="SIGNED_MESSAGE_FEE_ESTIMATE_DIGEST_RECHECKED"
            or fee_audit.get("paid_fee_verified") is not False):
        raise ValueError("priority sensitivity signed source binding differs")
    consumed=metadata.get("positive_units_consumed")
    base=fee_audit.get("estimated_fee_lamports")
    gross=after[-1]-before[0]
    result={"status":"SIGNED_PRIORITY_FEE_SENSITIVITY_RESEARCH_ONLY",
        "source_slot":slot,"manifest_sha256":fixture["state_account_manifest_sha256"],
        "start_mint":mint,"input_base_units":before[0],"signed_gross":gross,
        "base_message_estimate_lamports":base,"observed_compute_units":consumed,
        "hypothetical_compute_limit":None,"scenarios":[],
        "priority_cost_paid_verified":False,"account_funding_included":False,
        "fee_acquisition_cost_verified":False,"net_profit_verified":False,**SAFE}
    if (type(consumed) is not int or not 0<consumed<=1400000
            or consumed!=receipt.get("positive_units_consumed")
            or type(base) is not int or not 0<base<2**64):
        return {**result,"status":"SIGNED_PRIORITY_FEE_SENSITIVITY_UNAVAILABLE"}
    # Ten percent headroom rounded up to 1000 CU, capped at protocol limit.
    limit=min(1400000,((consumed*11+9999)//10000)*1000)
    result["hypothetical_compute_limit"]=limit
    clock=contextual_pricing_clock(fixture)
    result["pricing_clock"]=clock
    for rate in PRIORITY_SENSITIVITY_MICROLAMPORTS:
        priority=(limit*rate+999999)//1000000
        total=base+priority
        cost=conversion=None
        reason="no authenticated fee conversion"
        if total>=2**64:
            reason="hypothetical total fee exceeds u64"
        elif mint==WSOL:
            cost=total
            reason="native WSOL valuation"
        elif clock is not None:
            convert=campaign_source_native_fee_conversion if native_pricing_policy is not None else source_native_fee_conversion
            cost,conversion,reason=convert(fixture,start_mint=mint,
                source_slot=slot,fee_lamports=total,observed_unix=clock["clock"]["unix_timestamp"],
                **({"native_pricing_policy":native_pricing_policy} if native_pricing_policy is not None else {}))
        if cost is not None and (type(cost) is not int or not 0<cost<2**64):
            raise ValueError("invalid priority sensitivity native fee valuation")
        if cost is not None and mint!=WSOL and (not isinstance(conversion,dict)
                or conversion.get("source_fee_lamports")!=total
                or conversion.get("modeled_start_mint_fee_units")!=cost
                or conversion.get("source_slot")!=slot
                or any(conversion.get(k) is not False for k in SAFE)):
            raise ValueError("priority sensitivity fee conversion identity differs")
        result["scenarios"].append({"micro_lamports_per_cu":rate,
            "hypothetical_priority_fee_lamports":priority,"total_estimated_fee_lamports":total,
            "modeled_fee_start_mint":cost,"modeled_net":gross-cost if cost is not None else None,
            "conversion":conversion,"cost_reason":reason,**SAFE})
    return result


PRIORITY_BOUNDARY_POLICY="BOUNDED_MEASURED_PRIORITY_FEE_TRANSITION_V1"


def priority_transition_probes(observations,*,measure,max_probes=16):
    """Measure integer priority-rate neighborhoods, never infer a global limit.

    Unknown conversions remain explicit holes. Search adjacent observations
    with opposite positive/nonpositive signs; no monotonicity assumption.
    """
    if type(max_probes) is not int or not 1<=max_probes<=32 or not callable(measure):
        raise ValueError("invalid priority boundary workload")
    rows={}
    def add(row):
        rate=row.get("micro_lamports_per_cu");net=row.get("modeled_net")
        if (type(rate) is not int or not 0<=rate<=1000000 or rate in rows
                or (net is not None and type(net) is not int)
                or any(row.get(k) is not False for k in SAFE)):
            raise ValueError("invalid measured priority observation")
        rows[rate]=row
    for row in observations:add(row)
    if not rows:raise ValueError("priority observations required")
    seeds=sorted(rows)
    new=[]
    for _ in range(max_probes):
        rates=sorted(rows)
        transitions=[]
        for lo,hi in zip(rates,rates[1:]):
            a,b=rows[lo]["modeled_net"],rows[hi]["modeled_net"]
            if a is None or b is None or (a>0)==(b>0) or hi-lo<=1:
                continue
            transitions.append((hi-lo,lo,hi))
        if not transitions:break
        _,lo,hi=max(transitions,key=lambda x:(x[0],-x[1]))
        rate=(lo+hi)//2
        measured=measure(rate)
        if not isinstance(measured,dict) or measured.get("micro_lamports_per_cu")!=rate:
            raise ValueError("priority boundary measured rate differs")
        add(measured);new.append(rate)
    ordered=[rows[r] for r in sorted(rows)]
    positive=[r for r in ordered if type(r["modeled_net"]) is int and r["modeled_net"]>0]
    transitions=[]
    for a,b in zip(ordered,ordered[1:]):
        x,y=a["modeled_net"],b["modeled_net"]
        if x is not None and y is not None and (x>0)!=(y>0):
            transitions.append({"lower_rate":a["micro_lamports_per_cu"],"upper_rate":b["micro_lamports_per_cu"],
                "lower_modeled_net":x,"upper_modeled_net":y})
    return {"policy":PRIORITY_BOUNDARY_POLICY,"seed_rates":seeds,"new_measured_rates":new,
        "observations":ordered,"observed_sign_transitions":transitions,
        "highest_measured_positive_rate":positive[-1]["micro_lamports_per_cu"] if positive else None,
        "unknown_conversion_count":sum(r["modeled_net"] is None for r in ordered),
        "global_break_even_verified":False,"monotonicity_assumed":False,
        "net_profit_verified":False,**SAFE}


def source_priority_transition_research(fixture,sensitivity,*,native_pricing_policy=None):
    """Reprice additional exact integer fees on the signed source observation."""
    from arb.source_snapshot_manifest import verify
    from arb.next_ten_fork_pool_probe import contextual_pricing_clock
    from arb.fixture_quote_execution_pipeline import fixture_decode_scope
    verify(fixture)
    slot=fixture["state_accounts_observed_slot"];mint=fixture["route_mints"][0]
    clock=contextual_pricing_clock(fixture)
    limit=sensitivity.get("hypothetical_compute_limit")
    base=sensitivity.get("base_message_estimate_lamports")
    gross=sensitivity.get("signed_gross")
    if (sensitivity.get("status")!="SIGNED_PRIORITY_FEE_SENSITIVITY_RESEARCH_ONLY"
            or sensitivity.get("source_slot")!=slot or sensitivity.get("start_mint")!=mint
            or sensitivity.get("manifest_sha256")!=fixture["state_account_manifest_sha256"]
            or clock is None or sensitivity.get("pricing_clock")!=clock
            or type(limit) is not int or not 0<limit<=1400000
            or type(base) is not int or not 0<base<2**64
            or type(gross) is not int or not -2**64<gross<2**64
            or any(sensitivity.get(k) is not False for k in (*SAFE,"net_profit_verified"))):
        raise ValueError("priority transition source identity differs")
    def measure(rate):
        priority=(limit*rate+999999)//1000000
        total=base+priority
        cost=proof=None;reason="hypothetical total fee exceeds u64"
        if total<2**64:
            if mint==WSOL:
                cost=total;reason="native WSOL valuation"
            else:
                cost,proof,reason=campaign_source_native_fee_conversion(fixture,start_mint=mint,
                    source_slot=slot,fee_lamports=total,observed_unix=clock["clock"]["unix_timestamp"],
                    native_pricing_policy=native_pricing_policy)
        if cost is not None and (type(cost) is not int or not 0<cost<2**64):
            raise ValueError("invalid priority boundary valuation")
        if cost is not None and mint!=WSOL and (not isinstance(proof,dict)
                or proof.get("source_fee_lamports")!=total or proof.get("modeled_start_mint_fee_units")!=cost
                or proof.get("source_slot")!=slot or any(proof.get(k) is not False for k in SAFE)):
            raise ValueError("priority boundary fee conversion identity differs")
        return {"micro_lamports_per_cu":rate,"hypothetical_priority_fee_lamports":priority,
            "total_estimated_fee_lamports":total,"modeled_fee_start_mint":cost,
            "modeled_net":gross-cost if cost is not None else None,"conversion":proof,"cost_reason":reason,**SAFE}
    with fixture_decode_scope(fixture):
        seeds=[measure(rate) for rate in PRIORITY_SENSITIVITY_MICROLAMPORTS]
        if seeds!=sensitivity["scenarios"]:
            raise ValueError("priority boundary initial scenarios differ from signed sensitivity")
        refined=priority_transition_probes(seeds,measure=measure)
    return {**refined,"source_slot":slot,"manifest_sha256":fixture["state_account_manifest_sha256"],
        "start_mint":mint,"signed_gross":gross,"hypothetical_compute_limit":limit,
        "base_message_estimate_lamports":base,"priority_cost_paid_verified":False,
        "account_funding_included":False,"fee_acquisition_cost_verified":False}


def compact_primary_economic_evidence(entry):
    """Export independently checked gross/cost evidence without large traces."""
    audit=entry["audit"]
    if any(audit.get(k) is not False for k in SAFE):
        raise ValueError("unsafe primary signed audit")
    amount=entry["amount"];post=audit["positive_post_balances"]
    if (type(amount) is not int or not 0<amount<2**64 or not isinstance(post,list)
            or len(post)!=4 or any(type(x) is not int or not 0<=x<2**64 for x in post)
            or audit["planned_inputs"][0]!=amount):
        raise ValueError("primary economic audit amount mismatch")
    gross=post[-1]-amount
    signed=audit.get("signed_economics")
    source=audit.get("source_economic_model")
    cost=net=model_output=model_gross=model_net=None
    if signed is not None:
        if (any(signed.get(k) is not False for k in SAFE)
                or signed.get("net_profit_verified") is not False
                or signed.get("paid_network_fee_verified") is not False
                or signed.get("start_mint")!=entry["start_mint"]
                or signed.get("source_slot")!=entry["source_slot"]
                or signed.get("observed_local_fork_gross_delta_start_mint_base_units")!=gross):
            raise ValueError("primary signed economics identity mismatch")
        cost=signed.get("estimated_cost_start_mint_base_units")
        net=signed.get("estimated_net_delta_start_mint_base_units")
        if (cost is None and net is not None or cost is not None and
                (type(cost) is not int or cost<0 or type(net) is not int or net!=gross-cost)):
            raise ValueError("primary signed estimated net mismatch")
    if source is not None:
        if (any(source.get(k) is not False for k in SAFE)
                or source.get("net_profit_verified") is not False
                or source.get("start_mint")!=entry["start_mint"]
                or source.get("source_slot")!=entry["source_slot"]
                or source.get("input_base_units")!=amount):
            raise ValueError("primary source economics identity mismatch")
        model_output=source.get("output_base_units")
        model_gross=source.get("gross_delta");model_net=source.get("estimated_net_delta")
        if model_output is not None:
            if (type(model_output) is not int or not 0<model_output<2**64
                    or model_gross!=model_output-amount or source.get("status")!="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
                    or (model_net is not None and (
                        type(source.get("estimated_message_fee_base_units")) is not int
                        or source["estimated_message_fee_base_units"]<0
                        or type(model_net) is not int
                        or model_net!=model_gross-source["estimated_message_fee_base_units"]))):
                raise ValueError("primary model economic arithmetic mismatch")
        elif model_gross is not None or model_net is not None:
            raise ValueError("blocked primary model contains economic result")
        if model_net is not None and entry["start_mint"]!=WSOL:
            conversion=source.get("source_native_fee_conversion")
            if (not isinstance(conversion,dict) or any(conversion.get(k) is not False for k in SAFE)
                    or conversion.get("source_slot")!=entry["source_slot"]
                    or conversion.get("source_fee_lamports")!=source.get("message_fee_scenario_lamports")
                    or conversion.get("modeled_start_mint_fee_units")!=source["estimated_message_fee_base_units"]
                    or conversion.get("paid_fee_verified") is not False
                    or conversion.get("protocol_exact_verified") is not False):
                raise ValueError("unbound primary source fee conversion model")
    return {"id":entry["id"],"start_mint":entry["start_mint"],"source_slot":entry["source_slot"],
        "fixture_sha256":entry["fixture_sha256"],"receipt_sha256":entry["receipt_sha256"],
        "amount":amount,"terminal":post[-1],"observed_gross":gross,"estimated_cost":cost,
        "estimated_net":net,"modeled_output":model_output,"modeled_gross":model_gross,
        "modeled_net":model_net,
        "modeled_cost":source.get("estimated_message_fee_base_units") if source else None,
        "source_model_status":source.get("status") if source else None,
        "source_model_matches_terminal":model_output==post[-1] if model_output is not None else None,
        **({"source_execution_time_comparison":audit["source_execution_time_comparison"]}
           if "source_execution_time_comparison" in audit else {}),
        "net_profit_verified":False,**SAFE}


def compact_primary_size_evidence(row,fixture,plan,*,fixture_sha256,requested):
    """Keep pre-sign research distinct from independently accepted receipts."""
    accepted=row.get("simulation_status")=="SIGNED_SIMULATION_AND_ROLLBACK_VERIFIED"
    status="RECOMPUTED_SIZE_PLAN" if plan is not None else "SIZE_PLAN_UNAVAILABLE"
    return {"id":row["id"],"fixture_sha256":fixture_sha256,
        "start_mint":fixture["route_mints"][0],"source_slot":fixture["state_accounts_observed_slot"],
        "requested_input":requested,"status":status,
        "initial_signed_input":plan["initial_signed_input"] if plan else None,
        "selection_reason":plan["selection_reason"] if plan else None,
        "samples":plan["samples"] if plan else [],
        "runner_signed_rollback_accepted":accepted,
        "accepted_signed_input":row.get("signed_exact_input_base_units") if accepted else None,
        "net_profit_verified":False,**SAFE}


def summarize_primary_size_evidence(rows,*,expected_ids,verified_ids):
    """Aggregate counts, never sums of unlike raw mint denominations."""
    if (not isinstance(rows,list) or len(rows)!=len(expected_ids)
            or len({r["id"] for r in rows})!=len(rows)
            or {r["id"] for r in rows}!=set(expected_ids)
            or not set(verified_ids)<=set(expected_ids)):
        raise ValueError("primary size evidence coverage mismatch")
    verified=set(verified_ids)
    samples=complete=costed=positive=selected_positive=changed=0
    accepted_positive=rejected_positive=unavailable=0
    accepted_at_selected_positive_size=accepted_at_other_size=0
    for r in rows:
        if (any(r.get(k) is not False for k in SAFE)
                or r.get("net_profit_verified") is not False
                or r.get("runner_signed_rollback_accepted") is not (r["id"] in verified)
                or not isinstance(r.get("start_mint"),str) or not r["start_mint"]
                or type(r.get("source_slot")) is not int or r["source_slot"]<0
                or type(r.get("requested_input")) is not int or not 0<r["requested_input"]<2**64):
            raise ValueError("invalid primary size evidence identity")
        actual=r.get("accepted_signed_input")
        if (r["id"] in verified and (type(actual) is not int or not 0<actual<2**64)
                or r["id"] not in verified and actual is not None):
            raise ValueError("primary size evidence accepted input mismatch")
        if r["status"]=="SIZE_PLAN_UNAVAILABLE":
            if r["samples"] or r["initial_signed_input"] is not None or r["selection_reason"] is not None:
                raise ValueError("unavailable primary size plan contains model results")
            unavailable+=1
            continue
        if r["status"]!="RECOMPUTED_SIZE_PLAN":
            raise ValueError("invalid primary size plan status")
        requested=r["requested_input"]
        grid=sorted({v for v in (requested//10,requested,requested*10) if 0<v<2**64})
        if [s.get("amount") for s in r["samples"]]!=grid:
            raise ValueError("primary size grid coverage mismatch")
        positives=[]
        for s in r["samples"]:
            samples+=1
            if any(s.get(k) is not False for k in SAFE) or s.get("net_profit_verified") is not False:
                raise ValueError("unsafe primary size sample")
            output,gross,cost,net=(s[k] for k in ("output","gross","estimated_message_fee","estimated_net"))
            if s["status"]=="PRIMARY_SOURCE_ECONOMICS_UNAVAILABLE":
                if any(v is not None for v in (output,gross,cost,net)):
                    raise ValueError("blocked primary size sample has economic results")
                continue
            if (s["status"]!="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
                    or type(output) is not int or not 0<output<2**64
                    or type(gross) is not int or gross!=output-s["amount"]
                    or (cost is None and net is not None)
                    or (cost is not None and (type(cost) is not int or cost<0
                        or type(net) is not int or net!=gross-cost))):
                raise ValueError("primary size evidence arithmetic mismatch")
            complete+=1
            costed+=int(cost is not None)
            if type(net) is int and net>0:
                positive+=1
                positives.append(s)
        best=max(positives,key=lambda s:(s["estimated_net"],
                 s["amount"]==requested,-s["amount"])) if positives else None
        expected=best["amount"] if best is not None else requested
        reason="POSITIVE_MODELED_MESSAGE_FEE_NET" if best else "REQUESTED_CONTROL"
        if r["initial_signed_input"]!=expected or r["selection_reason"]!=reason:
            raise ValueError("primary size selection mismatch")
        changed+=int(expected!=requested)
        if best:
            selected_positive+=1
            if r["id"] in verified:
                accepted_positive+=1
                if actual==expected:
                    accepted_at_selected_positive_size+=1
                else:
                    accepted_at_other_size+=1
            else:
                rejected_positive+=1
    return {"status":"PRIMARY_PRE_SIGN_SIZE_RESEARCH_ONLY",
        "source_route_count":len(rows),"recomputed_size_plans":len(rows)-unavailable,
        "unavailable_size_plans":unavailable,"grid_samples":samples,
        "complete_models":complete,"costed_models":costed,
        "positive_modeled_net_samples":positive,"positive_model_selected_routes":selected_positive,
        "initial_size_changed_routes":changed,
        "positive_model_routes_with_independent_signed_acceptance":accepted_positive,
        "positive_model_routes_without_independent_signed_acceptance":rejected_positive,
        "positive_model_routes_accepted_at_selected_size":accepted_at_selected_positive_size,
        "positive_model_routes_accepted_at_other_size":accepted_at_other_size,
        "net_profit_verified":False,"priority_cost_included":False,
        "account_funding_included":False,"cross_mint_economic_ranking":False,
        "routes":sorted(rows,key=lambda r:r["id"]),**SAFE}


def rank_primary_economic_evidence(rows,*,expected_ids):
    """Rank comparable signed controls only; never aggregate token units across mints."""
    from collections import defaultdict
    if (not isinstance(rows,list) or len(rows)!=len(expected_ids)
            or len({r["id"] for r in rows})!=len(rows)
            or {r["id"] for r in rows}!=set(expected_ids)):
        raise ValueError("primary economic evidence coverage mismatch")
    groups=defaultdict(list)
    for r in rows:
        if (any(r.get(k) is not False for k in SAFE) or r.get("net_profit_verified") is not False
                or not isinstance(r.get("start_mint"),str) or not r["start_mint"]
                or type(r.get("source_slot")) is not int or r["source_slot"]<0
                or any(type(r.get(k)) is not int for k in ("amount","terminal","observed_gross"))
                or not 0<r["amount"]<2**64 or not 0<r["terminal"]<2**64
                or r["observed_gross"]!=r["terminal"]-r["amount"]):
            raise ValueError("invalid primary economic evidence")
        cost=r["estimated_cost"];net=r["estimated_net"]
        if (cost is None and net is not None or cost is not None and
                (type(cost) is not int or cost<0 or type(net) is not int or net!=r["observed_gross"]-cost)):
            raise ValueError("primary economic evidence net mismatch")
        output=r["modeled_output"]
        if (output is None and (r["modeled_gross"] is not None or r["modeled_net"] is not None
                or r["source_model_matches_terminal"] is not None)
                or output is not None and (type(output) is not int or not 0<output<2**64
                or r["modeled_gross"]!=output-r["amount"]
                or r["source_model_matches_terminal"] is not (output==r["terminal"]))):
            raise ValueError("primary economic model output mismatch")
        model_cost=r.get("modeled_cost")
        if (model_cost is None and r["modeled_net"] is not None or model_cost is not None and
                (type(model_cost) is not int or model_cost<0 or type(r["modeled_net"]) is not int
                 or output is None or r["modeled_net"]!=r["modeled_gross"]-model_cost)):
            raise ValueError("primary modeled estimated net mismatch")
        groups[(r["start_mint"],r["amount"])].append(r)
    comparisons=[]
    for (mint,amount),items in sorted(groups.items()):
        gross=sorted(items,key=lambda r:(-r["observed_gross"],r["id"]))
        net=sorted((r for r in items if r["estimated_net"] is not None),
                   key=lambda r:(-r["estimated_net"],r["id"]))
        modeled=sorted((r for r in items if r["modeled_gross"] is not None),
                   key=lambda r:(-r["modeled_gross"],r["id"]))
        modeled_net=sorted((r for r in items if r["modeled_net"] is not None),
                           key=lambda r:(-r["modeled_net"],r["id"]))
        slots=[r["source_slot"] for r in items]
        comparisons.append({"start_mint":mint,"amount":amount,"source_slot_range":[min(slots),max(slots)],
            "gross_ranked_ids":[r["id"] for r in gross],"estimated_net_ranked_ids":[r["id"] for r in net],
            "modeled_gross_ranked_ids":[r["id"] for r in modeled],
            "modeled_net_ranked_ids":[r["id"] for r in modeled_net],
            "net_unconverted_ids":[r["id"] for r in gross if r["estimated_net"] is None],
            "simultaneous_source_snapshot":False,"net_profit_verified":False,**SAFE})
    return {"status":"PRIMARY_ACCEPTED_ROUTE_ECONOMIC_RESEARCH_ONLY",
        "accepted_route_count":len(rows),"comparable_group_count":len(comparisons),
        "complete_source_models":sum(r["modeled_output"] is not None for r in rows),
        "complete_source_cost_models":sum(r["modeled_net"] is not None for r in rows),
        "positive_modeled_net_count":sum(r["modeled_net"] is not None and r["modeled_net"]>0 for r in rows),
        "source_terminal_matches":sum(r["source_model_matches_terminal"] is True for r in rows),
        "positive_observed_gross_count":sum(r["observed_gross"]>0 for r in rows),
        "estimated_cost_converted_count":sum(r["estimated_cost"] is not None for r in rows),
        "positive_estimated_net_count":sum(r["estimated_net"] is not None and r["estimated_net"]>0 for r in rows),
        "unconverted_cost_count":sum(r["estimated_cost"] is None for r in rows),
        "groups":comparisons,"routes":sorted(rows,key=lambda r:r["id"]),
        "priority_cost_fully_verified":False,"paid_network_fee_verified":False,
        "net_profit_verified":False,**SAFE}
