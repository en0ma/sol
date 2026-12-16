"""Replay the actual recovery window's later-then-earlier positive models.

The original ranking and preparation rejection are digest-pinned. The
replay retains separate receipts, never mutates cumulative queue coverage.
"""
import hashlib
import json
from pathlib import Path
from arb.m5_economic_campaign import (
    SAFE,_fixture,_write,validate_source_inventory,validate_candidate_manifest,
    verify_capture_journal,pricing_coverage,rank_positive,verified_economic_packet_partition,
    economic_size_plan,source_size_grid,reconcile_archived_dlmm_receipt,run_bound_native_control,
    verify_economic_clock_selection)
from arb.m5_offline_candidate_fork import fresh_candidate_fork,POLICY
from arb.m5_retained_positive_replay import read_pinned_json
from arb.blockzilla_multihop import audit_signed_core,reserve_receipt_signatures
from arb.m5_source_indicative_route_chain import campaign_contextual_economic_model

RUN=49647340786
CONTROL="RECOVERY_WINDOW3_ORIGINAL_RANK_ORDER_ISOLATED_CLOCK_V1"
DIGESTS={
    "economic-source-inventory.json":"558ecf684b53748aa874f640031ee872edfbdeff664b40c0699730e8c275985a",
    "economic-offline-report.json":"ac146d38a21464b8c2a28e6d50c675a1e5985e0fdcd9b0d71d32b52bf3a217d3",
    "economic-independent-audit.json":"d1fb8855e4ce3ee21d186b46df25b77f58433bcd723805681c43205550266166",
    "economic-queue-terminal-coverage.json":"2359e4be06407f360aeb2e119c81551b1259796922d5c1d24cc40f08c8e50813",
    "receipt-EC-00853.json":"ff8358e1fcd8fa341d76176d1b8e62040e754f011248766fc85c0948ead5956e"}
ORDER=("EC-00853","EC-00850")


