"""Separate source-recapture queue of alternate routes for failed retained cycles.

A retained empty direction is a historical scheduling hint, not a live pool
exclusion. All seven authenticated venue inventories are indexed. Keep the
start mint, ordered token path and hop count while substituting pool edges.
No previous source, pricing, or signing coverage is changed by this planner.
"""
from collections import Counter, defaultdict
from pathlib import Path
from arb.m5_economic_campaign import (
    SAFE, candidate_manifest, identity, primary_identity, validate_candidate_manifest)
from arb.m5_economic_continuation import (
    CONTINUATION_ORDER, canonical_digest, validate_window_manifest,
    validate_window_pool_topology)
from arb.m5_retained_unpriced_recovery import load

POLICY="RETAINED_FAILED_LEG_ALTERNATE_TOPOLOGY_V1"
MAX_FRONTIER=48
MAX_OPTIONS=64
PINNED={
    "retry/retry-plan.json":"ab101f9d5ea85596678e30623b047a3371e5af741b75ef405d1e0a71aa6ac66c",
    "retry/economic-source-inventory.json":"3caf815c3b46be2fa07cacb7d9d397021ad28575a8b068224abc3032ba8e708b",
    "retry/three-hop-inventory.json":"49fd001c3d4c856d5fde3a0ccfac95700daeaa9692997bda8f9a1235d6c89bdc",
    "latest/economic-source-inventory.json":"0a86ce44c037e4b7c7c0da72ffc6d3369d258363baa3597be5f1cc58416b3120",
    "latest/full-authenticated-pool-inventory.json":"1f8254c782d6c3b48d4c2f3abac30d4fbfa070ee0dd627e87186be7e49bdd56e",
    "latest/three-hop-inventory.json":"087ee5e406403b8588f60a410ad69ae077c36079c77b4d2e64925df2053b3ed4",
    "replay/dlmm-partial-fill.json":"be7742c6d202172fdb8e40f19ae6b5ac68236c3d30b47417cd10be64ba5a2966",
    "report/economic-offline-report.json":"eb575566c1e99aa887eb18b660d351e245f4cee2ceb5b7e1e57fd13627f2968e",
}


def safe(row):
    if not isinstance(row,dict) or any(row.get(k) is not False for k in SAFE):
        raise ValueError("unsafe replacement topology evidence")


def pool_index(readiness):
    from arb.m5_seven_venue_route_scan import ORDER
    safe(readiness)
    if (readiness.get("source")!="READ_ONLY_MAINNET_BACKED_SURFPOOL"
            or readiness.get("source_pool_count_limit") is not None
            or readiness.get("source_pool_per_venue_limit") is not None
            or set(readiness["authenticated_pools"])!=set(ORDER)):
        raise ValueError("unrestricted seven-venue topology required")
    pairs=defaultdict(list);pools=[];seen=set()
    for venue,records in readiness["authenticated_pools"].items():
        for row in records:
            safe(row)
            address=row["pool"];mints=row["mints"]
            if (row["venue"]!=venue or row.get("authenticated") is not True
                    or type(row["slot"]) is not int or row["slot"]<0
                    or not isinstance(address,str) or not address
                    or len(mints)!=2 or len(set(mints))!=2
                    or any(not isinstance(m,str) or not m for m in mints)
                    or address in seen):
                raise ValueError("invalid authenticated replacement pool")
            seen.add(address)
            pools.append({"venue":venue,"address":address,"mints":mints})
            for a,b in (mints,mints[::-1]):
                pairs[a,b].append((venue,address,a,b))
    for edges in pairs.values():
        edges.sort()
    return pairs,pools


