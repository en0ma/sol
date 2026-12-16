"""Second-stage bounded graph rerouting for unpriced retained parents.

Unlike fixed mint-path substitution, this uses the existing 2–6-hop graph
engine to change intermediate mints while preserving start mint and hop
count. Historical observations only prioritize directions; no pool filter.
The existing 355 candidates are immutable and never reselected.
"""
from collections import Counter, defaultdict
from pathlib import Path
from arb.m5_economic_campaign import SAFE,candidate_manifest,identity,primary_identity
from arb.m5_economic_continuation import (
    CONTINUATION_ORDER,canonical_digest,validate_window_manifest,validate_window_pool_topology)
from arb.m5_replacement_topology import PINNED,observations,pool_index,safe
from arb.m5_replacement_capture import bind_plan,PLAN_SHA,COUNT
from arb.m5_retained_unpriced_recovery import load
from arb.opportunity_graph import cycles

POLICY="RETAINED_UNRESOLVED_PARENT_ALTERNATE_MINT_PATH_V1"
EDGE_BUDGET=60000
CYCLE_BUDGET=128


def graph_key(path):
    return tuple(e[:3] for e in path)


def priority(failed,empty,successful):
    # Observed successful complete routes break ties between otherwise
    # comparable historical directions. Unknown is not a failure.
    return {e:(int(empty[e]>0),empty[e],failed[e])
            for e in set(failed)|set(empty)|set(successful)}


def choose(parent,routes,excluded,used,failed,empty,successful):
    old=parent["legs"]
    bad={old[i] for i in parent["blocked_legs"]}
    zeros={old[i] for i in parent["empty_legs"]}
    eligible=[]
    for route in routes:
        path=identity(route["legs"])
        if (route["start_mint"]!=parent["start_mint"] or route["hops"]!=parent["hops"]
                or len(path)!=len(old) or path[0][2]!=path[-1][3]
                or len({e[1] for e in path})!=len(path)
                or any(a[3]!=b[2] for a,b in zip(path,path[1:]))):
            raise ValueError("replacement graph returned malformed route")
        if path in excluded or path==old or (bad and bad<=set(path)):
            continue
        score=(sum(e in zeros for e in path),sum(e in bad for e in path),
               sum(empty[e]>0 for e in path),sum(empty[e] for e in path),
               sum(failed[e] for e in path),sum(used[e] for e in path),
               -sum(successful[e] for e in path),-sum(e in old for e in path),path)
        eligible.append((score,path))
    return min(eligible)[1] if eligible else None


def reroute(pools,parents,excluded,failed,empty,successful):
    groups=defaultdict(list)
    for parent in parents:
        groups[parent["hops"],parent["start_mint"]].append(parent)
    if len({p["retry_id"] for p in parents})!=len(parents):
        raise ValueError("duplicate unresolved parent")
    used=Counter();attempts=[];chosen=[];searches=[]
    directed=priority(failed,empty,successful)
    # Graph search uses the same verified pool list for each hop count.
    # No filtering by observed empty direction or venue.
    graph_pools=[{**p,"verified":True} for p in pools]
    for hops in range(2,7):
        anchors=sorted(m for h,m in groups if h==hops)
        if not anchors:
            continue
        # The exclusion set is fixed for the duration of this stream.
        # Earlier groups cannot duplicate later groups (anchor/hops differ).
        old_keys=frozenset(graph_key(k) for k in excluded)
        stream=cycles(graph_pools,anchors=anchors,anchor_order=anchors,min_hops=hops,
            max_hops=hops,max_cycles=CYCLE_BUDGET,max_edge_visits=EDGE_BUDGET,
            maximum_pools=None,per_anchor=True,truncate=True,direction_priority=directed,
            excluded_cycle_identities=old_keys)
        visited=set()
        for anchor,routes,stats in stream:
            if anchor in visited or (hops,anchor) not in groups:
                raise ValueError("replacement anchor search partition differs")
            visited.add(anchor)
            searches.append({"start_mint":anchor,"hops":hops,**stats})
            for parent in sorted(groups[hops,anchor],key=lambda r:(not bool(r["empty_legs"]),r["retry_id"])):
                path=choose(parent,routes,excluded,used,failed,empty,successful)
                row={k:v for k,v in parent.items() if k!="legs"}
                row.update(replacement_id=None,search_stop_reason=stats["stop_reason"],
                    returned_novel_cycles=len(routes),edge_visits=stats["edge_visits"],**SAFE)
                if path is None:
                    row["status"]="NO_NOVEL_GRAPH_ALTERNATIVE_IN_BOUNDED_SEARCH" if stats["stop_reason"] else "NO_NOVEL_GRAPH_ALTERNATIVE_IN_INDEX"
                else:
                    row["status"]="GRAPH_ALTERNATIVE_SELECTED"
                    row["replacement_id"]="EC-%05d"%len(chosen)
                    row["changed_intermediate_mint_path"]=[e[3] for e in path]!=[e[3] for e in parent["legs"]]
                    row["replaced_empty_legs"]=sum(parent["legs"][i] not in path for i in parent["empty_legs"])
                    row["remaining_historical_empty_directions"]=sum(empty[e]>0 for e in path)
                    chosen.append({"hops":hops,"start_mint":anchor,
                        "legs":[dict(zip(("venue","pool","input","output"),e)) for e in path],**SAFE})
                    excluded.add(path);used.update(path)
                attempts.append(row)
        if visited!=set(anchors):
            raise ValueError("unattempted replacement anchor")
    if len(attempts)!=len(parents):
        raise ValueError("unattempted unresolved parent")
    return chosen,attempts,searches


