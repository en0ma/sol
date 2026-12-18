"""Target exact failed DLMM preflight directions in a completed primary queue.

Historical failure observations order graph traversal; they never invalidate a
pool today. This stage builds a novel capture workload, not new quote evidence.
"""
from collections import Counter
from pathlib import Path

from arb.m5_economic_campaign import SAFE, candidate_manifest, identity, primary_identity, validate_candidate_manifest
from arb.m5_economic_continuation import (CONTINUATION_ORDER, canonical_digest, validate_progress,
    validate_window_manifest, validate_window_pool_topology, audited_attempt_rows, progress_counts)
from arb.m5_replacement_capture import terminal_packets
from arb.m5_replacement_refresh import require_refreshed
from arb.m5_replacement_topology import PINNED, alternatives, pool_index, safe
from arb.m5_replacement_reroute import reroute
from arb.m5_retained_unpriced_recovery import load

POLICY = "PRIMARY_CAPTURE_BLOCKED_DIRECTION_REPLACEMENT_V1"
TERMINAL_SHA = "1aff369cba99e196bf5b9e4f12aa4aef83715c182bd77e5d771237dd499f2b26"
REPLACEMENT_SHA = "0b8a778398448d2ec89978aaa3ba455b409e198536dbce57fa407d2cda3c8c46"
BLOCKER = "no initialized DLMM array in authenticated direction"
EXPECTED_QUEUE_SHA = "b5a38c942ef3b690674e13a0d1849c69e98302dc6930176b738c9ad8395d57bb"


def pinned(path, digest):
    value, actual = load(path)
    if actual != digest:
        raise ValueError("capture-blocked source digest differs: " + str(path))
    safe(value)
    return value


def failed_direction(row):
    """Do not infer which DLMM leg failed from venue-only error text."""
    safe(row)
    if (row["status"] != "SOURCE_CAPTURE_BLOCKED" or row.get("diagnostic") != BLOCKER
            or row.get("error_class") != "ValueError"):
        raise ValueError("unexpected capture blocker")
    preflight = row["shared_direction_preflight_evidence"]
    safe(preflight)
    blocked = [e for e in preflight["events"] if e["outcome"] == "PRELIMINARY_LOAD_BLOCKED"]
    if len(blocked) != 1 or preflight.get("blocked_loads") != 1:
        raise ValueError("ambiguous preliminary failed direction")
    event = blocked[0]
    direction = event["direction"]
    if (not isinstance(direction,list) or len(direction) != 5 or direction[0] != "meteora_dlmm"
            or direction[4] != "initialized_bitmap_path" or event.get("error_class") != "ValueError"):
        raise ValueError("failed direction is not a DLMM bitmap preflight")
    key = tuple(direction[:4])
    path = identity(row["legs"])
    if path.count(key) != 1:
        raise ValueError("failed preflight direction not uniquely bound to route")
    return key, path.index(key), event


def collect(base, progress, terminal, windows):
    """Join local source rows to the audited global candidate queue."""
    candidates = base["candidate_routes"]
    if len(windows) != 5 or len(candidates) != 3305 or len(progress["attempts"]) != 3305:
        raise ValueError("primary window population differs")
    parents = []
    failed = Counter()
    successful = Counter()
    cursor = 0
    for n, source in enumerate(windows):
        safe(source)
        stop = terminal["windows"][n-1]["actual_stop"] if n else terminal["windows"][0]["planned_start"]
        if n and terminal["windows"][n-1]["planned_start"] != cursor:
            raise ValueError("continuation window cursor differs")
        attempts = source["routes"]
        if len(attempts) != stop-cursor:
            raise ValueError("capture attempt window length differs")
        for offset,row in enumerate(attempts):
            global_row = candidates[cursor+offset]
            audited = progress["attempts"][cursor+offset]
            path = identity(row["legs"])
            if (row["id"] != "EC-%05d" % offset or path != identity(global_row["legs"])
                    or global_row["id"] != audited["id"] or row["status"] != audited["status"]
                    or row["hops"] != global_row["hops"] or row["start_mint"] != global_row["start_mint"]
                    or canonical_digest(global_row) != audited["route_sha256"]):
                raise ValueError("capture attempt global identity differs")
            if row["status"] == "SOURCE_CAPTURED":
                if any(row[k]!=audited[k] for k in ("source_slot","fixture_sha256","manifest_sha256")):
                    raise ValueError("captured row differs from independent progress")
                if audited["complete_model"]:
                    successful.update(path)
                continue
            key,index,event = failed_direction(row)
            failed[key] += 1
            parents.append({"retry_id":global_row["id"],"original_id":global_row["id"],
                "source_window":n,"source_local_id":row["id"],"source_attempt_sha256":canonical_digest(row),
                "failed_event_sha256":canonical_digest(event),"failed_direction":list(key),
                "legs":path,"hops":row["hops"],"start_mint":row["start_mint"],
                "blocked_legs":[index],"empty_legs":[index]})
        cursor = stop
    if cursor != len(candidates) or len(parents) != terminal["source_capture_blocked"]:
        raise ValueError("capture-blocked parent population differs")
    return parents, failed, successful


