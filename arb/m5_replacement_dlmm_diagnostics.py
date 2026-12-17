"""Compare composed native research policies on the current audited primary prefix.

Reopen all captured routes, not just failed routes. Only exact-input models
can enter economics; new native outcomes remain separate signed controls.
No source RPC or modification to original campaign coverage.
"""
import hashlib,json,re
from contextlib import contextmanager
from pathlib import Path
from collections import Counter
from arb.m5_economic_campaign import (
    SAFE,_fixture,_write,source_size_grid,economic_size_plan,validate_source_inventory,
    verify_capture_journal,rank_positive,bound_native_control_cost_matches,
    run_bound_native_control,reconcile_archived_dlmm_receipt,UNPRICED_RECOVERY_POLICY)
from arb.m5_full_sdk_replay import metrics,compare_complete_amounts
from arb.m5_retained_unpriced_recovery import load,complete
from arb.m5_replacement_preflight import require_preflight,initial_partition,historical_partition,add_disjoint
from arb.m5_replacement_refresh import CURRENT_SHA
from arb.m5_source_indicative_route_chain import campaign_contextual_economic_model
from arb.meteora_dlmm_bin_quote import sdk_zero_output_step_scope,sdk_order_fee_scope
from arb.whirlpool_ticks import sparse_zero_range_scope
from arb.orca_native_step_math import native_step_scope
from arb.meteora_dlmm_consumed_input_targets import consumed_input_scope
from arb.m5_unpriced_route_recovery import measured_target_recovery_scope
from arb.meteora_damm_v2_sdk_boundaries import boundary_scope
from arb.m5_offline_candidate_fork import fresh_candidate_fork,POLICY as FORK_POLICY
from arb.m5_dlmm_depth_comparison import blocked_samples
from arb.m5_dlmm_blocker_details import route_dlmm_blockers,summarize as summarize_dlmm_blockers

POLICY="REPLACEMENT_DLMM_BLOCKER_ATTRIBUTION_V1"
CONTROL="CURRENT_PRIMARY_SIZING_ONLY_SIGNED_CONTROL_V1"


@contextmanager
def scopes(candidate):
    if type(candidate) is not bool:
        raise ValueError("explicit native policy required")
    with sdk_zero_output_step_scope(),sparse_zero_range_scope(),sdk_order_fee_scope(False),native_step_scope(False),consumed_input_scope(False),measured_target_recovery_scope(False),boundary_scope(False):
        yield


def bind(root):
    p=Path(root)
    source,sh=load(p/"source/economic-source-inventory.json")
    report,rh=load(p/"results/economic-offline-report.json")
    if (sh,rh)!=("5515287408729ba037726563fc3637c89cf91734ebcc250392be43d94a77e768","bb7f14e38c5067224bb22868d2f003d36b494d26472fbcd37f5cb91b7766ed08"):
        raise ValueError("replacement source or report digest differs")
    audits=[load(f) for f in (p/"independent").rglob("*.json")]
    terminals=[v for v,h in audits if v.get("policy")=="COMBINED_RETAINED_ALTERNATIVE_TERMINAL_V1"]
    if len(terminals)!=1:
        raise ValueError("replacement terminal missing")
    t=terminals[0]
    if (t["source_sha256"],t["report_sha256"],t["audit_sha256"])!=(sh,rh,"9785295bc7c91bb4ae8c05fc515c8caf322fe4c1beec5a772a27d7a3613017a5") or (t["attempted_candidates"],t["source_captured"],t["complete_model"],t["costed_model"],t["positive_model"])!=(656,617,510,472,0):
        raise ValueError("replacement terminal identity differs")
    captured=validate_source_inventory(source)
    journal=verify_capture_journal(p/"source",source)
    if len(captured)!=617 or len(report["pricing_rows"])!=617 or report["capture_journal_audit"]!=journal:
        raise ValueError("replacement journal differs")
    return captured,report,set()

def select_controls(rows,old_rank,new_rank):
    old={r["id"]:r for r in old_rank};new={r["id"]:r for r in new_rank}
    selected=[]
    for row in rows:
        rid=row["id"]
        if not row["baseline"]["complete"] and row["candidate"]["complete"] or (rid in new and new[rid]!=old.get(rid)):
            samples=row["new_complete_samples"]
            if rid in new:
                target=new[rid]
                matches=[s for s in samples if s["amount"]==target["amount"] and s["estimated_net"]==target["modeled_net"]]
                if len(matches)!=1:
                    raise ValueError("new positive rank must bind exact sample")
                sample=matches[0]
            else:
                if not samples:
                    raise ValueError("recovery has no complete sample")
                sample=min(samples,key=lambda s:(s["estimated_net"] is None,abs(s["amount"]-100000),s["amount"]))
            selected.append({"id":rid,"sample":sample})
    return selected


