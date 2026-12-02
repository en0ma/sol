"""Long-running, read-only source-authenticated route coverage scanner.

Run against a locally managed *source-backed* Surfpool RPC; no RPC writes,
no trade broadcasts, no invented quotes or profitability. A process manager
must keep this service alive. This is NOT the offline signing verifier.
"""
import argparse
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from arb.pumpswap_local_simulation import local_rpc_only
from arb.rpc import ProductionSourceRPC,source_rpc_only,production_source_transport,PRODUCTION_SOURCE_TRANSPORT

SAFE={"actionable":False,"live_execution_approved":False,"broadcast":False}


def scan_once(rpc,registry,*,candidate_budget=200,target_unique_starts=200,
              source_probe=None,route_builder=None,shadow_directory=None,
              shadow_capture_seconds=60,shadow_pricing_seconds=60,shadow_max_slot_lag=16,
              shadow_rotation_offset=None,shadow_upstream_market=False,shadow_direct_upstream=False):
    """Separate authenticated topology coverage from executable/quoted starts."""
    from arb.m5_seven_venue_route_scan import ORDER
    from arb.m5_three_hop_atomic_inventory import diversified_three_hop_graph
    from arb.m5_start_mint_expansion import topology
    from arb.next_ten_fork_pool_probe import probe
    source_rpc_only(rpc)
    production=production_source_transport(rpc)
    if not isinstance(registry,dict) or not isinstance(registry.get("pools"),list):
        raise ValueError("pool registry required")
    if (type(candidate_budget)is not int or not 1<=candidate_budget<=200 or
            type(target_unique_starts)is not int or not 1<=target_unique_starts<=100000):
        raise ValueError("invalid discovery limits")
    shadow=shadow_directory is not None
    if (type(shadow_upstream_market) is not bool or type(shadow_direct_upstream) is not bool
            or (shadow_upstream_market and not shadow) or (shadow_direct_upstream and not shadow_upstream_market)):
        raise ValueError("upstream market observation requires explicit shadow mode")
    if production and not (shadow and shadow_upstream_market and shadow_direct_upstream):
        raise ValueError("production RPC requires direct read-only economic shadow mode")
    if shadow_upstream_market:
        from arb.shadow_upstream_market import source_provider_endpoint
        source_provider_endpoint()
    if shadow:
        validate_shadow_limits(shadow_capture_seconds,shadow_pricing_seconds,shadow_max_slot_lag)
        if os.environ.get("SURFPOOL_EXPLICITLY_OFFLINE")=="1" or (
                not production and not os.environ.get("SURFPOOL_DATASOURCE_RPC_URL")):
            raise ValueError("shadow scan requires explicit source-backed transport")
    # The source-backed probe authenticates program owner, token identity,
    # vault state and slot. Registry records alone have NO evidence status.
    source_probe=source_probe or probe
    readiness=source_probe(rpc,registry,
        batch=tuple((a,b) for a in ORDER for b in ORDER if a!=b),
        maximum_per_venue=None if shadow else 48,require_dlmm_swap_eligible=True,
        prefer_start_mint_coverage=True,**({"batch_pool_headers":True,
            "allow_contextual_timestamp_dlmm":True} if shadow else {}))
    if (not isinstance(readiness,dict) or
            readiness.get("source")!="READ_ONLY_MAINNET_BACKED_SURFPOOL" or
            readiness.get("source_transport")!=(PRODUCTION_SOURCE_TRANSPORT if production else None) or
            any(readiness.get(key) is not False for key in SAFE)):
        raise ValueError("source-authenticated safety evidence unavailable")
    verified=readiness.get("authenticated_pools")
    if not isinstance(verified,dict) or set(verified)!=set(ORDER):
        raise ValueError("incomplete authenticated venue coverage")
    pools=[]
    for venue in ORDER:
        if not isinstance(verified[venue],list):
            raise ValueError("invalid source venue pool list")
        for p in verified[venue]:
            if (not isinstance(p,dict) or p.get("authenticated") is not True
                    or p.get("venue")!=venue or
                    type(p.get("slot")) is not int or p["slot"]<0 or
                    any(p.get(key) is not False for key in SAFE) or
                    not isinstance(p.get("pool"),str) or not p["pool"] or
                    not isinstance(p.get("mints"),list) or len(p["mints"])!=2):
                raise ValueError("untrusted source pool row")
            pools.append({"venue":venue,"address":p["pool"],
                          "mints":p["mints"]})
    topology_evidence=topology(pools) if pools else {"three_hop_start_mint_count":0,
                                                      "three_hop_start_mints":[]}
    if shadow:
        return shadow_economic_scan(rpc,readiness,shadow_directory,capture_limit=candidate_budget,
            capture_seconds=shadow_capture_seconds,pricing_seconds=shadow_pricing_seconds,
            max_slot_lag=shadow_max_slot_lag,target_unique_starts=target_unique_starts,
            rotation_offset=shadow_rotation_offset,upstream_market=shadow_upstream_market,
            direct_upstream=shadow_direct_upstream)
    route_builder=route_builder or diversified_three_hop_graph
    graph=route_builder(readiness,maximum=candidate_budget,
                        allow_start_rotations=True)
    if (graph.get("status")!="SOURCE_AUTHENTICATED_ROUTE_DISCOVERY_ONLY"
            or any(graph.get(key) is not False for key in SAFE)):
        raise ValueError("source graph did not pass safety contract")
    selected={r["start_mint"] for r in graph["routes"] if r.get("hops")==3}
    authenticated=set(topology_evidence["three_hop_start_mints"])
    if not selected.issubset(authenticated):
        raise ValueError("graph start not independently source-authenticated")
    return {
        "status":"READ_ONLY_COVERAGE_SCAN_NOT_PROFITABILITY_VERIFIED",
        "observed_at":datetime.now(timezone.utc).isoformat(),
        "target_unique_start_mints":target_unique_starts,
        "source_authenticated_pool_count":len(pools),
        "source_topology_unique_start_mints":len(authenticated),
        "selected_graph_unique_start_mints":len(selected),
        "selected_three_hop_candidate_routes":sum(
            r.get("hops")==3 for r in graph["routes"]),
        "candidate_route_budget":candidate_budget,
        "candidate_graph_truncated":graph.get("cycle_coverage_by_hops",{})
            .get("3",{}).get("truncated"),
        "target_met_on_topology":len(authenticated)>=target_unique_starts,
        "target_met_on_verified_execution":False,
        "source_captured_start_mints":None,
        "signed_rollback_verified_start_mints":None,
        "quoted_routes":0,
        "profitable_routes":None,
        "profitability_status":"NOT_EVALUATED",
        "continuous_scan_service":True,
        **SAFE,
    }