def choose_routes(parents, pairs, pools, excluded, failed, successful):
    """Reuse the fixed-path and graph search engines with one shared exclusion set."""
    exclusion = set(excluded)
    used = Counter()
    fixed = []
    attempts = []
    unresolved = []
    for parent in sorted(parents,key=lambda r:(r["start_mint"],r["hops"],r["retry_id"])):
        path,status,explored,truncated,available = alternatives(
            parent,pairs,exclusion,used,failed,failed,successful)
        row = {k:v for k,v in parent.items() if k!="legs"}
        row.update(status=status,replacement_id=None,stage="fixed_path",
                   explored_extensions=explored,bounded_search_truncated=truncated,indexed_pair_edge_counts=available,**SAFE)
        if path is None:
            unresolved.append({**parent,"first_stage_status":status})
        else:
            row["replacement_id"] = "EC-%05d" % len(fixed)
            row["remaining_historical_empty_directions"] = sum(failed[e]>0 for e in path)
            fixed.append({"hops":len(path),"start_mint":parent["start_mint"],
                "legs":[dict(zip(("venue","pool","input","output"),e)) for e in path],**SAFE})
            exclusion.add(path)
            used.update(path)
        attempts.append(row)
    graph, graph_attempts, searches = reroute(pools,unresolved,exclusion,failed,failed,successful)
    by_parent = {r["retry_id"]:r for r in graph_attempts}
    for row in attempts:
        if row["replacement_id"] is not None:
            continue
        g = by_parent[row["retry_id"]]
        row.update(stage="graph_reroute",first_stage_status=row["status"],status=g["status"],
                   search_stop_reason=g["search_stop_reason"],edge_visits=g["edge_visits"])
        if g["replacement_id"] is not None:
            row["replacement_id"] = "EC-%05d" % (len(fixed)+int(g["replacement_id"][3:]))
            row["remaining_historical_empty_directions"] = g["remaining_historical_empty_directions"]
    canonical,digest = candidate_manifest(fixed+graph)
    selected = {r["replacement_id"]:r for r in attempts if r["replacement_id"] is not None}
    parents_by_id = {r["retry_id"]:r for r in parents}
    if (set(selected) != {r["id"] for r in canonical} or len(selected) != len(canonical)
            or len(attempts) != len(parents) or len(parents_by_id)!=len(parents)):
        raise ValueError("new replacement route mapping differs")
    for row in canonical:
        parent = parents_by_id[selected[row["id"]]["retry_id"]]
        direction = tuple(parent["failed_direction"])
        path = identity(row["legs"])
        if (path in excluded or direction in path or row["start_mint"]!=parent["start_mint"]
                or row["hops"]!=parent["hops"]):
            # Fixed-path search may move a failed direction to another leg.
            # Never schedule a path still containing that exact failed direction.
            raise ValueError("selected alternative retains original failed direction or is not novel")
    return canonical,digest,attempts,searches


