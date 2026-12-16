"""Apply only the two signed-validated native policies to the latest retained primary."""
from pathlib import Path
from arb.m5_full_sdk_replay import bind_window,compare_complete_amounts,metrics,LATEST_PRIMARY_COUNTS
from arb.m5_economic_campaign import SAFE,_fixture,source_size_grid,economic_size_plan,rank_positive,downstream_boundary_policy
from arb.m5_retained_unpriced_recovery import complete
from arb.m5_retained_refresh import FRESH_PRIMARY_TERMINAL_SHA,require_completed_primary
from arb.meteora_dlmm_bin_quote import sdk_zero_output_step_scope,SDK_ZERO_OUTPUT_STEP_POLICY
from arb.whirlpool_ticks import sparse_zero_range_scope,SPARSE_ZERO_RANGE_POLICY

POLICY="LATEST_PRIMARY_PROMOTED_NATIVE_REPLAY_V1"

def global_id(offset,local_id):
    return "EC-%05d"%(offset+int(local_id[3:]))

def replay(source_dir,evidence_dir,terminal_path,*,window):
    captured,report,offset,digests=bind_window(source_dir,evidence_dir,terminal_path,window,latest_primary=True)
    if (report.get("dlmm_bin_policy") is not None or report.get("orca_sparse_policy") is not None
            or report["capacity_refinement_policy"]!=downstream_boundary_policy()):
        raise ValueError("latest primary original policy differs")
    originals={r["id"]:r for r in captured}
    rows=[];new_rows=[]
    options={"optimize_positive":True,"native_pricing_policy":report["native_pricing_policy"],
        "capacity_refinement":report["capacity_refinement_policy"]}
    for old in report["pricing_rows"]:
        original=originals[old["id"]]
        if any(old.get(k)!=v for k,v in original.items()):
            raise ValueError("latest primary pricing identity differs")
        fixture=_fixture(Path(source_dir),original)
        grid=source_size_grid(fixture)
        if grid!=old["size_grid"]:
            raise ValueError("latest primary source grid differs")
        with sdk_zero_output_step_scope(False),sparse_zero_range_scope(False):
            baseline,baseline_meta=economic_size_plan(fixture,grid,**options)
        if (baseline,baseline_meta)!=(old["size_plan"],old.get("size_refinement")):
            raise ValueError("latest primary baseline reproduction differs: "+original["id"])
        with sdk_zero_output_step_scope(),sparse_zero_range_scope():
            fixed,meta=economic_size_plan(fixture,grid,**options)
            uncached,uncached_meta=economic_size_plan(fixture,grid,memoize_native_quotes=False,**options)
            lost,changed,omitted=compare_complete_amounts(fixture,baseline,fixed,native_policy=options["native_pricing_policy"])
        if (fixed,meta)!=(uncached,uncached_meta):
            raise ValueError("latest primary cache parity differs")
        gid=global_id(offset,original["id"])
        old_amounts={s["amount"] for s in complete(baseline)}
        rows.append({"id":gid,"local_id":original["id"],"hops":original["hops"],
            "source_slot":original["source_slot"],"fixture_sha256":original["fixture_sha256"],
            "manifest_sha256":original["manifest_sha256"],"old":metrics(baseline),"promoted":metrics(fixed),
            "lost_complete_amounts":lost,"changed_complete_amounts":changed,
            "omitted_complete_amounts_repriced":omitted,
            "new_complete_samples":[s for s in complete(fixed) if s["amount"] not in old_amounts],**SAFE})
        new_rows.append({**original,"size_grid":grid,"size_plan":fixed,
            **({"size_refinement":meta} if meta is not None else {}),"net_profit_verified":False,**SAFE})
    ranks=lambda priced:[{**r,"id":global_id(offset,r["id"])} for r in rank_positive(priced)]
    return {"policy":POLICY,"window":window,"terminal_sha256":FRESH_PRIMARY_TERMINAL_SHA,
        "source_inventory_sha256":digests[0],"offline_report_sha256":digests[1],"independent_audit_sha256":digests[2],
        "dlmm_bin_policy":SDK_ZERO_OUTPUT_STEP_POLICY,"orca_sparse_policy":SPARSE_ZERO_RANGE_POLICY,
        "rows":rows,"baseline_positive":ranks(report["pricing_rows"]),"promoted_positive":ranks(new_rows),
        "net_profit_verified":False,**SAFE}