SHADOW_POLICY_V1="SOURCE_CAPTURE_NATIVE_ECONOMIC_SHADOW_V1"
SHADOW_POLICY="SOURCE_CAPTURE_INLINE_NATIVE_ECONOMIC_SHADOW_V2"


def validate_shadow_limits(capture_seconds,pricing_seconds,max_slot_lag):
    if (type(capture_seconds) is not int or not 60<=capture_seconds<=1800
            or type(pricing_seconds) is not int or not 1<=pricing_seconds<=1800
            or type(max_slot_lag) is not int or not 0<=max_slot_lag<=10000):
        raise ValueError("invalid shadow research budgets")


def observed_source_slot(rpc):
    from arb.rpc import call
    local_rpc_only(rpc)
    slot=call(rpc,"getSlot",[{"commitment":"confirmed"}])
    if type(slot) is not int or slot<0:
        raise ValueError("invalid observed source RPC slot")
    return slot


def shadow_freshness(source_slot,before,after,max_slot_lag):
    if (any(type(n) is not int or n<0 for n in (source_slot,before,after,max_slot_lag))
            or after<before or source_slot>before):
        raise ValueError("invalid or regressing shadow source slot observation")
    return {"source_slot":source_slot,"before_pricing_slot":before,"after_pricing_slot":after,
        "slot_lag_before":before-source_slot,"slot_lag_after":after-source_slot,
        "maximum_slot_lag":max_slot_lag,"within_slot_lag_budget":after-source_slot<=max_slot_lag,
        "same_bank_attested":False,**SAFE}


