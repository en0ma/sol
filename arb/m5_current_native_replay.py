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

POLICY="CURRENT_PRIMARY_COMPOSED_NATIVE_RECOVERY_V1"
CONTROL="CURRENT_PRIMARY_COMPOSED_SIGNED_CONTROL_V1"


@contextmanager
def scopes(candidate):
    if type(candidate) is not bool:
        raise ValueError("explicit native policy required")
    with sdk_zero_output_step_scope(),sparse_zero_range_scope(),sdk_order_fee_scope(candidate),native_step_scope(candidate),consumed_input_scope(candidate),measured_target_recovery_scope(candidate),boundary_scope(candidate):
        yield


def bind(root):
    p=Path(root);require_preflight(p/"bound")
    initial=initial_partition(p/"bound")
    source,digest=load(p/"source/economic-source-inventory.json")
    if digest!=CURRENT_SHA["economic-source-inventory.json"]:
        raise ValueError("current replay source differs")
    report,_=load(p/"bound/initial/report/economic-offline-report.json")
    audit,_=load(p/"bound/initial/audit/economic-independent-audit.json")
    captured=validate_source_inventory(source)
    journal=verify_capture_journal(p/"source",source)
    if len(captured)!=307 or report["capture_journal_audit"]!=journal or audit["capture_journal_audit"]!=journal:
        raise ValueError("current replay captured population differs")
    prior=add_disjoint(historical_partition(p/"bound"),initial["packet_signatures"],label="current primary prefix")
    return captured,report,prior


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
    return replay_population(p/"source",captured,report,prior,composed=True,policy=POLICY)


def replay_population(source_dir,captured,report,prior,*,composed,policy):
    source_dir=Path(source_dir)
    if type(composed) is not bool or not captured:
        raise ValueError("explicit replay population and native policy required")
    options={"optimize_positive":True,"native_pricing_policy":report["native_pricing_policy"]}
    rows=[];baseline_rows=[];candidate_rows=[]
    for original,old in zip(captured,report["pricing_rows"]):
        if any(old.get(k)!=v for k,v in original.items()):
            raise ValueError("current replay original identity differs")
        f=_fixture(source_dir,original);grid=source_size_grid(f)
        if grid!=old["size_grid"]:
            raise ValueError("current replay original size grid differs")
        with scopes(False):
            baseline,meta=economic_size_plan(f,grid,capacity_refinement=report["capacity_refinement_policy"],**options)
        if (baseline,meta)!=(old["size_plan"],old.get("size_refinement")):
            raise ValueError("current primary baseline differs: "+original["id"])
        with scopes(composed):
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
            "baseline_blockers":blocked_samples(baseline),"candidate_blockers":blocked_samples(candidate),
            "new_complete_samples":[s for s in complete(candidate) if old_amounts.get(s["amount"])!=s],
            **SAFE})
    if len(rows)!=len(captured) or len({r["id"] for r in rows})!=len(captured):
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
    return {"policy":policy,"attempted":len(rows),"unattempted":0,
        "baseline_complete":sum(r["baseline"]["complete"] for r in rows),
        "candidate_complete":sum(r["candidate"]["complete"] for r in rows),
        "baseline_costed":sum(r["baseline"]["costed"] for r in rows),
        "candidate_costed":sum(r["candidate"]["costed"] for r in rows),
        "recovered_routes":recovered,"lost_routes":lost,"lost_costed_routes":lost_cost,
        "changed_complete_sample_routes":changed,"baseline_positive":old_rank,"candidate_positive":new_rank,
        "prior_positive_models_preserved":preserved,"native_nonregression":gate,
        "selected_controls":controls,"signed_recovery_verified":False,"prior_distinct_packets":len(prior),
        "by_hops":{str(h):{"attempted":sum(r["hops"]==h for r in rows),
            "baseline_complete":sum(r["hops"]==h and r["baseline"]["complete"] for r in rows),
            "candidate_complete":sum(r["hops"]==h and r["candidate"]["complete"] for r in rows)} for h in range(2,7)},
        "rows":rows,"fresh_source_capture":False,"original_queue_coverage_modified":False,
        "net_profit_verified":False,**SAFE}


def controls(root,archived):
    p=Path(root);captured,report,prior=bind(p)
    return controls_population(p/"source",captured,report,prior,archived,composed=True,policy=POLICY)


