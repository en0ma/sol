"""Durable refresh sessions over the existing inline native economic scanner.

Each epoch owns fresh contextual fixtures. Readiness records are discovery
hints for the capture engine, which reauthenticates each selected direction.
Signing remains a separate isolated-offline operation on the retained bytes.
"""
import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import time
import uuid

from arb.continuous_source_scanner import (
    SAFE, VALIDATED_NATIVE_POLICY, audit_shadow_scan, shadow_economic_scan,
    validate_shadow_limits,
)

POLICY = "REFRESHABLE_M5_ECONOMIC_EPOCH_V2"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def load(path):
    raw = Path(path).read_bytes()
    return json.loads(raw), digest(raw)


def save(path, value):
    path = Path(path)
    temporary = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        with temporary.open("x", encoding="utf-8") as stream:
            json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


@contextmanager
def operation(root):
    with (Path(root) / ".operation.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError("another epoch operation is running") from exc
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def artifacts(root):
    root = Path(root)
    return {str(path.relative_to(root)): digest(path.read_bytes())
            for path in sorted(root.rglob("*")) if path.is_file()}


def validate_config(config):
    validate_shadow_limits(config["capture_seconds"], config["pricing_seconds"],
                           config["max_slot_lag"])
    if (type(config["capture_limit"]) is not int or not 1 <= config["capture_limit"] <= 200
            or type(config["max_age_seconds"]) is not int or not 1 <= config["max_age_seconds"] <= 3600
            or any(type(config[k]) is not int or config[k] < 0
                   for k in ("route_offset", "fee_batch_offset"))):
        raise ValueError("invalid refresh epoch configuration")
    page=config.get("fee_terminal_page")
    if page is not None and (type(page) is not int or page<0):
        raise ValueError("invalid refresh fee terminal page")
    entry=config.get("fee_entry_rotation")
    if entry is not None and (page is None or type(entry) is not int or entry<0):
        raise ValueError("invalid refresh fee entry rotation")


def evidence(root, state):
    if (state.get("policy") != POLICY
            or any(state.get(k) is not False for k in (*SAFE, "net_profit_verified"))):
        raise ValueError("unsafe epoch identity")
    validate_config(state["config"])
    if artifacts(Path(root) / "source") != state["source_artifacts"]:
        raise ValueError("epoch source artifacts changed")
    readiness, readiness_hash = load(Path(root) / "readiness.json")
    if readiness_hash != state["readiness_sha256"]:
        raise ValueError("epoch discovery hints changed")
    report, _ = load(Path(root) / "source/shadow-economic-report.json")
    if "targets_sha256" in state:
        targets,targets_hash=load(Path(root)/"targets.json")
        if targets_hash!=state["targets_sha256"] or report.get("refresh_targets")!=targets:
            raise ValueError("epoch selected targets changed")
    elif report.get("refresh_targets") is not None:
        raise ValueError("epoch targets lack input binding")
    config = state["config"]
    if config.get("fee_terminal_page")!=report.get("fee_terminal_page"):
        raise ValueError("epoch terminal page differs from capture policy")
    if config.get("fee_entry_rotation")!=report.get("fee_entry_rotation"):
        raise ValueError("epoch entry rotation differs from capture policy")
    if config.get("fee_terminal_page") is not None:
        from arb.m5_fee_conversion_paths import FeeConversionIndex,terminal_page_size,validate_entry_rotation
        pools=[dict(venue=venue,address=p["pool"],mints=p["mints"],verified=True)
               for venue,records in readiness["authenticated_pools"].items() for p in records]
        index=FeeConversionIndex(pools)
        source,_=load(Path(root)/"source/economic-source-inventory.json")
        for row in source["routes"]:
            terminal_page_size(row["fee_conversion_path_candidates"])
            if config.get("fee_entry_rotation") is not None:
                validate_entry_rotation(row["fee_conversion_path_candidates"])
            expected=index.candidates(row["start_mint"],row["legs"],limit=16,diverse=True,
                **({"entry_rotation":config["fee_entry_rotation"]} if config.get("fee_entry_rotation") is not None else {}),
                terminal_diverse=True,terminal_page=config["fee_terminal_page"])
            if row["fee_conversion_path_candidates"]!=expected:
                raise ValueError("epoch terminal page does not reproduce from discovery hints")
    if (report.get("native_quote_policy") != VALIDATED_NATIVE_POLICY
            or report.get("fee_portfolio_batch_offset") != config["fee_batch_offset"]
            or report["capture_rotation"]["requested_offset"] != config["route_offset"]
            or report["capture_limit"] != config["capture_limit"]
            or report["maximum_slot_lag"] != config["max_slot_lag"]
            or report["capture_seconds"] != config["capture_seconds"]
            or report["pricing_seconds"] != config["pricing_seconds"]):
        raise ValueError("epoch capture policy differs")
    return report


def capture(rpc, directory, readiness, *, capture_limit=3, capture_seconds=120,
            pricing_seconds=120, max_slot_lag=16, max_age_seconds=60,
            route_offset=0, fee_batch_offset=0,target_routes=None,fee_terminal_page=None,fee_entry_rotation=None):
    from arb.m5_economic_campaign import refresh_target_manifest
    targets=refresh_target_manifest(target_routes) if target_routes is not None else None
    config = dict(capture_limit=capture_limit, capture_seconds=capture_seconds,
                  pricing_seconds=pricing_seconds, max_slot_lag=max_slot_lag,
                  max_age_seconds=max_age_seconds, route_offset=route_offset,
                  fee_batch_offset=fee_batch_offset)
    if fee_terminal_page is not None:
        config["fee_terminal_page"]=fee_terminal_page
    if fee_entry_rotation is not None:
        config["fee_entry_rotation"]=fee_entry_rotation
    validate_config(config)
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=False)
    with operation(root):
        state = dict(policy=POLICY, epoch_id=uuid.uuid4().hex, config=config,
                     status="CAPTURING", started_unix=int(time.time()),
                     net_profit_verified=False, **SAFE)
        save(root / "epoch.json", state)
        save(root / "readiness.json", readiness)
        if targets is not None:
            save(root/"targets.json",targets)
            state["targets_sha256"]=load(root/"targets.json")[1]
        try:
            result = shadow_economic_scan(rpc, readiness, root / "source",
                capture_limit=capture_limit, capture_seconds=capture_seconds,
                pricing_seconds=pricing_seconds, max_slot_lag=max_slot_lag,
                target_unique_starts=1, rotation_offset=route_offset,
                native_quote_policy=VALIDATED_NATIVE_POLICY, fee_batch_offset=fee_batch_offset,
                **({"fee_terminal_page":fee_terminal_page} if fee_terminal_page is not None else {}),
                **({"fee_entry_rotation":fee_entry_rotation} if fee_entry_rotation is not None else {}),
                **({"refresh_targets":targets} if targets is not None else {}))
            state.update(status="CAPTURED", completed_unix=int(time.time()),
                         readiness_sha256=load(root / "readiness.json")[1],
                         source_artifacts=artifacts(root / "source"),
                         next_route_offset=route_offset + result["capture_attempts"],
                         next_fee_batch_offset=fee_batch_offset + 3)
        except Exception as exc:
            state.update(status="CAPTURE_FAILED", error_class=type(exc).__name__,
                         diagnostic=str(exc)[:320])
            save(root / "epoch.json", state)
            raise
        save(root / "epoch.json", state)
    return state


