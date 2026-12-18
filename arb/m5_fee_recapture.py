"""Reprice three historical gross-positive cycles under fresh fee contexts."""
from pathlib import Path
from arb import m5_capture_blocked_reroute as prior

TARGETS = ((1069, 727), (1982, 740), (2711, 569))


def inputs(root):
    p = Path(root)
    terminal = prior.pinned(p/"terminal/economic-queue-terminal-coverage.json", prior.TERMINAL_SHA)
    base = prior.pinned(p/"bound/current/economic-source-inventory.json", terminal["parent_source_inventory_sha256"])
    controls = prior.pinned(p/"bound/current/three-hop-inventory.json",
        "a903f0ec0c86e9026bf41839b9eeebe599c973b7a2de897d048480433dc8f3fd")["routes"]
    _, readiness, historical, _ = prior.require_refreshed(p/"bound")
    controls = list({prior.primary_identity(r): r for r in historical + controls}.values())
    selected, origins = [], []
    for n, (global_id, local_id) in enumerate(TARGETS, 1):
        report = prior.pinned(p/f"window{n}/economic-offline-report.json", terminal["windows"][n-1]["offline_report_sha256"])
        route = base["candidate_routes"][global_id]
        old, = [r for r in report["pricing_rows"] if r["id"] == f"EC-{local_id:05d}"]
        samples = old["size_plan"]["samples"]
        if (route["legs"] != old["legs"] or not any((s.get("gross") or 0)>0 for s in samples)
                or any(s.get("estimated_net") is not None for s in samples)):
            raise ValueError("historical route or uncosted sample evidence differs")
        selected.append(route)
        origins.append({"id":route["id"], "source_slot":old["source_slot"], "report_sha256":terminal["windows"][n-1]["offline_report_sha256"]})
    rows, digest = prior.candidate_manifest(selected)
    window = dict(policy=prior.CONTINUATION_ORDER, parent_source_inventory_sha256=terminal["parent_source_inventory_sha256"],
        parent_candidate_inventory_sha256=digest, previous_progress_sha256=prior.canonical_digest(origins),
        parent_candidate_count=len(rows), start_offset=0, stop_offset=len(rows), global_candidate_ids=[r["id"] for r in rows],
        candidate_routes=rows, window_candidate_inventory_sha256=digest, **prior.SAFE)
    _, pools = prior.pool_index(readiness)
    prior.validate_window_pool_topology(window, pools, controls)
    return dict(window=window, origins=origins, candidate_inventory_sha256=digest, **prior.SAFE), readiness, controls


def build(root):
    return inputs(root)[0]


def audit(root, plan):
    if build(root) != plan:
        raise ValueError("fee retry manifest differs")
    return dict(plan_sha256=prior.canonical_digest(plan), **prior.SAFE)


def bound(root):
    plan, readiness, controls = inputs(root)
    if prior.load(Path(root)/"fee-recapture-plan.json")[0] != plan or prior.load(Path(root)/"fee-recapture-plan-audit.json")[0] != audit(root, plan):
        raise ValueError("retained fee retry manifest differs")
    return plan, readiness, controls


def authorize(root):
    plan, _, _ = bound(root)
    packets, evidence = prior.sizing_prior(root)
    return dict(plan_sha256=prior.canonical_digest(plan), candidate_inventory_sha256=plan["candidate_inventory_sha256"],
        prior_distinct_packets=len(packets), fresh_source_capture_authorized=True,
        pricing_policy=prior.activated_pricing_policy(), **evidence, **prior.SAFE)


def authorized_offline_policy(root):
    plan, _, _ = bound(root)
    gate, _ = prior.load(Path(root)/"capture-authorization.json")
    if gate["plan_sha256"] != prior.canonical_digest(plan) or gate["pricing_policy"] != prior.activated_pricing_policy():
        raise ValueError("fee retry authorization differs")
    options = dict(gate["pricing_policy"])
    options["capacity_refinement"] = options.pop("capacity_refinement_policy")
    return options


def terminal_capture(root):
    p = Path(root)
    plan, _, controls = bound(p)
    if authorize(p) != prior.load(p/"capture-authorization.json")[0]:
        raise ValueError("capture gate differs")
    source, sh = prior.load(p/"source/economic-source-inventory.json")
    report, rh = prior.load(p/"results/economic-offline-report.json")
    check, _ = prior.load(p/"results/economic-independent-audit.json")
    prior.validate_candidate_manifest(source, controls)
    if source["continuation_window"] != plan["window"] or len(source["routes"]) != 3 or source["unattempted_candidates"]:
        raise ValueError("incomplete fee retry population")
    rows, packets = prior.audited_attempt_rows(source,report,check,global_rows=plan["window"]["candidate_routes"],source_sha256=sh,report_sha256=rh)
    if packets & prior.sizing_prior(p)[0]:
        raise ValueError("prior packet reused")
    for row, origin in zip(rows, plan["origins"]):
        if row["status"] == "SOURCE_CAPTURED" and row["source_slot"] <= origin["source_slot"]:
            raise ValueError("stale recapture")
        row["original_id"] = origin["id"]
    return dict(rows=rows, **prior.progress_counts(rows,3), **prior.SAFE)
