"""Source-bound PumpSwap fee-tier envelope, not an effective-fee guess.

Canonical fee-program PDA, global config and pool vaults must be captured
together. Every applicable rate candidate is assessed; absent authenticated
market cap or fee mode the answer is a bounded research interval only.
"""
from arb.fixture_pool_fundamentals import extract
from arb.fixture_quote_execution_pipeline import extract_pool_states
from arb.pumpswap_fee_account import authenticated_address,decode_authenticated
from arb.pumpswap_global_config import ADDRESS,decode as global_decode
from arb.pumpswap_pool import PROGRAM
from arb.pumpswap_quote import DENOM
from arb.source_snapshot_manifest import verify
import base64
SAFE={"actionable":False,"broadcast":False,"live_execution_approved":False}
def quote_component_rounding_scenarios(*,amount_in,reserve_in,reserve_out,
                                      component_fee_bps,output_liquidity_cap=None):
    """Integer constant-product gross exact-in outputs under fee-rounding modes.

    Each rate comes from authenticated fee account bytes in the caller.
    The independent-component and aggregate fee ceilings are deliberately
    retained as *possible outcomes*, not a claim of source-exact execution.
    """
    if (any(type(x)is not int for x in (amount_in,reserve_in,reserve_out))
            or not 0<amount_in<2**64 or not 0<reserve_in<2**64
            or not 0<reserve_out<2**64 or
            not isinstance(component_fee_bps,(list,tuple)) or
            len(component_fee_bps)!=3 or
            any(type(x)is not int or x<0 for x in component_fee_bps)
            or sum(component_fee_bps)>=10000 or
            (output_liquidity_cap is not None and
             (type(output_liquidity_cap)is not int or
              not 0<output_liquidity_cap<=reserve_out))):
        raise ValueError("invalid source PumpSwap reserves or native fee components")
    rates=[v*100 for v in component_fee_bps]
    rate=sum(rates)
    aggregate_ceil=(amount_in*rate+DENOM-1)//DENOM
    aggregate_floor=amount_in*rate//DENOM
    independent_ceil=sum((amount_in*x+DENOM-1)//DENOM for x in rates)
    results=[]
    for mode,deduction in (("AGGREGATE_CEIL",aggregate_ceil),
                           ("COMPONENT_CEIL",independent_ceil),
                           ("AGGREGATE_FLOOR",aggregate_floor)):
        net=amount_in-deduction
        if net<=0:
            continue
        output=reserve_out*net//(reserve_in+net)
        if output<=0 or output>=reserve_out:
            continue
        if output_liquidity_cap is not None and output>output_liquidity_cap:
            continue
        results.append({"rounding_mode":mode,"fee_input_base_units":deduction,
                        "modeled_output_base_units":output})
    if not results:
        raise ValueError("source PumpSwap fees or liquidity prevent an exact-in fill")
    return {"modeled_outputs":results,
            "minimum_modeled_output_base_units":min(
                x["modeled_output_base_units"] for x in results),
            "maximum_modeled_output_base_units":max(
                x["modeled_output_base_units"] for x in results),
            "aggregate_ceiling_fee_units":aggregate_ceil,
            "aggregate_floor_fee_units":aggregate_floor,
            "component_ceiling_fee_units":independent_ceil,
            "effective_fee_rounding_verified":False,
            "protocol_exact_verified":False,**SAFE}

def directional_quote_scenarios(*,amount_in,base_reserve,quote_reserve,
                                quote_spendable,from_base,component_fee_bps):
    """Quote-denominated V2 fee hypotheses, not an asserted deployed formula.

    A sell can charge fees on the quote output; a budgeted buy can compute
    fees on net quote input and invert net+fees <= budget. Preserve rounding
    variants independently. These scenarios deliberately do not claim which
    fee schedule, liabilities, rounding or V2 fee split the program uses.
    """
    if (type(from_base) is not bool or
            any(type(v) is not int or not 0<v<2**64 for v in (amount_in,base_reserve,quote_reserve,quote_spendable))
            or not isinstance(component_fee_bps,(list,tuple)) or len(component_fee_bps)!=3
            or any(type(v) is not int or v<0 for v in component_fee_bps)
            or sum(component_fee_bps)>=10000):
        raise ValueError("invalid PumpSwap directional scenario inputs")
    rate=sum(component_fee_bps)
    modes=("AGGREGATE_CEIL","COMPONENT_CEIL","AGGREGATE_FLOOR")
    def fees(x,mode):
        if mode=="COMPONENT_CEIL":
            return sum((x*r+9999)//10000 for r in component_fee_bps)
        return (x*rate+(9999 if mode=="AGGREGATE_CEIL" else 0))//10000
    results=[]
    for mode in modes:
        if from_base:
            gross=quote_reserve*amount_in//(base_reserve+amount_in)
            fee=fees(gross,mode)
            output=gross-fee
            if not 0<output<=gross<=quote_spendable or gross>=quote_reserve:
                continue
            results.append({"scenario":"SELL_QUOTE_OUTPUT_"+mode,
                "fee_quote_base_units":fee,"gross_quote_base_units":gross,
                "modeled_output_base_units":output,"input_budget_unspent_base_units":0})
        else:
            lo,hi=0,amount_in
            while lo<hi:
                mid=(lo+hi+1)//2
                if mid+fees(mid,mode)<=amount_in:
                    lo=mid
                else:
                    hi=mid-1
            net=lo
            fee=fees(net,mode)
            output=base_reserve*net//(quote_reserve+net)
            if not 0<output<base_reserve:
                continue
            results.append({"scenario":"BUY_NET_QUOTE_PLUS_FEE_"+mode,
                "fee_quote_base_units":fee,"net_quote_input_base_units":net,
                "input_budget_unspent_base_units":amount_in-net-fee,
                "modeled_output_base_units":output})
            # Captured V2 buy events show a one-unit reduction of the net
            # quote input before invariant math. Preserve as a distinct
            # source-derived hypothesis, not an asserted universal rule.
            if mode=="COMPONENT_CEIL" and net>1:
                curve_in=net-1
                adjusted=base_reserve*curve_in//(quote_reserve+curve_in)
                if 0<adjusted<base_reserve:
                    results.append({"scenario":"BUY_NET_QUOTE_PLUS_COMPONENT_CEIL_MINUS_ONE",
                        "fee_quote_base_units":fee,"net_quote_input_base_units":net,
                        "curve_input_base_units":curve_in,
                        "input_budget_unspent_base_units":amount_in-net-fee,
                        "modeled_output_base_units":adjusted})
    return results


def compare_directional_scenarios(envelope,signed_output):
    """Reconcile an existing source envelope; never pick a winning fee model.

    Matching multiple hypotheses is ambiguous. Even a single match is
    sample agreement only; independent native SDK or repeated direction
    and rounding-boundary evidence is still required.
    """
    if type(signed_output) is not int or signed_output<=0:
        raise ValueError("positive actual PumpSwap output required")
    candidates=envelope.get("candidates",[]) if isinstance(envelope,dict) else []
    if not isinstance(candidates,list) or len(candidates)>131:
        raise ValueError("invalid PumpSwap candidate budget")
    comparisons=[]
    for c in candidates:
        scenarios=c.get("directional_fee_scenarios",[])
        if not isinstance(scenarios,list) or len(scenarios)>4:
            raise ValueError("invalid directional scenario budget")
        for scenario in scenarios:
            out=scenario.get("modeled_output_base_units")
            if type(out) is not int or out<=0:
                raise ValueError("invalid PumpSwap scenario output")
            comparisons.append({"tier":c["tier"],"scenario":scenario["scenario"],
                "modeled_output":out,"delta":out-signed_output,
                "fee_quote_base_units":scenario["fee_quote_base_units"]})
    matches=[x for x in comparisons if x["delta"]==0]
    return {"status":"PUMPSWAP_DIRECTIONAL_SCENARIO_COMPARISON" if comparisons else
            "NO_PUMPSWAP_DIRECTIONAL_SCENARIOS_AVAILABLE",
        "scenario_count":len(comparisons),"matching_scenario_count":len(matches),
        "matching_scenarios":matches,
        "closest_absolute_delta":min((abs(x["delta"]) for x in comparisons),default=None),
        "signed_output":signed_output,"effective_fee_verified":False,
        "protocol_exact_verified":False,**SAFE}


def selected_directional_model(envelope,*,allow_non_wsol_flat=False):
    """Preselect a research model without observing the execution output.

    Limited to ordinary canonical WSOL and creator-free noncanonical WSOL
    flat-fee configurations tested in isolated execution. Do not infer other pool modes or choose the closest model
    after observing signed output. Budget residue blocks full-input chaining.
    """
    if type(allow_non_wsol_flat) is not bool:
        raise ValueError("explicit non-WSOL flat-fee research policy required")
    if not isinstance(envelope,dict) or envelope.get("fee_mode_selected_from_source") is not True:
        return None
    from arb.pumpswap_source_tier_selector import active_pump_directional_policy
    status=envelope.get("status")
    fallback=(status=="PUMPSWAP_SOURCE_SELECTED_DIRECTION_ONLY"
        and active_pump_directional_policy() is not None
        and envelope.get("directional_fallback_policy")==active_pump_directional_policy())
    if ((status!="PUMPSWAP_SOURCE_FEE_TIER_SCENARIOS_NOT_EXHAUSTIVE" and not fallback)
            or any(envelope.get(k) is not False for k in SAFE)):
        return None
    tier=envelope.get("canonical_source_tier_selection") or {}
    canonical=tier.get("status")=="PUMP_CANONICAL_SOURCE_MARKET_CAP_TIER_SELECTED"
    ordinary_flat=(tier.get("status")=="PUMP_NONCANONICAL_SOURCE_FLAT_FEE"
        and tier.get("ordinary_creator_free_wsol_mode") is True
        and (tier.get("fees") or {}).get("creator_fee_bps")==0)
    experimental_flat=(allow_non_wsol_flat
        and tier.get("status")=="PUMP_NONCANONICAL_SOURCE_FLAT_FEE"
        and tier.get("quote_asset")=="OTHER"
        and tier.get("ordinary_creator_free_non_wsol_mode") is True
        and tier.get("tier_selected") is True
        and (tier.get("fees") or {}).get("creator_fee_bps")==0)
    if (not (((canonical or ordinary_flat) and tier.get("quote_asset")=="WSOL") or experimental_flat)
            or tier.get("source_tier_account_authenticated") is not True):
        return None
    if experimental_flat and (any(tier.get(k) is not False for k in (*SAFE,"protocol_exact_verified",
            "onchain_fee_rounding_parity_verified")) or tier.get("ordinary_creator_free_wsol_mode") is not False):
        return None
    fees=tier.get("fees")
    if (not isinstance(fees,dict) or set(fees)!={"lp_fee_bps","protocol_fee_bps","creator_fee_bps"}
            or any(type(v) is not int or v<0 for v in fees.values()) or sum(fees.values())>=10000):
        return None
    rows=envelope.get("candidates",[])
    if len(rows)!=1 or rows[0].get("tier")!="selected_onchain_source_tier":
        return None
    direction=envelope.get("direction")
    expected={"BUY_WITH_QUOTE":"BUY_NET_QUOTE_PLUS_COMPONENT_CEIL_MINUS_ONE",
              "SELL_BASE":"SELL_QUOTE_OUTPUT_COMPONENT_CEIL"}.get(direction)
    if not expected:
        return None
    selected=[r for r in rows[0].get("directional_fee_scenarios",[]) if r.get("scenario")==expected]
    if len(selected)!=1 or selected[0].get("input_budget_unspent_base_units")!=0:
        return None
    result=selected[0]
    amount=result.get("modeled_output_base_units")
    if type(amount) is not int or not 0<amount<2**64:
        return None
    return {"status":"PUMPSWAP_SOURCE_SELECTED_DIRECTIONAL_RESEARCH_MODEL",
            "scenario":expected,"amount_out":amount,"pool":envelope["pool"],
            "source_slot":envelope["source_slot"],"input_mint":envelope["input_mint"],
            "output_mint":envelope["output_mint"],"amount_in":envelope["amount_in"],
            "fee_components_bps":tier["fees"],"fee_quote_base_units":result["fee_quote_base_units"],
            "source_fee_selection_status":tier["status"],
            **({"experimental_non_wsol_flat_model":True,
                "ordinary_economic_ranking_allowed":False} if experimental_flat else {}),
            "protocol_exact_verified":False,"effective_fee_verified":False,**SAFE}


def source_direction_only_envelope(*,tier,pool,source_slot,mint_in,mint_out,amount_in,
                                   from_base,base,quote,virtual,accrued):
    """Rescue only a preselected full-input directional model.

    The input-deduction constant-product hypotheses are not the directional
    V2 formula. Their failure does not disprove a quote-denominated sell.
    No min/max envelope is asserted where those hypotheses cannot fill.
    """
    from arb.pumpswap_source_tier_selector import active_pump_directional_policy
    policy=active_pump_directional_policy()
    if policy is None or not isinstance(tier,dict) or tier.get("tier_selected") is not True:
        return None
    fees=tier.get("fees")
    if (not isinstance(fees,dict) or set(fees)!={"lp_fee_bps","protocol_fee_bps","creator_fee_bps"}
            or any(type(v) is not int or v<0 for v in fees.values()) or sum(fees.values())>=10000):
        return None
    scenarios=directional_quote_scenarios(amount_in=amount_in,base_reserve=base,
        quote_reserve=quote+virtual,quote_spendable=quote-accrued,from_base=from_base,
        component_fee_bps=[fees[k] for k in ("lp_fee_bps","protocol_fee_bps","creator_fee_bps")])
    envelope={"status":"PUMPSWAP_SOURCE_SELECTED_DIRECTION_ONLY",
        "directional_fallback_policy":policy,"pool":pool,"source_slot":source_slot,
        "input_mint":mint_in,"output_mint":mint_out,"amount_in":amount_in,
        "direction":"SELL_BASE" if from_base else "BUY_WITH_QUOTE",
        "source_reserves":{"base":base,"quote_vault":quote,"virtual_quote":virtual,
            "quote_spendable":quote-accrued,"accrued_quote_fee_liabilities":accrued},
        "candidate_count":1,"candidates":[{"tier":"selected_onchain_source_tier",
            "directional_fee_scenarios":scenarios,"fee_rounding_is_protocol_verified":False}],
        "canonical_source_tier_selection":tier,"fee_mode_selected_from_source":True,
        "effective_fee_verified":False,"protocol_exact_verified":False,**SAFE}
    # Do not broaden the existing selected mode or full-input checks.
    if selected_directional_model(envelope,allow_non_wsol_flat=True) is None:
        return None
    return envelope


def quote_fee_candidates(fixture,*,pool,mint_in,amount_in):
    if type(amount_in)is not int or not 0<amount_in<2**64 or any(fixture.get(k)is not False for k in SAFE):
        raise ValueError("safe integer source amount required")
    verify(fixture)
    rows=extract_pool_states(fixture)
    row=next((r for r in rows if r["venue"]=="pumpswap" and r["address"]==pool),None)
    if row is None:raise ValueError("PumpSwap source pool absent")
    state=row["decoded_pool_state"]
    included=set(fixture["state_account_addresses"])
    fee_address,_=authenticated_address()
    if fee_address not in included or ADDRESS not in included:
        raise ValueError("canonical fee and global config not present in same-slot source manifest")
    if fee_address not in fixture["accounts"] or ADDRESS not in fixture["accounts"]:
        raise ValueError("canonical fee or global account bytes missing")
    fee=decode_authenticated(fixture["accounts"][fee_address],address=fee_address)
    account=fixture["accounts"][ADDRESS]
    if account.get("owner")!=PROGRAM or account.get("executable") is not False:
        raise ValueError("unauthenticated PumpSwap global config")
    encoded=account.get("data")
    if not isinstance(encoded,list) or len(encoded)!=2 or encoded[1]!="base64":
        raise ValueError("untrusted global configuration bytes")
    global_state=global_decode(base64.b64decode(encoded[0],validate=True))
    fundamentals=next((x for x in extract(fixture)["fundamentals"] if x["address"]==pool),None)
    if fundamentals is None:raise ValueError("PumpSwap SPL vault evidence absent")
    base,quote=fundamentals["vault_base_units"]
    # Earlier PumpSwap Pool versions predate appended fee counters.
    # Official PumpSwap account compatibility treats absent trailing fields
    # as zero, never as unvalidated liquidity or a fabricated fee tier.
    pfee=state.get("protocol_fees")
    cfee=state.get("creator_fees")
    if pfee is None:pfee=0
    if cfee is None:cfee=0
    if type(pfee)is not int or type(cfee)is not int:
        raise ValueError("PumpSwap accrued fee counters malformed")
    accrued=pfee+cfee
    virtual=state["virtual_quote_reserves"]
    if any(type(x)is not int for x in (base,quote,accrued,virtual)) or min(base,quote)<=0 or accrued<0 or accrued>=quote or quote+virtual<=0:
        raise ValueError("invalid source PumpSwap fee liabilities")
    base_mint,quote_mint=state["base_mint"],state["quote_mint"]
    if mint_in not in (base_mint,quote_mint):raise ValueError("PumpSwap input direction mismatch")
    from_base=mint_in==base_mint
    if not global_state["sell_enabled" if from_base else "buy_enabled"]:
        raise ValueError("source PumpSwap direction disabled")
    pricing_quote=quote+virtual
    spent_quote=quote-accrued
    r_in,r_out=(base,pricing_quote) if from_base else (pricing_quote,base)
    candidates=[("global",global_state)]
    for name,fees in (("flat",fee["flat_fees"]),("exotic",fee["exotic_flat_fees"])):
        candidates.append((name,fees))
    for kind,tiers in (("standard",fee["fee_tiers"]),("stable",fee["stable_fee_tiers"])):
        candidates.extend((kind+":"+str(t["market_cap_threshold"]),t["fees"]) for t in tiers)
    # The canonical source mint account supplies actual decimals. The
    # source fee tier's threshold is in the corresponding quote base unit.
    selected=None
    if base_mint in included and base_mint in fixture["accounts"]:
        from arb.pumpswap_source_tier_selector import (
            choose_tier_by_source_market_cap,mint_decimals_from_account)
        mint_account=fixture["accounts"][base_mint]
        from arb.token_vaults import TOKEN_PROGRAM
        encoded_mint=mint_account.get("data")
        if (mint_account.get("owner")==TOKEN_PROGRAM and
                mint_account.get("executable") is False and
                isinstance(encoded_mint,list) and len(encoded_mint)==2 and
                encoded_mint[1]=="base64"):
            raw_mint=base64.b64decode(encoded_mint[0],validate=True)
            decimals=mint_decimals_from_account(raw_mint)
            actual_supply=int.from_bytes(raw_mint[36:44],"little")
            selected=choose_tier_by_source_market_cap(
                pool_state=state,fee_config=fee,
                base_reserve=base,quote_reserve=quote,
                base_decimals=decimals,
                base_supply_base_units=actual_supply)
    if selected is not None and selected.get("tier_selected") is True:
        candidates=[("selected_onchain_source_tier",selected["fees"])]
    outcomes=[]
    for name,fees in candidates:
        values=[fees[k] for k in ("lp_fee_bps","protocol_fee_bps")]+[
            fees.get("creator_fee_bps",fees.get("coin_creator_fee_bps"))]
        if any(type(v)is not int or v<0 for v in values):
            raise ValueError("malformed account-derived PumpSwap fee tier")
        rate=sum(values)*100
        if rate>=DENOM:raise ValueError("PumpSwap fee tier exhausts input")
        try:
            model=quote_component_rounding_scenarios(
                amount_in=amount_in,reserve_in=r_in,reserve_out=r_out,
                component_fee_bps=values,
                output_liquidity_cap=spent_quote if from_base else None)
        except ValueError:
            continue
        conservative=next((x["modeled_output_base_units"]
            for x in model["modeled_outputs"]
            if x["rounding_mode"]=="AGGREGATE_CEIL"),None)
        if conservative is None:
            continue
        outcomes.append({"tier":name,"total_fee_ppm":rate,
                         "amount_out":conservative,
                         "component_ceiling_fee_units":model["component_ceiling_fee_units"],
                         "aggregate_ceiling_fee_units":model["aggregate_ceiling_fee_units"],
                         "aggregate_floor_fee_units":model["aggregate_floor_fee_units"],
                         "modeled_output_rounding_low":model["minimum_modeled_output_base_units"],
                         "modeled_output_rounding_high":model["maximum_modeled_output_base_units"],
                         "directional_fee_scenarios":directional_quote_scenarios(
                             amount_in=amount_in,base_reserve=base,quote_reserve=pricing_quote,
                             quote_spendable=spent_quote,from_base=from_base,component_fee_bps=values),
                         "fee_rounding_is_protocol_verified":False})
    if not outcomes:
        fallback=source_direction_only_envelope(tier=selected,pool=pool,
            source_slot=fixture["state_accounts_observed_slot"],mint_in=mint_in,
            mint_out=quote_mint if from_base else base_mint,amount_in=amount_in,
            from_base=from_base,base=base,quote=quote,virtual=virtual,accrued=accrued)
        if fallback is not None:
            return fallback
        return {"status":"PUMPSWAP_SOURCE_FEE_CANDIDATES_CANNOT_FILL",
                "source_slot":fixture["state_accounts_observed_slot"],
                "effective_fee_verified":False,"protocol_exact_verified":False,**SAFE}
    return {"status":"PUMPSWAP_SOURCE_FEE_TIER_SCENARIOS_NOT_EXHAUSTIVE",
            "source_slot":fixture["state_accounts_observed_slot"],"pool":pool,
            "input_mint":mint_in,"output_mint":quote_mint if from_base else base_mint,
            "amount_in":amount_in,
            "direction":"SELL_BASE" if from_base else "BUY_WITH_QUOTE",
            "source_reserves":{"base":base,"quote_vault":quote,"virtual_quote":virtual,
                "quote_spendable":spent_quote,"accrued_quote_fee_liabilities":accrued},
            "candidate_count":len(outcomes),"candidates":outcomes,
            "canonical_source_tier_selection":selected,
            "fee_mode_selected_from_source":selected is not None and selected.get("tier_selected") is True,
            "minimum_candidate_output":min(x["amount_out"] for x in outcomes),
            "maximum_candidate_output":max(x["amount_out"] for x in outcomes),
            "minimum_rounding_scenario_output":min(
                x["modeled_output_rounding_low"] for x in outcomes),
            "maximum_rounding_scenario_output":max(
                x["modeled_output_rounding_high"] for x in outcomes),
            "all_possible_fee_modes_exhaustively_verified":False,
            "effective_fee_verified":False,"protocol_exact_verified":False,**SAFE}