def bind_recovery_positive_models(source_dir,results_dir,evidence_dir,terminal_path,primary_rows):
    root=Path(source_dir);results=Path(results_dir);evidence=Path(evidence_dir)
    source,report,audit,terminal,receipt=(read_pinned_json(p,DIGESTS[p.name]) for p in (
        root/"economic-source-inventory.json",results/"economic-offline-report.json",
        evidence/"economic-independent-audit.json",Path(terminal_path),results/"receipt-EC-00853.json"))
    captured=validate_source_inventory(source)
    validate_candidate_manifest(source,primary_rows)
    journal=verify_capture_journal(root,source)
    coverage=pricing_coverage(captured,report["pricing_rows"])
    ranked=rank_positive(report["pricing_rows"])
    if (len(captured)!=863 or len(source["routes"])!=900 or source["continuation_window"]["start_offset"]!=2031
            or report.get("capture_journal_audit")!=journal or audit.get("capture_journal_audit")!=journal
            or any(report.get(k)!=v for k,v in coverage.items())
            or ranked!=report["ranked_positive"] or tuple(r["id"] for r in ranked)!=ORDER
            or tuple(r["id"] for r in report["attempts"])!=ORDER
            or audit["captured_fixtures_rechecked"]!=863
            or audit["independently_accepted"]!=1 or audit["signed_attempts"]!=2
            or terminal["coverage_complete"] is not True or terminal["unattempted_candidates"]!=0
            or terminal["candidate_count"]!=3254 or terminal["source_captured"]!=3133
            or any(r.get(k) is not False for r in (report,audit,terminal) for k in (*SAFE,"net_profit_verified"))):
        raise ValueError("recovery retained positive population differs")
    prior=verified_economic_packet_partition(report,audit)
    terminal_packets=set(terminal["packet_signatures"])
    if len(prior)!=2 or len(terminal_packets)!=6 or not prior<=terminal_packets:
        raise ValueError("recovery original packet partition differs")
    selected=[]
    for rank,candidate in enumerate(ranked):
        rid=candidate["id"];attempt=report["attempts"][rank]
        original=next(r for r in captured if r["id"]==rid)
        priced=next(r for r in report["pricing_rows"] if r["id"]==rid)
        fixture=_fixture(root,original)
        grid=source_size_grid(fixture)
        options={"optimize_positive":True,"native_pricing_policy":report.get("native_pricing_policy"),
            "capacity_refinement":report["capacity_refinement_policy"]}
        metrics={}
        plan,refinement=economic_size_plan(fixture,grid,native_quote_metrics=metrics,**options)
        uncached=economic_size_plan(fixture,grid,memoize_native_quotes=False,**options)
        if uncached!=(plan,refinement):
            raise ValueError("recovery source native grid memoization changed pricing results")
        if (grid!=priced["size_grid"] or plan!=priced["size_plan"] or refinement!=priced.get("size_refinement")
                or any(attempt.get(k)!=v for k,v in candidate.items())):
            raise ValueError("recovery original native size plan differs")
        model=campaign_contextual_economic_model(fixture,amount_in=candidate["amount"],
            native_pricing_policy=candidate.get("campaign_native_pricing_policy"))
        sample=next(s for s in plan["samples"] if s["amount"]==candidate["amount"])
        if (model["status"]!="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
                or model["estimated_net_delta"]!=candidate["modeled_net"]
                or model["output_base_units"]!=sample["output"]
                or model["estimated_message_fee_base_units"]!=sample["estimated_message_fee"]
                or model["gross_delta"]!=sample["gross"]):
            raise ValueError("recovery retained selected economics differ")
        global_id=source["continuation_window"]["global_candidate_ids"][int(rid[3:])]
        terminal_row=next(r for group in terminal["positive_candidates_by_start_mint"] for r in group["ranked"] if r["id"]==global_id)
        if (terminal_row["fixture_sha256"]!=original["fixture_sha256"] or terminal_row["source_slot"]!=original["source_slot"]
                or terminal_row["modeled_net"]!=candidate["modeled_net"] or terminal_row["signed_status"]!=attempt["status"]):
            raise ValueError("recovery terminal positive identity differs")
        if rank==0:
            core=audit_signed_core(receipt,fixture,original,candidate["amount"])
            seen=set();reserve_receipt_signatures(receipt,seen)
            if core!=attempt["audit"] or seen!=prior:
                raise ValueError("recovery original accepted signed packets differ")
            verify_economic_clock_selection(fixture,attempt,receipt)
        else:
            selection=attempt["clock_selection"]
            if (attempt["status"]!="SIGNED_PREPARATION_BLOCKED"
                    or selection["reason"]!="OFFLINE_SLOT_ALREADY_AHEAD"
                    or selection["use_contextual_replay"] is not False
                    or selection["offline_before_selection"]["slot"]<=selection["source_pricing_clock"]["clock"]["slot"]
                    or (results/("receipt-"+rid+".json")).exists()):
                raise ValueError("recovery original Clock preparation blocker differs")
        control={k:original[k] for k in ("id","source_slot","manifest_sha256","fixture_sha256","start_mint","hops")}
        control.update(control=CONTROL,global_id=global_id,amount=candidate["amount"],output=sample["output"],
            gross=sample["gross"],estimated_net=sample["estimated_net"],nonpositive=False,
            net_profit_verified=False,**SAFE)
        if candidate.get("campaign_native_pricing_policy") is not None:
            control["campaign_native_pricing_policy"]=candidate["campaign_native_pricing_policy"]
        selected.append((original,fixture,control,model,attempt["clock_selection"]))
    return selected,terminal_packets


def run_recovery_clock_replay(rpc,source_dir,results_dir,evidence_dir,terminal_path,primary_rows,output):
    selected,prior=bind_recovery_positive_models(source_dir,results_dir,evidence_dir,terminal_path,primary_rows)
    root=Path(output);root.mkdir(parents=True,exist_ok=False)
    seen=set(prior);rows=[]
    for original,fixture,control,model,old_clock in selected:
        with fresh_candidate_fork(rpc,original["id"],root/"fork-logs") as lifecycle:
            result=run_bound_native_control(rpc,fixture,original,control,model,seen,
                root/original["id"],control=CONTROL)
        if seen.intersection(result["new_packets"]):
            raise ValueError("recovery replay duplicate packet")
        seen.update(result["new_packets"])
        rows.append({"id":original["id"],"global_id":control["global_id"],"original_clock":old_clock,
            "lifecycle":lifecycle,"result":result})
    out={"status":"RECOVERY_CLOCK_REPLAY_RECORDED","control":CONTROL,"rows":rows,
        "new_packets":sorted(seen-prior),"net_profit_verified":False,**SAFE}
    _write(root/"replay-report.json",out)
    return out


