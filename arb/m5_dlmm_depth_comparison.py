"""Same-source eight versus twelve array pricing, independently bound to the retry audit."""
from collections import Counter
from pathlib import Path
from arb.m5_economic_campaign import (
    SAFE, _fixture, source_size_grid, economic_size_plan, pricing_coverage,
    validate_source_inventory, verify_capture_journal, rank_positive,
    downstream_boundary_policy,
)
from arb.m5_full_sdk_replay import compare_complete_amounts, metrics
from arb.m5_retained_refresh import audit_retry
from arb.m5_retained_unpriced_recovery import load, complete
from arb.m5_unpriced_route_recovery import measured_target_recovery_scope,TARGET_POLICY
from arb.m5_economic_campaign import UNPRICED_RECOVERY_POLICY
from arb.meteora_dlmm_bitmap_path import research_array_cap_scope, EXTENDED_BITMAP_POLICY
from arb.meteora_dlmm_bin_quote import sdk_zero_output_step_scope,sdk_order_fee_scope,SDK_ORDER_FEE_POLICY
from arb.whirlpool_ticks import sparse_zero_range_scope
from arb.orca_native_step_math import native_step_scope,POLICY as ORCA_STEP_POLICY
from arb.m5_dlmm_blocker_details import route_dlmm_blockers,summarize as summarize_dlmm_blockers
from arb.meteora_dlmm_consumed_input_targets import consumed_input_scope,POLICY as CONSUMED_POLICY,summarize as summarize_consumed
from arb.meteora_damm_v2_sdk_boundaries import boundary_scope,POLICY as DAMM_BOUNDARY_POLICY,summarize as summarize_damm

POLICY="RETAINED_FRESH_SAME_CONTEXT_DLMM_DEPTH_COMPARISON_V1"
SOURCE_SHA="3cef97a64aa3f7f4a02e2556a8d0d2719c6740e0eeba3a8ce7bab6723f97a0c2"
REPORT_SHA="eb575566c1e99aa887eb18b660d351e245f4cee2ceb5b7e1e57fd13627f2968e"
AUDIT_SHA="154d80e55c7312a4e0e74f49163ea5b4acfb55379e7a17b4a44d8b6cc80243a9"


def extended_legs(fixture):
    result=[]
    for i,p in enumerate(fixture["leg_evidence_by_index"]):
        if p["venue"]!="meteora_dlmm":
            continue
        source=(p.get("auxiliary") or {}).get("directional_bin_source") or {}
        if source.get("extended_bitmap_policy")!=EXTENDED_BITMAP_POLICY:
            continue
        if source.get("max_arrays_checked")!=12:
            raise ValueError("extended array proof budget differs")
        observations=source["observations"]
        if len(observations)>12:
            raise ValueError("extended array observation count differs")
        result.append({"leg_index":i,"pool":p["pool"],"input_is_x":source["input_is_x"],
                       "captured_array_observations":len(observations),
                       "stop_reason":source.get("stop_reason")})
    return result


def sample_economics(plan):
    return {s["amount"]:(s["output"],s["gross"],s["estimated_message_fee"],s["estimated_net"])
            for s in complete(plan)}


def blocked_samples(plan):
    counts=Counter()
    for s in (plan or {}).get("samples",[]):
        if s["status"]=="PRIMARY_SOURCE_ECONOMICS_UNAVAILABLE":
            prefix=s.get("blocked_native_prefix") or {}
            counts[str(prefix.get("blocked_venue") or s.get("reason") or "UNCLASSIFIED")]+=1
    return dict(sorted(counts.items()))