def build(root):
    p=Path(root)
    first,readiness,primary,_=bind_plan(p)
    data={}
    for name,digest in PINNED.items():
        value,actual=load(p/name)
        if actual!=digest:
            raise ValueError("reroute source digest differs: "+name)
        data[name]=value
    old=data["retry/economic-source-inventory.json"]
    latest=data["latest/economic-source-inventory.json"]
    retry=data["retry/retry-plan.json"]
    blocked,failed,empty,successful=observations(retry,data["report/economic-offline-report.json"],
        data["replay/dlmm-partial-fill.json"])
    lookup={r["retry_id"]:r for r in first["attempts"]}
    if set(lookup)!={r["retry_id"] for r in blocked} or len(lookup)!=756:
        raise ValueError("reroute parent partition differs")
    parents=[{**r,"first_stage_status":lookup[r["retry_id"]]["status"]} for r in blocked
             if lookup[r["retry_id"]]["replacement_id"] is None]
    if len(parents)!=401 or first["replacement_count"]!=COUNT:
        raise ValueError("reroute unresolved parent population differs")
    _,pools=pool_index(readiness)
    excluded={identity(r["legs"]) for b in (old,latest) for r in b["candidate_routes"]}
    excluded.update(primary_identity(r) for r in (*data["retry/three-hop-inventory.json"]["routes"],*primary))
    excluded.update(identity(r["route"]["legs"]) for r in retry["mapping"])
    excluded.update(identity(r["legs"]) for r in first["window"]["candidate_routes"])
    chosen,attempts,searches=reroute(pools,parents,excluded,failed,empty,successful)
    routes,digest=candidate_manifest(chosen)
    window=None
    if routes:
        window={"policy":CONTINUATION_ORDER,"parent_source_inventory_sha256":PINNED["latest/economic-source-inventory.json"],
            "parent_candidate_inventory_sha256":digest,"previous_progress_sha256":canonical_digest(attempts),
            "parent_candidate_count":len(routes),"start_offset":0,"stop_offset":len(routes),
            "global_candidate_ids":[r["id"] for r in routes],"candidate_routes":routes,
            "window_candidate_inventory_sha256":digest,**SAFE}
        validate_window_manifest(window,routes)
        validate_window_pool_topology(window,pools,primary)
    return {"policy":POLICY,"first_plan_sha256":PLAN_SHA,"pool_count":len(pools),
        "parent_attempted":len(attempts),"unattempted_parents":0,
        "new_alternatives":len(routes),"first_alternatives":COUNT,
        "combined_distinct_alternatives":COUNT+len(routes),
        "candidate_inventory_sha256":digest,"source_capture_attempted":0,
        "unattempted_replacement_capture":len(routes),
        "changed_intermediate_mint_paths":sum(r.get("changed_intermediate_mint_path",False) for r in attempts),
        "replaced_empty_legs":sum(r.get("replaced_empty_legs",0) for r in attempts),
        "by_hops":{str(h):sum(r["hops"]==h for r in routes) for h in range(2,7)},
        "dispositions":dict(Counter(r["status"] for r in attempts)),
        "by_first_disposition":{s:{"attempted":sum(r["first_stage_status"]==s for r in attempts),
            "selected":sum(r["first_stage_status"]==s and r["replacement_id"] is not None for r in attempts)}
            for s in sorted({r["first_stage_status"] for r in attempts})},
        "anchor_searches":len(searches),"truncated_anchor_searches":sum(not s["complete"] for s in searches),
        "edge_visits":sum(s["edge_visits"] for s in searches),
        "previously_sampled_cycles_skipped":sum(s["previously_sampled_cycles_skipped"] for s in searches),
        "attempts":attempts,"searches":searches,"window":window,
        "fresh_source_capture":False,"original_queue_coverage_modified":False,
        "net_profit_verified":False,**SAFE}


def audit(root,plan):
    if build(root)!=plan:
        raise ValueError("independent reroute reconstruction differs")
    return {"policy":POLICY,"plan_sha256":canonical_digest(plan),
        "parent_attempted":plan["parent_attempted"],"new_alternatives":plan["new_alternatives"],
        "unattempted_parents":0,"unattempted_replacement_capture":plan["new_alternatives"],
        "fresh_source_capture":False,"net_profit_verified":False,**SAFE}
