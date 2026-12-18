"""Pinned full-population sizing-only research, with independent signed controls."""
from pathlib import Path

from arb.m5_economic_campaign import (
    SAFE, validate_source_inventory, verify_capture_journal, pricing_coverage,
    rank_positive, verified_economic_packet_partition, downstream_boundary_policy,
)
from arb.m5_current_native_replay import (
    replay_population, controls_population, run_population, audit_population,
)
from arb.m5_replacement_preflight import (
    bind_active_terminal, historical_partition, initial_partition, require_preflight,
    INITIAL_DIGESTS, add_disjoint,
)
from arb.m5_retained_unpriced_recovery import load
from arb.meteora_dlmm_bin_quote import SDK_ZERO_OUTPUT_STEP_POLICY
from arb.whirlpool_ticks import SPARSE_ZERO_RANGE_POLICY

POLICY = "CURRENT_FULL_SIZING_ONLY_REPLAY_V1"
TERMINAL_DIGEST = "1aff369cba99e196bf5b9e4f12aa4aef83715c182bd77e5d771237dd499f2b26"
REPLACEMENT_DIGEST = "0b8a778398448d2ec89978aaa3ba455b409e198536dbce57fa407d2cda3c8c46"
RECOVERY_DIGEST = "40f01ff533149739315744f021b9965ae26b6fdef5b2d3073b084552adbb4f71"
ATTRIBUTION_DIGEST = "d4b6efe30f77ffc0fcc42f6b52b682f3bb37715023c7cafab66d7e6e5f8f743b"
PARTITIONS = ("0", "1", "2", "3", "4", "replacement")


def safe(record):
    if any(record.get(k) is not False for k in (*SAFE, "net_profit_verified")):
        raise ValueError("unsafe archived evidence")


def pinned(path, digest, *, source=False):
    value, actual = load(path)
    if actual != digest:
        raise ValueError("archived evidence digest differs: " + str(path))
    if source:
        if any(value.get(k) is not False for k in SAFE) or value.get("net_profit_verified", False) is not False:
            raise ValueError("unsafe source evidence")
    else:
        safe(value)
    return value


def terminals(root):
    p = Path(root)
    primary = pinned(p/"terminal/economic-queue-terminal-coverage.json", TERMINAL_DIGEST)
    replacement = pinned(p/"replacement/replacement-terminal.json", REPLACEMENT_DIGEST)
    for record, counts in ((primary, (3305, 3044, 2255, 2100, 14)),
                           (replacement, (656, 617, 510, 472, 0))):
        if (record.get("coverage_complete") is not True or
                tuple(record[k] for k in ("candidate_count", "source_captured", "complete_model",
                                           "costed_model", "independently_accepted")) != counts or
                record["attempted_candidates"] != counts[0] or
                record["pricing_attempted"] != counts[1] or
                record["positive_model"] != counts[4] or
                any(record[k] for k in ("unattempted_candidates",
                                         "unattempted_pricing_candidates",
                                         "unattempted_positive_candidates"))):
            raise ValueError("terminal population differs")
    return primary, replacement


def prior_packets(root, primary, replacement):
    p = Path(root)
    require_preflight(p/"bound")
    seen = bind_active_terminal(primary, initial_partition(p/"bound"), historical_partition(p/"bound"))
    recovery = pinned(p/"recovery/current-native-audit.json", RECOVERY_DIGEST)
    attribution = pinned(p/"attribution/attribution.json", ATTRIBUTION_DIGEST)
    if (recovery["accepted_ids"] != ["EC-00088"] or recovery["signed_recovery_verified"] is not True
            or len(recovery["new_packets"]) != 2 or attribution["id"] != "EC-00088"
            or attribution["attempted"] != 64
            or attribution["minimal_signed_sample_factor_sets"] != [["recovery_policy"]]):
        raise ValueError("signed sizing attribution differs")
    seen = add_disjoint(seen, recovery["new_packets"], label="attributed signed recovery")
    if len(seen) != 66 or replacement["prior_distinct_packets"] != len(seen) or replacement["distinct_new_packets"] != 0:
        raise ValueError("replacement and prior packet partition differs")
    return seen


def population_spec(partition, primary, replacement):
    if partition not in PARTITIONS:
        raise ValueError("unknown research partition")
    if partition == "replacement":
        return (replacement["source_sha256"], replacement["report_sha256"], replacement["audit_sha256"]), 0, 656
    n = int(partition)
    if n == 0:
        return (primary["parent_source_inventory_sha256"], *INITIAL_DIGESTS.values()), 0, primary["windows"][0]["planned_start"]
    w = primary["windows"][n-1]
    if w["window"] != n:
        raise ValueError("terminal continuation ordering differs")
    return (w["source_inventory_sha256"], w["offline_report_sha256"], w["independent_audit_sha256"]), w["planned_start"], w["actual_stop"]