def compare(root,*,experiment="depth"):
    if experiment not in ("depth","order_fee","measured_targets","orca_steps","consumed_input","damm_boundaries","sizing_only"):
        raise ValueError("unsupported retained research experiment")
    order_fee=experiment=="order_fee"
    measured_targets=experiment=="measured_targets"
    orca_steps=experiment=="orca_steps"
    consumed_input=experiment=="consumed_input"
    damm_boundaries=experiment=="damm_boundaries"
    sizing_only=experiment=="sizing_only"
    candidate_experiment=sizing_only or order_fee or measured_targets or orca_steps or consumed_input or damm_boundaries
    p=Path(root)
    source,source_hash=load(p/"source/economic-source-inventory.json")
    report,report_hash=load(p/"results/economic-offline-report.json")
    independent,audit_hash=load(p/"independent/economic-independent-audit.json")
    plan,_=load(p/"queue/retry-plan.json")
    terminal,_=load(p/"independent/retry-terminal.json")
    if (source_hash,report_hash,audit_hash)!=(SOURCE_SHA,REPORT_SHA,AUDIT_SHA):
        raise ValueError("fresh retry digest differs")
    rebuilt=audit_retry(plan,p/"source/economic-source-inventory.json",
                        p/"results/economic-offline-report.json",p/"independent/economic-independent-audit.json",
                        p/"terminal/economic-queue-terminal-coverage.json",
                        fresh_primary_terminal_path=p/"latest-primary-terminal/economic-queue-terminal-coverage.json")
    if terminal!=rebuilt or (terminal["attempted"],terminal["captured"],terminal["complete_at_new_context"],
            terminal["costed_at_new_context"],terminal["positive_model"])!=(836,799,43,39,0):
        raise ValueError("fresh retry terminal evidence differs")
    captured=validate_source_inventory(source)
    journal=verify_capture_journal(p/"source",source)
    if report.get("capture_journal_audit")!=journal or independent.get("capture_journal_audit")!=journal:
        raise ValueError("fresh retry journal differs")
    coverage=pricing_coverage(captured,report["pricing_rows"])
    if any(report.get(k)!=v for k,v in coverage.items()) or coverage["unattempted_pricing_candidates"]:
        raise ValueError("fresh retry pricing coverage differs")
    if report["capacity_refinement_policy"]!=downstream_boundary_policy():
        raise ValueError("fresh retry refinement policy differs")
    options={"optimize_positive":True,"native_pricing_policy":report["native_pricing_policy"],
             "capacity_refinement":report["capacity_refinement_policy"]}
    rows=[];eight_rows=[];twelve_rows=[]
    for original,old in zip(captured,report["pricing_rows"]):
        if any(old.get(k)!=v for k,v in original.items()):
            raise ValueError("fresh retry captured pricing identity differs")
        fixture=_fixture(p/"source",original)
        legs=extended_legs(fixture)
        grid=source_size_grid(fixture)
        if grid!=old["size_grid"] or old["size_plan"] is None:
            raise ValueError("fresh retry original pricing plan missing or differs: "+original["id"])
        with sdk_zero_output_step_scope(),sparse_zero_range_scope():
            with research_array_cap_scope():
                full,full_meta=economic_size_plan(fixture,grid,**options)
                if (full,full_meta)!=(old["size_plan"],old.get("size_refinement")):
                    raise ValueError("fresh retry baseline does not reproduce: "+original["id"])
            details=route_dlmm_blockers(fixture,full) if orca_steps else []
            with research_array_cap_scope(None if candidate_experiment else 8),sdk_order_fee_scope(order_fee),measured_target_recovery_scope(measured_targets),native_step_scope(orca_steps),consumed_input_scope(consumed_input),boundary_scope(damm_boundaries):
                candidate_options={**options,"capacity_refinement":UNPRICED_RECOVERY_POLICY} if measured_targets or sizing_only else options
                short,short_meta=economic_size_plan(fixture,grid,**candidate_options)
                uncached,uncached_meta=economic_size_plan(fixture,grid,memoize_native_quotes=False,**candidate_options)
                if (short,short_meta)!=(uncached,uncached_meta):
                    raise ValueError("eight-array cache parity differs")
            with research_array_cap_scope(),sdk_order_fee_scope(order_fee),native_step_scope(orca_steps):
                lost,changed,omitted=compare_complete_amounts(fixture,full if candidate_experiment else short,
                                         short if candidate_experiment else full,
                                         native_policy=options["native_pricing_policy"])
        if order_fee:
            if "meteora_dlmm" not in fixture["route_venues"] and (short,short_meta)!=(full,full_meta):
                raise ValueError("order fee experiment changed route without DLMM")
        elif damm_boundaries:
            if "meteora_damm_v2" not in fixture["route_venues"] and (short,short_meta)!=(full,full_meta):
                raise ValueError("DAMM boundary experiment changed route without DAMM")
        elif consumed_input:
            if "meteora_dlmm" not in fixture["route_venues"] and (short,short_meta)!=(full,full_meta):
                raise ValueError("consumed-input experiment changed route without DLMM")
        elif orca_steps:
            if "orca" not in fixture["route_venues"] and (short,short_meta)!=(full,full_meta):
                raise ValueError("Whirlpool step experiment changed route without Orca")
        elif not measured_targets and not sizing_only and not any(l["captured_array_observations"]>8 for l in legs) and (short,short_meta)!=(full,full_meta):
            raise ValueError("array cap changed a route without extended captured depth")
        for dest,model,meta in ((eight_rows,short,short_meta),(twelve_rows,full,full_meta)):
            dest.append({**original,"size_grid":grid,"size_plan":model,
                         **({"size_refinement":meta} if meta is not None else {}),
                         "net_profit_verified":False,**SAFE})
        short_metrics=metrics(short);full_metrics=metrics(full)
        rows.append({"id":original["id"],"hops":original["hops"],"source_slot":original["source_slot"],
                     "fixture_sha256":original["fixture_sha256"],"manifest_sha256":original["manifest_sha256"],
                     "extended_legs":legs,"eight":short_metrics,"twelve":full_metrics,
                     "lost_complete_amounts":lost,"changed_complete_amounts":changed,
                     "omitted_complete_amounts_repriced":omitted,
                     "eight_blockers":blocked_samples(short),"twelve_blockers":blocked_samples(full),
                     **({"damm_boundary_legs":[l["damm_sdk_boundaries"] for v in (short_meta or {}).values()
                         if isinstance(v,dict) for l in v.get("legs",[]) if "damm_sdk_boundaries" in l]} if damm_boundaries else {}),
                     **({"consumed_input_legs":[{"leg_index":l["leg_index"],
                         "bitmap_path_stop_reason":l["capacity"].get("bitmap_path_stop_reason"),
                         "trace":l["capacity"]["consumed_input_trace"]} for l in
                         ((short_meta or {}).get("dlmm_capacity_refinement") or {}).get("legs",[])
                         if (l.get("capacity") or {}).get("consumed_input_trace") is not None]} if consumed_input else {}),
                     **({"dlmm_blocker_details":details} if orca_steps else {}),
                     **({"target_recovery":(short_meta or {}).get("unpriced_route_recovery")} if measured_targets else {}),
                     "new_complete_samples":[s for s in complete(short if candidate_experiment else full)
                         if s["amount"] not in sample_economics(full if candidate_experiment else short)],
                     **SAFE})
    if len(rows)!=799 or len({r["id"] for r in rows})!=799:
        raise ValueError("fresh retry comparison coverage differs")
    if rank_positive(twelve_rows)!=report["ranked_positive"]:
        raise ValueError("fresh retry positive ranking changed")
    if candidate_experiment:
        # The two plans above are intentionally bound to one immutable source
        # and original pricing policy. Relabel before publishing the result.
        for row in rows:
            row["baseline"]=row.pop("twelve")
            row["candidate"]=row.pop("eight")
            row["baseline_blockers"]=row.pop("twelve_blockers")
            row["candidate_blockers"]=row.pop("eight_blockers")
        recovered=[r["id"] for r in rows if r["candidate"]["complete"] and not r["baseline"]["complete"]]
        lost_routes=[r["id"] for r in rows if r["baseline"]["complete"] and not r["candidate"]["complete"]]
        lost_costed=[r["id"] for r in rows if r["baseline"]["costed"] and not r["candidate"]["costed"]]
        changed=[r["id"] for r in rows if r["lost_complete_amounts"] or r["changed_complete_amounts"]]
        positives=rank_positive(eight_rows)
        by_hops={str(h):{"attempted":sum(r["hops"]==h for r in rows),
                          "baseline_complete":sum(r["hops"]==h and r["baseline"]["complete"] for r in rows),
                          "candidate_complete":sum(r["hops"]==h and r["candidate"]["complete"] for r in rows)}
                 for h in range(2,7)}
        return {"policy":"RETAINED_SIZING_ONLY_NONREGRESSION_V1" if sizing_only else DAMM_BOUNDARY_POLICY if damm_boundaries else CONSUMED_POLICY if consumed_input else ORCA_STEP_POLICY if orca_steps else TARGET_POLICY if measured_targets else SDK_ORDER_FEE_POLICY,"source_sha256":source_hash,
                "report_sha256":report_hash,"audit_sha256":audit_hash,"attempted":len(rows),"unattempted":0,
                "baseline_complete":sum(r["baseline"]["complete"] for r in rows),
                "candidate_complete":sum(r["candidate"]["complete"] for r in rows),
                "baseline_costed":sum(r["baseline"]["costed"] for r in rows),
                "candidate_costed":sum(r["candidate"]["costed"] for r in rows),
                "recovered_routes":recovered,"lost_routes":lost_routes,"lost_costed_routes":lost_costed,
                "changed_complete_sample_routes":changed,"positive_models":positives,"by_hops":by_hops,
                **({"target_stop_reasons":dict(Counter((r["target_recovery"] or {}).get("stop_reason","ALREADY_COMPLETE") for r in rows)),
                    "route_probes":sum(len((r["target_recovery"] or {}).get("observations",[])) for r in rows),
                    "local_leg_probes":sum(len((r["target_recovery"] or {}).get("local_observations",[])) for r in rows)} if measured_targets else {}),
                **({"dlmm_blocker_summary":summarize_dlmm_blockers(rows)} if orca_steps else {}),
                **({"consumed_input_summary":summarize_consumed(rows)} if consumed_input else {}),
                **({"damm_boundary_summary":summarize_damm(rows)} if damm_boundaries else {}),
                "native_nonregression":not (lost_routes or changed or lost_costed),
                "signed_recovery_required":bool(recovered or positives),
                "signed_recovery_verified":False,"rows":rows,"fresh_source_capture":False,
                "original_queue_coverage_modified":False,"net_profit_verified":False,**SAFE}
    recovered=[r["id"] for r in rows if r["twelve"]["complete"] and not r["eight"]["complete"]]
    lost_routes=[r["id"] for r in rows if r["eight"]["complete"] and not r["twelve"]["complete"]]
    changed=[r["id"] for r in rows if r["lost_complete_amounts"] or r["changed_complete_amounts"]]
    lost_costed=[r["id"] for r in rows if r["eight"]["costed"] and not r["twelve"]["costed"]]
    by_hops={str(h):{"attempted":sum(r["hops"]==h for r in rows),
                      "eight_complete":sum(r["hops"]==h and r["eight"]["complete"] for r in rows),
                      "twelve_complete":sum(r["hops"]==h and r["twelve"]["complete"] for r in rows)}
             for h in range(2,7)}
    return {"policy":POLICY,"source_sha256":source_hash,"report_sha256":report_hash,
            "audit_sha256":audit_hash,"attempted":len(rows),"unattempted":0,
            "routes_with_extra_array_observations":sum(any(l["captured_array_observations"]>8 for l in r["extended_legs"]) for r in rows),
            "eight_complete":sum(r["eight"]["complete"] for r in rows),
            "twelve_complete":sum(r["twelve"]["complete"] for r in rows),
            "eight_costed":sum(r["eight"]["costed"] for r in rows),
            "twelve_costed":sum(r["twelve"]["costed"] for r in rows),
            "recovered_by_depth":recovered,"lost_routes":lost_routes,"lost_costed_routes":lost_costed,
            "changed_complete_sample_routes":changed,"eight_positive":rank_positive(eight_rows),
            "twelve_positive":rank_positive(twelve_rows),"by_hops":by_hops,"rows":rows,
            "native_depth_nonregression":not (lost_routes or changed or lost_costed),
            "signed_depth_parity_verified":False,"fresh_source_capture":False,
            "original_queue_coverage_modified":False,"net_profit_verified":False,**SAFE}
