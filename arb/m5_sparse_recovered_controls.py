"""Bind two sparse-range Whirlpool recoveries to retained offline signed controls."""
import hashlib
import json
from pathlib import Path
from arb.m5_economic_campaign import (
    SAFE,_fixture,_write,validate_source_inventory,pricing_coverage,
    verified_economic_packet_partition,run_bound_native_control,
    reconcile_archived_dlmm_receipt)
from arb.m5_retained_unpriced_recovery import load,TERMINAL_SHA
from arb.meteora_dlmm_bin_quote import sdk_zero_output_step_scope
from arb.whirlpool_ticks import sparse_zero_range_scope,SPARSE_ZERO_RANGE_POLICY
from arb.m5_source_indicative_route_chain import campaign_contextual_economic_model
from arb.m5_offline_candidate_fork import fresh_candidate_fork,POLICY as FORK_POLICY

CONTROL="RETAINED_WHIRLPOOL_SPARSE_RANGE_SIGNED_CONTROL_V1"
WINDOWS={
    1:("1c2d316a8eefc8fd587450d61145e9671ef292e04d5cff2b644316aac89811d5",("EC-00937",)),
    3:("c36faaf3d9d0e1bbb75a8fe42e7506499ee33ac7728aab9eb59d9e793a6f58e2",("EC-02134",)),
}


def bind(source_dir,evidence_dir,terminal_path,recovery_path,*,window):
    digest,ids=WINDOWS[window]
    terminal,terminal_hash=load(terminal_path)
    replay,replay_hash=load(recovery_path)
    if (terminal_hash!=TERMINAL_SHA or replay_hash!=digest
            or terminal["coverage_complete"] is not True
            or terminal["unattempted_candidates"]!=0 or replay["window"]!=window
            or replay["experiment"]!="orca_sparse" or replay["step_policy"]!=SPARSE_ZERO_RANGE_POLICY):
        raise ValueError("retained Sparse control artifact identity differs")
    source,source_hash=load(Path(source_dir)/"economic-source-inventory.json")
    report,report_hash=load(Path(evidence_dir)/"economic-offline-report.json")
    audit,audit_hash=load(Path(evidence_dir)/"economic-independent-audit.json")
    checkpoint=terminal["windows"][window-1]
    if (source_hash,report_hash,audit_hash)!=(checkpoint["source_inventory_sha256"],
            checkpoint["offline_report_sha256"],checkpoint["independent_audit_sha256"]):
        raise ValueError("Sparse control original evidence digest differs")
    if (source_hash,report_hash,audit_hash)!=(replay["source_inventory_sha256"],
            replay["offline_report_sha256"],replay["independent_audit_sha256"]):
        raise ValueError("Sparse control replay binding differs")
    captured=validate_source_inventory(source)
    coverage=pricing_coverage(captured,report["pricing_rows"])
    if any(report.get(k)!=v for k,v in coverage.items()) or coverage["unattempted_pricing_candidates"]:
        raise ValueError("Sparse control original pricing population differs")
    prior=set(terminal["packet_signatures"])
    if len(prior)!=6 or not verified_economic_packet_partition(report,audit)<=prior:
        raise ValueError("Sparse control prior packet partition differs")
    originals={r["id"]:r for r in captured}
    historical={r["id"]:r for r in report["pricing_rows"]}
    recovered=[r for r in replay["rows"] if r["experiment"]["complete"] and not r["baseline"]["complete"]]
    if tuple(r["id"] for r in recovered)!=ids:
        raise ValueError("Sparse recovered route identities differ")
    result=[]
    for row in recovered:
        rid=row["local_id"];original=originals[rid]
        if (row["id"]!="EC-%05d"%(checkpoint["planned_start"]+int(rid[3:]))
                or any(row[k]!=original[k] for k in ("source_slot","manifest_sha256","fixture_sha256"))
                or row["baseline"]["complete"] or not row["experiment"]["complete"]
                or row["lost_complete_amounts"] or row["changed_complete_amounts"]
                or any(row.get(k) is not False for k in SAFE)
                or any(s["status"]=="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY" for s in
                    (historical[rid]["size_plan"] or {}).get("samples",[]))):
            raise ValueError("Sparse recovered control source identity differs")
        f=_fixture(Path(source_dir),original)
        samples=row["new_complete_samples"]
        if not samples or any(type(s["estimated_net"]) is not int or s["estimated_net"]>0 for s in samples):
            raise ValueError("SDK retained control is not a costed nonpositive model")
        # Both recovered routes have a measured exact one-million-unit sample.
        # This is a nonpositive signed research control, not a trading rank.
        chosen=[s for s in samples if s["amount"]==1000000]
        if len(chosen)!=1:
            raise ValueError("sparse control sample identity differs")
        sample=chosen[0]
        selected={k:original[k] for k in ("id","source_slot","manifest_sha256",
            "fixture_sha256","start_mint","hops")}
        selected.update(control=CONTROL,global_id=row["id"],amount=sample["amount"],
            output=sample["output"],gross=sample["gross"],estimated_net=sample["estimated_net"],
            nonpositive=True,net_profit_verified=False,**SAFE)
        if sample.get("campaign_native_pricing_policy") is not None:
            selected["campaign_native_pricing_policy"]=sample["campaign_native_pricing_policy"]
        with sdk_zero_output_step_scope(),sparse_zero_range_scope():
            model=campaign_contextual_economic_model(f,amount_in=sample["amount"],
                native_pricing_policy=selected.get("campaign_native_pricing_policy"))
        if (model["status"]!="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
                or model["output_base_units"]!=sample["output"]
                or model["estimated_net_delta"]!=sample["estimated_net"]
                or model["gross_delta"]!=sample["gross"]):
            raise ValueError("Sparse recovered native model does not reproduce")
        result.append((original,f,selected,model))
    return result,prior