def audit(directory):
    root = Path(directory)
    with operation(root):
        state, _ = load(root / "epoch.json")
        if state["status"] not in ("CAPTURED", "AUDITED", "SIMULATED", "SIMULATION_FAILED"):
            raise ValueError("epoch capture is incomplete")
        evidence(root, state)
        proof = audit_shadow_scan(root / "source")
        save(root / "native-audit.json", proof)
        state["native_audit_sha256"] = load(root / "native-audit.json")[1]
        if state["status"] == "CAPTURED":
            state["status"] = "AUDITED"
        save(root / "epoch.json", state)
    return proof


def audit_simulation(directory):
    """Reopen simulation receipts and rederive the independent campaign audit."""
    from arb.m5_economic_campaign import audit_economic_campaign
    root = Path(directory)
    with operation(root):
        state, _ = load(root / "epoch.json")
        if state["status"] != "SIMULATED":
            raise ValueError("completed simulation required")
        evidence(root, state)
        destination = root / "simulations" / f"attempt-{state['simulation_attempts']:05d}"
        if artifacts(destination) != state["simulation_artifacts"]:
            raise ValueError("epoch simulation artifacts changed")
        proof, _ = load(destination / "economic-independent-audit.json")
        rebuilt = audit_economic_campaign(destination, primary_rows=[], audit_seconds=3600)
        if proof != rebuilt:
            raise ValueError("epoch simulation audit does not reproduce")
    return rebuilt