def build(root):
    p = Path(root)
    previous,readiness,primary,_ = require_refreshed(p/"bound")
    terminal = pinned(p/"terminal/economic-queue-terminal-coverage.json",TERMINAL_SHA)
    replacement = pinned(p/"replacement/replacement-terminal.json",REPLACEMENT_SHA)
    terminal_packets(terminal)
    if (terminal["candidate_count"]!=3305 or terminal["source_capture_blocked"]!=261
            or terminal["source_captured"]!=3044 or replacement["coverage_complete"] is not True
            or replacement["candidate_inventory_sha256"]!=previous["candidate_inventory_sha256"]
            or replacement["candidate_count"]!=len(previous["window"]["candidate_routes"])):
        raise ValueError("completed primary/replacement campaign binding differs")
    base = pinned(p/"bound/current/economic-source-inventory.json",terminal["parent_source_inventory_sha256"])
    current_controls = pinned(p/"bound/current/three-hop-inventory.json",
                              "a903f0ec0c86e9026bf41839b9eeebe599c973b7a2de897d048480433dc8f3fd")["routes"]
    validate_candidate_manifest(base,current_controls)
    progress,_ = load(p/"progress/progress.json")
    if canonical_digest(progress)!=terminal["progress_sha256"]:
        raise ValueError("final independent progress differs from terminal")
    validate_progress(base,progress,base_sha256=terminal["parent_source_inventory_sha256"])
    windows = [base]+[pinned(p/f"window{n}/economic-source-inventory.json", w["source_inventory_sha256"])
                      for n,w in enumerate(terminal["windows"],1)]
    parents,failed,successful = collect(base,progress,terminal,windows)
    if len(failed)!=18 or sum(failed.values())!=261:
        raise ValueError("observed failed direction population differs")
    historical = [pinned(p/"bound"/name,PINNED[name]) for name in
        ("retry/economic-source-inventory.json","latest/economic-source-inventory.json")]
    old_controls = pinned(p/"bound/retry/three-hop-inventory.json",PINNED["retry/three-hop-inventory.json"])["routes"]
    retry = pinned(p/"bound/retry/retry-plan.json",PINNED["retry/retry-plan.json"])
    excluded = {identity(r["legs"]) for src in (base,*historical) for r in src["candidate_routes"]}
    excluded.update(primary_identity(r) for r in (*primary,*current_controls,*old_controls))
    excluded.update(identity(r["route"]["legs"]) for r in retry["mapping"])
    excluded.update(identity(r["legs"]) for r in previous["window"]["candidate_routes"])
    pairs,pools = pool_index(readiness)
    rows,digest,attempts,searches = choose_routes(parents,pairs,pools,excluded,failed,successful)
    if len(rows)!=222 or digest!=EXPECTED_QUEUE_SHA:
        raise ValueError("locally reconstructed novel queue differs")
    window = None
    if rows:
        window={"policy":CONTINUATION_ORDER,"parent_source_inventory_sha256":terminal["parent_source_inventory_sha256"],
            "parent_candidate_inventory_sha256":digest,"previous_progress_sha256":canonical_digest(attempts),
            "parent_candidate_count":len(rows),"start_offset":0,"stop_offset":len(rows),
            "global_candidate_ids":[r["id"] for r in rows],"candidate_routes":rows,
            "window_candidate_inventory_sha256":digest,**SAFE}
        validate_window_manifest(window,rows)
        validate_window_pool_topology(window,pools,[*primary,*current_controls])
    return {"policy":POLICY,"primary_terminal_sha256":TERMINAL_SHA,
        "prior_max_source_slot":max(r["source_slot"] for r in (*progress["attempts"],*replacement["rows"]) if r["status"]=="SOURCE_CAPTURED"),"replacement_terminal_sha256":REPLACEMENT_SHA,
        "pool_count":len(pools),"excluded_cycle_count":len(excluded),"parent_attempted":len(attempts),
        "unattempted_parents":0,"distinct_failed_directions":len(failed),
        "failed_direction_counts":[{"direction":list(e),"failed_routes":n} for e,n in sorted(failed.items())],
        "candidate_inventory_sha256":digest,"novel_alternatives":len(rows),
        "unresolved_parents":len(attempts)-len(rows),"unattempted_source_capture":len(rows),
        "source_capture_attempted":0,"fixed_path_selected":sum(r["stage"]=="fixed_path" and r["replacement_id"] is not None for r in attempts),
        "graph_selected":sum(r["stage"]=="graph_reroute" and r["replacement_id"] is not None for r in attempts),
        "alternatives_with_other_historical_empty_directions":sum(r.get("remaining_historical_empty_directions",0)>0 for r in attempts),
        "dispositions":dict(Counter(r["status"] for r in attempts)),
        "by_hops":{str(h):sum(r["hops"]==h for r in rows) for h in range(2,7)},
        "anchor_searches":len(searches),"truncated_anchor_searches":sum(not s["complete"] for s in searches),
        "attempts":attempts,"searches":searches,"window":window,"fresh_source_capture":False,
        "original_queue_coverage_modified":False,"net_profit_verified":False,**SAFE}


