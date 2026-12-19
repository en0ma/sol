"""Resume one immutable economic candidate queue across fresh source windows.

The original pool inventory is an address/topology hint only. Every new
fixture uses the normal contextual source capture and offline audit pipeline.
A timeout advances the cursor by actual attempted rows, not planned rows.
No retained account bytes or prior quote may authorize a fresh capture.
"""
import hashlib
import json
from pathlib import Path

from arb.m5_economic_campaign import (
    SAFE,candidate_manifest,identity,primary_identity,validate_candidate_manifest,
    validate_source_inventory,pricing_coverage,rank_positive,verified_economic_packet_partition)

CONTINUATION_ORDER="PINNED_PARENT_CANDIDATE_CONTIGUOUS_WINDOW_V1"
PROGRESS_POLICY="INDEPENDENT_ECONOMIC_CANDIDATE_CONTINUATION_V1"
MAX_WINDOW_ROUTES=900


def canonical_digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":"),
        ensure_ascii=True).encode()).hexdigest()


def read_json(path):
    return json.loads(Path(path).read_bytes())


def raw_digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def reopen_historical_queue(source_root,topology_root,primary_path,output):
    """Select the primary artifact namespace, never its nested recent controls.

    Old source artifacts contain triangles/isolated-recent/three-hop-inventory.json
    as well as the actual primary inventory. A recursive basename lookup
    therefore cannot identify the primary route population.
    """
    from shutil import copyfile
    source=Path(source_root)/"economic-source-inventory.json"
    topology=Path(topology_root);primary=Path(primary_path);root=Path(output)
    layouts=[p for p in (topology/"triangles",topology)
             if (p/"full-authenticated-pool-inventory.json").is_file()
             and (p/"three-hop-inventory.json").is_file()]
    if len(layouts)!=1:
        raise ValueError("historical primary topology artifact layout differs")
    layout=layouts[0]
    if (layout/"three-hop-inventory.json").read_bytes()!=primary.read_bytes():
        raise ValueError("historical primary inventory differs from independent original artifact")
    base=read_json(source);original=read_json(primary)["routes"]
    validate_candidate_manifest(base,original)
    validate_source_inventory(base)
    readiness=read_json(layout/"full-authenticated-pool-inventory.json")
    from arb.m5_seven_venue_route_scan import ORDER
    if (readiness.get("source")!="READ_ONLY_MAINNET_BACKED_SURFPOOL"
            or readiness.get("source_pool_count_limit") is not None
            or any(readiness.get(k) is not False for k in SAFE)
            or set(readiness.get("authenticated_pools",{}))!=set(ORDER)):
        raise ValueError("historical primary topology not unrestricted and source authenticated")
    pools=[]
    for venue,records in readiness["authenticated_pools"].items():
        for p in records:
            if (p.get("venue")!=venue or p.get("authenticated") is not True
                    or type(p.get("slot")) is not int or p["slot"]<0
                    or any(p.get(k) is not False for k in SAFE)):
                raise ValueError("historical topology contains unauthenticated pool hint")
            pools.append({"venue":venue,"address":p["pool"],"mints":p["mints"]})
    if len(pools)!=base["source_pool_count"]:
        raise ValueError("historical topology pool count differs from original candidate inventory")
    lookup={}
    for p in pools:
        key=(p["venue"],p["address"]);mints=frozenset(p["mints"])
        if key in lookup or len(mints)!=2:
            raise ValueError("historical topology contains duplicate or malformed pool")
        lookup[key]=mints
    for row in base["candidate_routes"]:
        for leg in row["legs"]:
            if lookup.get((leg["venue"],leg["pool"]))!=frozenset((leg["input"],leg["output"])):
                raise ValueError("historical candidate leg outside original topology")
    root.mkdir(parents=True,exist_ok=True)
    for path,name in ((source,"economic-source-inventory.json"),(primary,"three-hop-inventory.json"),
                      (layout/"full-authenticated-pool-inventory.json","full-authenticated-pool-inventory.json")):
        copyfile(path,root/name)
    return {"status":"HISTORICAL_PRIMARY_QUEUE_TOPOLOGY_RECHECKED",
        "candidate_count":len(base["candidate_routes"]),"source_pool_count":len(pools),
        "primary_inventory_sha256":raw_digest(primary),"source_inventory_sha256":raw_digest(source),
        "historical_layout":"triangles" if layout==topology/"triangles" else "flat",
        "fresh_source_capture":False,**SAFE}