def cumulative(windows,terminal_path):
    terminal=require_completed_primary(terminal_path)
    if [w["window"] for w in windows]!=list(range(5)):
        raise ValueError("latest primary replay window order differs")
    rows=[];old_positive=[];new_positive=[]
    for i,w in enumerate(windows):
        if (w["policy"]!=POLICY or w["terminal_sha256"]!=FRESH_PRIMARY_TERMINAL_SHA
                or w["dlmm_bin_policy"]!=SDK_ZERO_OUTPUT_STEP_POLICY or w["orca_sparse_policy"]!=SPARSE_ZERO_RANGE_POLICY
                or any(w.get(k) is not False for k in (*SAFE,"net_profit_verified"))
                or len(w["rows"])!=LATEST_PRIMARY_COUNTS[i][0]):
            raise ValueError("latest primary replay identity differs")
        counts=(len(w["rows"]),sum(r["old"]["complete"] for r in w["rows"]),sum(r["old"]["costed"] for r in w["rows"]))
        if counts!=LATEST_PRIMARY_COUNTS[i]:
            raise ValueError("latest primary original window coverage differs")
        offset=terminal["windows"][i-1]["planned_start"] if i else 0
        limit=terminal["windows"][i-1]["actual_stop"] if i else terminal["windows"][0]["planned_start"]
        for r in w["rows"]:
            if (r["id"]!=global_id(offset,r["local_id"]) or not offset<=int(r["id"][3:])<limit
                    or any(r.get(k) is not False for k in SAFE)):
                raise ValueError("latest primary global route identity differs")
        rows.extend(w["rows"]);old_positive.extend(w["baseline_positive"]);new_positive.extend(w["promoted_positive"])
    if len(rows)!=2965 or len({r["id"] for r in rows})!=2965 or len(old_positive)!=7:
        raise ValueError("latest primary original population differs")
    expected={r["id"] for group in terminal["positive_candidates_by_start_mint"] for r in group["ranked"]}
    if {r["id"] for r in old_positive}!=expected:
        raise ValueError("latest primary original positive identity differs")
    recovered=[r["id"] for r in rows if r["promoted"]["complete"] and not r["old"]["complete"]]
    lost=[r["id"] for r in rows if r["old"]["complete"] and not r["promoted"]["complete"]]
    changed=[r["id"] for r in rows if r["lost_complete_amounts"] or r["changed_complete_amounts"]]
    lost_costed=[r["id"] for r in rows if r["old"]["costed"] and not r["promoted"]["costed"]]
    return {"policy":POLICY,"terminal_sha256":FRESH_PRIMARY_TERMINAL_SHA,"attempted":len(rows),"unattempted":0,
        "original_complete":2220,"original_costed":2118,"promoted_complete":sum(r["promoted"]["complete"] for r in rows),
        "promoted_costed":sum(r["promoted"]["costed"] for r in rows),
        "remaining_unpriced":sum(not r["promoted"]["complete"] for r in rows),
        "recovered_routes":recovered,"lost_routes":lost,"lost_costed_routes":lost_costed,"changed_complete_sample_routes":changed,
        "baseline_positive":old_positive,"promoted_positive":new_positive,
        "positive_rank_unchanged":old_positive==new_positive,
        "native_nonregression":not (lost or changed or lost_costed) and old_positive==new_positive,
        "new_recovered_routes_signed_verified":False,"original_queue_coverage_modified":False,"net_profit_verified":False,**SAFE}