def audit(root,plan):
    if build(root)!=plan:
        raise ValueError("independent capture-blocked plan reconstruction differs")
    return {"policy":POLICY,"plan_sha256":canonical_digest(plan),"candidate_inventory_sha256":plan["candidate_inventory_sha256"],
        "parent_attempted":plan["parent_attempted"],"novel_alternatives":plan["novel_alternatives"],
        "unattempted_parents":0,"unattempted_source_capture":plan["unattempted_source_capture"],
        "fresh_source_capture":False,"net_profit_verified":False,**SAFE}


def bound(root):
    """Rebuild the plan before opening source RPC or consuming signed evidence."""
    p=Path(root)
    plan,_=load(p/"capture-blocked-plan.json")
    proof,_=load(p/"capture-blocked-plan-audit.json")
    if audit(p,plan)!=proof:
        raise ValueError("independent capture-blocked plan proof differs")
    previous,readiness,primary,_=require_refreshed(p/"bound")
    current=pinned(p/"bound/current/three-hop-inventory.json",
                   "a903f0ec0c86e9026bf41839b9eeebe599c973b7a2de897d048480433dc8f3fd")["routes"]
    controls=list({primary_identity(r):r for r in (*primary,*current)}.values())
    if not plan["window"] or not plan["novel_alternatives"]:
        raise ValueError("no replacement routes available to capture")
    _,pools=pool_index(readiness)
    validate_window_pool_topology(plan["window"],pools,controls)
    return plan,readiness,controls


def sizing_prior(root):
    """A complete sizing run and all six actual packet partitions are mandatory."""
    from arb.m5_full_sizing_replay import PARTITIONS, reconcile, terminals, prior_packets
    from arb.m5_replacement_preflight import add_disjoint
    p=Path(root)
    primary,replacement=terminals(p)
    prior=prior_packets(p,primary,replacement)
    results={}
    for partition in PARTITIONS:
        folder=p/"sizing-windows"/f"sizing-window-{partition}"
        replay,_=load(folder/"sizing-replay.json")
        check,_=load(folder/"sizing-audit.json")
        results[partition]=(replay,check)
    cumulative,digest=load(p/"sizing-cumulative/sizing-cumulative.json")
    verified=reconcile(p,results)
    # JSON serialization converts the recovered-route tuple pairs into lists.
    if canonical_digest(cumulative)!=canonical_digest(verified):
        raise ValueError("sizing cumulative acceptance does not reproduce")
    for partition,(_,check) in results.items():
        prior=add_disjoint(prior,check["new_packets"],label="sizing "+partition)
    if len(prior)!=66+cumulative["new_distinct_packets"]:
        raise ValueError("sizing packet partition differs")
    return prior,{"sizing_cumulative_sha256":digest,"prior_packet_partition_sha256":canonical_digest(sorted(prior))}


def activated_pricing_policy():
    """Only the sizing scope independently evaluated by the completed prior run."""
    from arb.m5_economic_campaign import UNPRICED_RECOVERY_POLICY
    from arb.m5_source_indicative_route_chain import FRESH_PUMP_FLAT_NATIVE_POLICY
    from arb.meteora_dlmm_bin_quote import SDK_ZERO_OUTPUT_STEP_POLICY
    from arb.whirlpool_ticks import SPARSE_ZERO_RANGE_POLICY
    return {"capacity_refinement_policy":UNPRICED_RECOVERY_POLICY,
            "native_pricing_policy":FRESH_PUMP_FLAT_NATIVE_POLICY,
            "dlmm_bin_policy":SDK_ZERO_OUTPUT_STEP_POLICY,
            "orca_sparse_policy":SPARSE_ZERO_RANGE_POLICY}