def window_search_metadata(window,primary_rows):
    return {"per_length":{str(h):{"anchors_searched":0,"truncated_anchors":0,
                "routes":sum(r["hops"]==h for r in window["candidate_routes"])}
                for h in range(2,7)},
        "search_time_exhausted":False,"capture_order":CONTINUATION_ORDER,
        "primary_routes_excluded":len({primary_identity(r) for r in primary_rows}),
        "candidate_pool_count_limit":None,"parent_search_reused":True,**SAFE}


def validate_window_manifest(window,canonical):
    if not isinstance(window,dict):
        raise ValueError("economic continuation window required")
    start=window.get("start_offset");stop=window.get("stop_offset")
    total=window.get("parent_candidate_count")
    if (window.get("policy")!=CONTINUATION_ORDER
            or any(window.get(k) is not False for k in SAFE)
            or any(type(n) is not int for n in (start,stop,total))
            or not 0<=start<stop<=total or not 1<=stop-start<=MAX_WINDOW_ROUTES
            or len(canonical)!=stop-start
            or any(not isinstance(window.get(k),str) or len(window[k])!=64 for k in (
                "parent_candidate_inventory_sha256","parent_source_inventory_sha256","previous_progress_sha256"))
            or window.get("candidate_routes")!=canonical
            or window.get("global_candidate_ids")!=["EC-%05d"%i for i in range(start,stop)]):
        raise ValueError("economic continuation window manifest differs")
    rows,digest=candidate_manifest(canonical)
    if rows!=canonical or window.get("window_candidate_inventory_sha256")!=digest:
        raise ValueError("economic continuation local manifest digest differs")
    return True


def validate_window_pool_topology(window,pools,primary_rows):
    rows=window["candidate_routes"]
    validate_window_manifest(window,rows)
    return validate_route_pool_topology(rows,pools,primary_rows)


def validate_route_pool_topology(rows,pools,primary_rows):
    canonical,_=candidate_manifest(rows)
    if rows!=canonical:
        raise ValueError("economic route manifest is not canonical")
    lookup={}
    for pool in pools:
        key=(pool["venue"],pool["address"])
        mints=frozenset(pool["mints"])
        if len(mints)!=2 or (key in lookup and lookup[key]!=mints):
            raise ValueError("economic continuation pool topology differs")
        lookup[key]=mints
    excluded={primary_identity(r) for r in primary_rows}
    for row in rows:
        if identity(row["legs"]) in excluded:
            raise ValueError("economic continuation duplicates primary route")
        for leg in row["legs"]:
            if lookup.get((leg["venue"],leg["pool"]))!=frozenset((leg["input"],leg["output"])):
                raise ValueError("economic continuation leg outside parent topology")
    # prepare() adds per-route fee path candidates; never mutate pinned rows.
    from copy import deepcopy
    return deepcopy(rows)