def bind(root, partition):
    p = Path(root)
    primary, replacement = terminals(p)
    prior = prior_packets(p, primary, replacement)
    digests, start, stop = population_spec(partition, primary, replacement)
    source = pinned(p/"source/economic-source-inventory.json", digests[0], source=True)
    report = pinned(p/"evidence/economic-offline-report.json", digests[1])
    audit = pinned(p/"evidence/economic-independent-audit.json", digests[2])
    captured = validate_source_inventory(source)
    journal = verify_capture_journal(p/"source", source)
    counts = pricing_coverage(captured, report["pricing_rows"])
    if (len(source["routes"]) != stop-start or report["source_inventory_sha256"] != digests[0]
            or audit["source_inventory_sha256"] != digests[0] or audit["offline_report_sha256"] != digests[1]
            or report["capture_journal_audit"] != journal or audit["capture_journal_audit"] != journal
            or audit["captured_fixtures_rechecked"] != len(captured)
            or any(report.get(k) != v for k, v in counts.items())
            or counts["unattempted_pricing_candidates"] != 0
            or rank_positive(report["pricing_rows"]) != report["ranked_positive"]):
        raise ValueError("window original source/economic binding differs")
    for record in (report, audit):
        if (record["dlmm_bin_policy"] != SDK_ZERO_OUTPUT_STEP_POLICY
                or record["orca_sparse_policy"] != SPARSE_ZERO_RANGE_POLICY
                or record["capacity_refinement_policy"] != downstream_boundary_policy()):
            raise ValueError("window archived native or sizing policy differs")
    if not verified_economic_packet_partition(report, audit) <= prior:
        raise ValueError("archived window packets outside prior partition")
    return captured, report, prior


def replay(root, partition):
    captured, report, prior = bind(root, partition)
    return replay_population(Path(root)/"source", captured, report, prior, composed=False, policy=POLICY)


def selected(root, partition, archived):
    captured, report, prior = bind(root, partition)
    return controls_population(Path(root)/"source", captured, report, prior, archived,
                               composed=False, policy=POLICY)


def run(root, partition, archived, output):
    controls, prior = selected(root, partition, archived)
    return run_population(controls, prior, output, "http://127.0.0.1:8899", composed=False)


def audit(root, partition, archived, output):
    controls, prior = selected(root, partition, archived)
    return audit_population(controls, prior, output, composed=False)


def reconcile(root, results):
    primary, replacement = terminals(root)
    prior = prior_packets(root, primary, replacement)
    if set(results) != set(PARTITIONS):
        raise ValueError("missing or duplicate replay partitions")
    summary = {}
    old_positives = set()
    recovered = []
    for partition in PARTITIONS:
        report, audit_record = results[partition]
        safe(report)
        safe(audit_record)
        if (report["policy"] != POLICY or report["native_nonregression"] is not True
                or report["unattempted"] != 0 or report["prior_distinct_packets"] != 66
                or report["attempted"] != len(report["rows"])):
            raise ValueError("partition replay regression or incomplete coverage")
        _, start, stop = population_spec(partition, primary, replacement)
        ids = {r["id"] for r in report["rows"]}
        if len(ids) != len(report["rows"]) or any(
                rid != "EC-%05d" % int(rid[3:]) or not 0 <= int(rid[3:]) < stop-start for rid in ids):
            raise ValueError("partition route identifiers differ")
        for row in report["rows"]:
            if any(row.get(k) is not False for k in SAFE):
                raise ValueError("unsafe replay row")
        if partition == "replacement":
            terminal_rows = {r["id"]:r for r in replacement["rows"] if r["status"]=="SOURCE_CAPTURED"}
            if ids != set(terminal_rows) or any(
                    any(r[k] != terminal_rows[r["id"]][k] for k in ("source_slot","manifest_sha256","fixture_sha256"))
                    for r in report["rows"]):
                raise ValueError("replacement source identities differ from terminal")
        selected_ids = [r["id"] for r in report["selected_controls"]]
        if (len(set(selected_ids)) != len(selected_ids) or not set(selected_ids) <= ids
                or audit_record["selected"] != len(selected_ids)
                or audit_record["attempted"] != len(selected_ids)
                or audit_record["unattempted_recovery_controls"] != 0
                or audit_record["independently_accepted"] != len(selected_ids)
                or audit_record["accepted_ids"] != selected_ids
                or [r["id"] for r in audit_record["rows"]] != selected_ids
                or any(r.get("exact_native_parity") is not True for r in audit_record["rows"])
                or len(audit_record["new_packets"]) != 2*len(selected_ids)):
            raise ValueError("signed control not independently accepted")
        prior = add_disjoint(prior, audit_record["new_packets"], label=partition)
        for r in report["baseline_positive"]:
            if partition == "replacement":
                raise ValueError("unexpected historical replacement positive")
            old_positives.add(("EC-%05d" % (start+int(r["id"][3:])), r["amount"], r["modeled_net"]))
        recovered.extend((partition, rid) for rid in report["recovered_routes"])
        summary[partition] = {k: report[k] for k in ("attempted", "baseline_complete", "candidate_complete",
                                                     "baseline_costed", "candidate_costed")}
        summary[partition]["accepted_controls"] = len(selected_ids)
    expected = {(r["id"], r["amount"], r["modeled_net"])
                for group in primary["positive_candidates_by_start_mint"] for r in group["ranked"]}
    if old_positives != expected:
        raise ValueError("terminal original positive ranks differ")
    for partitions, counts in ((PARTITIONS[:-1], (3044,2255,2100)), (("replacement",), (617,510,472))):
        if tuple(sum(summary[p][k] for p in partitions) for k in
                 ("attempted", "baseline_complete", "baseline_costed")) != counts:
            raise ValueError("cumulative replay coverage differs")
    return {"policy": POLICY, "partitions": summary, "attempted": 3661,
            "unattempted": 0, "recovered_routes": recovered,
            "new_distinct_packets": len(prior)-66, "native_nonregression": True,
            "original_queue_coverage_modified": False, "fresh_source_capture": False,
            "net_profit_verified": False, **SAFE}