def authorize(root):
    plan,_,_=bound(root)
    prior,evidence=sizing_prior(root)
    return {"policy":POLICY,"plan_sha256":canonical_digest(plan),
            "candidate_inventory_sha256":plan["candidate_inventory_sha256"],
            "prior_distinct_packets":len(prior),**evidence,
            "pricing_policy":activated_pricing_policy(),
            "fresh_source_capture_authorized":True,"net_profit_verified":False,**SAFE}


def authorized_offline_policy(root):
    """The source gate's policy must match the exact research implementation."""
    p=Path(root)
    plan,_,_=bound(p)
    gate,_=load(p/"capture-authorization.json")
    safe(gate)
    if (gate.get("fresh_source_capture_authorized") is not True
            or gate.get("plan_sha256")!=canonical_digest(plan)
            or gate.get("candidate_inventory_sha256")!=plan["candidate_inventory_sha256"]
            or gate.get("pricing_policy")!=activated_pricing_policy()):
        raise ValueError("capture authorization policy differs")
    options=dict(gate["pricing_policy"])
    options["capacity_refinement"]=options.pop("capacity_refinement_policy")
    return options


def terminal_capture(root):
    """Independent reconciliation against the original blocked-parent mapping."""
    p=Path(root)
    gate,_=load(p/"capture-authorization.json")
    if gate!=authorize(p):
        raise ValueError("fresh capture authorization differs")
    plan,_,primary=bound(p)
    prior,evidence=sizing_prior(p)
    source,source_hash=load(p/"source/economic-source-inventory.json")
    report,report_hash=load(p/"results/economic-offline-report.json")
    independent,audit_hash=load(p/"results/economic-independent-audit.json")
    for record in (report,independent):
        if any(record.get(k)!=v for k,v in gate["pricing_policy"].items()):
            raise ValueError("independent fresh sizing policy differs from authorization")
    validate_candidate_manifest(source,primary)
    candidates=plan["window"]["candidate_routes"]
    if (source["continuation_window"]!=plan["window"] or source["candidate_routes"]!=candidates
            or source["unattempted_candidates"]!=0 or len(source["routes"])!=len(candidates)):
        raise ValueError("capture-blocked replacement source population differs")
    rows,packets=audited_attempt_rows(source,report,independent,global_rows=candidates,
                                    source_sha256=source_hash,report_sha256=report_hash)
    counts=progress_counts(rows,len(candidates))
    if any(counts[k] for k in ("unattempted_candidates","unattempted_pricing_candidates","unattempted_positive_candidates")):
        raise ValueError("capture-blocked replacement execution incomplete")
    if packets&prior:
        raise ValueError("replacement economic packet collides with prior partition")
    mapping={r["replacement_id"]:r for r in plan["attempts"] if r["replacement_id"] is not None}
    for row in rows:
        parent=mapping[row["id"]]
        if row["status"]=="SOURCE_CAPTURED" and row["source_slot"]<=plan["prior_max_source_slot"]:
            raise ValueError("replacement source did not advance beyond retained campaign")
        row.update(parent_primary_id=parent["original_id"],failed_direction=parent["failed_direction"],
                   parent_source_attempt_sha256=parent["source_attempt_sha256"],replacement_stage=parent["stage"])
    return {"policy":POLICY,"coverage_complete":True,"plan_sha256":canonical_digest(plan),
            "candidate_inventory_sha256":plan["candidate_inventory_sha256"],"candidate_count":len(candidates),
            "source_sha256":source_hash,"report_sha256":report_hash,"audit_sha256":audit_hash,
            "prior_distinct_packets":len(prior),"distinct_new_packets":len(packets),
            "new_packet_signatures":sorted(packets),"prior_evidence":evidence,"rows":rows,**counts,
            "fresh_source_capture":True,"original_queue_coverage_modified":False,"net_profit_verified":False,**SAFE}