def controls_population(source_dir,captured,report,prior,archived,*,composed,policy):
    rebuilt=replay_population(source_dir,captured,report,prior,composed=composed,policy=policy)
    if rebuilt!=archived or not rebuilt["native_nonregression"]:
        raise ValueError("composed replay does not reproduce or native regression")
    originals={r["id"]:r for r in captured}
    result=[]
    for row in rebuilt["selected_controls"]:
        original=originals[row["id"]];f=_fixture(Path(source_dir),original);s=row["sample"]
        net=s["estimated_net"]
        selected={k:original[k] for k in ("id","source_slot","manifest_sha256","fixture_sha256","start_mint","hops")}
        selected.update(control=CONTROL,amount=s["amount"],output=s["output"],gross=s["gross"],
            estimated_net=net,nonpositive=None if net is None else net<=0,
            campaign_native_pricing_policy=report["native_pricing_policy"],net_profit_verified=False,**SAFE)
        with scopes(composed):
            model=campaign_contextual_economic_model(f,amount_in=s["amount"],native_pricing_policy=report["native_pricing_policy"])
        if (model["status"]!="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY" or model["output_base_units"]!=s["output"]
                or model["gross_delta"]!=s["gross"] or not bound_native_control_cost_matches(selected,model,allow_uncosted=True)):
            raise ValueError("composed native control model differs")
        result.append((original,f,selected,model))
    return result,prior


def run(root,archived,output,rpc="http://127.0.0.1:8899"):
    selected,prior=controls(root,archived)
    return run_population(selected,prior,output,rpc,composed=True)


def run_population(selected,prior,output,rpc,*,composed):
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    rows=[];seen=set(prior)
    for original,f,control,model in selected:
        with fresh_candidate_fork(rpc,original["id"],output/"fork-logs") as lifecycle:
            with scopes(composed):
                result=run_bound_native_control(rpc,f,original,control,model,seen,output/original["id"],
                    control=CONTROL,allow_uncosted=True)
        seen=add_disjoint(seen,result["new_packets"],label=original["id"])
        rows.append({"id":original["id"],"lifecycle":lifecycle,"result":result})
    report={"control":CONTROL,"rows":rows,"new_packets":sorted(seen-prior),"net_profit_verified":False,**SAFE}
    _write(output/"report.json",report)
    return report


def audit(root,archived,output):
    selected,prior=controls(root,archived)
    return audit_population(selected,prior,output,composed=True)


def audit_population(selected,prior,output,*,composed):
    output=Path(output)
    report,_=load(output/"report.json")
    if report["control"]!=CONTROL or len(report["rows"])!=len(selected) or any(report.get(k) is not False for k in (*SAFE,"net_profit_verified")):
        raise ValueError("composed control population differs")
    seen=set(prior);containers=set();accepted=[];rows=[]
    for (original,f,control,model),row in zip(selected,report["rows"]):
        rid=original["id"];folder=output/rid;result,_=load(folder/"control-result.json")
        lifecycle=row["lifecycle"];cid=lifecycle.get("container_id")
        if (row["id"]!=rid or row["result"]!=result or result["selected"]!=control
                or result["control"]!=CONTROL or load(folder/"source-model.json")[0]!=model
                or lifecycle.get("policy")!=FORK_POLICY or lifecycle.get("candidate_id")!=rid
                or not isinstance(cid,str) or not re.fullmatch(r"[0-9a-f]{64}",cid) or cid in containers
                or any(lifecycle.get(k) is not False for k in (*SAFE,"source_rpc_configured","independent_svm_replay"))
                or any(result.get(k) is not False for k in (*SAFE,"net_profit_verified","fresh_source_capture","independent_svm_replay"))):
            raise ValueError("composed signed control identity differs")
        containers.add(cid)
        receipt=folder/"signed-receipt.json"
        if result["receipt_sha256"] is None:
            if receipt.exists() or result["status"]!="SIGNED_PREPARATION_BLOCKED" or result["new_packets"] or not isinstance(result.get("error_class"),str):
                raise ValueError("composed preparation blocker differs")
        else:
            raw=receipt.read_bytes()
            if hashlib.sha256(raw).hexdigest()!=result["receipt_sha256"]:
                raise ValueError("composed receipt digest differs")
            with scopes(composed):
                rebuilt=reconcile_archived_dlmm_receipt(f,original,control,model,json.loads(raw),seen)
            if any(result.get(k)!=v for k,v in rebuilt.items()):
                raise ValueError("composed independent receipt differs")
            seen=add_disjoint(seen,rebuilt["new_packets"],label=rid)
        matched=result["status"]=="INDEPENDENT_SIGNED_ROLLBACK_ACCEPTED" and result.get("source_terminal_matches") is True and result["comparison"].get("all_execution_leg_outputs_match") is True
        if matched:
            accepted.append(rid)
        rows.append({"id":rid,"exact_native_parity":matched,"status":result["status"],"receipt_sha256":result["receipt_sha256"],**SAFE})
    if sorted(seen-prior)!=report["new_packets"]:
        raise ValueError("composed signed packet partition differs")
    return {"control":CONTROL,"selected":len(selected),"attempted":len(rows),
        "unattempted_recovery_controls":len(selected)-len(rows),"independently_accepted":len(accepted),
        "accepted_ids":accepted,"new_packets":sorted(seen-prior),
        "signed_recovery_verified":bool(selected) and len(accepted)==len(selected),
        "rows":rows,"original_queue_coverage_modified":False,"net_profit_verified":False,**SAFE}

