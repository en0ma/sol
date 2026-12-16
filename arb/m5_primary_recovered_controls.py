"""Verify newly recovered latest-primary native models without changing old evidence."""
import hashlib
import json
import re
from pathlib import Path

from arb.m5_economic_campaign import (
    SAFE, _fixture, _write, bound_native_control_cost_matches,
    reconcile_archived_dlmm_receipt, run_bound_native_control,
    verified_economic_packet_partition,
)
from arb.m5_full_sdk_replay import bind_window
from arb.m5_offline_candidate_fork import fresh_candidate_fork, POLICY as FORK_POLICY
from arb.m5_primary_promoted_replay import cumulative, replay, global_id
from arb.m5_retained_refresh import require_completed_primary
from arb.m5_retained_unpriced_recovery import load, TERMINAL_SHA
from arb.m5_source_indicative_route_chain import campaign_contextual_economic_model
from arb.meteora_dlmm_bin_quote import sdk_zero_output_step_scope
from arb.whirlpool_ticks import sparse_zero_range_scope

CONTROL = "LATEST_PRIMARY_RECOVERED_SIGNED_CONTROL_V1"
WINDOW = 1
RECOVERED = ("EC-00385", "EC-00960")
POSITIVE = "EC-00960"


def recovery_population(summary):
    """Allow additional positives only after preserving every prior ranked model."""
    if (summary["attempted"] != 2965 or summary["unattempted"] != 0
            or summary["lost_routes"] or summary["lost_costed_routes"]
            or summary["changed_complete_sample_routes"]
            or tuple(summary["recovered_routes"]) != RECOVERED):
        raise ValueError("latest primary recovery population or native regression differs")
    old = summary["baseline_positive"]
    promoted = summary["promoted_positive"]
    old_ids = {r["id"] for r in old}
    new = [r for r in promoted if r["id"] not in old_ids]
    if (len(old) != 7 or len(old_ids) != 7 or len(promoted) != 8
            or [r for r in promoted if r["id"] in old_ids] != old
            or len(new) != 1 or new[0]["id"] != POSITIVE
            or new[0]["amount"] != 578125000 or new[0]["modeled_net"] != 9626300):
        raise ValueError("latest primary positive model population differs")
    return new[0]


def prior_packets(terminal, historical_path, recovery_audits):
    historical, digest = load(historical_path)
    if (digest != TERMINAL_SHA or historical["coverage_complete"] is not True
            or len(set(historical["packet_signatures"])) != 6):
        raise ValueError("historical terminal packet evidence differs")
    seen = set(terminal["packet_signatures"])
    old = set(historical["packet_signatures"])
    if seen & old:
        raise ValueError("primary and historical packet populations overlap")
    seen.update(old)
    if len(recovery_audits) != 4:
        raise ValueError("all previous signed recovery audits required")
    for path, expected in zip(recovery_audits, (1, 3, 1, 1)):
        report, _ = load(path)
        packets = report["new_packets"]
        if (report["attempted"] != expected or report["independently_accepted"] != expected
                or report["exact_native_parity"] != expected or len(set(packets)) != 2*expected
                or len(packets) != 2*expected or seen.intersection(packets)
                or any(report.get(k) is not False for k in SAFE)):
            raise ValueError("prior recovery packet evidence differs")
        seen.update(packets)
    return seen


def select_sample(row, positive):
    samples = row["new_complete_samples"]
    if not samples or any(any(s.get(k) is not False for k in SAFE) for s in samples):
        raise ValueError("recovery samples missing or unsafe")
    if positive:
        matches = [s for s in samples if s["amount"] == positive["amount"]
                   and s["estimated_net"] == positive["modeled_net"]]
        if len(matches) != 1:
            raise ValueError("ranked recovery sample differs")
        return matches[0]
    if any(s["estimated_net"] is not None for s in samples):
        raise ValueError("expected native-only recovery with unconverted cost")
    return min(samples, key=lambda s: (abs(s["amount"]-100000), s["amount"]))


