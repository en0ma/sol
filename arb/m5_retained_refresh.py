"""Fresh source retry of the exact retained unpriced population, separate campaign."""
import hashlib,json
from pathlib import Path
from arb.m5_economic_campaign import SAFE,candidate_manifest,validate_candidate_manifest,validate_source_inventory,pricing_coverage,verified_economic_packet_partition,_write
from arb.m5_economic_continuation import canonical_digest,validate_window_manifest,CONTINUATION_ORDER
from arb.m5_retained_unpriced_recovery import load,TERMINAL_SHA
from arb.meteora_dlmm_bin_quote import SDK_ZERO_OUTPUT_STEP_POLICY
from arb.whirlpool_ticks import SPARSE_ZERO_RANGE_POLICY

POLICY="RETAINED_836_NEW_CONTEXT_RECAPTURE_V2"
FRESH_PRIMARY_TERMINAL_SHA="757e20f96e0885a93d96590c4408b00483489a775037894fc147e3cbb11079a2"
FRESH_PRIMARY_RUN=49712922465


def require_completed_primary(path):
    terminal,digest=load(path)
    if (digest!=FRESH_PRIMARY_TERMINAL_SHA or terminal.get("coverage_complete") is not True
            or terminal.get("candidate_count")!=3235 or terminal.get("attempted_candidates")!=3235
            or any(terminal.get(k)!=0 for k in ("unattempted_candidates","unattempted_pricing_candidates","unattempted_positive_candidates"))
            or any(terminal.get(k) is not False for k in (*SAFE,"net_profit_verified"))
            or terminal.get("independently_accepted")!=7 or len(set(terminal["packet_signatures"]))!=14):
        raise ValueError("fresh retry requires completed independent primary terminal proof")
    return terminal
WINDOW_HASHES=("897b29555177fb643657d30a8044cbe728e8c405a024361960134bbd543e4a1c","1c2d316a8eefc8fd587450d61145e9671ef292e04d5cff2b644316aac89811d5","392ecb9edb54cf1ffb9ded139642b244727f7b88f9504b2f616d326450d32fc2","c36faaf3d9d0e1bbb75a8fe42e7506499ee33ac7728aab9eb59d9e793a6f58e2","7341536de79e67a47ca9316c207adbeeddb8a9cc6401695cb03137f19ab4ffd2")
SIGNED_HASHES=("8fde64dd7d0eb8803ab0505ab83aacf3d6c6507341f2615d5af87f9256aba10e","ea1b3adf3ee0234063971d66cd9ef2f52e509e886652e3fd1458485e2ba3b934")
RECOVERED_IDS=("EC-00937","EC-02134")
COUNTS=(222,872,856,863,320)


def build_plan(base_path,terminal_path,replay_paths,primary_rows,*,signed_paths):
    if len(signed_paths)!=2:
        raise ValueError("both signed sparse acceptance artifacts required")
    prior_recovery_packets=set()
    for path,expected_hash,rid in zip(signed_paths,SIGNED_HASHES,RECOVERED_IDS):
        signed,digest=load(path)
        if (digest!=expected_hash or signed["attempted"]!=1 or signed["independently_accepted"]!=1
                or signed["exact_native_parity"]!=1 or len(signed["rows"])!=1
                or signed["rows"][0]["id"]!=rid or signed["rows"][0]["exact_native_parity"] is not True
                or any(signed.get(k) is not False for k in SAFE)):
            raise ValueError("sparse signed recovery identity differs")
        if len(signed["new_packets"])!=2 or prior_recovery_packets.intersection(signed["new_packets"]):
            raise ValueError("sparse recovery packet partition differs")
        prior_recovery_packets.update(signed["new_packets"])
    base,base_hash=load(base_path);terminal,terminal_hash=load(terminal_path)
    validate_candidate_manifest(base,primary_rows)
    if (terminal_hash!=TERMINAL_SHA or terminal["parent_source_inventory_sha256"]!=base_hash
            or terminal["parent_candidate_inventory_sha256"]!=base["candidate_inventory_sha256"]
            or terminal["coverage_complete"] is not True or terminal["unattempted_candidates"]!=0
            or len(replay_paths)!=5):
        raise ValueError("retry original campaign identity differs")
    originals={r["id"]:r for r in base["candidate_routes"]}
    missing=[];seen=set();complete=0;recovered=[]
    for i,path in enumerate(replay_paths):
        window,digest=load(path)
        if (digest!=WINDOW_HASHES[i] or window["window"]!=i or len(window["rows"])!=COUNTS[i]
                or window["experiment"]!="orca_sparse" or window["step_policy"]!=SPARSE_ZERO_RANGE_POLICY
                or any(window.get(k) is not False for k in (*SAFE,"net_profit_verified"))):
            raise ValueError("retry retained replay identity differs")
        for row in window["rows"]:
            rid=row["id"];original=originals[rid]
            if rid in seen or row["hops"]!=original["hops"] or any(row.get(k) is not False for k in SAFE):
                raise ValueError("retry retained route identity differs")
            seen.add(rid)
            if row["lost_complete_amounts"] or row["changed_complete_amounts"]:
                raise ValueError("sparse replay regression in retry source")
            if row["experiment"]["complete"]:
                complete+=1
                if not row["baseline"]["complete"]:
                    recovered.append(rid)
            else:
                missing.append((original,row,i))
    if (len(seen),complete,len(missing))!=(3133,2297,836) or tuple(recovered)!=RECOVERED_IDS:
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
        "replay_window_sha256":list(WINDOW_HASHES),"candidate_count":836,"mapping":mapping,
        "accepted_sparse_recoveries":list(RECOVERED_IDS),"accepted_sparse_audit_sha256":list(SIGNED_HASHES),
        "prior_recovery_packets":sorted(prior_recovery_packets),
        "window":window,"original_queue_coverage_modified":False,
        "fresh_source_capture":False,"net_profit_verified":False,**SAFE}