def audit_series(directory):
    """Recompute epochs and account for actual fee paths captured at each slot."""
    from arb.m5_economic_campaign import _fixture,identity,validate_source_inventory
    from arb.m5_fee_path_portfolio import path_coverage
    root=Path(directory)
    with operation(root):
        session,_=load(root/"session.json")
        if session.get("policy")!=POLICY or any(session.get(k) is not False for k in SAFE):
            raise ValueError("invalid refresh session")
        epochs=[(folder,load(folder/"epoch.json")[0]) for folder in root.glob("epoch-*")
                if folder.is_dir()]
        order=session.get("epoch_folders")
        if (not isinstance(order,list) or any(not isinstance(name,str) for name in order)
                or len(order)!=len(set(order))):
            raise ValueError("refresh session epoch order is missing or ambiguous")
        known={folder.name for folder,state in epochs if state["status"]!="CAPTURE_FAILED"}
        if known!=set(order):
            raise ValueError("refresh session omitted or added a completed epoch")
        positions={name:i for i,name in enumerate(order)}
        epochs.sort(key=lambda item:positions.get(item[0].name,-1))
        observations=[];failures=[];last_slots={};fee_paths={};target_ids={};scheduled={};rejections={}
        target_plan=None
        for folder,state in epochs:
            if state.get("policy")!=POLICY or any(state.get(k) is not False for k in SAFE):
                raise ValueError("unsafe refresh series epoch")
            if state["status"]=="CAPTURE_FAILED":
                failures.append({"epoch_id":state["epoch_id"],"error_class":state["error_class"],**SAFE})
                continue
            audit(folder)
            summary=report(folder)
            source,_=load(folder/"source/economic-source-inventory.json")
            selected=source.get("refresh_targets")
            if selected is None:
                raise ValueError("targeted refresh series requires an explicit route set")
            if target_plan is None:
                target_plan=selected
                target_ids={identity(r["legs"]):rid for r,rid in zip(
                    selected["candidate_routes"],selected["source_candidate_ids"])}
            elif target_plan!=selected:
                raise ValueError("refresh series target manifest changed")
            captured=validate_source_inventory(source)
            for row in source["routes"]:
                planned=row.get("fee_conversion_path_candidates",{}).get("paths",[])
                scheduled.setdefault(identity(row["legs"]),set()).update(identity(p["legs"]) for p in planned)
            path_count=0
            for row in captured:
                key=identity(row["legs"])
                slot=row["source_slot"]
                if key in last_slots and slot<=last_slots[key]:
                    raise ValueError("repeated target capture did not advance its source slot")
                last_slots[key]=slot
                fixture=_fixture(folder/"source",row)
                paths=fee_paths.setdefault(key,set())
                plan=row.get("fee_conversion_path_candidates")
                if plan is not None:
                    for coverage in path_coverage(fixture,plan):
                        path=identity(coverage["legs"])
                        scheduled.setdefault(key,set()).add(path)
                        if coverage["status"]=="CAPTURED":
                            paths.add(path);path_count+=1
                        elif coverage["status"]!="UNATTEMPTED":
                            rejections.setdefault(key,{})[path]=coverage
            observations.append({"epoch_id":state["epoch_id"],"evidence_folder":folder.name,
                "fee_batch_offset":state["config"]["fee_batch_offset"],
                "fee_terminal_page":state["config"].get("fee_terminal_page"),
                "fee_entry_rotation":state["config"].get("fee_entry_rotation"),
                "capture_attempts":source["candidate_count"]-source["unattempted_candidates"],
                "source_captured":len(captured),"captured_fee_paths":path_count,
                "source_slots":[r["source_slot"] for r in captured],
                "costed_candidates":summary["costed_candidates"],
                "complete_model_samples":summary["complete_model_samples"],
                "costed_model_samples":summary["costed_model_samples"],
                "positive_model_count":summary["positive_model_count"],**SAFE})
        if not observations:
            raise ValueError("no independently audited target refresh epochs")
        if session.get("latest_epoch")!=observations[-1]["evidence_folder"]:
            raise ValueError("refresh session latest pointer differs from audited series")
        if digest(json.dumps(target_plan,sort_keys=True).encode())!=session.get("target_selection_sha256"):
            raise ValueError("refresh session target selection differs from audited epochs")
        totals={k:sum(r[k] for r in observations) for k in (
            "capture_attempts","source_captured","captured_fee_paths",
            "complete_model_samples","costed_model_samples","positive_model_count")}
        targets=[]
        for key,rid in target_ids.items():
            captured=fee_paths.get(key,set())
            rejected=rejections.get(key,{})
            uncaptured=[r for path,r in rejected.items() if path not in captured]
            targets.append({"source_candidate_id":rid,"last_source_slot":last_slots.get(key),
                "sampled_fee_paths":len(scheduled.get(key,set())),
                "distinct_captured_fee_paths":len(captured),
                "fee_capture_coverage_status":("FULL_SAMPLED_SOURCE_CAPTURE" if
                    scheduled.get(key,set())<=captured else "PARTIAL_SAMPLED_SOURCE_CAPTURE"),
                "uncaptured_rejected_fee_paths":uncaptured,
                "unattempted_fee_paths":len(scheduled.get(key,set())-captured-set(rejected)),**SAFE})
        result={"policy":POLICY,"status":"TARGET_REFRESH_SERIES_INDEPENDENTLY_RECHECKED",
            "audited_epochs":len(observations),"failed_epochs":failures,"epochs":observations,
            "targets":targets,"totals":totals,
            "net_profit_verified":False,**SAFE}
        save(root/"refresh-series-audit.json",result)
    return result