def validate_progress(base,progress,*,base_sha256):
    canonical,checksum=candidate_manifest(base["candidate_routes"])
    if (canonical!=base["candidate_routes"] or checksum!=base["candidate_inventory_sha256"]
            or not isinstance(progress,dict) or progress.get("policy")!=PROGRESS_POLICY
            or any(progress.get(k) is not False for k in (*SAFE,"net_profit_verified"))
            or progress.get("parent_source_inventory_sha256")!=base_sha256
            or progress.get("parent_candidate_inventory_sha256")!=checksum
            or progress.get("candidate_count")!=len(canonical)):
        raise ValueError("economic continuation parent identity differs")
    history=progress.get("windows")
    if (not isinstance(history,list) or type(progress.get("completed_windows")) is not int
            or progress["completed_windows"]!=len(history)):
        raise ValueError("economic continuation window history differs")
    cursor=len(base["routes"])
    for entry in history:
        if (entry.get("planned_start")!=cursor
                or type(entry.get("planned_stop")) is not int
                or type(entry.get("actual_stop")) is not int
                or not cursor<entry["actual_stop"]<=entry["planned_stop"]<=len(canonical)
                or entry["planned_stop"]-cursor>MAX_WINDOW_ROUTES
                or any(not isinstance(entry.get(k),str) or len(entry[k])!=64 for k in (
                    "source_inventory_sha256","offline_report_sha256","independent_audit_sha256",
                    "previous_progress_sha256"))):
            raise ValueError("economic continuation history skipped or repeated candidate offsets")
        cursor=entry["actual_stop"]
    if (progress.get("last_window")!=(history[-1] if history else None)
            or (history and progress.get("previous_progress_sha256")!=history[-1]["previous_progress_sha256"])):
        raise ValueError("economic continuation last window identity differs")
    rows=progress.get("attempts")
    if not isinstance(rows,list) or not len(base["routes"])<=len(rows)<=len(canonical) or len(rows)!=cursor:
        raise ValueError("economic continuation attempt population differs")
    for i,row in enumerate(rows):
        expected=canonical[i]
        if (row.get("id")!=expected["id"] or row.get("route_sha256")!=canonical_digest(expected)
                or row.get("status") not in ("SOURCE_CAPTURED","SOURCE_CAPTURE_BLOCKED")
                or any(row.get(k) is not False for k in SAFE)
                or any(type(row.get(k)) is not bool for k in (
                    "pricing_attempted","complete_model","costed_model","positive_model",
                    "signed_attempted","independently_accepted","positive_estimated_net_accepted"))
                or (row["status"]!="SOURCE_CAPTURED" and any(row[k] for k in (
                    "pricing_attempted","complete_model","costed_model","positive_model",
                    "signed_attempted","independently_accepted","positive_estimated_net_accepted")))
                or (row["complete_model"] and not row["pricing_attempted"])
                or (row["costed_model"] and not row["complete_model"])
                or (row["positive_model"] and not row["costed_model"])
                or (row["signed_attempted"] and not row["positive_model"])
                or (row["independently_accepted"] and not row["signed_attempted"])
                or (row["positive_estimated_net_accepted"] and not row["independently_accepted"])):
            raise ValueError("economic continuation attempt identity or stage coverage differs")
        if row["status"]=="SOURCE_CAPTURED":
            if (type(row.get("source_slot")) is not int or row["source_slot"]<0
                    or any(not isinstance(row.get(k),str) or len(row[k])!=64
                           for k in ("fixture_sha256","manifest_sha256"))):
                raise ValueError("economic continuation captured source identity differs")
        elif any(k in row for k in ("source_slot","fixture_sha256","manifest_sha256")):
            raise ValueError("economic continuation failed capture contains source identity")
        if i<len(base["routes"]):
            original=base["routes"][i]
            for k in ("status","source_slot","fixture_sha256","manifest_sha256"):
                if row.get(k)!=original.get(k):
                    raise ValueError("economic continuation changed initial attempt")
    packets=progress.get("packet_signatures")
    if not isinstance(packets,list) or packets!=sorted(set(packets)) or any(
            not isinstance(p,str) or not p for p in packets):
        raise ValueError("economic continuation packet partition differs")
    expected=progress_counts(rows,len(canonical))
    if any(progress.get(k)!=v for k,v in expected.items()):
        raise ValueError("economic continuation progress totals differ")
    if len(packets)<2*expected["independently_accepted"]:
        raise ValueError("economic continuation accepted packet count differs")
    return progress