def shadow_economic_scan(rpc,readiness,directory,*,capture_limit,capture_seconds,
                         pricing_seconds,max_slot_lag,target_unique_starts,rotation_offset=None,
                         upstream_market=False,direct_upstream=False):
    """Capture fresh 2–6-hop source fixtures then price on original bytes.

    This process never invokes the isolated signer or simulation methods.
    Freshness is a local source-RPC slot-lag observation, NOT mainnet bank
    attestation or an executable quote. Missing RPC and stale samples remain
    research evidence only, never current positive candidates.
    """
    import hashlib
    from arb.m5_economic_campaign import (prepare,validate_source_inventory,
        validate_candidate_manifest,verify_capture_journal,_fixture,price_captured_route,
        pricing_coverage,rank_positive,_write)
    from arb.m5_source_indicative_route_chain import FRESH_PUMP_FLAT_NATIVE_POLICY
    source_rpc_only(rpc)
    production=production_source_transport(rpc)
    validate_shadow_limits(capture_seconds,pricing_seconds,max_slot_lag)
    if (type(upstream_market) is not bool or type(direct_upstream) is not bool
            or (direct_upstream and not upstream_market)):
        raise ValueError("explicit upstream market observation option required")
    if upstream_market:
        from arb.shadow_upstream_market import source_provider_endpoint
        source_provider_endpoint()
    if (production and not direct_upstream) or os.environ.get("SURFPOOL_EXPLICITLY_OFFLINE")=="1" or (
            not production and not os.environ.get("SURFPOOL_DATASOURCE_RPC_URL")):
        raise ValueError("shadow scan requires explicit source-backed transport")
    if (type(capture_limit) is not int or not 1<=capture_limit<=200
            or type(target_unique_starts) is not int or target_unique_starts<1):
        raise ValueError("invalid shadow route workload")
    root=Path(directory)
    root.mkdir(parents=True,exist_ok=False)
    start=time.monotonic()
    rows=[];observations=[]
    if direct_upstream:
        from arb.shadow_upstream_market import direct_head_slot
        slot_reader=direct_head_slot
    else:
        slot_reader=lambda:observed_source_slot(rpc)
    pricing_elapsed=0.0
    def price_now(original):
        nonlocal pricing_elapsed
        if pricing_elapsed>=pricing_seconds:
            return
        started=time.monotonic()
        fixture=_fixture(root,original)
        before=slot_reader()
        priced=price_captured_route(fixture,original,optimize_positive=production,
            native_pricing_policy=FRESH_PUMP_FLAT_NATIVE_POLICY,fee_acquisition=False,
            **({"capacity_refinement":production_native_refinement()} if production else {}))
        priority=shadow_priority_sensitivity(fixture,priced)
        after=slot_reader()
        proof=shadow_freshness(original["source_slot"],before,after,max_slot_lag)
        elapsed=time.monotonic()-started
        pricing_elapsed+=elapsed
        observations.append({"id":original["id"],"freshness":proof,
            "pricing_elapsed_seconds":round(elapsed,6),
            "hypothetical_priority_fee_sensitivity":priority,**SAFE})
        rows.append(priced)
        if upstream_market:
            from arb.shadow_upstream_market import POLICY,observe_upstream_market
            market_started=time.monotonic()
            try:
                evidence=observe_upstream_market(fixture,priced,max_slot_lag=max_slot_lag)
            except (ValueError,RuntimeError,KeyError,TypeError,ArithmeticError,OSError) as exc:
                # A market read failure cannot certify freshness or priority
                # costs, nor erase the separately valid historical local grid.
                evidence={"status":"UPSTREAM_MARKET_OBSERVATION_BLOCKED","policy":POLICY,
                    "id":priced["id"],"fixture_sha256":priced["fixture_sha256"],
                    "error_class":type(exc).__name__,**SAFE}
            market_path=root/("upstream-market-"+priced["id"]+".json")
            _write(market_path,evidence)
            observations[-1]["upstream_market_evidence"]={
                "sha256":hashlib.sha256(market_path.read_bytes()).hexdigest(),
                "summary":evidence.get("summary",evidence),
                "elapsed_seconds":round(time.monotonic()-market_started,6),**SAFE}
        # Publish the route-local observation before reading the next route.
        # This is explicitly a snapshot at the recorded slot, never a live
        # recommendation or retained current-candidate guarantee.
        local_rank=rank_positive([priced])
        _write(root/"latest-route-observation.json",{"policy":SHADOW_POLICY,
            "status":"ROUTE_LOCAL_MODEL_OBSERVATION_ONLY","source_fixture_sha256":original["fixture_sha256"],
            "pricing_row":priced,"slot_observation":observations[-1],
            "within_slot_budget_positive_models":shadow_current_candidates(local_rank,
                observations[-1:],after,max_slot_lag),"net_profit_verified":False,**SAFE})
    source=prepare(rpc,root,readiness,[],seconds=capture_seconds,workers=1,
        capture_limit=capture_limit,on_captured=price_now,shadow_rotation_offset=rotation_offset,
        **({"direct_upstream":True} if direct_upstream else {}))
    raw=(root/"economic-source-inventory.json").read_bytes()
    if json.loads(raw)!=source:
        raise ValueError("shadow retained source inventory differs")
    captured=validate_source_inventory(source)
    validate_candidate_manifest(source,[])
    journal=verify_capture_journal(root,source)
    final_slot=slot_reader()
    coverage=pricing_coverage(captured,rows)
    ranked=rank_positive(rows)
    current=shadow_current_candidates(ranked,observations,final_slot,max_slot_lag)
    report={"status":"READ_ONLY_NATIVE_ECONOMIC_SHADOW_NOT_EXECUTION_VERIFIED","policy":SHADOW_POLICY,
        "observed_at":datetime.now(timezone.utc).isoformat(),"source_inventory_sha256":hashlib.sha256(raw).hexdigest(),
        "source_pool_count_limit":None,"source_authenticated_pool_count":source["source_pool_count"],
        "candidate_count":source["candidate_count"],"capture_attempts":len(source["routes"]),
        **({"capture_rotation":source["search"]["shadow_capture_rotation"],
            "attempted_route_identities":[r["legs"] for r in source["routes"]]}
            if rotation_offset is not None else {}),
        "source_captured":len(captured),"source_unattempted_candidates":source["unattempted_candidates"],
        "target_unique_start_mints":target_unique_starts,"target_met_on_verified_execution":False,
        "source_captured_start_mints":len({r["start_mint"] for r in captured}),
        "signed_rollback_verified_start_mints":None,"quoted_routes":coverage["priced_candidates"],
        "profitable_routes":None,"profitability_status":"MODEL_ONLY_NOT_REALIZED",
        "source_capture_journal":journal,"capture_seconds":capture_seconds,"pricing_seconds":pricing_seconds,
        "capture_limit":capture_limit,"maximum_slot_lag":max_slot_lag,"final_observed_slot":final_slot,
        "pricing_rows":rows,"slot_observations":observations,"ranked_positive_message_fee_model":ranked,
        "within_slot_budget_positive_message_fee_model":current,
        "positive_model_count":len(ranked),"within_slot_budget_positive_model_count":len(current),
        "within_slot_budget_at_quote_count":sum(o["freshness"]["within_slot_lag_budget"] for o in observations),
        "within_slot_budget_at_publication_count":sum(final_slot-o["freshness"]["source_slot"]<=max_slot_lag
            for o in observations),"inline_pricing":True,
        "priority_cost_included":False,"net_profit_verified":False,"signed_attempts":0,
        "elapsed_seconds":round(time.monotonic()-start,6),**coverage,**SAFE}
    if upstream_market:
        from arb.shadow_upstream_market import POLICY
        report.update(upstream_market_policy=POLICY,**shadow_market_coverage(observations))
    if production:
        report.update(source_transport=PRODUCTION_SOURCE_TRANSPORT,
            native_refinement_policy=production_native_refinement(),
            positive_peak_refinement=True)
    if direct_upstream:
        from arb.shadow_upstream_market import DIRECT_CAPTURE_POLICY
        report.update(direct_capture_policy=DIRECT_CAPTURE_POLICY,
            freshness_slot_domain="UPSTREAM_PROCESSED_HEAD",
            direct_source_captured_count=len(captured),
            direct_source_exact_clock_count=len(captured),
            direct_source_priced_count=len(rows),
            direct_source_provider_consensus_attested=False)
    _write(root/"shadow-economic-report.json",report)
    return report


def production_native_refinement():
    """Extend V3 with deterministic integer boundary probes."""
    from arb.m5_source_indicative_route_chain import INTEGER_ROUTE_REFINEMENT_POLICY
    return INTEGER_ROUTE_REFINEMENT_POLICY


def supported_production_refinements():
    from arb.m5_source_indicative_route_chain import RANGE_CAPACITY_REFINEMENT_POLICY
    return (RANGE_CAPACITY_REFINEMENT_POLICY,production_native_refinement())


def shadow_market_coverage(observations):
    summaries=[o["upstream_market_evidence"]["summary"] for o in observations]
    states=[s["source_state"] for s in summaries if s.get("status")=="UPSTREAM_MARKET_OBSERVATION_RESEARCH_ONLY"]
    fees=[s["recent_priority_fee_window"] for s in summaries if s.get("status")=="UPSTREAM_MARKET_OBSERVATION_RESEARCH_ONLY"]
    return {"upstream_market_attempts":len(summaries),
        "upstream_state_rechecks":sum(s.get("status")=="UPSTREAM_STATE_RECHECKED" for s in states),
        "upstream_source_account_bytes_match_count":sum(s.get("source_account_bytes_match") is True for s in states),
        "upstream_source_pricing_clock_match_count":sum(s.get("source_pricing_clock_matches") is True for s in states),
        "upstream_source_context_still_matches_count":sum(s.get("source_context_still_matches") is True for s in states),
        "upstream_recent_fee_window_count":sum(f.get("status")=="UPSTREAM_RECENT_FEE_SAMPLES_RESEARCH_ONLY" for f in fees),
        "upstream_positive_model_fee_sensitivities":sum(isinstance(s.get("source_fee_rate_sensitivity"),dict) for s in summaries),
        "upstream_rpc_consensus_attested":False}


