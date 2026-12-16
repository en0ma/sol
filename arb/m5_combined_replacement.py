"""Combine independently reconstructed alternate-route manifests without renumbering parents."""
from pathlib import Path
from collections import Counter
from arb.m5_economic_campaign import SAFE,candidate_manifest,identity
from arb.m5_economic_continuation import (
    CONTINUATION_ORDER,canonical_digest,validate_window_manifest,validate_window_pool_topology)
from arb.m5_replacement_topology import PINNED,pool_index,safe
from arb.m5_replacement_capture import (
    bind_plan as bind_first,PLAN_SHA as FIRST_SHA,COUNT as FIRST_COUNT,
    audit_bound_capture,load_prior as load_base_prior)
from arb.m5_replacement_reroute import POLICY as SECOND_POLICY
from arb.m5_retained_unpriced_recovery import load
from arb.m5_primary_recovered_controls import prior_packets

POLICY="COMBINED_RETAINED_ALTERNATIVE_CAPTURE_V1"
TERMINAL_POLICY="COMBINED_RETAINED_ALTERNATIVE_TERMINAL_V1"
SECOND_SHA="de228823191e8c36bb980b15c4af3e91ed15b4a0b6aa432c8b8ee01f5bd6d42f"
SECOND_QUEUE_SHA="5622edc0a7b2435872e986931c75baa6a97be006f5714c4cc11ecca7822b90be"
SECOND_COUNT=301
COUNT=656
HOPS={"2":51,"3":108,"4":147,"5":203,"6":147}


def combine(first,second):
    """Bind one disposition per original parent and globally canonical route IDs."""
    for p in (first,second):
        safe(p)
        if p.get("fresh_source_capture") is not False or p.get("original_queue_coverage_modified") is not False:
            raise ValueError("replacement plan cannot contain fresh or modified coverage")
    first_parents={r["retry_id"]:r for r in first["attempts"]}
    second_parents={r["retry_id"]:r for r in second["attempts"]}
    if len(first_parents)!=len(first["attempts"]) or len(second_parents)!=len(second["attempts"]):
        raise ValueError("duplicate replacement parent")
    unresolved={k for k,r in first_parents.items() if r["replacement_id"] is None}
    if unresolved!=set(second_parents):
        raise ValueError("second plan does not cover exactly unresolved parents")
    for rid,r in second_parents.items():
        old=first_parents[rid]
        for key in ("original_id","source_slot","fixture_sha256","manifest_sha256","hops","start_mint","blocked_legs","empty_legs"):
            if old[key]!=r[key]:
                raise ValueError("replacement parent identity differs between stages")
        if r["first_stage_status"]!=old["status"]:
            raise ValueError("replacement parent first-stage disposition differs")
    rows=[];mapping=[];seen=set();parents=set()
    for stage,p in (("fixed_mint_path",first),("graph_reroute",second)):
        window=p["window"];local=window["candidate_routes"]
        validate_window_manifest(window,local)
        selected={r["replacement_id"]:r for r in p["attempts"] if r["replacement_id"] is not None}
        if len(selected)!=len(local) or set(selected)!={r["id"] for r in local}:
            raise ValueError("replacement stage mapping differs")
        for row in local:
            parent=selected[row["id"]]
            safe(parent);safe(row)
            if (parent["retry_id"] in parents or identity(row["legs"]) in seen
                    or parent["hops"]!=row["hops"] or parent["start_mint"]!=row["start_mint"]):
                raise ValueError("duplicate route/parent or replacement denomination differs")
            parents.add(parent["retry_id"]);seen.add(identity(row["legs"]))
            mapping.append({"replacement_id":"EC-%05d"%len(rows),"stage":stage,
                "stage_local_id":row["id"],"retry_id":parent["retry_id"],
                "original_id":parent["original_id"],"source_slot":parent["source_slot"],
                "fixture_sha256":parent["fixture_sha256"],"manifest_sha256":parent["manifest_sha256"],
                "hops":row["hops"],"start_mint":row["start_mint"],
                "stage_route_sha256":canonical_digest(row),**SAFE})
            rows.append(row)
    canonical,digest=candidate_manifest(rows)
    for r,m,old in zip(canonical,mapping,rows):
        if r["id"]!=m["replacement_id"] or identity(r["legs"])!=identity(old["legs"]):
            raise ValueError("combined global route ordering differs")
    unresolved_rows=[{"retry_id":rid,"original_id":first_parents[rid]["original_id"],
        "first_stage_status":first_parents[rid]["status"],"second_stage_status":second_parents[rid]["status"],**SAFE}
        for rid in sorted(set(first_parents)-parents)]
    window={"policy":CONTINUATION_ORDER,
        "parent_source_inventory_sha256":PINNED["latest/economic-source-inventory.json"],
        "parent_candidate_inventory_sha256":digest,"previous_progress_sha256":canonical_digest(mapping),
        "parent_candidate_count":len(canonical),"start_offset":0,"stop_offset":len(canonical),
        "global_candidate_ids":[r["id"] for r in canonical],"candidate_routes":canonical,
        "window_candidate_inventory_sha256":digest,**SAFE}
    validate_window_manifest(window,canonical)
    return window,mapping,unresolved_rows


