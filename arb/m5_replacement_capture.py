"""End-to-end replacement capture, pricing and signed acceptance binding.

The planner's 355 novel cycles are not recovered economic quotes. This gate
keeps their complete source/pricing/signing partition distinct from parents.
"""
from pathlib import Path
from arb.m5_economic_campaign import SAFE,candidate_manifest,validate_candidate_manifest
from arb.m5_economic_continuation import (
    canonical_digest,validate_window_manifest,validate_window_pool_topology,
    audited_attempt_rows,progress_counts,FINAL_COVERAGE_POLICY)
from arb.m5_replacement_topology import POLICY,PINNED,pool_index,safe
from arb.m5_retained_unpriced_recovery import load

PLAN_SHA="e452ee1b30439be51c63ab3a37aaa51a7e0a562eb4bae9bc786377e095e3b967"
QUEUE_SHA="86379340371c99122bb2f23d2ce7ad6736380ee3a0a318724d5f6ed367497312"
COUNT=355
ACTIVE_PRIMARY_RUN=49845862508
TERMINAL_POLICY="REPLACEMENT_TOPOLOGY_FRESH_SOURCE_TERMINAL_V1"


def bind_plan(root):
    p=Path(root)
    plan,_=load(p/"plan/replacement-plan.json")
    proof,_=load(p/"plan/replacement-plan-audit.json")
    for r in (plan,proof):
        safe(r)
        if r.get("policy")!=POLICY or r.get("fresh_source_capture") is not False:
            raise ValueError("replacement plan identity differs")
    if (canonical_digest(plan)!=PLAN_SHA or proof.get("plan_sha256")!=PLAN_SHA
            or plan["candidate_inventory_sha256"]!=QUEUE_SHA
            or plan["replacement_count"]!=COUNT or proof["replacement_count"]!=COUNT
            or plan["parent_attempted"]!=756 or proof["parent_attempted"]!=756
            or plan["unattempted_parents"]!=0 or proof["unattempted_parents"]!=0
            or plan["unattempted_replacement_capture"]!=COUNT
            or proof["unattempted_replacement_capture"]!=COUNT
            or plan["original_queue_coverage_modified"] is not False):
        raise ValueError("replacement manifest or independent plan digest differs")
    readiness,h=load(p/"latest/full-authenticated-pool-inventory.json")
    primary,ph=load(p/"latest/three-hop-inventory.json")
    if (h!=PINNED["latest/full-authenticated-pool-inventory.json"]
            or ph!=PINNED["latest/three-hop-inventory.json"]):
        raise ValueError("replacement capture topology digest differs")
    _,pools=pool_index(readiness)
    rows=plan["window"]["candidate_routes"]
    canonical,digest=candidate_manifest(rows)
    if rows!=canonical or digest!=QUEUE_SHA or len(rows)!=COUNT:
        raise ValueError("replacement capture manifest differs")
    validate_window_manifest(plan["window"],rows)
    validate_window_pool_topology(plan["window"],pools,primary["routes"])
    selected={r["replacement_id"]:r for r in plan["attempts"] if r["replacement_id"] is not None}
    if set(selected)!={r["id"] for r in rows} or len(selected)!=COUNT:
        raise ValueError("replacement parent mapping differs")
    return plan,readiness,primary["routes"],selected


def terminal_packets(terminal):
    safe(terminal)
    if (terminal.get("policy")!=FINAL_COVERAGE_POLICY
            or terminal.get("coverage_complete") is not True
            or type(terminal.get("candidate_count")) is not int
            or terminal["candidate_count"]<=0
            or terminal["candidate_count"]!=terminal.get("attempted_candidates")
            or terminal.get("source_captured")!=terminal.get("pricing_attempted")
            or terminal.get("positive_model")!=terminal.get("signed_attempted")
            or any(terminal.get(k)!=0 for k in ("unattempted_candidates",
                "unattempted_pricing_candidates","unattempted_positive_candidates"))
            or terminal.get("net_profit_verified") is not False):
        raise ValueError("completed independent primary terminal required")
    packets=terminal.get("packet_signatures")
    if (not isinstance(packets,list) or any(not isinstance(p,str) or not p for p in packets)
            or len(packets)!=len(set(packets))):
        raise ValueError("invalid primary terminal packet partition")
    return set(packets)