def audit_shadow_market_evidence(root,fixture,priced,observation,max_slot_lag):
    import hashlib,math
    from arb.shadow_upstream_market import POLICY,market_summary
    claim=observation.get("upstream_market_evidence")
    if not isinstance(claim,dict) or any(claim.get(k) is not False for k in SAFE):
        raise ValueError("missing safe upstream market evidence reference")
    elapsed=claim.get("elapsed_seconds")
    if type(elapsed) not in (int,float) or not math.isfinite(elapsed) or elapsed<0:
        raise ValueError("invalid upstream market elapsed time")
    raw=(root/("upstream-market-"+priced["id"]+".json")).read_bytes()
    evidence=json.loads(raw)
    if hashlib.sha256(raw).hexdigest()!=claim.get("sha256"):
        raise ValueError("upstream market artifact digest differs")
    if evidence.get("status")=="UPSTREAM_MARKET_OBSERVATION_BLOCKED":
        if (set(evidence)!={"status","policy","id","fixture_sha256","error_class",*SAFE}
                or evidence.get("policy")!=POLICY or evidence.get("id")!=priced["id"]
                or evidence.get("fixture_sha256")!=priced["fixture_sha256"]
                or not isinstance(evidence.get("error_class"),str)
                or any(evidence.get(k) is not False for k in SAFE)
                or claim.get("summary")!=evidence):
            raise ValueError("blocked upstream market source binding differs")
    else:
        rebuilt=market_summary(fixture,priced,evidence["raw"],max_slot_lag)
        if evidence.get("summary")!=rebuilt or claim.get("summary")!=rebuilt:
            raise ValueError("upstream account or fee window recomputation differs")


def shadow_priority_sensitivity(fixture,priced):
    """Reprice only the ranked positive sample; unknown costs stay unknown."""
    from arb.m5_economic_campaign import rank_positive
    from arb.m5_signed_start_mint_economics import modeled_priority_fee_sensitivity
    ranked=rank_positive([priced])
    if not ranked:
        return None
    best=ranked[0]
    plan=priced["size_plan"]
    sample=next(s for s in plan["samples"] if s["amount"]==best["amount"])
    return modeled_priority_fee_sensitivity(fixture,sample=sample,pricing_clock=plan["pricing_clock"])


def shadow_current_candidates(ranked,observations,final_slot,max_slot_lag):
    """Re-evaluate lag at publication, not only immediately after pricing."""
    if (type(final_slot) is not int or final_slot<0 or type(max_slot_lag) is not int or max_slot_lag<0):
        raise ValueError("invalid shadow publication slot")
    by_id={}
    for row in observations:
        proof=row["freshness"];rid=row["id"]
        if (rid in by_id or any(row.get(k) is not False for k in SAFE)
                or proof!=shadow_freshness(proof["source_slot"],proof["before_pricing_slot"],
                    proof["after_pricing_slot"],max_slot_lag)
                or final_slot<proof["after_pricing_slot"]):
            raise ValueError("shadow publication slot evidence differs")
        by_id[rid]=proof
    return [r for r in ranked if by_id[r["id"]]["within_slot_lag_budget"]
        and final_slot-by_id[r["id"]]["source_slot"]<=max_slot_lag]


