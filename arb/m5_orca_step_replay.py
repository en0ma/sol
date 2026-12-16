"""Compare Whirlpool step policy against the promoted DLMM/V6 baseline."""
from pathlib import Path
from arb.m5_economic_campaign import SAFE,_fixture,source_size_grid,economic_size_plan,downstream_boundary_policy,rank_positive
from arb.m5_full_sdk_replay import bind_window,compare_complete_amounts,metrics,COUNTS
from arb.m5_retained_unpriced_recovery import complete
from arb.meteora_dlmm_bin_quote import sdk_zero_output_step_scope,sdk_zero_net_order_fee_scope,SDK_ZERO_NET_ORDER_FEE_POLICY
from arb.orca_multitick_quote import orca_zero_step_scope,ORCA_ZERO_STEP_POLICY
from arb.meteora_damm_v2_native_quote import damm_partial_target_scope,DAMM_PARTIAL_TARGET_POLICY

from arb.whirlpool_ticks import sparse_zero_range_scope,SPARSE_ZERO_RANGE_POLICY

EXPERIMENT_POLICIES={"orca":ORCA_ZERO_STEP_POLICY,"dlmm_order":SDK_ZERO_NET_ORDER_FEE_POLICY,"damm_partial":DAMM_PARTIAL_TARGET_POLICY,"orca_sparse":SPARSE_ZERO_RANGE_POLICY}


def rankable_replay_row(original,grid,plan,metadata):
    row={**original,"size_grid":grid,"size_plan":plan,"net_profit_verified":False,**SAFE}
    if metadata is not None:
        row["size_refinement"]=metadata
    # Fail on the first inconsistent route, not after the entire window.
    rank_positive([row])
    return row


def replay(source_dir,evidence_dir,terminal_path,*,window,experiment="orca"):
    if experiment not in EXPERIMENT_POLICIES:
        raise ValueError("unknown retained step experiment")
    policy=EXPERIMENT_POLICIES[experiment]
    captured,report,offset,digests=bind_window(source_dir,evidence_dir,terminal_path,window)
    originals={r["id"]:r for r in captured}
    rows=[];baseline_rows=[];experiment_rows=[]
    options=dict(optimize_positive=True,native_pricing_policy=report.get("native_pricing_policy"),
        capacity_refinement=downstream_boundary_policy())
    for old in report["pricing_rows"]:
        original=originals[old["id"]]
        fixture=_fixture(Path(source_dir),original)
        grid=source_size_grid(fixture)
        if grid!=old["size_grid"]:
            raise ValueError("Whirlpool retained grid identity differs")
        with sdk_zero_output_step_scope():
            with orca_zero_step_scope(False),sdk_zero_net_order_fee_scope(False),damm_partial_target_scope(False),sparse_zero_range_scope(False):
                baseline,meta=economic_size_plan(fixture,grid,**options)
            with orca_zero_step_scope(experiment=="orca"),sdk_zero_net_order_fee_scope(experiment=="dlmm_order"),damm_partial_target_scope(experiment=="damm_partial"),sparse_zero_range_scope(experiment=="orca_sparse"):
                candidate,new_meta=economic_size_plan(fixture,grid,**options)
                uncached,uncached_meta=economic_size_plan(fixture,grid,memoize_native_quotes=False,**options)
                lost,changed,omitted=compare_complete_amounts(fixture,baseline,candidate,
                    native_policy=options["native_pricing_policy"])
        if (candidate,new_meta)!=(uncached,uncached_meta):
            raise ValueError("Whirlpool step cache parity differs")
        old_metrics=metrics(baseline);new_metrics=metrics(candidate)
        gid="EC-%05d"%(offset+int(original["id"][3:]))
        row={"id":gid,"local_id":original["id"],"hops":original["hops"],
            "source_slot":original["source_slot"],"fixture_sha256":original["fixture_sha256"],
            "manifest_sha256":original["manifest_sha256"],"baseline":old_metrics,"experiment":new_metrics,
            "lost_complete_amounts":lost,"changed_complete_amounts":changed,
            "omitted_complete_amounts_repriced":omitted,
            "new_complete_samples":[s for s in complete(candidate) if s["amount"] not in
                {x["amount"] for x in complete(baseline)}],**SAFE}
        rows.append(row)
        baseline_rows.append(rankable_replay_row(original,grid,baseline,meta))
        experiment_rows.append(rankable_replay_row(original,grid,candidate,new_meta))
    def ranks(priced):
        return [{**r,"id":"EC-%05d"%(offset+int(r["id"][3:]))} for r in rank_positive(priced)]
    return {"status":"WHIRLPOOL_RETAINED_STEP_COMPARISON","window":window,
        "experiment":experiment,"step_policy":policy,"source_inventory_sha256":digests[0],
        "offline_report_sha256":digests[1],"independent_audit_sha256":digests[2],
        "rows":rows,"baseline_positive":ranks(baseline_rows),"experiment_positive":ranks(experiment_rows),
        "net_profit_verified":False,**SAFE}