def load_prior(root):
    p=Path(root)
    old,h=load(p/"original/economic-queue-terminal-coverage.json")
    latest,lh=load(p/"previous/economic-queue-terminal-coverage.json")
    active,ah=load(p/"active/economic-queue-terminal-coverage.json")
    signed,sh=load(p/"signed/primary-recovered-audit.json")
    retry,rh=load(p/"retry/retry-plan.json")
    if (h!="2359e4be06407f360aeb2e119c81551b1259796922d5c1d24cc40f08c8e50813"
            or lh!="757e20f96e0885a93d96590c4408b00483489a775037894fc147e3cbb11079a2"
            or sh!="00d44aa1c989ef454b5a9ed0f4dee58bc90d3390f18dff97edd185749996c7bf"
            or rh!=PINNED["retry/retry-plan.json"]):
        raise ValueError("historical prior packet evidence digest differs")
    packets=terminal_packets(old)|terminal_packets(latest)|terminal_packets(active)
    safe(signed)
    if (signed.get("control")!="LATEST_PRIMARY_RECOVERED_SIGNED_CONTROL_V1"
            or signed.get("native_recovery_gate") is not True
            or signed.get("attempted")!=2 or signed.get("independently_accepted")!=2
            or signed.get("unattempted_recovery_controls")!=0
            or set(signed.get("accepted_ids",[]))!={"EC-00385","EC-00960"}
            or len(set(signed["new_packets"]))!=4):
        raise ValueError("prior signed recovery evidence differs")
    packets.update(signed["new_packets"])
    packets.update(retry["prior_recovery_packets"])
    return packets,{"original_terminal_sha256":h,"previous_terminal_sha256":lh,
                    "active_primary_terminal_sha256":ah,"signed_recovery_audit_sha256":sh}


def audit_capture(root):
    p=Path(root)
    return audit_bound_capture(p,bind_plan(p),plan_sha=PLAN_SHA,terminal_policy=TERMINAL_POLICY)


def audit_bound_capture(root,binding,*,plan_sha,terminal_policy,prior_loader=load_prior):
    """Common independently rechecked acceptance gate for a pinned route manifest."""
    p=Path(root)
    plan,_,primary,selected=binding
    count=len(plan["window"]["candidate_routes"])
    queue_sha=plan["window"]["window_candidate_inventory_sha256"]
    if canonical_digest(plan)!=plan_sha or len(selected)!=count:
        raise ValueError("replacement bound plan changed")
    prior,prior_hashes=prior_loader(p)
    source,source_hash=load(p/"source/economic-source-inventory.json")
    report,report_hash=load(p/"results/economic-offline-report.json")
    independent,audit_hash=load(p/"results/economic-independent-audit.json")
    validate_candidate_manifest(source,primary)
    if (source["continuation_window"]!=plan["window"] or source["candidate_count"]!=count
            or source["candidate_inventory_sha256"]!=queue_sha or len(source["routes"])!=count
            or source["unattempted_candidates"]!=0):
        raise ValueError("replacement source workload incomplete or differs")
    rows,packets=audited_attempt_rows(source,report,independent,
        global_rows=plan["window"]["candidate_routes"],source_sha256=source_hash,report_sha256=report_hash)
    counts=progress_counts(rows,count)
    if any(counts[k] for k in ("unattempted_candidates","unattempted_pricing_candidates","unattempted_positive_candidates")):
        raise ValueError("replacement workload incomplete")
    if packets&prior:
        raise ValueError("replacement signature collides with prior audited partition")
    for r in rows:
        parent=selected[r["id"]]
        if r["status"]=="SOURCE_CAPTURED" and (
                r["source_slot"]<=parent["source_slot"] or r["fixture_sha256"]==parent["fixture_sha256"]):
            raise ValueError("replacement source context not newer than retained parent")
        r.update(parent_retry_id=parent["retry_id"],parent_original_id=parent["original_id"],
            **({"replacement_stage":parent["stage"],"stage_local_id":parent["stage_local_id"]}
               if "stage" in parent else {}))
    return {"policy":terminal_policy,"candidate_count":count,
        "candidate_inventory_sha256":queue_sha,"plan_sha256":plan_sha,
        "source_sha256":source_hash,"report_sha256":report_hash,"audit_sha256":audit_hash,
        "prior_evidence":prior_hashes,"prior_distinct_packets":len(prior),
        "distinct_new_packets":len(packets),"rows":rows,**counts,
        "coverage_complete":True,"fresh_source_capture":True,
        "original_queue_coverage_modified":False,"net_profit_verified":False,**SAFE}