def audit_shadow_scan(directory):
    """Independently reopen retained source bytes and rederive pricing/ranking.

    Slot observations are recorded local RPC responses, not authenticated
    consensus or a new read of the historical bank.
    """
    import hashlib,math
    from arb.m5_economic_campaign import (validate_source_inventory,validate_candidate_manifest,
        verify_capture_journal,_fixture,price_captured_route,pricing_coverage,rank_positive)
    from arb.m5_source_indicative_route_chain import FRESH_PUMP_FLAT_NATIVE_POLICY
    root=Path(directory)
    raw=(root/"economic-source-inventory.json").read_bytes()
    source=json.loads(raw)
    report=json.loads((root/"shadow-economic-report.json").read_bytes())
    captured=validate_source_inventory(source)
    validate_candidate_manifest(source,[])
    journal=verify_capture_journal(root,source)
    validate_shadow_limits(report["capture_seconds"],report["pricing_seconds"],report["maximum_slot_lag"])
    if (report.get("policy") not in (SHADOW_POLICY,SHADOW_POLICY_V1)
            or report.get("status")!="READ_ONLY_NATIVE_ECONOMIC_SHADOW_NOT_EXECUTION_VERIFIED"
            or report.get("source_inventory_sha256")!=hashlib.sha256(raw).hexdigest()
            or report.get("source_capture_journal")!=journal
            or report.get("capture_limit")!=source.get("capture_workload_limit")
            or report.get("source_captured")!=len(captured)
            or report.get("capture_attempts")!=len(source["routes"])
            or report.get("candidate_count")!=source["candidate_count"]
            or report.get("source_unattempted_candidates")!=source["unattempted_candidates"]
            or report.get("source_authenticated_pool_count")!=source["source_pool_count"]
            or report.get("source_captured_start_mints")!=len({r["start_mint"] for r in captured})
            or report.get("source_pool_count_limit","missing") is not None
            or report.get("signed_attempts")!=0 or report.get("profitable_routes","missing") is not None
            or any(report.get(k) is not False for k in (*SAFE,"net_profit_verified",
                "priority_cost_included","target_met_on_verified_execution"))):
        raise ValueError("shadow report source or safety identity differs")
    rotation=source["search"].get("shadow_capture_rotation")
    if rotation is not None and (report.get("capture_rotation")!=rotation
            or report.get("attempted_route_identities")!=[r["legs"] for r in source["routes"]]):
        raise ValueError("shadow attempted route rotation evidence differs")
    from arb.shadow_upstream_market import POLICY,DIRECT_CAPTURE_POLICY
    market=report.get("upstream_market_policy")
    production=source.get("source_transport")==PRODUCTION_SOURCE_TRANSPORT
    if (source.get("source_transport") not in (None,PRODUCTION_SOURCE_TRANSPORT)
            or source.get("source_transport")!=report.get("source_transport")
            or (production and (report.get("native_refinement_policy") not in supported_production_refinements()
                or report.get("positive_peak_refinement") is not True
                or any(r.get("source_transport")!=PRODUCTION_SOURCE_TRANSPORT for r in captured)))):
        raise ValueError("shadow source transport or pricing policy differs")
    direct=source.get("direct_capture_policy")
    if production and direct!=DIRECT_CAPTURE_POLICY:
        raise ValueError("production RPC requires direct contextual capture")
    if direct not in (None,DIRECT_CAPTURE_POLICY) or direct!=report.get("direct_capture_policy"):
        raise ValueError("direct upstream capture policy differs")
    if direct:
        if (market!=POLICY or report.get("freshness_slot_domain")!="UPSTREAM_PROCESSED_HEAD"
                or report.get("direct_source_captured_count")!=len(captured)
                or report.get("direct_source_exact_clock_count")!=len(captured)
                or report.get("direct_source_priced_count")!=len(report["pricing_rows"])
                or report.get("direct_source_provider_consensus_attested") is not False
                or any(r.get("direct_capture_proof",{}).get("policy")!=DIRECT_CAPTURE_POLICY for r in captured)):
            raise ValueError("direct upstream source coverage differs")
    elif any("direct_capture_proof" in r for r in captured):
        raise ValueError("unexpected direct upstream source evidence")
    if market not in (None,POLICY):
        raise ValueError("unknown upstream market observation policy")
    rows=report["pricing_rows"];observations=report["slot_observations"]
    expected_market={"upstream-market-"+r["id"]+".json" for r in rows} if market else set()
    if {p.name for p in root.glob("upstream-market-*.json")}!=expected_market:
        raise ValueError("upstream market artifact inventory differs")
    coverage=pricing_coverage(captured,rows)
    if (any(report.get(k)!=v for k,v in coverage.items())
            or report.get("quoted_routes")!=coverage["priced_candidates"]
            or [r["id"] for r in rows]!=[r["id"] for r in observations]):
        raise ValueError("shadow pricing coverage differs")
    for i,original in enumerate(captured):
        fixture=_fixture(root,original)
        if i>=len(rows):
            continue
        observation=observations[i]
        elapsed=observation.get("pricing_elapsed_seconds")
        if (type(elapsed) not in (int,float) or not math.isfinite(elapsed) or elapsed<0
                or observation["freshness"].get("source_slot")!=original["source_slot"]):
            raise ValueError("shadow timing observation identity differs")
        rebuilt=price_captured_route(fixture,original,optimize_positive=production,
            native_pricing_policy=FRESH_PUMP_FLAT_NATIVE_POLICY,fee_acquisition=False,
            **({"capacity_refinement":report["native_refinement_policy"]} if production else {}))
        if rebuilt!=rows[i]:
            raise ValueError("shadow native grid differs on independent recomputation")
        if report["policy"]==SHADOW_POLICY and (
                "hypothetical_priority_fee_sensitivity" not in observation
                or observation["hypothetical_priority_fee_sensitivity"]!=shadow_priority_sensitivity(fixture,rebuilt)):
            raise ValueError("shadow hypothetical priority fee scenario differs")
        if market:
            audit_shadow_market_evidence(root,fixture,rebuilt,observation,report["maximum_slot_lag"])
        elif "upstream_market_evidence" in observation:
            raise ValueError("unexpected upstream market evidence")
    market_coverage=shadow_market_coverage(observations) if market else {}
    if any(report.get(k)!=v for k,v in market_coverage.items()):
        raise ValueError("upstream market coverage differs")
    ranked=rank_positive(rows)
    current=shadow_current_candidates(ranked,observations,report["final_observed_slot"],report["maximum_slot_lag"])
    if report["policy"]==SHADOW_POLICY:
        if (report.get("inline_pricing") is not True
                or report.get("within_slot_budget_at_quote_count")!=sum(o["freshness"]["within_slot_lag_budget"] for o in observations)
                or report.get("within_slot_budget_at_publication_count")!=sum(
                    report["final_observed_slot"]-o["freshness"]["source_slot"]<=report["maximum_slot_lag"] for o in observations)):
            raise ValueError("shadow inline freshness counts differ")
        if rows:
            local=json.loads((root/"latest-route-observation.json").read_bytes())
            expected={"policy":SHADOW_POLICY,"status":"ROUTE_LOCAL_MODEL_OBSERVATION_ONLY",
                "source_fixture_sha256":rows[-1]["fixture_sha256"],"pricing_row":rows[-1],
                "slot_observation":observations[-1],"within_slot_budget_positive_models":
                    shadow_current_candidates(rank_positive([rows[-1]]),observations[-1:],
                        observations[-1]["freshness"]["after_pricing_slot"],report["maximum_slot_lag"]),
                "net_profit_verified":False,**SAFE}
            if local!=expected:
                raise ValueError("shadow latest route observation differs")
    if (ranked!=report["ranked_positive_message_fee_model"] or len(ranked)!=report["positive_model_count"]
            or current!=report["within_slot_budget_positive_message_fee_model"]
            or len(current)!=report["within_slot_budget_positive_model_count"]):
        raise ValueError("shadow economic ranking differs")
    return {"status":"SHADOW_NATIVE_PRICING_INDEPENDENTLY_RECHECKED",
        "report_sha256":hashlib.sha256((root/"shadow-economic-report.json").read_bytes()).hexdigest(),
        "captured_fixtures_rechecked":len(captured),"positive_message_fee_models":len(ranked),
        "within_slot_budget_positive_message_fee_models":len(current),
        "slot_observations_cryptographically_attested":False,"independent_svm_replay":False,
        "net_profit_verified":False,**coverage,**market_coverage,
        **({k:report[k] for k in ("source_transport","native_refinement_policy","positive_peak_refinement")}
            if production else {}),
        **({k:report[k] for k in ("direct_capture_policy","freshness_slot_domain",
            "direct_source_captured_count","direct_source_exact_clock_count","direct_source_priced_count",
            "direct_source_provider_consensus_attested")} if direct else {}),**SAFE}