def report(directory, *, current_slot=None, now_unix=None):
    root = Path(directory)
    state, _ = load(root / "epoch.json")
    observed = evidence(root, state)
    now = int(time.time()) if now_unix is None else now_unix
    if type(now) is not int or now < state["completed_unix"]:
        raise ValueError("invalid epoch publication time")
    if current_slot is not None and (type(current_slot) is not int
            or current_slot < observed["final_observed_slot"]):
        raise ValueError("invalid epoch publication slot")
    independently_audited = state["status"] in ("AUDITED", "SIMULATED", "SIMULATION_FAILED")
    if independently_audited and load(root / "native-audit.json")[1] != state["native_audit_sha256"]:
        raise ValueError("epoch native audit changed")
    if state["status"] == "SIMULATED":
        simulation = root / "simulations" / f"attempt-{state['simulation_attempts']:05d}"
        if artifacts(simulation) != state["simulation_artifacts"]:
            raise ValueError("epoch simulation artifacts changed")
    elapsed = now - state["started_unix"]
    expired = elapsed >= state["config"]["max_age_seconds"]
    candidates = []
    if independently_audited and not expired and current_slot is not None:
        from arb.continuous_source_scanner import shadow_current_candidates
        candidates = shadow_current_candidates(observed["ranked_positive_message_fee_model"],
            observed["slot_observations"], current_slot, state["config"]["max_slot_lag"])
    fields = ("source_captured", "candidate_count", "capture_attempts", "priced_candidates",
              "costed_candidates", "complete_model_samples", "costed_model_samples",
              "positive_model_count", "unattempted_pricing_candidates", "source_unattempted_candidates")
    return dict(policy=POLICY, epoch_id=state["epoch_id"], status=state["status"],
        independently_audited=independently_audited, expired=expired,
        elapsed_seconds=elapsed, publication_slot=current_slot,
        current_model_candidates=candidates, current_model_count=len(candidates),
        recorded_model_candidates=observed["ranked_positive_message_fee_model"],
        native_quote_policy=VALIDATED_NATIVE_POLICY,
        fee_batch_offset=state["config"]["fee_batch_offset"],
        fee_terminal_page=state["config"].get("fee_terminal_page"),
        fee_entry_rotation=state["config"].get("fee_entry_rotation"),
        next_route_offset=state["next_route_offset"],
        next_fee_batch_offset=state["next_fee_batch_offset"],
        target_candidate_ids=observed.get("refresh_targets",{}).get("source_candidate_ids",[]),
        signed_attempts=state.get("signed_attempts", 0),
        independently_accepted=state.get("independently_accepted", 0),
        **{k: observed[k] for k in fields}, net_profit_verified=False, **SAFE)