def audit_recovery_clock_replay(source_dir,results_dir,evidence_dir,terminal_path,primary_rows,output):
    selected,prior=bind_recovery_positive_models(source_dir,results_dir,evidence_dir,terminal_path,primary_rows)
    root=Path(output);record=json.loads((root/"replay-report.json").read_bytes())
    if (record.get("status")!="RECOVERY_CLOCK_REPLAY_RECORDED" or record.get("control")!=CONTROL
            or len(record.get("rows",[]))!=len(selected)
            or any(record.get(k) is not False for k in (*SAFE,"net_profit_verified"))):
        raise ValueError("recovery replay evidence population differs")
    seen=set(prior);containers=set();rows=[]
    for (original,fixture,control,model,old_clock),row in zip(selected,record["rows"]):
        rid=original["id"];path=root/rid
        result=json.loads((path/"control-result.json").read_bytes())
        if (row["id"]!=rid or row["global_id"]!=control["global_id"] or row["original_clock"]!=old_clock
                or result!=row["result"] or result["selected"]!=control
                or json.loads((path/"source-model.json").read_bytes())!=model
                or any(result.get(k) is not False for k in (*SAFE,"net_profit_verified"))):
            raise ValueError("recovery replay selected evidence differs")
        lifecycle=row["lifecycle"];cid=lifecycle.get("container_id")
        import re
        if (lifecycle.get("policy")!=POLICY or lifecycle.get("candidate_id")!=rid
                or not isinstance(cid,str) or not re.fullmatch(r"[0-9a-f]{64}",cid) or cid in containers
                or lifecycle["initial_clock"]["slot"]>model["pricing_clock"]["clock"]["slot"]
                or any(lifecycle.get(k) is not False for k in (*SAFE,"source_rpc_configured","independent_svm_replay"))):
            raise ValueError("recovery replay lifecycle differs")
        containers.add(cid)
        if result["status"]!="INDEPENDENT_SIGNED_ROLLBACK_ACCEPTED":
            raise ValueError("recovery contextual replay not independently accepted: "+rid)
        raw=(path/"signed-receipt.json").read_bytes()
        if hashlib.sha256(raw).hexdigest()!=result["receipt_sha256"]:
            raise ValueError("recovery replay receipt digest differs")
        rebuilt=reconcile_archived_dlmm_receipt(fixture,original,control,model,json.loads(raw),seen)
        if (any(result.get(k)!=v for k,v in rebuilt.items()) or seen.intersection(rebuilt["new_packets"])
                or rebuilt["source_terminal_matches"] is not True
                or rebuilt["comparison"]["all_execution_leg_outputs_match"] is not True):
            raise ValueError("recovery replay native signed reconciliation differs")
        seen.update(rebuilt["new_packets"])
        rows.append({"global_id":control["global_id"],"source_slot":original["source_slot"],
            "input":control["amount"],"output":control["output"],"estimated_net":control["estimated_net"],
            "receipt_sha256":result["receipt_sha256"],"signed_audit":rebuilt,
            "original_clock":old_clock,"lifecycle":lifecycle,**SAFE})
    if sorted(seen-prior)!=record["new_packets"] or len(seen-prior)!=4:
        raise ValueError("recovery replay packet partition differs")
    return {"status":"RECOVERY_RANK_ORDER_CLOCK_REPLAY_INDEPENDENTLY_RECHECKED",
        "control":CONTROL,"rows":rows,"distinct_recorded_forks":len(containers),
        "new_packets":sorted(seen-prior),"original_queue_packets":len(prior),
        "original_queue_coverage_modified":False,"independent_svm_replay":False,"net_profit_verified":False,**SAFE}