def audit_shadow_series(directory):
    """Reopen each completed scan and independently recompute its rotation.

    History covers only the recorded bounded session, not an attestation of
    continuous upstream bank state. Repeated topology is counted explicitly.
    """
    import hashlib
    from arb.m5_economic_campaign import identity,BASE,rank_positive,_fixture,validate_source_inventory
    from arb.blockzilla_source_footprint import source_footprint
    root=Path(directory)
    raw=(root/"history.jsonl").read_bytes()
    if not raw or not raw.endswith(b"\n"):
        raise ValueError("incomplete shadow series history")
    history=[json.loads(line) for line in raw.splitlines()]
    offset=0;seen=set();folders=set();summaries=[];choices=[]
    prior_final=None
    for item in history:
        if any(item.get(k) is not False for k in SAFE):
            raise ValueError("unsafe shadow series history")
        if item["status"]=="SOURCE_SCAN_FAILED":
            summaries.append({"status":"SOURCE_SCAN_FAILED","error_class":item["error_class"],**SAFE})
            continue
        folder=Path(item["evidence_directory"]).name
        if (folder in folders or not folder.startswith("shadow-")
                or len(folder)!=39 or any(x not in "0123456789abcdef" for x in folder[7:])):
            raise ValueError("invalid shadow series evidence folder")
        folders.add(folder)
        audit=audit_shadow_scan(root/folder)
        report=json.loads((root/folder/"shadow-economic-report.json").read_bytes())
        if report!={k:v for k,v in item.items() if k!="evidence_directory"}:
            raise ValueError("shadow series history differs from retained scan")
        if report["capture_rotation"]["requested_offset"]!=offset:
            raise ValueError("shadow series rotation offset differs")
        offset+=report["capture_attempts"]
        keys=[identity(legs) for legs in report["attempted_route_identities"]]
        novel=sum(k not in seen for k in keys)
        seen.update(keys)
        final=report["final_observed_slot"]
        if prior_final is not None and final<prior_final:
            raise ValueError("shadow series source slot regressed")
        prior_final=final
        observations={o["id"]:o for o in report["slot_observations"]}
        ranked={r["id"]:r for r in rank_positive(report["pricing_rows"])}
        inventory=json.loads((root/folder/"economic-source-inventory.json").read_bytes())
        originals={r["id"]:r for r in validate_source_inventory(inventory)}
        for row in report["pricing_rows"]:
            observation=observations[row["id"]]
            if not observation["freshness"]["within_slot_lag_budget"] or row["size_plan"] is None:
                continue
            samples=[s for s in row["size_plan"]["samples"] if s["status"]=="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
                and type(s["estimated_net"]) is int]
            if row["id"] in ranked:
                best=ranked[row["id"]]
                sample=next(s for s in samples if s["amount"]==best["amount"])
            elif row["hops"] in (4,5,6) and samples:
                sample=min(samples,key=lambda s:(abs(s["amount"]-BASE),s["amount"]))
            else:
                continue
            selected={k:row[k] for k in ("id","hops","start_mint","source_slot","manifest_sha256","fixture_sha256")}
            selected.update(control="shadow-"+row["id"],amount=sample["amount"],output=sample["output"],
                gross=sample["gross"],estimated_net=sample["estimated_net"],nonpositive=sample["estimated_net"]<=0,
                net_profit_verified=False,**SAFE)
            if sample.get("campaign_native_pricing_policy") is not None:
                selected["campaign_native_pricing_policy"]=sample["campaign_native_pricing_policy"]
            footprint=None
            if row["hops"]>=3:
                try:
                    footprint=source_footprint(_fixture(root/folder,originals[row["id"]]),contextual_v2=True)
                except (ValueError,RuntimeError,KeyError,TypeError,ArithmeticError,OSError) as exc:
                    footprint={"status":"SHADOW_FOOTPRINT_UNAVAILABLE","error_class":type(exc).__name__,**SAFE}
            choices.append({"evidence_folder":folder,"selected":selected,"freshness":observation["freshness"],
                **({"direct_capture_proof":originals[row["id"]]["direct_capture_proof"]}
                    if "direct_capture_proof" in originals[row["id"]] else {}),
                "unsigned_source_footprint":footprint,
                **({"upstream_market_summary":observation["upstream_market_evidence"]["summary"]}
                   if "upstream_market_evidence" in observation else {}),**SAFE})
        summaries.append({"status":audit["status"],"evidence_folder":folder,
            "report_sha256":audit["report_sha256"],"capture_attempts":len(keys),
            "novel_attempted_routes":novel,"repeated_attempted_routes":len(keys)-novel,
            "within_slot_budget_at_quote_count":report["within_slot_budget_at_quote_count"],
            "within_slot_budget_at_publication_count":report["within_slot_budget_at_publication_count"],
            "complete_model_samples":audit["complete_model_samples"],
            **{k:v for k,v in audit.items() if k.startswith(("upstream_","direct_")) or k in ("freshness_slot_domain","source_transport","native_refinement_policy","positive_peak_refinement")},**SAFE})
    # Prefer a modeled positive control, otherwise demonstrate a long hop.
    # Do not compare net base units across different starting mints.
    def footprint_order(choice):
        proof=choice["unsigned_source_footprint"] or {}
        estimate=proof.get("resolved_account_key_estimate")
        return 0 if proof.get("within_preferred_key_budget") is True else 1 if estimate is None else 2
    selected=min(choices,key=lambda x:(x["selected"]["nonpositive"],footprint_order(x),
        -x["selected"]["hops"],x["selected"]["source_slot"],x["selected"]["id"])) if choices else None
    return {"status":"SHADOW_SERIES_NATIVE_AND_ROTATION_RECHECKED",
        "history_sha256":hashlib.sha256(raw).hexdigest(),"recorded_scans":len(history),
        "successful_scans":len(folders),"capture_attempts":offset,"distinct_attempted_routes":len(seen),
        "scans":summaries,"selected_control":selected,"net_profit_verified":False,
        "source_rpc_independently_attested":False,**SAFE}