def simulate(rpc, directory, *, pricing_seconds=1800, signing_seconds=1800):
    """Reprice and sign retained candidates on isolated forks, then audit them."""
    from arb.m5_economic_campaign import offline, audit_economic_campaign, UNPRICED_RECOVERY_POLICY
    from arb.m5_source_indicative_route_chain import FRESH_PUMP_FLAT_NATIVE_POLICY
    from arb.meteora_dlmm_bin_quote import SDK_ZERO_OUTPUT_STEP_POLICY
    from arb.whirlpool_ticks import SPARSE_ZERO_RANGE_POLICY
    root = Path(directory)
    with operation(root):
        state, _ = load(root / "epoch.json")
        if state["status"] not in ("AUDITED", "SIMULATION_FAILED", "SIMULATING"):
            raise ValueError("independently audited epoch required before simulation")
        evidence(root, state)
        if load(root / "native-audit.json")[1] != state["native_audit_sha256"]:
            raise ValueError("epoch native audit changed")
        attempt = state.get("simulation_attempts", 0) + 1
        destination = root / "simulations" / f"attempt-{attempt:05d}"
        destination.parent.mkdir(exist_ok=True)
        shutil.copytree(root / "source", destination)
        state.update(status="SIMULATING", simulation_attempts=attempt)
        save(root / "epoch.json", state)
        try:
            outcome = offline(rpc, destination, primary_rows=[], isolated_signing=True,
                pricing_seconds=pricing_seconds, signing_seconds=signing_seconds,
                native_pricing_policy=FRESH_PUMP_FLAT_NATIVE_POLICY,
                dlmm_bin_policy=SDK_ZERO_OUTPUT_STEP_POLICY, orca_sparse_policy=SPARSE_ZERO_RANGE_POLICY,
                capacity_refinement=UNPRICED_RECOVERY_POLICY)
            proof = audit_economic_campaign(destination, primary_rows=[], audit_seconds=pricing_seconds)
            if outcome["unattempted_pricing_candidates"] or outcome["unattempted_positive_candidates"]:
                raise RuntimeError("epoch simulation workload is incomplete")
            state.update(status="SIMULATED", simulation_artifacts=artifacts(destination),
                         signed_attempts=len(outcome["attempts"]),
                         independently_accepted=proof["independently_accepted"])
        except Exception as exc:
            state.update(status="SIMULATION_FAILED", error_class=type(exc).__name__,
                         diagnostic=str(exc)[:320])
            save(root / "epoch.json", state)
            raise
        save(root / "epoch.json", state)
    return proof