def run(rpc,source_dir,evidence_dir,terminal_path,recovery_path,output,*,window):
    selected,prior=bind(source_dir,evidence_dir,terminal_path,recovery_path,window=window)
    root=Path(output);root.mkdir(parents=True,exist_ok=False)
    seen=set(prior);rows=[]
    for original,f,control,model in selected:
        with fresh_candidate_fork(rpc,original["id"],root/"fork-logs") as lifecycle:
            with sdk_zero_output_step_scope(),sparse_zero_range_scope():
                result=run_bound_native_control(rpc,f,original,control,model,seen,
                    root/original["id"],control=CONTROL)
        if seen.intersection(result["new_packets"]):
            raise ValueError("Sparse control reused packet")
        seen.update(result["new_packets"])
        rows.append({"global_id":control["global_id"],"lifecycle":lifecycle,"result":result})
    report={"status":"SPARSE_RECOVERY_SIGNED_CONTROLS_RECORDED","window":window,
        "rows":rows,"new_packets":sorted(seen-prior),"net_profit_verified":False,**SAFE}
    _write(root/"report.json",report)
    return report


def audit(source_dir,evidence_dir,terminal_path,recovery_path,output,*,window):
    selected,prior=bind(source_dir,evidence_dir,terminal_path,recovery_path,window=window)
    root=Path(output);report=json.loads((root/"report.json").read_bytes())
    if (report.get("status")!="SPARSE_RECOVERY_SIGNED_CONTROLS_RECORDED" or report["window"]!=window
            or len(report["rows"])!=len(selected)
            or any(report.get(k) is not False for k in (*SAFE,"net_profit_verified"))):
        raise ValueError("Sparse control signed population differs")
    rows=[];seen=set(prior);containers=set()
    for (original,f,control,model),row in zip(selected,report["rows"]):
        folder=root/original["id"];lifecycle=row["lifecycle"];cid=lifecycle.get("container_id")
        result=json.loads((folder/"control-result.json").read_bytes())
        if (row["global_id"]!=control["global_id"] or row["result"]!=result
                or result["selected"]!=control or result["control"]!=CONTROL
                or json.loads((folder/"source-model.json").read_bytes())!=model
                or any(result.get(k) is not False for k in (*SAFE,"net_profit_verified","fresh_source_capture","independent_svm_replay"))
                or lifecycle.get("policy")!=FORK_POLICY or lifecycle.get("candidate_id")!=original["id"]
                or not isinstance(cid,str) or len(cid)!=64 or any(c not in "0123456789abcdef" for c in cid)
                or cid in containers or any(lifecycle.get(k) is not False for k in
                    (*SAFE,"source_rpc_configured","independent_svm_replay"))):
            raise ValueError("Sparse signed control evidence binding differs")
        containers.add(cid)
        path=folder/"signed-receipt.json"
        if result["receipt_sha256"] is None:
            if (path.exists() or result["status"]!="SIGNED_PREPARATION_BLOCKED"
                    or result["new_packets"] or not isinstance(result.get("error_class"),str)):
                raise ValueError("Sparse preparation blocker evidence differs")
        else:
            raw=path.read_bytes()
            if hashlib.sha256(raw).hexdigest()!=result["receipt_sha256"]:
                raise ValueError("Sparse receipt digest differs")
            with sdk_zero_output_step_scope(),sparse_zero_range_scope():
                rebuilt=reconcile_archived_dlmm_receipt(f,original,control,model,json.loads(raw),seen)
            if any(result.get(k)!=v for k,v in rebuilt.items()) or seen.intersection(rebuilt["new_packets"]):
                raise ValueError("Sparse independent receipt evidence differs")
            seen.update(rebuilt["new_packets"])
        matched=(result["status"]=="INDEPENDENT_SIGNED_ROLLBACK_ACCEPTED"
            and result.get("source_terminal_matches") is True
            and result["comparison"].get("all_execution_leg_outputs_match") is True)
        rows.append({"id":control["global_id"],"source_slot":original["source_slot"],
            "hops":original["hops"],"amount":control["amount"],"modeled_output":control["output"],
            "modeled_net":control["estimated_net"],"exact_native_parity":matched,
            "receipt_sha256":result["receipt_sha256"],"status":result["status"],"result":result,**SAFE})
    if sorted(seen-prior)!=report["new_packets"]:
        raise ValueError("Sparse signed control packet partition differs")
    return {"status":"SPARSE_RECOVERY_SIGNED_CONTROLS_INDEPENDENTLY_RECHECKED",
        "window":window,"attempted":len(rows),"independently_accepted":sum(
            r["status"]=="INDEPENDENT_SIGNED_ROLLBACK_ACCEPTED" for r in rows),
        "exact_native_parity":sum(r["exact_native_parity"] for r in rows),
        "new_packets":sorted(seen-prior),"rows":rows,"original_queue_coverage_modified":False,
        "net_profit_verified":False,**SAFE}
