"""Full retained campaign gate for promoting the SDK DLMM arithmetic policy.

Use the same source fixtures and sizing policy for the baseline; separately
evaluate the proposed V6+SDK policy. Never count new controls as original
campaign signatures or claim that a native result proves live execution.
"""
import hashlib
from collections import Counter
from pathlib import Path
from arb.m5_economic_campaign import (
    SAFE,BASE,_fixture,source_size_grid,economic_size_plan,downstream_boundary_policy,
    validate_source_inventory,pricing_coverage,rank_positive,verify_capture_journal)
from arb.m5_retained_unpriced_recovery import load,complete,TERMINAL_SHA
from arb.meteora_dlmm_bin_quote import sdk_zero_output_step_scope,SDK_ZERO_OUTPUT_STEP_POLICY
from arb.m5_source_indicative_route_chain import primary_economic_size_plan

COUNTS=((222,164,154),(872,647,598),(856,630,589),(863,613,583),(320,237,229))
INITIAL_HASHES=("fedbadf41aabfbc6831d614b3e97140a96a7465db38830ab6f86862c001ee539",
    "b39afaa6cc033c448467e31120aff30147fd55d50be418d852f72f6a7dd9cbaa")
SIGNED_RECOVERED={"EC-01705","EC-03047","EC-03219","EC-03234"}
LATEST_PRIMARY_COUNTS=((334,238,220),(830,622,590),(823,636,605),(816,608,588),(162,116,115))
LATEST_PRIMARY_INITIAL_HASHES=("8bbdb6cd876cbb592eb47f8ce02d970d6f8ea6a5c4bcf724a36f3b5dae20e66d",
    "046674aa88b8884c1136f8c73840c4d05e2834e3538431eb6e88f1ee96f81164")


def bind_window(source_dir,evidence_dir,terminal_path,window,*,latest_primary=False):
    if type(latest_primary) is not bool:
        raise ValueError("explicit retained campaign identity required")
    expected_counts=LATEST_PRIMARY_COUNTS if latest_primary else COUNTS
    if type(window) is not int or not 0<=window<len(expected_counts):
        raise ValueError("invalid full retained window")
    terminal,terminal_hash=load(terminal_path)
    if latest_primary:
        from arb.m5_retained_refresh import require_completed_primary,FRESH_PRIMARY_TERMINAL_SHA
        require_completed_primary(terminal_path)
        expected_terminal=FRESH_PRIMARY_TERMINAL_SHA
        candidate_count,capture_count=3235,2965
    else:
        expected_terminal=TERMINAL_SHA
        candidate_count,capture_count=3254,3133
    if (terminal_hash!=expected_terminal or terminal["coverage_complete"] is not True
            or terminal["candidate_count"]!=candidate_count or terminal["source_captured"]!=capture_count
            or any(terminal[k] for k in ("unattempted_candidates","unattempted_pricing_candidates",
                "unattempted_positive_candidates"))):
        raise ValueError("full retained terminal identity differs")
    source,source_hash=load(Path(source_dir)/"economic-source-inventory.json")
    report,report_hash=load(Path(evidence_dir)/"economic-offline-report.json")
    audit,audit_hash=load(Path(evidence_dir)/"economic-independent-audit.json")
    if window:
        checkpoint=terminal["windows"][window-1]
        expected=(checkpoint["source_inventory_sha256"],checkpoint["offline_report_sha256"],
                  checkpoint["independent_audit_sha256"])
        offset=checkpoint["planned_start"]
    else:
        initial_hashes=LATEST_PRIMARY_INITIAL_HASHES if latest_primary else INITIAL_HASHES
        expected=(terminal["parent_source_inventory_sha256"],*initial_hashes)
        offset=0
    if (source_hash,report_hash,audit_hash)!=expected:
        raise ValueError("full retained window evidence digest differs")
    if (report["source_inventory_sha256"]!=source_hash or audit["source_inventory_sha256"]!=source_hash
            or audit["offline_report_sha256"]!=report_hash
            or any(any(r.get(k) is not False for k in (*SAFE,"net_profit_verified")) for r in (report,audit))):
        raise ValueError("full retained source/offline/audit binding differs")
    captured=validate_source_inventory(source)
    journal=verify_capture_journal(Path(source_dir),source)
    if report.get("capture_journal_audit")!=journal or audit.get("capture_journal_audit")!=journal:
        raise ValueError("full retained journal binding differs")
    counts=pricing_coverage(captured,report["pricing_rows"])
    if (any(report.get(k)!=v for k,v in counts.items())
            or counts["unattempted_pricing_candidates"]
            or (len(captured),counts["priced_candidates"],counts["costed_candidates"])!=expected_counts[window]
            or audit["captured_fixtures_rechecked"]!=len(captured)
            or rank_positive(report["pricing_rows"])!=report["ranked_positive"]):
        raise ValueError("full retained original attempt population differs")
    return captured,report,offset,(source_hash,report_hash,audit_hash)