def observations(retry,report,replay):
    """Exact retry row binding, separate local failures from whole route status."""
    for r in (retry,report,replay):
        safe(r)
    mapping=retry["mapping"]
    if (len(mapping)!=836 or retry["candidate_count"]!=836
            or replay["attempted"]!=799 or replay["unattempted"]!=0
            or replay["baseline_complete"]!=43 or replay["candidate_complete"]!=43
            or not replay["native_nonregression"] or replay["recovered_routes"]
            or replay["source_sha256"]!=report["source_inventory_sha256"]
            or replay["report_sha256"]!=PINNED["report/economic-offline-report.json"]
            or report["unattempted_pricing_candidates"]!=0
            or report["unattempted_positive_candidates"]!=0):
        raise ValueError("retained replacement evidence partition differs")
    lookup={r["retry_id"]:r for r in mapping}
    if len(lookup)!=836:
        raise ValueError("duplicate retry identity")
    blocked=[];direction_counts=Counter();empty_counts=Counter();positive_counts=Counter()
    rows=report["pricing_rows"];comparison=replay["rows"]
    if len(rows)!=799 or len(comparison)!=799:
        raise ValueError("retained comparison coverage differs")
    seen=set()
    for row,comp in zip(rows,comparison):
        safe(row);safe(comp)
        rid=row["id"]
        if rid in seen or rid not in lookup or rid!=comp["id"]:
            raise ValueError("retained replacement route order differs")
        seen.add(rid)
        if (any(row[k]!=comp[k] for k in ("source_slot","fixture_sha256","manifest_sha256","hops"))
                or any(row[k]!=lookup[rid]["route"][k] for k in ("legs","hops","start_mint"))):
            raise ValueError("retained replacement route source differs")
        key=identity(row["legs"])
        samples=row["size_plan"]["samples"]
        full=any(s["status"]=="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY" for s in samples)
        if full!=comp["baseline"]["complete"] or full!=comp["candidate"]["complete"]:
            raise ValueError("retained replacement native coverage differs")
        fail=Counter()
        for s in samples:
            p=s.get("blocked_native_prefix")
            if p is None:
                continue
            safe(p);i=p["completed_legs"]
            if (type(i) is not int or not 0<=i<len(key)
                    or (p["blocked_venue"],p["blocked_pool"],p["blocked_leg_input_mint"])!=key[i][:3]
                    or p.get("full_route_quoted") is not False):
                raise ValueError("retained blocked leg identity differs")
            fail[i]+=1
        empty=set()
        for leg in comp["consumed_input_legs"]:
            i=leg["leg_index"];trace=leg["trace"];safe(trace)
            if type(i) is not int or not 0<=i<len(key) or key[i][0]!="meteora_dlmm" or i not in fail:
                raise ValueError("retained consumed input leg differs")
            fs=trace["failures"]
            if (leg["bitmap_path_stop_reason"]=="BITMAP_COVERAGE_END"
                    and fs and len(fs)==trace["anchor_attempts"] and not trace["targets"]
                    and all(f["reason"]=="NO_DIRECTIONAL_INPUT_CONSUMED" and
                            f["consumed_input"]==f["partial_output"]==0 for f in fs)):
                empty.add(i)
        if full:
            positive_counts.update(key)
        for i in fail:
            direction_counts[key[i]]+=1
        for i in empty:
            empty_counts[key[i]]+=1
        if not full:
            blocked.append({"retry_id":rid,"original_id":lookup[rid]["original_id"],
                "source_slot":row["source_slot"],"fixture_sha256":row["fixture_sha256"],
                "manifest_sha256":row["manifest_sha256"],"legs":key,"hops":row["hops"],
                "start_mint":row["start_mint"],"blocked_legs":sorted(fail),
                "empty_legs":sorted(empty)})
    if len(blocked)!=756:
        raise ValueError("unpriced replacement population differs")
    return blocked,direction_counts,empty_counts,positive_counts


def alternatives(parent,pairs,excluded,used,failed,empty,successful):
    """Bounded beam over a fixed mint path; never repeat pools within a route.

    Local evidence scores only prioritize. A historically failed direction is
    still an available edge. Search all pair indexes before applying the
    explicit per-leg option and frontier budgets; report truncation.
    """
    old=parent["legs"];bad=set(parent["blocked_legs"]);zero=set(parent["empty_legs"])
    frontier=[((),frozenset(),(0,0,0,0,0,0))]
    truncated=False;explored=0;available=[]
    for i,leg in enumerate(old):
        edges=pairs.get(leg[2:],[])
        available.append(len(edges))
        if not edges:
            return None,"NO_HISTORICAL_PAIR_IN_LATEST_TOPOLOGY",explored,truncated,available
        def cost(edge):
            return (int(i in zero and edge==leg),int(i in bad and edge==leg),
                    int(empty[edge]>0),empty[edge],failed[edge],
                    int(i not in bad and edge!=leg))
        ranked=sorted(edges,key=lambda e:(cost(e),-successful[e],used[e],e))
        if len(ranked)>MAX_OPTIONS:
            truncated=True
        next_rows=[]
        for path,pools,score in frontier:
            for edge in ranked[:MAX_OPTIONS]:
                if edge[1] in pools:
                    continue
                explored+=1
                c=cost(edge)
                next_rows.append(((*path,edge),pools|{edge[1]},
                    tuple(a+b for a,b in zip(score,c))))
        if not next_rows:
            return None,"NO_DISTINCT_POOL_PATH_IN_BOUNDED_SEARCH",explored,truncated,available
        next_rows.sort(key=lambda r:(r[2],sum(used[e] for e in r[0]),
                                    -sum(successful[e] for e in r[0]),r[0]))
        truncated|=len(next_rows)>MAX_FRONTIER
        frontier=next_rows[:MAX_FRONTIER]
    for path,_,_ in frontier:
        if path==old or path in excluded or not any(path[i]!=old[i] for i in bad):
            continue
        return path,"ALTERNATIVE_SELECTED",explored,truncated,available
    return None,"NO_NOVEL_BLOCKED_LEG_REPLACEMENT_IN_BOUNDED_SEARCH",explored,truncated,available