def refresh(rpc, directory, readiness, **options):
    """Capture the next session epoch, retaining cursors across process restarts."""
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=True)
    with operation(root):
        session_path = root / "session.json"
        session = load(session_path)[0] if session_path.exists() else {
            "policy": POLICY, "route_offset": 0, "fee_batch_offset": 0, **SAFE}
        if session.get("policy") != POLICY or any(session.get(k) is not False for k in SAFE):
            raise ValueError("invalid refresh session")
        options = dict(options)
        from arb.m5_economic_campaign import refresh_target_manifest
        targets=options.get("target_routes")
        target_key=(digest(json.dumps(refresh_target_manifest(targets),sort_keys=True).encode())
                    if targets is not None else None)
        if session_path.exists() and session.get("target_selection_sha256")!=target_key:
            raise ValueError("refresh target set changed; use a new session directory")
        options.setdefault("route_offset", session["route_offset"])
        options.setdefault("fee_batch_offset", session["fee_batch_offset"])
        folder = "epoch-" + uuid.uuid4().hex
        save(root / "latest.json", dict(status="CAPTURING", evidence_folder=folder, **SAFE))
        try:
            captured = capture(rpc, root / folder, readiness, **options)
            # Commit cursors before the audit. A failed audit retains the source
            # evidence and does not make an already attempted route disappear.
            session.update(route_offset=captured["next_route_offset"],
                           fee_batch_offset=captured["next_fee_batch_offset"],
                           target_selection_sha256=target_key,
                           latest_epoch=folder)
            session.setdefault("epoch_folders",[]).append(folder)
            save(session_path, session)
            audit(root / folder)
            result = report(root / folder)
            result["evidence_folder"] = folder
        except Exception as exc:
            save(root / "latest.json", dict(status="REFRESH_FAILED", evidence_folder=folder,
                error_class=type(exc).__name__, diagnostic=str(exc)[:320], **SAFE))
            raise
        save(root / "latest.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("capture", "refresh", "audit", "audit-series", "audit-simulation", "report", "simulate"))
    parser.add_argument("--directory", required=True)
    parser.add_argument("--rpc", default="http://127.0.0.1:8899")
    parser.add_argument("--readiness", help="seven-venue discovery hint artifact for fresh reauthentication")
    parser.add_argument("--targets",help="source inventory or explicit route list to refresh")
    parser.add_argument("--candidate-id",action="append",dest="candidate_ids",
                        help="original candidate ID from --targets; repeat to select multiple routes")
    parser.add_argument("--capture-limit", type=int, default=3)
    parser.add_argument("--capture-seconds", type=int, default=120)
    parser.add_argument("--pricing-seconds", type=int, default=120)
    parser.add_argument("--signing-seconds", type=int, default=1800)
    parser.add_argument("--max-slot-lag", type=int, default=16)
    parser.add_argument("--max-age-seconds", type=int, default=60)
    parser.add_argument("--route-offset", type=int)
    parser.add_argument("--fee-batch-offset", type=int)
    parser.add_argument("--fee-terminal-page", type=int,help="bounded page of terminal-diverse fee paths")
    parser.add_argument("--fee-entry-rotation", type=int,help="rotate WSOL entries within each terminal page hub")
    parser.add_argument("--current-slot", type=int)
    args = parser.parse_args()
    if args.command in ("capture", "refresh"):
        if args.readiness is None:
            parser.error("capture requires --readiness")
        runner = capture if args.command == "capture" else refresh
        offsets = {k: v for k, v in (("route_offset", args.route_offset),
                    ("fee_batch_offset", args.fee_batch_offset),
                    ("fee_terminal_page",args.fee_terminal_page),
                    ("fee_entry_rotation",args.fee_entry_rotation)) if v is not None}
        if args.candidate_ids and args.targets is None:
            parser.error("--candidate-id requires --targets")
        if args.targets is not None:
            supplied=load(args.targets)[0]
            if isinstance(supplied,dict) and supplied.get("policy")=="UNIQUE_DIRECTED_CYCLE_COSTED_WATCHLIST_V1":
                from arb.m5_costed_watchlist import validate
                validate(supplied)
            routes=supplied.get("candidate_routes") if isinstance(supplied,dict) else supplied
            if not isinstance(routes,list):
                parser.error("--targets must contain a candidate_routes list or a route list")
            if args.candidate_ids:
                by_id={r["id"]:r for r in routes}
                if len(set(args.candidate_ids))!=len(args.candidate_ids) or any(
                        rid not in by_id for rid in args.candidate_ids):
                    parser.error("--candidate-id must select unique IDs present in --targets")
                routes=[by_id[rid] for rid in args.candidate_ids]
            offsets["target_routes"]=routes
        result = runner(args.rpc, args.directory, load(args.readiness)[0],
            capture_limit=args.capture_limit, capture_seconds=args.capture_seconds,
            pricing_seconds=args.pricing_seconds, max_slot_lag=args.max_slot_lag,
            max_age_seconds=args.max_age_seconds, **offsets)
    elif args.command == "audit":
        result = audit(args.directory)
    elif args.command == "audit-series":
        result = audit_series(args.directory)
    elif args.command == "audit-simulation":
        result = audit_simulation(args.directory)
    elif args.command == "simulate":
        result = simulate(args.rpc, args.directory, pricing_seconds=args.pricing_seconds,
                          signing_seconds=args.signing_seconds)
    else:
        result = report(args.directory, current_slot=args.current_slot)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