def bind_plan(root):
    p=Path(root)
    first,readiness,primary,_=bind_first(p)
    second,_=load(p/"reroute/reroute-plan.json")
    proof,_=load(p/"reroute/reroute-plan-audit.json")
    safe(second);safe(proof)
    if (canonical_digest(second)!=SECOND_SHA or proof["plan_sha256"]!=SECOND_SHA
            or second["policy"]!=SECOND_POLICY or proof["policy"]!=SECOND_POLICY
            or second["first_plan_sha256"]!=FIRST_SHA
            or second["candidate_inventory_sha256"]!=SECOND_QUEUE_SHA
            or second["parent_attempted"]!=401 or proof["parent_attempted"]!=401
            or second["unattempted_parents"]!=0 or proof["unattempted_parents"]!=0
            or second["new_alternatives"]!=SECOND_COUNT or proof["new_alternatives"]!=SECOND_COUNT
            or second["unattempted_replacement_capture"]!=SECOND_COUNT
            or proof["unattempted_replacement_capture"]!=SECOND_COUNT
            or proof["fresh_source_capture"] is not False):
        raise ValueError("reroute manifest or independent proof digest differs")
    window,mapping,unresolved=combine(first,second)
    rows=window["candidate_routes"]
    by_hops=dict(Counter(str(r["hops"]) for r in rows))
    if len(rows)!=COUNT or len(unresolved)!=100 or by_hops!=HOPS:
        raise ValueError("combined replacement population differs")
    _,pools=pool_index(readiness)
    validate_window_pool_topology(window,pools,primary)
    plan={"policy":POLICY,"first_plan_sha256":FIRST_SHA,"second_plan_sha256":SECOND_SHA,
        "candidate_inventory_sha256":window["window_candidate_inventory_sha256"],
        "candidate_count":COUNT,"parent_attempted":756,"unattempted_parents":0,
        "by_hops":by_hops,"stage_counts":{"fixed_mint_path":FIRST_COUNT,"graph_reroute":SECOND_COUNT},
        "source_capture_attempted":0,"unattempted_replacement_capture":COUNT,
        "fresh_source_capture":False,"original_queue_coverage_modified":False,
        "unresolved_parents":unresolved,"mapping":mapping,"window":window,
        "net_profit_verified":False,**SAFE}
    return plan,readiness,primary,{r["replacement_id"]:r for r in mapping}


def verify_prior_recoveries(root):
    p=Path(root)
    latest,_=load(p/"previous/economic-queue-terminal-coverage.json")
    paths=[p/"prior"/name/"audit.json" for name in (
        "sdk-recovered-audit-2","sdk-recovered-audit-4",
        "sparse-recovered-audit-1","sparse-recovered-audit-3")]
    old=prior_packets(latest,p/"original/economic-queue-terminal-coverage.json",paths)
    if len(old)!=32:
        raise ValueError("prior four recovery audits differ")
    return old


def load_prior(root):
    packets,hashes=load_base_prior(root)
    historic=verify_prior_recoveries(root)
    return packets|historic,{**hashes,"prior_four_recovery_audits_rechecked":True}


def audit_capture(root):
    binding=bind_plan(root)
    plan=binding[0]
    from arb.m5_replacement_preflight import load_prior as authorized_prior
    r=audit_bound_capture(root,binding,plan_sha=canonical_digest(plan),
        terminal_policy=TERMINAL_POLICY,prior_loader=authorized_prior)
    stages={}
    for stage in plan["stage_counts"]:
        rows=[row for row in r["rows"] if row["replacement_stage"]==stage]
        if len(rows)!=plan["stage_counts"][stage]:
            raise ValueError("replacement terminal stage partition differs")
        from arb.m5_economic_continuation import progress_counts
        stages[stage]=progress_counts(rows,plan["stage_counts"][stage])
    return {**r,"stage_coverage":stages,"unresolved_parent_topology":len(plan["unresolved_parents"])}