def progress_counts(rows,total):
    captured=sum(r["status"]=="SOURCE_CAPTURED" for r in rows)
    counts={k:sum(r[k] for r in rows) for k in (
        "pricing_attempted","complete_model","costed_model","positive_model",
        "signed_attempted","independently_accepted","positive_estimated_net_accepted")}
    return {"attempted_candidates":len(rows),"next_candidate_offset":len(rows),
        "unattempted_candidates":total-len(rows),"source_captured":captured,
        "source_capture_blocked":len(rows)-captured,
        "unattempted_pricing_candidates":captured-counts["pricing_attempted"],
        "unattempted_positive_candidates":counts["positive_model"]-counts["signed_attempted"],
        "all_sampled_candidates_attempted":len(rows)==total,
        "all_captured_candidates_pricing_attempted":captured==counts["pricing_attempted"],
        "all_positive_candidates_signed_attempted":counts["positive_model"]==counts["signed_attempted"],**counts}


def audited_attempt_rows(source,report,audit,*,global_rows,source_sha256,report_sha256):
    captured=validate_source_inventory(source)
    if (report.get("source_inventory_sha256")!=source_sha256
            or audit.get("source_inventory_sha256")!=source_sha256
            or audit.get("offline_report_sha256")!=report_sha256
            or report.get("dlmm_bin_policy")!=audit.get("dlmm_bin_policy")
            or report.get("orca_sparse_policy")!=audit.get("orca_sparse_policy")
            or report.get("candidate_inventory_sha256")!=source["candidate_inventory_sha256"]
            or audit.get("candidate_inventory_sha256")!=source["candidate_inventory_sha256"]
            or report.get("primary_exclusion_rechecked") is not True
            or audit.get("captured_fixtures_rechecked")!=len(captured)
            or any(any(r.get(k) is not False for k in (*SAFE,"net_profit_verified")) for r in (report,audit))):
        raise ValueError("economic continuation source/offline/independent artifact binding differs")
    coverage=pricing_coverage(captured,report["pricing_rows"])
    if any(report.get(k)!=v for k,v in coverage.items()):
        raise ValueError("economic continuation pricing coverage differs")
    ranked=rank_positive(report["pricing_rows"])
    if ranked!=report.get("ranked_positive") or len(ranked)!=audit.get("positive_modeled_candidates"):
        raise ValueError("economic continuation positive rank differs")
    attempts=report["attempts"]
    if (len(attempts)!=audit.get("signed_attempts") or len(attempts)>len(ranked)
            or any(any(a.get(k)!=v for k,v in candidate.items()) for a,candidate in zip(attempts,ranked))
            or report.get("unattempted_positive_candidates")!=len(ranked)-len(attempts)):
        raise ValueError("economic continuation signed attempt coverage differs")
    packets=verified_economic_packet_partition(report,audit)
    priced={r["id"]:r for r in report["pricing_rows"]}
    positive={r["id"] for r in ranked};signed={r["id"] for r in attempts}
    accepted={r["id"]:r for r in audit["accepted"]}
    if (len(accepted)!=audit["independently_accepted"] or not set(accepted)<=signed
            or len(global_rows)<len(source["routes"])):
        raise ValueError("economic continuation acceptance population differs")
    result=[]
    for row,global_row in zip(source["routes"],global_rows):
        if identity(row["legs"])!=identity(global_row["legs"]):
            raise ValueError("economic continuation attempted global route differs")
        rid=row["id"];plan=priced.get(rid,{}).get("size_plan") or {}
        full=[s for s in plan.get("samples",[]) if s["status"]=="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"]
        net=accepted.get(rid,{}).get("economics",{}).get("estimated_net_delta_start_mint_base_units")
        result.append({"id":global_row["id"],"route_sha256":canonical_digest(global_row),
            "status":row["status"],
            **({k:row[k] for k in ("source_slot","fixture_sha256","manifest_sha256")}
                if row["status"]=="SOURCE_CAPTURED" else {}),
            "pricing_attempted":rid in priced,"complete_model":bool(full),
            "costed_model":any(type(s["estimated_net"]) is int for s in full),
            "positive_model":rid in positive,"signed_attempted":rid in signed,
            "independently_accepted":rid in accepted,
            "positive_estimated_net_accepted":type(net) is int and net>0,**SAFE})
    return result,packets