def audit_retry(plan,source_path,report_path,audit_path,terminal_path,*,fresh_primary_terminal_path):
    fresh_primary=require_completed_primary(fresh_primary_terminal_path)
    source,source_hash=load(source_path);report,report_hash=load(report_path);audit,audit_hash=load(audit_path)
    terminal,terminal_hash=load(terminal_path)
    if (plan["policy"]!=POLICY or terminal_hash!=TERMINAL_SHA
            or source.get("continuation_window")!=plan["window"]
            or source["candidate_routes"]!=[r["route"] for r in plan["mapping"]]
            or len(source["routes"])!=836 or source["unattempted_candidates"]!=0
            or report["source_inventory_sha256"]!=source_hash
            or audit["offline_report_sha256"]!=report_hash
            or audit["source_inventory_sha256"]!=source_hash
            or report.get("dlmm_bin_policy")!=SDK_ZERO_OUTPUT_STEP_POLICY
            or audit.get("dlmm_bin_policy")!=SDK_ZERO_OUTPUT_STEP_POLICY
            or report.get("orca_sparse_policy")!=SPARSE_ZERO_RANGE_POLICY
            or audit.get("orca_sparse_policy")!=SPARSE_ZERO_RANGE_POLICY
            or any(any(r.get(k) is not False for k in SAFE) for r in (plan,source,report,audit))):
        raise ValueError("retry source or independent audit identity differs")
    captured=validate_source_inventory(source)
    coverage=pricing_coverage(captured,report["pricing_rows"])
    if any(report.get(k)!=v for k,v in coverage.items()) or report["unattempted_pricing_candidates"] or report["unattempted_positive_candidates"]:
        raise ValueError("retry pricing/signing coverage incomplete")
    packets=verified_economic_packet_partition(report,audit)
    if packets&(set(terminal["packet_signatures"])|set(plan["prior_recovery_packets"])|set(fresh_primary["packet_signatures"])):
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
            "fresh_fixture_sha256":current.get("fixture_sha256"),"fresh_manifest_sha256":current.get("manifest_sha256"),
            "hops":original["hops"],
            "complete":bool(samples),"costed":any(type(s["estimated_net"]) is int for s in samples),**SAFE})
    return {"policy":POLICY,"attempted":len(rows),"unattempted":0,"captured":len(captured),
        "complete_at_new_context":sum(r["complete"] for r in rows),
        "costed_at_new_context":sum(r["costed"] for r in rows),
        "positive_model":report["positive_modeled_candidates"],
        "independently_accepted":audit["independently_accepted"],
        "distinct_new_packets":len(packets),"source_sha256":source_hash,"report_sha256":report_hash,
        "fresh_primary_terminal_sha256":FRESH_PRIMARY_TERMINAL_SHA,
        "fresh_primary_packet_partition_checked":True,
        "audit_sha256":audit_hash,"rows":rows,"original_queue_coverage_modified":False,
        "net_profit_verified":False,**SAFE}