def bind(root):
    root = Path(root)
    terminal_path = root/"terminal/economic-queue-terminal-coverage.json"
    terminal = require_completed_primary(terminal_path)
    windows = [json.loads((root/"windows"/f"primary-promoted-replay-window-{i}"/
                           "primary-promoted-replay.json").read_bytes()) for i in range(5)]
    summary = cumulative(windows, terminal_path)
    archived = json.loads((root/"cumulative/primary-promoted-cumulative.json").read_bytes())
    if summary != archived:
        raise ValueError("archived full-population replay does not reconcile")
    positive = recovery_population(summary)
    # Independently recompute the original and both promoted policies for the
    # entire affected window, rather than trusting a selected sample artifact.
    if replay(root/"source", root/"evidence", terminal_path, window=WINDOW) != windows[WINDOW]:
        raise ValueError("affected source window does not reproduce")
    captured, report, offset, _ = bind_window(
        root/"source", root/"evidence", terminal_path, WINDOW, latest_primary=True)
    prior = prior_packets(terminal, root/"historical/economic-queue-terminal-coverage.json",
                          [root/"prior"/name/"audit.json" for name in
                           ("sdk-recovered-audit-2", "sdk-recovered-audit-4",
                            "sparse-recovered-audit-1", "sparse-recovered-audit-3")])
    audit = json.loads((root/"evidence/economic-independent-audit.json").read_bytes())
    if not verified_economic_packet_partition(report, audit) <= set(terminal["packet_signatures"]):
        raise ValueError("original window packet partition differs")
    originals = {r["id"]: r for r in captured}
    controls = []
    for row in windows[WINDOW]["rows"]:
        if row["id"] not in RECOVERED:
            continue
        original = originals[row["local_id"]]
        if (row["id"] != global_id(offset, original["id"])
                or row["old"]["complete"] or not row["promoted"]["complete"]
                or any(row[k] != original[k] for k in
                       ("source_slot", "manifest_sha256", "fixture_sha256"))):
            raise ValueError("recovery source identity differs")
        fixture = _fixture(root/"source", original)
        sample = select_sample(row, positive if row["id"] == POSITIVE else None)
        net = sample["estimated_net"]
        selected = {k: original[k] for k in
                    ("id", "source_slot", "manifest_sha256", "fixture_sha256", "start_mint", "hops")}
        selected.update(control=CONTROL, global_id=row["id"], amount=sample["amount"],
                        output=sample["output"], gross=sample["gross"], estimated_net=net,
                        nonpositive=None if net is None else net <= 0,
                        net_profit_verified=False, **SAFE)
        if sample.get("campaign_native_pricing_policy") is not None:
            selected["campaign_native_pricing_policy"] = sample["campaign_native_pricing_policy"]
        with sdk_zero_output_step_scope(), sparse_zero_range_scope():
            model = campaign_contextual_economic_model(fixture, amount_in=selected["amount"],
                        native_pricing_policy=selected.get("campaign_native_pricing_policy"))
        if (model["status"] != "PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
                or model["output_base_units"] != selected["output"]
                or model["gross_delta"] != selected["gross"]
                or not bound_native_control_cost_matches(selected, model, allow_uncosted=True)):
            raise ValueError("recovered source model does not reproduce")
        controls.append((original, fixture, selected, model))
    if tuple(c[2]["global_id"] for c in controls) != RECOVERED:
        raise ValueError("recovered control coverage differs")
    return controls, prior, summary


def run(root, output, rpc="http://127.0.0.1:8899"):
    controls, prior, _ = bind(root)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    seen = set(prior)
    rows = []
    for original, fixture, control, model in controls:
        with fresh_candidate_fork(rpc, original["id"], output/"fork-logs") as lifecycle:
            with sdk_zero_output_step_scope(), sparse_zero_range_scope():
                result = run_bound_native_control(rpc, fixture, original, control, model, seen,
                    output/original["id"], control=CONTROL, allow_uncosted=True)
        if seen.intersection(result["new_packets"]):
            raise ValueError("recovery control reused a packet")
        seen.update(result["new_packets"])
        rows.append({"global_id": control["global_id"], "lifecycle": lifecycle, "result": result})
    report = {"control": CONTROL, "rows": rows, "new_packets": sorted(seen-prior),
              "net_profit_verified": False, **SAFE}
    _write(output/"report.json", report)
    return report