def replay(root):
    p=Path(root);captured,report,prior=bind(p)
    options={"optimize_positive":True,"native_pricing_policy":report["native_pricing_policy"]}
    rows=[];baseline_rows=[];candidate_rows=[]
    for original,old in zip(captured,report["pricing_rows"]):
        if any(old.get(k)!=v for k,v in original.items()):
            raise ValueError("current replay original identity differs")
        f=_fixture(p/"source",original);grid=source_size_grid(f)
        if grid!=old["size_grid"]:
            raise ValueError("current replay original size grid differs")
        with scopes(False):
            baseline,meta=economic_size_plan(f,grid,capacity_refinement=report["capacity_refinement_policy"],**options)
        if (baseline,meta)!=(old["size_plan"],old.get("size_refinement")):
            raise ValueError("current primary baseline differs: "+original["id"])
        with scopes(True):
            candidate,cmeta=economic_size_plan(f,grid,capacity_refinement=UNPRICED_RECOVERY_POLICY,**options)
            uncached,umeta=economic_size_plan(f,grid,capacity_refinement=UNPRICED_RECOVERY_POLICY,
                memoize_native_quotes=False,**options)
            if (candidate,cmeta)!=(uncached,umeta):
                raise ValueError("composed native cache parity differs")
            lost,changed,omitted=compare_complete_amounts(f,baseline,candidate,native_policy=options["native_pricing_policy"])
        for dest,plan,m in ((baseline_rows,baseline,meta),(candidate_rows,candidate,cmeta)):
            dest.append({**original,"size_grid":grid,"size_plan":plan,
                **({"size_refinement":m} if m is not None else {}),"net_profit_verified":False,**SAFE})
        old_amounts={s["amount"]:s for s in complete(baseline)}
        rows.append({**{k:original[k] for k in ("id","hops","source_slot","manifest_sha256","fixture_sha256")},
            "baseline":metrics(baseline),"candidate":metrics(candidate),
            "lost_complete_amounts":lost,"changed_complete_amounts":changed,"omitted_repriced":omitted,
            "dlmm_blocker_details":route_dlmm_blockers(f,baseline),
            "baseline_blockers":blocked_samples(baseline),"candidate_blockers":blocked_samples(candidate),
            "new_complete_samples":[s for s in complete(candidate) if old_amounts.get(s["amount"])!=s],
            **SAFE})
    if len(rows)!=617 or len({r["id"] for r in rows})!=617:
        raise ValueError("current replay incomplete")
    old_rank=rank_positive(baseline_rows);new_rank=rank_positive(candidate_rows)
    if old_rank!=report["ranked_positive"]:
        raise ValueError("archived positive rank differs")
    recovered=[r["id"] for r in rows if not r["baseline"]["complete"] and r["candidate"]["complete"]]
    lost=[r["id"] for r in rows if r["baseline"]["complete"] and not r["candidate"]["complete"]]
    lost_cost=[r["id"] for r in rows if r["baseline"]["costed"] and not r["candidate"]["costed"]]
    changed=[r["id"] for r in rows if r["lost_complete_amounts"] or r["changed_complete_amounts"]]
    new_by_id={r["id"]:r for r in new_rank}
    preserved=all(new_by_id.get(r["id"])==r for r in old_rank)
    gate=not(lost or lost_cost or changed) and preserved
    controls=select_controls(rows,old_rank,new_rank) if gate else []
    return {"policy":POLICY,"attempted":len(rows),"unattempted":0,
        "baseline_complete":sum(r["baseline"]["complete"] for r in rows),
        "candidate_complete":sum(r["candidate"]["complete"] for r in rows),
        "baseline_costed":sum(r["baseline"]["costed"] for r in rows),
        "candidate_costed":sum(r["candidate"]["costed"] for r in rows),
        "recovered_routes":recovered,"lost_routes":lost,"lost_costed_routes":lost_cost,
        "changed_complete_sample_routes":changed,"baseline_positive":old_rank,"candidate_positive":new_rank,
        "prior_positive_models_preserved":preserved,"native_nonregression":gate,
        "dlmm_blocker_summary":summarize_dlmm_blockers(rows),
        "selected_controls":controls,"signed_recovery_verified":False,"prior_distinct_packets":len(prior),
        "by_hops":{str(h):{"attempted":sum(r["hops"]==h for r in rows),
            "baseline_complete":sum(r["hops"]==h and r["baseline"]["complete"] for r in rows),
            "candidate_complete":sum(r["hops"]==h and r["candidate"]["complete"] for r in rows)} for h in range(2,7)},
        "rows":rows,"fresh_source_capture":False,"original_queue_coverage_modified":False,
        "net_profit_verified":False,**SAFE}



if __name__=="__main__":
    import sys
    p=Path(sys.argv[1])
    result=replay(p)
    _write(p/"replacement-sizing.json",result)
    print(json.dumps({k:v for k,v in result.items() if k!="rows"}))
    if not result["native_nonregression"] or result["selected_controls"]:
        raise RuntimeError("regression or new signed controls required")
