"""Bind the newly authenticated primary topology without changing either queue.

Historical-only pools remain reauthentication hints. Current overlapping
pool records replace older hints only when venue/mints agree. The merged
inventory is not a single-slot snapshot and cannot authorize native prices.
"""
from collections import Counter
from pathlib import Path
from arb.m5_economic_campaign import SAFE,identity,primary_identity,validate_candidate_manifest
from arb.m5_economic_continuation import canonical_digest,validate_window_pool_topology
from arb.m5_replacement_topology import pool_index,safe
from arb.m5_retained_unpriced_recovery import load
from arb.m5_combined_replacement import bind_plan

POLICY="REPLACEMENT_REFRESHED_TOPOLOGY_HINT_UNION_V1"
CURRENT_RUN=49845862508
CURRENT_SHA={
    "economic-source-inventory.json":"3f2ba6b6adeae943432a35fe4d91b62651e5ee46cfbd95505877a0a271e7fd2a",
    "full-authenticated-pool-inventory.json":"bfb8f50546de1a359c1de030a6cb262b89f221b0297fa91410572f95c33f6eb9",
    "three-hop-inventory.json":"a903f0ec0c86e9026bf41839b9eeebe599c973b7a2de897d048480433dc8f3fd",
}
CURRENT_QUEUE_SHA="2353fecac5b608478fc220b7a4e685ca602fe69a9e5fc24202f95792e37c9875"


def merge_topology(historical,current):
    for r in (historical,current):
        pool_index(r)
    def indexed(r):
        return {p["pool"]:p for rows in r["authenticated_pools"].values() for p in rows}
    old,new=indexed(historical),indexed(current)
    overlap=set(old)&set(new)
    for key in overlap:
        a,b=old[key],new[key]
        if a["venue"]!=b["venue"] or set(a["mints"])!=set(b["mints"]):
            raise ValueError("conflicting pool identity across source inventories")
        if b["slot"]<a["slot"]:
            raise ValueError("current overlapping pool authentication older than historical hint")
    combined={**old,**new}
    pools={v:[] for v in current["authenticated_pools"]}
    for address,row in sorted(combined.items()):
        pools[row["venue"]].append(row)
    # This wrapper supplies only the discovery-hint interface consumed by
    # prepare(). No merged source slot or discovery/authentication result.
    readiness={"source":"READ_ONLY_MAINNET_BACKED_SURFPOOL",
        "source_pool_count_limit":None,"source_pool_per_venue_limit":None,
        "authenticated_pools":pools,"topology_hint_union_policy":POLICY,
        "single_context_snapshot":False,"fresh_direction_reauthentication_required":True,**SAFE}
    _,checked=pool_index(readiness)
    if len(checked)!=len(combined):
        raise ValueError("merged pool identity count differs")
    return readiness,{"historical_pool_count":len(old),"current_pool_count":len(new),
        "common_pool_count":len(overlap),"historical_only_pool_count":len(set(old)-set(new)),
        "current_only_pool_count":len(set(new)-set(old)),"combined_pool_count":len(combined),
        "new_pool_venues":dict(Counter(new[k]["venue"] for k in set(new)-set(old)))}


def classify_replacements(plan,source,primary,current):
    rows=plan["window"]["candidate_routes"]
    canonical=validate_candidate_manifest(source,primary)
    sampled={identity(r["legs"]):r["id"] for r in canonical}
    controls={primary_identity(r):r["id"] for r in primary}
    attempted={r["id"]:r["status"] for r in source["routes"]}
    _,pools=pool_index(current)
    known={(r["venue"],r["address"]):set(r["mints"]) for r in pools}
    result=[]
    for row in rows:
        key=identity(row["legs"])
        overlap=sampled.get(key);control=controls.get(key)
        absent=[i for i,e in enumerate(key) if known.get(e[:2])!=set(e[2:])]
        result.append({"replacement_id":row["id"],"hops":row["hops"],
            "current_primary_candidate_id":overlap,"current_primary_control_id":control,
            "current_primary_initial_capture_status":attempted.get(overlap),
            "legs_absent_from_current_topology":absent,
            "requires_fresh_reauthentication":True,"retained_for_capture":True,**SAFE})
    if len(result)!=len(rows) or len({r["replacement_id"] for r in result})!=len(rows):
        raise ValueError("replacement readiness population differs")
    return result


def bind_refreshed(root):
    p=Path(root)
    plan,historical,primary,selected=bind_plan(p)
    actual={}
    for name,expected in CURRENT_SHA.items():
        value,digest=load(p/"current"/name)
        if digest!=expected:
            raise ValueError("fresh primary readiness artifact digest differs: "+name)
        actual[name]=value
    source=actual["economic-source-inventory.json"]
    current=actual["full-authenticated-pool-inventory.json"]
    controls=actual["three-hop-inventory.json"]["routes"]
    safe(source)
    if (source["candidate_inventory_sha256"]!=CURRENT_QUEUE_SHA or source["candidate_count"]!=3305
            or source["source_pool_count"]!=2206 or len(source["routes"])!=342
            or source["source_captured"]!=307 or source["unattempted_candidates"]!=2963):
        raise ValueError("new primary initial window differs")
    readiness,counts=merge_topology(historical,current)
    rows=classify_replacements(plan,source,controls,current)
    _,pools=pool_index(readiness)
    validate_window_pool_topology(plan["window"],pools,primary)
    if (counts["combined_pool_count"]!=2321 or counts["common_pool_count"]!=2087
            or len(rows)!=656 or sum(r["current_primary_candidate_id"] is not None for r in rows)!=3
            or sum(bool(r["legs_absent_from_current_topology"]) for r in rows)!=65):
        raise ValueError("refreshed topology overlap differs")
    report={"policy":POLICY,"current_run":CURRENT_RUN,"current_artifact_sha256":CURRENT_SHA,
        "combined_plan_sha256":canonical_digest(plan),
        "candidate_inventory_sha256":plan["candidate_inventory_sha256"],
        "hint_union_sha256":canonical_digest(readiness),**counts,
        "replacement_count":len(rows),"unattempted_replacement_capture":len(rows),
        "current_queue_overlap":sum(r["current_primary_candidate_id"] is not None for r in rows),
        "current_control_overlap":sum(r["current_primary_control_id"] is not None for r in rows),
        "initial_primary_attempted_overlap":sum(r["current_primary_initial_capture_status"] is not None for r in rows),
        "replacement_routes_with_historical_only_legs":sum(bool(r["legs_absent_from_current_topology"]) for r in rows),
        "rows":rows,"fresh_source_capture":False,"original_queue_coverage_modified":False,
        "single_context_snapshot":False,"net_profit_verified":False,**SAFE}
    return (plan,readiness,primary,selected),report


def require_refreshed(root):
    binding,report=bind_refreshed(root)
    archived,_=load(Path(root)/"refreshed-topology.json")
    if archived!=report:
        raise ValueError("refreshed topology independent readiness differs")
    return binding
