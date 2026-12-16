"""Fresh source retry of the exact retained unpriced population, separate campaign."""
import hashlib,json
from pathlib import Path
from arb.m5_economic_campaign import SAFE,candidate_manifest,validate_candidate_manifest,validate_source_inventory,pricing_coverage,verified_economic_packet_partition,_write
from arb.m5_economic_continuation import canonical_digest,validate_window_manifest,CONTINUATION_ORDER
from arb.m5_retained_unpriced_recovery import load,TERMINAL_SHA
from arb.meteora_dlmm_bin_quote import SDK_ZERO_OUTPUT_STEP_POLICY

POLICY="RETAINED_838_NEW_CONTEXT_RECAPTURE_V1"
WINDOW_HASHES=("b9c566530292761ca463557afa483102309dd8f57f7dd8f1354e3ef3f2b3a55f",
    "b00d3b506d92dad921b61cc3e5ea1f4777b4b3f0ab6868644226df97704b6dff",
    "5dc8f306490051e2add3266ad5ca0a431c572d0b8e3bbd478a1064ecd9e9b722",
    "737a1b20d3ef3b952d08d397a88ce936edce246731c78a778dfc9178c14caae9",
    "0d227831ce32f37f2e9b889e925ab2f6a8b04c54012c34c786e5439d4099f2f9")
COUNTS=(222,872,856,863,320)


def build_plan(base_path,terminal_path,replay_paths,primary_rows):
    base,base_hash=load(base_path);terminal,terminal_hash=load(terminal_path)
    validate_candidate_manifest(base,primary_rows)
    if (terminal_hash!=TERMINAL_SHA or terminal["parent_source_inventory_sha256"]!=base_hash
            or terminal["parent_candidate_inventory_sha256"]!=base["candidate_inventory_sha256"]
            or terminal["coverage_complete"] is not True or terminal["unattempted_candidates"]!=0
            or len(replay_paths)!=5):
        raise ValueError("retry original campaign identity differs")
    originals={r["id"]:r for r in base["candidate_routes"]}
    missing=[];seen=set();complete=0
    for i,path in enumerate(replay_paths):
        window,digest=load(path)
        if (digest!=WINDOW_HASHES[i] or window["window"]!=i or len(window["rows"])!=COUNTS[i]
                or window["dlmm_bin_policy"]!=SDK_ZERO_OUTPUT_STEP_POLICY
                or any(window.get(k) is not False for k in (*SAFE,"net_profit_verified"))):
            raise ValueError("retry retained replay identity differs")
        for row in window["rows"]:
            rid=row["id"];original=originals[rid]
            if rid in seen or row["hops"]!=original["hops"] or any(row.get(k) is not False for k in SAFE):
                raise ValueError("retry retained route identity differs")
            seen.add(rid)
            if row["sdk"]["complete"]:
                complete+=1
            else:
                missing.append((original,row,i))
    if (len(seen),complete,len(missing))!=(3133,2295,838):
        raise ValueError("retry retained population differs")
    candidates,checksum=candidate_manifest([r[0] for r in missing])
    mapping=[{"retry_id":candidate["id"],"original_id":old["id"],
        "original_window":i,"original_source_slot":row["source_slot"],
        "original_fixture_sha256":row["fixture_sha256"],"original_manifest_sha256":row["manifest_sha256"],
        "hops":old["hops"],"route":candidate,**SAFE}
        for candidate,(old,row,i) in zip(candidates,missing)]
    window={"policy":CONTINUATION_ORDER,"parent_source_inventory_sha256":base_hash,
        "parent_candidate_inventory_sha256":checksum,"previous_progress_sha256":canonical_digest(mapping),
        "parent_candidate_count":len(candidates),"start_offset":0,"stop_offset":len(candidates),
        "global_candidate_ids":[r["id"] for r in candidates],"candidate_routes":candidates,
        "window_candidate_inventory_sha256":checksum,**SAFE}
    validate_window_manifest(window,candidates)
    return {"policy":POLICY,"original_terminal_sha256":terminal_hash,
        "original_candidate_inventory_sha256":base["candidate_inventory_sha256"],
        "replay_window_sha256":list(WINDOW_HASHES),"candidate_count":838,"mapping":mapping,
        "window":window,"original_queue_coverage_modified":False,
        "fresh_source_capture":False,"net_profit_verified":False,**SAFE}


def audit_retry(plan,source_path,report_path,audit_path,terminal_path):
    source,source_hash=load(source_path);report,report_hash=load(report_path);audit,audit_hash=load(audit_path)
    terminal,terminal_hash=load(terminal_path)
    if (plan["policy"]!=POLICY or terminal_hash!=TERMINAL_SHA
            or source.get("continuation_window")!=plan["window"]
            or source["candidate_routes"]!=[r["route"] for r in plan["mapping"]]
            or len(source["routes"])!=838 or source["unattempted_candidates"]!=0
            or report["source_inventory_sha256"]!=source_hash
            or audit["offline_report_sha256"]!=report_hash
            or audit["source_inventory_sha256"]!=source_hash
            or report.get("dlmm_bin_policy")!=SDK_ZERO_OUTPUT_STEP_POLICY
            or audit.get("dlmm_bin_policy")!=SDK_ZERO_OUTPUT_STEP_POLICY
            or any(any(r.get(k) is not False for k in SAFE) for r in (plan,source,report,audit))):
        raise ValueError("retry source or independent audit identity differs")
    captured=validate_source_inventory(source)
    coverage=pricing_coverage(captured,report["pricing_rows"])
    if any(report.get(k)!=v for k,v in coverage.items()) or report["unattempted_pricing_candidates"] or report["unattempted_positive_candidates"]:
        raise ValueError("retry pricing/signing coverage incomplete")
    packets=verified_economic_packet_partition(report,audit)
    if packets&set(terminal["packet_signatures"]):
        raise ValueError("retry reused original campaign packet")
    priced={r["id"]:r for r in report["pricing_rows"]}
    rows=[]
    for original,current in zip(plan["mapping"],source["routes"]):
        if current["id"]!=original["retry_id"]:
            raise ValueError("retry source order differs")
        fresh=priced.get(current["id"])
        samples=[s for s in (fresh or {}).get("size_plan",{}).get("samples",[])
                 if s["status"]=="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"] if fresh and fresh.get("size_plan") else []
        if fresh is not None and (fresh["source_slot"]<=original["original_source_slot"]
                or fresh["fixture_sha256"]==original["original_fixture_sha256"]):
            raise ValueError("retry captured stale original fixture")
        rows.append({"original_id":original["original_id"],"retry_id":current["id"],
            "source_status":current["status"],"fresh_source_slot":current.get("source_slot"),
            "complete":bool(samples),"costed":any(type(s["estimated_net"]) is int for s in samples),**SAFE})
    return {"policy":POLICY,"attempted":len(rows),"unattempted":0,"captured":len(captured),
        "complete_at_new_context":sum(r["complete"] for r in rows),
        "costed_at_new_context":sum(r["costed"] for r in rows),
        "positive_model":report["positive_modeled_candidates"],
        "independently_accepted":audit["independently_accepted"],
        "distinct_new_packets":len(packets),"source_sha256":source_hash,"report_sha256":report_hash,
        "audit_sha256":audit_hash,"rows":rows,"original_queue_coverage_modified":False,
        "net_profit_verified":False,**SAFE}