def build(root):
    p=Path(root)
    data={}
    for name,digest in PINNED.items():
        value,actual=load(p/name)
        if actual!=digest:
            raise ValueError("replacement artifact digest differs: "+name)
        data[name]=value
    old=data["retry/economic-source-inventory.json"]
    latest=data["latest/economic-source-inventory.json"]
    old_primary=data["retry/three-hop-inventory.json"]["routes"]
    primary=data["latest/three-hop-inventory.json"]["routes"]
    validate_candidate_manifest(old,old_primary)
    validate_candidate_manifest(latest,primary)
    pairs,pools=pool_index(data["latest/full-authenticated-pool-inventory.json"])
    if len(pools)!=latest["source_pool_count"]:
        raise ValueError("replacement topology pool count differs")
    retry=data["retry/retry-plan.json"]
    if retry["original_candidate_inventory_sha256"]!=old["candidate_inventory_sha256"]:
        raise ValueError("replacement original candidate binding differs")
    blocked,failed,empty,successful=observations(retry,data["report/economic-offline-report.json"],
        data["replay/dlmm-partial-fill.json"])
    excluded={identity(r["legs"]) for base in (old,latest) for r in base["candidate_routes"]}
    excluded.update(primary_identity(r) for r in (*old_primary,*primary))
    excluded.update(identity(r["route"]["legs"]) for r in retry["mapping"])
    used=Counter();attempts=[];chosen=[]
    for parent in sorted(blocked,key=lambda r:(not bool(r["empty_legs"]),r["start_mint"],r["hops"],r["retry_id"])):
        path,status,explored,truncated,available=alternatives(parent,pairs,excluded,used,failed,empty,successful)
        row={k:v for k,v in parent.items() if k!="legs"}
        row.update(status=status,explored_extensions=explored,bounded_search_truncated=truncated,
            indexed_pair_edge_counts=available,replacement_id=None,**SAFE)
        if path is not None:
            row["replacement_id"]="EC-%05d"%len(chosen)
            row["changed_legs"]=[i for i,(a,b) in enumerate(zip(parent["legs"],path)) if a!=b]
            row["historically_empty_legs_replaced"]=sum(i in parent["empty_legs"] for i in row["changed_legs"])
            chosen.append({"hops":len(path),"start_mint":parent["start_mint"],
                "legs":[dict(zip(("venue","pool","input","output"),edge)) for edge in path],**SAFE})
            excluded.add(path);used.update(path)
        attempts.append(row)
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
    if len(attempts)!=756 or len({r["retry_id"] for r in attempts})!=756:
        raise ValueError("replacement search lost unpriced parent")
    return {"policy":POLICY,"artifact_sha256":PINNED,"pool_count":len(pools),
        "parent_attempted":len(attempts),"unattempted_parents":0,
        "replacement_count":len(routes),"candidate_inventory_sha256":digest,
        "source_capture_attempted":0,"unattempted_replacement_capture":len(routes),
        "parent_dispositions":dict(Counter(r["status"] for r in attempts)),
        "by_hops":{str(h):sum(r["hops"]==h for r in routes) for h in range(2,7)},
        "parents_with_empty_legs":sum(bool(r["empty_legs"]) for r in attempts),
        "replaced_empty_legs":sum(r.get("historically_empty_legs_replaced",0) for r in attempts),
        "bounded_search_truncated_parents":sum(r["bounded_search_truncated"] for r in attempts),
        "attempts":attempts,"window":window,"fresh_source_capture":False,
        "original_queue_coverage_modified":False,"net_profit_verified":False,**SAFE}


def audit(root,plan):
    if build(root)!=plan:
        raise ValueError("independent replacement plan reconstruction differs")
    return {"policy":POLICY,"plan_sha256":canonical_digest(plan),
        "parent_attempted":plan["parent_attempted"],"replacement_count":plan["replacement_count"],
        "unattempted_parents":0,"unattempted_replacement_capture":plan["replacement_count"],
        "fresh_source_capture":False,"net_profit_verified":False,**SAFE}