def initial_progress(base_path,report_path,audit_path,primary_rows):
    base=read_json(base_path);source_sha=raw_digest(base_path)
    canonical=validate_candidate_manifest(base,primary_rows)
    rows,packets=audited_attempt_rows(base,read_json(report_path),read_json(audit_path),
        global_rows=canonical,source_sha256=source_sha,report_sha256=raw_digest(report_path))
    if any(r["status"]=="SOURCE_CAPTURED" and not r["pricing_attempted"] for r in rows) or any(
            r["positive_model"] and not r["signed_attempted"] for r in rows):
        raise RuntimeError("initial economic offline workload incomplete; finish original pricing/signing before continuation")
    progress={"policy":PROGRESS_POLICY,"parent_source_inventory_sha256":source_sha,
        "parent_candidate_inventory_sha256":base["candidate_inventory_sha256"],
        "candidate_count":len(canonical),"completed_windows":0,"windows":[],"attempts":rows,
        "packet_signatures":sorted(packets),"net_profit_verified":False,
        **progress_counts(rows,len(canonical)),**SAFE}
    return validate_progress(base,progress,base_sha256=source_sha)


def resolve_previous_progress(base_path,report_path,audit_path,primary_rows,*,previous_path=None,window_number):
    """Bind the previous checkpoint independently to the original accepted prefix."""
    initial=initial_progress(base_path,report_path,audit_path,primary_rows)
    if type(window_number) is not int or window_number<1:
        raise ValueError("invalid continuation window number")
    if previous_path is None:
        if window_number!=1:
            raise ValueError("continuation prior progress artifact missing")
        return initial
    prior=validate_progress(read_json(base_path),read_json(previous_path),base_sha256=raw_digest(base_path))
    if (window_number!=prior["completed_windows"]+1
            or prior["attempts"][:len(initial["attempts"])]!=initial["attempts"]
            or not set(initial["packet_signatures"])<=set(prior["packet_signatures"])):
        raise ValueError("continuation prior progress changed original audited evidence")
    return prior


def plan_window(base,progress,*,base_sha256,max_routes=MAX_WINDOW_ROUTES):
    validate_progress(base,progress,base_sha256=base_sha256)
    if type(max_routes) is not int or not 1<=max_routes<=MAX_WINDOW_ROUTES:
        raise ValueError("invalid continuation window workload")
    start=progress["next_candidate_offset"]
    stop=min(base["candidate_count"],start+max_routes)
    if start==stop:
        return None
    parent=base["candidate_routes"][start:stop]
    rows,digest=candidate_manifest(parent)
    window={"policy":CONTINUATION_ORDER,"parent_source_inventory_sha256":base_sha256,
        "parent_candidate_inventory_sha256":base["candidate_inventory_sha256"],
        "previous_progress_sha256":canonical_digest(progress),"parent_candidate_count":base["candidate_count"],
        "start_offset":start,"stop_offset":stop,"global_candidate_ids":[r["id"] for r in parent],
        "candidate_routes":rows,"window_candidate_inventory_sha256":digest,**SAFE}
    validate_window_manifest(window,rows)
    return window