def cumulative(windows,*,experiment="orca"):
    if experiment not in EXPERIMENT_POLICIES:
        raise ValueError("unknown retained step experiment")
    policy=EXPERIMENT_POLICIES[experiment]
    if [w["window"] for w in windows]!=list(range(5)):
        raise ValueError("Whirlpool retained window sequence differs")
    rows=[r for w in windows for r in w["rows"]]
    if len(rows)!=3133 or len({r["id"] for r in rows})!=3133 or any(
            len(w["rows"])!=COUNTS[i][0] or w["step_policy"]!=policy or w["experiment"]!=experiment
            or any(w.get(k) is not False for k in (*SAFE,"net_profit_verified"))
            for i,w in enumerate(windows)):
        raise ValueError("Whirlpool retained population differs")
    recovered=[r["id"] for r in rows if r["experiment"]["complete"] and not r["baseline"]["complete"]]
    lost=[r["id"] for r in rows if r["baseline"]["complete"] and not r["experiment"]["complete"]]
    lost_costed=[r["id"] for r in rows if r["baseline"]["costed"] and not r["experiment"]["costed"]]
    changed=[r["id"] for r in rows if r["lost_complete_amounts"] or r["changed_complete_amounts"]]
    baseline_positive=[r for w in windows for r in w["baseline_positive"]]
    experiment_positive=[r for w in windows for r in w["experiment_positive"]]
    baseline_count=sum(r["baseline"]["complete"] for r in rows)
    baseline_costed=sum(r["baseline"]["costed"] for r in rows)
    if (baseline_count,baseline_costed,len(baseline_positive))!=(2295,2157,4):
        raise ValueError("promoted DLMM baseline did not reproduce")
    return {"status":"WHIRLPOOL_RETAINED_STEP_COMPARISON_CUMULATIVE",
        "experiment":experiment,"step_policy":policy,"attempted":len(rows),"unattempted":0,
        "baseline_complete":baseline_count,"baseline_costed":baseline_costed,
        "experiment_complete":sum(r["experiment"]["complete"] for r in rows),
        "experiment_costed":sum(r["experiment"]["costed"] for r in rows),
        "remaining_unpriced":sum(not r["experiment"]["complete"] for r in rows),
        "recovered_routes":recovered,"lost_routes":lost,"lost_costed_routes":lost_costed,
        "changed_complete_sample_routes":changed,"baseline_positive":baseline_positive,
        "experiment_positive":experiment_positive,"new_positive_routes":sorted(
            {r["id"] for r in experiment_positive}-{r["id"] for r in baseline_positive}),
        "positive_rank_unchanged":baseline_positive==experiment_positive,
        "lost_positive_routes":sorted({r["id"] for r in baseline_positive}-{r["id"] for r in experiment_positive}),
        "native_nonregression":not (lost or lost_costed or changed) and baseline_positive==experiment_positive,
        "signed_recovery_verified":False,"original_queue_coverage_modified":False,
        "net_profit_verified":False,**SAFE}