def shadow_signed_control_binding(directory,series):
    from arb.m5_economic_campaign import _fixture,validate_source_inventory
    from arb.m5_source_indicative_route_chain import campaign_contextual_economic_model
    if series!=audit_shadow_series(directory) or series["selected_control"] is None:
        raise ValueError("no independently bound shadow signed control")
    choice=series["selected_control"];selected=choice["selected"]
    root=Path(directory)/choice["evidence_folder"]
    inventory=json.loads((root/"economic-source-inventory.json").read_bytes())
    matches=[r for r in validate_source_inventory(inventory) if r["id"]==selected["id"]]
    if len(matches)!=1:
        raise ValueError("shadow signed source selection differs")
    original=matches[0];fixture=_fixture(root,original)
    if choice.get("direct_capture_proof")!=original.get("direct_capture_proof"):
        raise ValueError("shadow selected direct capture evidence differs")
    model=campaign_contextual_economic_model(fixture,amount_in=selected["amount"],
        native_pricing_policy=selected.get("campaign_native_pricing_policy"))
    if (model.get("status")!="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
            or model.get("output_base_units")!=selected["output"]
            or model.get("estimated_net_delta")!=selected["estimated_net"]
            or model.get("gross_delta")!=selected["gross"]):
        raise ValueError("shadow selected native source model differs")
    return fixture,original,selected,model


def run_shadow_signed_control(rpc,directory,series,output):
    from arb.m5_economic_campaign import run_bound_native_control
    fixture,original,selected,model=shadow_signed_control_binding(directory,series)
    return run_bound_native_control(rpc,fixture,original,selected,model,set(),output,control=selected["control"])


def audit_shadow_signed_control(directory,series,control_directory):
    import hashlib
    from arb.m5_economic_campaign import reconcile_archived_dlmm_receipt
    fixture,original,selected,model=shadow_signed_control_binding(directory,series)
    root=Path(control_directory)
    row=json.loads((root/"control-result.json").read_bytes())
    if (row.get("control")!=selected["control"] or row.get("selected")!=selected
            or row.get("direct_capture_proof")!=original.get("direct_capture_proof")
            or json.loads((root/"source-model.json").read_bytes())!=model
            or any(row.get(k) is not False for k in (*SAFE,"net_profit_verified","independent_svm_replay"))):
        raise ValueError("shadow signed receipt source binding differs")
    raw_path=root/"signed-receipt.json"
    if row.get("receipt_sha256") is None:
        if raw_path.exists() or row.get("status")!="SIGNED_PREPARATION_BLOCKED" or row.get("new_packets")!=[]:
            raise ValueError("shadow signed preparation evidence differs")
        return {"status":"SHADOW_SIGNED_PREPARATION_BLOCKED","row":row,**SAFE}
    raw=raw_path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=row["receipt_sha256"]:
        raise ValueError("shadow signed receipt digest differs")
    result=reconcile_archived_dlmm_receipt(fixture,original,selected,model,json.loads(raw),set())
    if any(row.get(k)!=v for k,v in result.items()):
        raise ValueError("shadow signed independent reconciliation differs")
    return {"status":"SHADOW_SIGNED_PACKET_INDEPENDENTLY_RECHECKED","row":row,
        "fresh_source_capture":False,"independent_svm_replay":False,"net_profit_verified":False,**SAFE}


def write_snapshot(directory,result):
    root=Path(directory)
    root.mkdir(parents=True,exist_ok=True)
    # Replace the latest view atomically; retain append-only history.
    payload=json.dumps(result,sort_keys=True)+"\n"
    tmp=root/("latest.json.tmp."+str(os.getpid()))
    try:
        tmp.write_text(payload,encoding="utf-8")
        os.replace(tmp,root/"latest.json")
    finally:
        if tmp.exists():
            tmp.unlink()
    with (root/"history.jsonl").open("a",encoding="utf-8") as log:
        log.write(payload)


def expand_production_registry(rpc,registry,*,seconds,discover=None,now=time.monotonic):
    """Existing public index + current source verification, session-local only."""
    from arb.paginated_top_pool_discovery import campaign
    from arb.m5_registry_capacity import admit
    from arb.m5_seven_venue_route_scan import ORDER
    if (not production_source_transport(rpc) or type(seconds) is not int
            or not 1<=seconds<=3600 or not isinstance(registry,dict)
            or not isinstance(registry.get("pools"),list)):
        raise ValueError("explicit production index discovery budget required")
    source_rpc_only(rpc)
    existing=registry["pools"]
    discover=discover or campaign
    report=discover(rpc,existing,all_discovered=True,max_pages=50,pace=0,
        secondary_mint_limit=None,deadline=now()+seconds)
    if (report.get("pool_count_limit","missing") is not None
            or report.get("registry_mutated") is not False or report.get("broadcast") is not False
            or not isinstance(report.get("new_verified_pools"),list)
            or report.get("existing_pool_count")!=len(existing)
            or report.get("authenticated_new_pool_count")!=len(report["new_verified_pools"])):
        raise ValueError("unrestricted production index source discovery evidence differs")
    additions=[]
    for row in report["new_verified_pools"]:
        if row.get("venue") not in ORDER:
            raise ValueError("unsupported production discovery venue")
        additions.append({"venue":row["venue"],"address":row["address"],"mints":row["mints"],
            "source_verified_slot":row["source_slot"],"source_verified_only":True})
    admission=admit(existing,additions,maximum=None)
    if admission["unadmitted_count"]!=0:
        raise ValueError("unrestricted production discovery lost candidate pools")
    expanded={**registry,"pools":[*existing,*admission["admitted"]]}
    return expanded,{"status":"PRODUCTION_INDEX_DISCOVERY_SESSION_HINTS_ONLY",
        "discovery":report,"admission":admission,"original_registry_count":len(existing),
        "expanded_registry_count":len(expanded["pools"]),"pool_count_limit":None,
        "independent_scan_reauthentication_required":True,"registry_persisted":False,**SAFE}