def audit(root, output):
    controls, prior, summary = bind(root)
    output = Path(output)
    report = json.loads((output/"report.json").read_bytes())
    if (report.get("control") != CONTROL or len(report["rows"]) != len(controls)
            or any(report.get(k) is not False for k in (*SAFE, "net_profit_verified"))):
        raise ValueError("signed recovery population differs")
    rows, seen, containers = [], set(prior), set()
    for (original, fixture, control, model), row in zip(controls, report["rows"]):
        folder = output/original["id"]
        lifecycle = row["lifecycle"]
        cid = lifecycle.get("container_id")
        result = json.loads((folder/"control-result.json").read_bytes())
        if (row["global_id"] != control["global_id"] or row["result"] != result
                or result["selected"] != control or result["control"] != CONTROL
                or json.loads((folder/"source-model.json").read_bytes()) != model
                or any(result.get(k) is not False for k in
                       (*SAFE, "net_profit_verified", "fresh_source_capture", "independent_svm_replay"))
                or lifecycle.get("policy") != FORK_POLICY or lifecycle.get("candidate_id") != original["id"]
                or not isinstance(cid, str) or not re.fullmatch(r"[0-9a-f]{64}", cid)
                or cid in containers or any(lifecycle.get(k) is not False for k in
                       (*SAFE, "source_rpc_configured", "independent_svm_replay"))):
            raise ValueError("signed recovery identity differs")
        containers.add(cid)
        receipt = folder/"signed-receipt.json"
        if result["receipt_sha256"] is None:
            if (receipt.exists() or result["status"] != "SIGNED_PREPARATION_BLOCKED"
                    or result["new_packets"] or not isinstance(result.get("error_class"), str)):
                raise ValueError("preparation blocker evidence differs")
        else:
            raw = receipt.read_bytes()
            if hashlib.sha256(raw).hexdigest() != result["receipt_sha256"]:
                raise ValueError("signed receipt digest differs")
            with sdk_zero_output_step_scope(), sparse_zero_range_scope():
                rebuilt = reconcile_archived_dlmm_receipt(fixture, original, control, model,
                                                          json.loads(raw), seen)
            if any(result.get(k) != v for k, v in rebuilt.items()) or seen.intersection(rebuilt["new_packets"]):
                raise ValueError("independent receipt evidence differs")
            seen.update(rebuilt["new_packets"])
        matched = (result["status"] == "INDEPENDENT_SIGNED_ROLLBACK_ACCEPTED"
                   and result.get("source_terminal_matches") is True
                   and result["comparison"].get("all_execution_leg_outputs_match") is True)
        rows.append({"id": control["global_id"], "source_slot": original["source_slot"],
                     "hops": original["hops"], "amount": control["amount"],
                     "modeled_output": control["output"], "modeled_net": control["estimated_net"],
                     "exact_native_parity": matched, "receipt_sha256": result["receipt_sha256"],
                     "status": result["status"], "result": result, **SAFE})
    if sorted(seen-prior) != report["new_packets"]:
        raise ValueError("signed control packet partition differs")
    accepted = [r["id"] for r in rows if r["exact_native_parity"]]
    return {"control": CONTROL, "attempted": len(rows), "unattempted_recovery_controls": len(RECOVERED)-len(rows),
            "independently_accepted": len(accepted), "accepted_ids": accepted,
            "new_positive_signing_attempted": sum(r["id"] == POSITIVE for r in rows),
            "new_positive_signed_native_parity": POSITIVE in accepted,
            "new_packets": sorted(seen-prior), "prior_distinct_packets": len(prior),
            "native_recovery_gate": tuple(accepted) == RECOVERED and len(seen-prior) == 4,
            "historical_replay": summary, "rows": rows,
            "original_queue_coverage_modified": False, "net_profit_verified": False, **SAFE}