def advance_progress(base_path,previous,source_path,report_path,audit_path,primary_rows,*,max_routes):
    base=read_json(base_path);base_sha=raw_digest(base_path)
    validate_candidate_manifest(base,primary_rows)
    expected=plan_window(base,previous,base_sha256=base_sha,max_routes=max_routes)
    source=read_json(source_path);report=read_json(report_path);audit=read_json(audit_path)
    validate_candidate_manifest(source,primary_rows)
    if expected is None or source.get("continuation_window")!=expected:
        raise ValueError("economic continuation window does not follow previous cursor")
    new,packets=audited_attempt_rows(source,report,audit,
        global_rows=base["candidate_routes"][expected["start_offset"]:expected["stop_offset"]],
        source_sha256=raw_digest(source_path),report_sha256=raw_digest(report_path))
    if not new:
        raise RuntimeError("economic continuation made no progress")
    # A source capture budget can stop a window early. Do not advance the
    # accepted cursor past pricing or signing work that was never attempted.
    if report["unattempted_pricing_candidates"] or report["unattempted_positive_candidates"]:
        raise RuntimeError("economic continuation offline workload incomplete; retain source window and retry offline")
    prior=set(previous["packet_signatures"])
    if prior&packets:
        raise ValueError("economic continuation reuses previously audited packet")
    rows=[*previous["attempts"],*new]
    history_entry={"planned_start":expected["start_offset"],"planned_stop":expected["stop_offset"],
        "actual_stop":len(rows),"source_inventory_sha256":raw_digest(source_path),
        "offline_report_sha256":raw_digest(report_path),"independent_audit_sha256":raw_digest(audit_path),
        "previous_progress_sha256":canonical_digest(previous)}
    progress={**previous,"completed_windows":previous["completed_windows"]+1,
        "previous_progress_sha256":history_entry["previous_progress_sha256"],
        "last_window":history_entry,"windows":[*previous["windows"],history_entry],
        "attempts":rows,"packet_signatures":sorted(prior|packets),
        **progress_counts(rows,base["candidate_count"])}
    return validate_progress(base,progress,base_sha256=base_sha)


FINAL_COVERAGE_POLICY="REBUILT_ECONOMIC_QUEUE_TERMINAL_COVERAGE_V1"