def compare_complete_amounts(fixture,old,fixed,*,native_policy):
    """Check every historical complete amount even if V6 chooses other probes."""
    old_full=complete(old)
    fixed_by={s["amount"]:s for s in fixed["samples"]}
    missing=[s["amount"] for s in old_full if s["amount"] not in fixed_by]
    # The native grid permits 16 amounts including BASE. Reopen exact
    # original integers instead of asserting a missing adaptive probe failed.
    for i in range(0,len(missing),15):
        check=primary_economic_size_plan(fixture,amount_in=BASE,
            amounts=sorted({BASE,*missing[i:i+15]}),retain_blocked_prefix=True,
            native_pricing_policy=native_policy)
        if any(check.get(k)!=fixed.get(k) for k in ("source_slot","manifest_sha256","pricing_clock","start_mint",*SAFE)):
            raise ValueError("full replay historical sample source binding differs")
        fixed_by.update({s["amount"]:s for s in check["samples"] if s["amount"] not in fixed_by})
    lost=[];changed=[]
    for sample in old_full:
        n=sample["amount"];new=fixed_by[n]
        if new["status"]!=sample["status"]:
            lost.append(n)
        elif new!=sample:
            changed.append({"amount":n,"old":sample,"new":new})
    return lost,changed,missing


def metrics(plan):
    samples=complete(plan)
    costed=[s for s in samples if type(s["estimated_net"]) is int]
    return {"complete":bool(samples),"costed":bool(costed),
        "positive":any(s["estimated_net"]>0 for s in costed),
        "complete_samples":len(samples),"costed_samples":len(costed)}


def replay_full(source_dir,evidence_dir,terminal_path,*,window):
    captured,report,offset,digests=bind_window(source_dir,evidence_dir,terminal_path,window)
    rows=[];fixed_rows=[];originals={r["id"]:r for r in captured}
    options={"optimize_positive":True,"native_pricing_policy":report.get("native_pricing_policy")}
    for historical in report["pricing_rows"]:
        original=originals[historical["id"]]
        if any(historical.get(k)!=v for k,v in original.items()):
            raise ValueError("full replay historical route differs")
        f=_fixture(Path(source_dir),original);grid=source_size_grid(f)
        if grid!=historical["size_grid"]:
            raise ValueError("full replay source size grid differs")
        with sdk_zero_output_step_scope(False):
            baseline,meta=economic_size_plan(f,grid,capacity_refinement=report["capacity_refinement_policy"],**options)
            v6,v6_meta=economic_size_plan(f,grid,capacity_refinement=downstream_boundary_policy(),**options)
        historical_reproduced=(baseline==historical["size_plan"] and meta==historical.get("size_refinement"))
        with sdk_zero_output_step_scope():
            fixed,fixed_meta=economic_size_plan(f,grid,capacity_refinement=downstream_boundary_policy(),**options)
            uncached,uncached_meta=economic_size_plan(f,grid,capacity_refinement=downstream_boundary_policy(),
                memoize_native_quotes=False,**options)
            lost,changed,historical_omitted=compare_complete_amounts(f,historical["size_plan"],fixed,
                native_policy=report.get("native_pricing_policy"))
            v6_lost,v6_changed,v6_omitted=compare_complete_amounts(f,v6,fixed,
                native_policy=report.get("native_pricing_policy"))
        if (fixed,fixed_meta)!=(uncached,uncached_meta):
            raise ValueError("full SDK replay cache parity differs")
        # A different adaptive probe selection is not a different quote.
        # Same-amount comparisons above explicitly reprice every omitted complete size.
        old=metrics(historical["size_plan"]);new=metrics(fixed)
        global_id="EC-%05d"%(offset+int(original["id"][3:]))
        fixed_rows.append({**original,"size_grid":grid,"size_plan":fixed,
            **({"size_refinement":fixed_meta} if fixed_meta is not None else {}),
            "net_profit_verified":False,**SAFE})
        rows.append({"id":global_id,"hops":original["hops"],"source_slot":original["source_slot"],
            "fixture_sha256":original["fixture_sha256"],"manifest_sha256":original["manifest_sha256"],
            "historical_reproduced":historical_reproduced,"old":old,"v6":metrics(v6),"sdk":new,
            "lost_historical_complete_amounts":lost,"changed_historical_complete_amounts":changed,
            "lost_v6_complete_amounts":v6_lost,"changed_v6_complete_amounts":v6_changed,
            "omitted_historical_complete_amounts_repriced":historical_omitted,
            "omitted_v6_complete_amounts_repriced":v6_omitted,**SAFE})
    ranks=rank_positive(fixed_rows)
    by_id={r["id"]:r for r in rows}
    positive=[{**r,"id":"EC-%05d"%(offset+int(r["id"][3:]))} for r in ranks]
    if len(rows)!=COUNTS[window][0]:
        raise ValueError("full replay attempted fixture coverage differs")
    return {"status":"FULL_RETAINED_SDK_NATIVE_REPLAY","window":window,"dlmm_bin_policy":SDK_ZERO_OUTPUT_STEP_POLICY,
        "source_inventory_sha256":digests[0],"offline_report_sha256":digests[1],
        "independent_audit_sha256":digests[2],"rows":rows,"positive_models":positive,
        "net_profit_verified":False,**SAFE}