def run(rpc,registry,directory,*,interval_seconds=60,max_scans=0,
        candidate_budget=200,target_unique_starts=200,
        sleeper=time.sleep,scan=scan_once,shadow=False,
        shadow_capture_seconds=60,shadow_pricing_seconds=60,shadow_max_slot_lag=16,
        shadow_upstream_market=False,shadow_direct_upstream=False,production_index_seconds=0):
    source_rpc_only(rpc)
    if (type(production_index_seconds) is not int or not 0<=production_index_seconds<=3600
            or (production_index_seconds and not production_source_transport(rpc))):
        raise ValueError("production index discovery is explicit read-only source work")
    if production_source_transport(rpc) and not (shadow and shadow_upstream_market and shadow_direct_upstream):
        raise ValueError("production RPC requires direct read-only economic shadow mode")
    if (type(interval_seconds) not in (int,float) or
            not 1<=interval_seconds<=3600 or
            type(max_scans)is not int or max_scans<0):
        raise ValueError("invalid scanner schedule")
    if (type(shadow) is not bool or type(shadow_upstream_market) is not bool
            or type(shadow_direct_upstream) is not bool or (shadow_upstream_market and not shadow)
            or (shadow_direct_upstream and not shadow_upstream_market)):
        raise ValueError("explicit shadow mode required")
    if shadow:
        validate_shadow_limits(shadow_capture_seconds,shadow_pricing_seconds,shadow_max_slot_lag)
    if production_index_seconds:
        from arb.m5_economic_campaign import _write
        registry,discovery=expand_production_registry(rpc,registry,seconds=production_index_seconds)
        root=Path(directory);root.mkdir(parents=True,exist_ok=True)
        target=root/"production-index-discovery.json"
        if target.exists():
            raise ValueError("production discovery evidence directory already used")
        _write(target,discovery)
    n=0
    rotation_offset=0
    while max_scans==0 or n<max_scans:
        n+=1
        try:
            options={}
            if shadow:
                import uuid
                options={"shadow_directory":Path(directory)/("shadow-"+uuid.uuid4().hex),
                    "shadow_capture_seconds":shadow_capture_seconds,"shadow_pricing_seconds":shadow_pricing_seconds,
                    "shadow_max_slot_lag":shadow_max_slot_lag,
                    "shadow_rotation_offset":rotation_offset}
                if shadow_upstream_market:
                    options["shadow_upstream_market"]=True
                if shadow_direct_upstream:
                    options["shadow_direct_upstream"]=True
            report=scan(rpc,registry,candidate_budget=candidate_budget,
                        target_unique_starts=target_unique_starts,**options)
            if shadow:
                attempts=report.get("capture_attempts")
                if (type(attempts) is not int or not 0<=attempts<=candidate_budget
                        or report.get("capture_rotation",{}).get("requested_offset")!=rotation_offset):
                    raise ValueError("shadow rotation progress differs")
                rotation_offset+=attempts
                report={**report,"evidence_directory":str(options["shadow_directory"])}
        except (ValueError,RuntimeError,KeyError,TypeError,OSError) as exc:
            # An authentication/RPC failure is explicit and cannot inherit
            # yesterday's coverage as a fresh valid scan.
            report={"status":"SOURCE_SCAN_FAILED",
                    "observed_at":datetime.now(timezone.utc).isoformat(),
                    "error_class":type(exc).__name__,
                    "diagnostic":str(exc)[:320],
                    "target_met_on_verified_execution":False,
                    "profitable_routes":None,
                    "profitability_status":"NOT_EVALUATED",**SAFE}
        write_snapshot(directory,report)
        print(json.dumps(report,sort_keys=True),flush=True)
        if max_scans==0 or n<max_scans:
            sleeper(interval_seconds)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--rpc",default="http://127.0.0.1:8899")
    parser.add_argument("--source-transport",choices=("surfpool","production-rpc"),default="surfpool",
        help="production-rpc uses SOLANA_SOURCE_RPC_URL for read-only discovery/capture; never submits transactions")
    parser.add_argument("--registry",default="arb/pool_registry.json")
    parser.add_argument("--production-index-seconds",type=int,default=0,
        help="optional public-index discovery and source verification budget before production scans")
    parser.add_argument("--output",default="scan-results")
    parser.add_argument("--interval-seconds",type=float,default=60)
    parser.add_argument("--max-scans",type=int,default=0,
                        help="0 means continuous until the process is stopped")
    parser.add_argument("--candidate-budget",type=int,default=200)
    parser.add_argument("--target-unique-starts",type=int,default=200)
    parser.add_argument("--shadow-economics",action="store_true",
        help="capture and price fresh research routes; never sign or broadcast")
    parser.add_argument("--shadow-capture-seconds",type=int,default=60)
    parser.add_argument("--shadow-pricing-seconds",type=int,default=60)
    parser.add_argument("--shadow-max-slot-lag",type=int,default=16)
    parser.add_argument("--shadow-direct-upstream",action="store_true",
        help="capture pricing state directly from configured provider; requires upstream market mode")
    parser.add_argument("--shadow-upstream-market",action="store_true",
        help="explicit read-only upstream account and recent fee observations; never sign or submit")
    args=parser.parse_args()
    with open(args.registry,encoding="utf-8") as source:
        registry=json.load(source)
    production=args.source_transport=="production-rpc"
    if production and not args.shadow_economics:
        parser.error("production-rpc requires --shadow-economics")
    rpc=ProductionSourceRPC() if production else args.rpc
    run(rpc,registry,args.output,interval_seconds=args.interval_seconds,
        max_scans=args.max_scans,candidate_budget=args.candidate_budget,
        target_unique_starts=args.target_unique_starts,shadow=args.shadow_economics,
        shadow_capture_seconds=args.shadow_capture_seconds,shadow_pricing_seconds=args.shadow_pricing_seconds,
        shadow_max_slot_lag=args.shadow_max_slot_lag,shadow_upstream_market=production or args.shadow_upstream_market,
        shadow_direct_upstream=production or args.shadow_direct_upstream,
        production_index_seconds=args.production_index_seconds)


if __name__=="__main__":
    main()