def rebuild_terminal_queue_coverage(base_path,report_path,audit_path,primary_rows,windows_directory,*,
                                    expected_dlmm_bin_policy=None,expected_orca_sparse_policy=None):
    """Rebuild the cursor from the original and every compact independently audited window.

    Individual window auditors re-open the full source fixtures and signed
    receipts. This terminal audit rebinds their exact manifests and reports,
    not a fresh simulation or another independent SVM. Partial coverage is
    a durable output, never a successful queue exhaustion claim.
    """
    base=read_json(base_path)
    progress=initial_progress(base_path,report_path,audit_path,primary_rows)
    root=Path(windows_directory)
    prefix="m5-economic-continuation-evidence-"
    entries={}
    if root.exists():
        for path in root.iterdir():
            suffix=path.name.removeprefix(prefix)
            if (not path.is_dir() or not path.name.startswith(prefix)
                    or not suffix.isdigit() or str(int(suffix))!=suffix or int(suffix)<1):
                raise ValueError("terminal economic window artifact name differs")
            entries[int(suffix)]=path
    if sorted(entries)!=list(range(1,len(entries)+1)):
        raise ValueError("terminal economic window artifacts contain a missing checkpoint")
    windows=[]
    batches=[(base,read_json(report_path),read_json(audit_path),0)]
    for n,path in sorted(entries.items()):
        expected={"economic-source-inventory.json","economic-offline-report.json",
            "economic-independent-audit.json","progress.json"}
        if {p.name for p in path.iterdir()}!=expected:
            raise ValueError("terminal economic window artifact inventory differs")
        src=path/"economic-source-inventory.json";report=path/"economic-offline-report.json"
        audit=path/"economic-independent-audit.json";source=read_json(src)
        window=source["continuation_window"]
        start=window["start_offset"];stop=window["stop_offset"]
        if start!=progress["next_candidate_offset"]:
            raise ValueError("terminal economic continuation window starts at wrong cursor")
        rebuilt=advance_progress(base_path,progress,src,report,audit,primary_rows,max_routes=stop-start)
        if rebuilt!=read_json(path/"progress.json") or rebuilt["completed_windows"]!=n:
            raise ValueError("terminal economic checkpoint differs from independently audited artifacts")
        progress=rebuilt
        windows.append({"window":n,**rebuilt["last_window"],
            "remaining":progress["unattempted_candidates"],"progress_sha256":canonical_digest(progress)})
        batches.append((source,read_json(report),read_json(audit),start))
    from arb.meteora_dlmm_bin_quote import SDK_ZERO_OUTPUT_STEP_POLICY
    if expected_dlmm_bin_policy not in (None,SDK_ZERO_OUTPUT_STEP_POLICY):
        raise ValueError("unknown terminal DLMM policy")
    policies=[report.get("dlmm_bin_policy") for _,report,_,_ in batches]
    if any(policy not in (None,SDK_ZERO_OUTPUT_STEP_POLICY) for policy in policies):
        raise ValueError("unknown retained terminal DLMM policy")
    if expected_dlmm_bin_policy is not None and any(policy!=expected_dlmm_bin_policy for policy in policies):
        raise ValueError("terminal campaign has mixed or missing DLMM arithmetic policy")
    from arb.whirlpool_ticks import SPARSE_ZERO_RANGE_POLICY
    if expected_orca_sparse_policy not in (None,SPARSE_ZERO_RANGE_POLICY):
        raise ValueError("unknown terminal Whirlpool sparse policy")
    orca_policies=[report.get("orca_sparse_policy") for _,report,_,_ in batches]
    if any(policy not in (None,SPARSE_ZERO_RANGE_POLICY) for policy in orca_policies):
        raise ValueError("unknown retained terminal Whirlpool sparse policy")
    if expected_orca_sparse_policy is not None and any(policy!=expected_orca_sparse_policy for policy in orca_policies):
        raise ValueError("terminal campaign has mixed or missing Whirlpool sparse policy")
    from collections import Counter,defaultdict
    by_hop={str(h):{"candidates":0,"attempted":0,"captured":0,"capture_blocked":0,
        "pricing_attempted":0,"complete_model":0,"costed_model":0,"positive_model":0,
        "signed_attempted":0,"independently_accepted":0} for h in range(2,7)}
    for row in base["candidate_routes"]:by_hop[str(row["hops"])]["candidates"]+=1
    for row,attempt in zip(base["candidate_routes"],progress["attempts"]):
        count=by_hop[str(row["hops"])]
        count["attempted"]+=1
        count["captured"]+=int(attempt["status"]=="SOURCE_CAPTURED")
        count["capture_blocked"]+=int(attempt["status"]=="SOURCE_CAPTURE_BLOCKED")
        for key in ("pricing_attempted","complete_model","costed_model","positive_model",
                    "signed_attempted","independently_accepted"):
            count[key]+=int(attempt[key])
    for count in by_hop.values():
        count["unattempted"]=count["candidates"]-count["attempted"]
        count["unpriced"]=count["captured"]-count["complete_model"]
    capture_failures=Counter();pricing_failures=Counter();signing_outcomes=Counter()
    positives=defaultdict(list)
    for source,report,audit,start in batches:
        originals={r["id"]:r for r in source["routes"]}
        signed={r["id"]:r for r in report["attempts"]}
        accepted={r["id"]:r for r in audit["accepted"]}
        for row in source["routes"]:
            if row["status"]=="SOURCE_CAPTURE_BLOCKED":
                capture_failures[(row.get("error_class","UNSPECIFIED"),row.get("diagnostic","UNSPECIFIED"))]+=1
        for row in report["pricing_rows"]:
            plan=row.get("size_plan")
            if plan is None:
                pricing_failures[("PRICING_ERROR",row.get("pricing_error_class","UNSPECIFIED"))]+=1
            else:
                for sample in plan["samples"]:
                    if sample["status"]!="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY":
                        blocker=sample.get("blocked_native_prefix") or {}
                        pricing_failures[(blocker.get("blocked_venue","UNATTRIBUTED"),
                            blocker.get("native_reason",sample["status"]))]+=1
        for attempt in signed.values():signing_outcomes[attempt["status"]]+=1
        for candidate in report["ranked_positive"]:
            rid=candidate["id"];original=originals[rid];global_id="EC-%05d"%(start+int(rid[3:]))
            receipt=accepted.get(rid)
            positives[candidate["start_mint"]].append({"id":global_id,
                "window_local_id":rid,"source_slot":original["source_slot"],
                "manifest_sha256":original["manifest_sha256"],"fixture_sha256":original["fixture_sha256"],
                "amount":candidate["amount"],"modeled_net":candidate["modeled_net"],
                "signed_status":signed.get(rid,{}).get("status","NOT_ATTEMPTED"),
                "independently_accepted":receipt is not None,
                "signed_estimated_net":receipt["economics"].get("estimated_net_delta_start_mint_base_units")
                    if receipt is not None else None,
                "receipt_sha256":receipt.get("receipt_sha256") if receipt else None,
                "net_profit_verified":False,**SAFE})
    groups=[{"start_mint":mint,"ranked":sorted(rows,key=lambda r:(-r["modeled_net"],r["id"]))}
        for mint,rows in sorted(positives.items())]
    if (sum(capture_failures.values())!=progress["source_capture_blocked"]
            or sum(signing_outcomes.values())!=progress["signed_attempted"]
            or sum(len(g["ranked"]) for g in groups)!=progress["positive_model"]):
        raise ValueError("terminal economic outcome population differs")
    complete=(progress["all_sampled_candidates_attempted"]
        and progress["all_captured_candidates_pricing_attempted"]
        and progress["all_positive_candidates_signed_attempted"])
    return {"status":"ECONOMIC_QUEUE_ATTEMPT_COVERAGE_COMPLETE" if complete else "ECONOMIC_QUEUE_ATTEMPT_COVERAGE_INCOMPLETE",
        "policy":FINAL_COVERAGE_POLICY,"coverage_complete":complete,
        "parent_source_inventory_sha256":progress["parent_source_inventory_sha256"],
        "parent_candidate_inventory_sha256":progress["parent_candidate_inventory_sha256"],
        "candidate_count":progress["candidate_count"],"completed_windows":progress["completed_windows"],
        **progress_counts(progress["attempts"],progress["candidate_count"]),
        "coverage_by_hops":by_hop,"windows":windows,
        **({"dlmm_bin_policy":expected_dlmm_bin_policy,"dlmm_bin_policy_by_window":policies}
            if expected_dlmm_bin_policy is not None else {}),
        **({"orca_sparse_policy":expected_orca_sparse_policy,"orca_sparse_policy_by_window":orca_policies}
            if expected_orca_sparse_policy is not None else {}),
        "capture_failure_counts":[{"error_class":k[0],"diagnostic":k[1],"count":v}
            for k,v in sorted(capture_failures.items())],
        "pricing_blocked_sample_counts":[{"venue":k[0],"reason":k[1],"count":v}
            for k,v in sorted(pricing_failures.items())],
        "signing_outcome_counts":dict(sorted(signing_outcomes.items())),
        "positive_candidates_by_start_mint":groups,"distinct_audited_packets":len(progress["packet_signatures"]),
        "packet_signatures":progress["packet_signatures"],"progress_sha256":canonical_digest(progress),
        "next_unattempted_candidate_id":None if complete else "EC-%05d"%progress["next_candidate_offset"],
        "cycle_search_exhaustive":False,"same_bank_or_continuous_profitability_verified":False,
        "independent_svm_replay":False,"net_profit_verified":False,**SAFE}