def cumulative(windows):
    if [w["window"] for w in windows]!=list(range(5)):
        raise ValueError("full SDK replay window identity differs")
    if any(w.get("dlmm_bin_policy")!=SDK_ZERO_OUTPUT_STEP_POLICY
            or any(w.get(k) is not False for k in (*SAFE,"net_profit_verified")) for w in windows):
        raise ValueError("full SDK replay policy differs")
    rows=[r for w in windows for r in w["rows"]]
    if len(rows)!=3133 or len({r["id"] for r in rows})!=3133:
        raise ValueError("full SDK replay global candidate coverage differs")
    for i,w in enumerate(windows):
        if len(w["rows"])!=COUNTS[i][0]:
            raise ValueError("full SDK replay per-window coverage differs")
    recovered=[r["id"] for r in rows if not r["old"]["complete"] and r["sdk"]["complete"]]
    lost=[r["id"] for r in rows if r["old"]["complete"] and not r["sdk"]["complete"]]
    lost_cost=[r["id"] for r in rows if r["old"]["costed"] and not r["sdk"]["costed"]]
    changed=[r["id"] for r in rows if r["lost_historical_complete_amounts"] or r["changed_historical_complete_amounts"]
        or r["lost_v6_complete_amounts"] or r["changed_v6_complete_amounts"]]
    adaptive=[{"id":r["id"],"historical":r["omitted_historical_complete_amounts_repriced"],
        "v6":r["omitted_v6_complete_amounts_repriced"]} for r in rows
        if r["omitted_historical_complete_amounts_repriced"] or r["omitted_v6_complete_amounts_repriced"]]
    mismatched=[r["id"] for r in rows if not r["historical_reproduced"]]
    positives=[r for w in windows for r in w["positive_models"]]
    new_positive=[r["id"] for r in rows if r["sdk"]["positive"] and not r["old"]["positive"]]
    lost_positive=[r["id"] for r in rows if r["old"]["positive"] and not r["sdk"]["positive"]]
    by_hops={str(h):{k:sum(r[k]["complete"] for r in rows if r["hops"]==h) for k in ("old","v6","sdk")} for h in range(2,7)}
    summary={"status":"FULL_RETAINED_SDK_NATIVE_REPLAY_CUMULATIVE",
        "dlmm_bin_policy":SDK_ZERO_OUTPUT_STEP_POLICY,"attempted":len(rows),"unattempted":0,
        "original_complete":sum(r["old"]["complete"] for r in rows),
        "original_costed":sum(r["old"]["costed"] for r in rows),
        "sdk_complete":sum(r["sdk"]["complete"] for r in rows),"sdk_costed":sum(r["sdk"]["costed"] for r in rows),
        "sdk_remaining_unpriced":sum(not r["sdk"]["complete"] for r in rows),
        "recovered_routes":recovered,"lost_routes":lost,"lost_costed_routes":lost_cost,
        "changed_complete_sample_routes":changed,"historical_reproduction_mismatches":mismatched,
        "adaptive_selection_differences_repriced":adaptive,
        "new_positive_routes":new_positive,"lost_positive_routes":lost_positive,"positive_models":positives,
        "signed_recovered_controls_covered":sorted(SIGNED_RECOVERED.intersection(recovered)),
        "native_nonregression":not (lost or lost_cost or changed or mismatched or lost_positive),
        "by_hops":by_hops,"original_queue_coverage_modified":False,"net_profit_verified":False,**SAFE}
    if (summary["original_complete"],summary["original_costed"])!=(2291,2153):
        raise ValueError("full SDK replay cumulative historical counts differ")
    return summary
