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
import re
import shutil
import time
import uuid

from arb.continuous_source_scanner import (
    SAFE, VALIDATED_NATIVE_POLICY, audit_shadow_scan, shadow_economic_scan,
    validate_shadow_limits,
)

POLICY = "REFRESHABLE_M5_ECONOMIC_EPOCH_V2"
WATCH_POLICY="COSTED_WATCHLIST_CONTINUOUS_REFRESH_V1"
HANDOFF_POLICY="AUDITED_FRESH_MODEL_ISOLATED_REPLAY_REQUEST_V1"
WATCH_CONTROL_POLICY="SEPARATE_NONPOSITIVE_WATCH_SIGNED_CONTROLS_V1"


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
    if "source_read_proof_sha256" in state:
        from arb.rpc import validate_source_read_proof
        proof,proof_hash=load(Path(root)/"source-read-proof.json")
        if proof_hash!=state["source_read_proof_sha256"]:
            raise ValueError("epoch upstream read provenance changed")
        source,_=load(Path(root)/"source/economic-source-inventory.json")
        validate_source_read_proof(proof,captured=report["source_captured"],
            final_slot=report["final_observed_slot"],
            source_slots=[r["source_slot"] for r in source["routes"] if r["status"]=="SOURCE_CAPTURED"])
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
            route_offset=0, fee_batch_offset=0,target_routes=None,fee_terminal_page=None,fee_entry_rotation=None,
            source_read_proof=None):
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
            if source_read_proof is not None:
                from arb.rpc import validate_source_read_proof
                source,_=load(root/"source/economic-source-inventory.json")
                validate_source_read_proof(source_read_proof,captured=result["source_captured"],
                    final_slot=result["final_observed_slot"],
                    source_slots=[r["source_slot"] for r in source["routes"] if r["status"]=="SOURCE_CAPTURED"])
                save(root/"source-read-proof.json",source_read_proof)
                state["source_read_proof_sha256"]=load(root/"source-read-proof.json")[1]
            state.update(status="CAPTURED", completed_unix=int(time.time()),
                         readiness_sha256=load(root / "readiness.json")[1],
                         source_artifacts=artifacts(root / "source"),
                         next_route_offset=route_offset + result["capture_attempts"],
                         next_fee_batch_offset=fee_batch_offset + 3)
        except (Exception,KeyboardInterrupt) as exc:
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
        except (Exception,KeyboardInterrupt) as exc:
            save(root / "latest.json", dict(status="REFRESH_FAILED", evidence_folder=folder,
                error_class=type(exc).__name__, diagnostic=str(exc)[:320], **SAFE))
            raise
        save(root / "latest.json", result)
    return result


def watch_inputs(directory):
    from arb.m5_costed_watchlist import validate
    root=Path(directory)
    catalog,catalog_hash=load(root/"watchlist.json")
    readiness,readiness_hash=load(root/"watch-readiness.json")
    state,_=load(root/"watch-state.json")
    if (state.get("policy")!=WATCH_POLICY or any(state.get(k) is not False for k in SAFE)
            or state.get("catalog_sha256")!=catalog_hash or state.get("readiness_sha256")!=readiness_hash):
        raise ValueError("watchlist or topology hints changed during refresh session")
    return validate(catalog),catalog,readiness,state


def recover_watch_capture(directory):
    """Retain abandoned source bytes and retry their uncommitted cursor position."""
    root=Path(directory);recovered=0
    with operation(root):
        session=load(root/"session.json")[0] if (root/"session.json").exists() else {}
        committed=set(session.get("epoch_folders",[]))
        for folder in root.glob("epoch-*"):
            if not folder.is_dir() or folder.name in committed:continue
            if re.fullmatch(r"epoch-[0-9a-f]{32}",folder.name) is None:
                raise ValueError("unexpected uncommitted watch folder")
            state,_=load(folder/"epoch.json")
            if state.get("policy")!=POLICY or any(state.get(k) is not False for k in SAFE):
                raise ValueError("unsafe abandoned watch capture")
            if state["status"]=="CAPTURE_FAILED":continue
            if state["status"] not in ("CAPTURING","CAPTURED"):
                raise ValueError("uncommitted watch epoch has unexpected acceptance state")
            state.update(status="CAPTURE_FAILED",error_class="InterruptedUncommittedCapture",
                diagnostic="source bytes retained; uncommitted cursor will be retried")
            save(folder/"epoch.json",state);recovered+=1
    return recovered


def watch(rpc,directory,catalog,readiness,*,max_epochs=1,pause_seconds=0,failure_limit=3,**options):
    """Repeat the existing epoch lifecycle; retain every route regardless of profit."""
    from arb.m5_costed_watchlist import validate
    from arb.m5_replacement_topology import pool_index
    from arb.m5_economic_continuation import validate_route_pool_topology
    from arb.continuous_source_scanner import observed_source_slot
    from arb.pumpswap_local_simulation import local_rpc_only
    from arb.rpc import source_read_scope
    local_rpc_only(rpc)
    if (max_epochs is not None and (type(max_epochs) is not int or max_epochs<1)
            or type(pause_seconds) is not int or not 0<=pause_seconds<=60
            or type(failure_limit) is not int or not 1<=failure_limit<=20
            or not set(options)<=set(("capture_limit","capture_seconds","pricing_seconds",
                "max_slot_lag","max_age_seconds","fee_terminal_page","fee_entry_rotation"))):
        raise ValueError("invalid recurrent watch limits or cursor overrides")
    targets=validate(catalog)
    _,pools=pool_index(readiness)
    validate_route_pool_topology(targets,pools,[])
    config=dict(capture_limit=1,capture_seconds=120,pricing_seconds=120,max_slot_lag=16,
        max_age_seconds=60,route_offset=0,fee_batch_offset=0)
    config.update(options);validate_config(config)
    config.pop("route_offset");config.pop("fee_batch_offset")
    root=Path(directory);root.mkdir(parents=True,exist_ok=True)
    control=root/"watch-control";control.mkdir(exist_ok=True)
    with operation(control):
        if (root/"watch-state.json").exists():
            _,old,old_hints,state=watch_inputs(root)
            if old!=catalog or old_hints!=readiness:
                raise ValueError("watch inputs changed; use a new session directory")
            # The cursor is only meaningful relative to a stable capture
            # contract. In particular, changing a bounded batch size halfway
            # through a session would make coverage and source-workload
            # accounting incomparable. Older, already-retained sessions did
            # not bind this configuration; preserve their historical evidence
            # but never silently alter a configuration once it is recorded.
            recorded=state.get("refresh_config")
            if recorded is not None and recorded!=config:
                raise ValueError("watch refresh configuration changed; use a new session directory")
            if recorded is None:
                state["refresh_config"]=config
        else:
            if (root/"session.json").exists() or list(root.glob("epoch-*")):
                raise ValueError("existing epoch session lacks watch input binding")
            save(root/"watchlist.json",catalog);save(root/"watch-readiness.json",readiness)
            state=dict(policy=WATCH_POLICY,catalog_sha256=load(root/"watchlist.json")[1],
                readiness_sha256=load(root/"watch-readiness.json")[1],refresh_config=config,
                invocations=0,failures=0,**SAFE)
        state.update(status="RUNNING",invocations=state["invocations"]+1)
        state["recovered_interrupted_epochs"]=state.get("recovered_interrupted_epochs",0)+recover_watch_capture(root)
        save(root/"watch-state.json",state)
        attempts=0;consecutive_failures=0
        try:
            while max_epochs is None or attempts<max_epochs:
                watch_inputs(root)
                attempts+=1
                try:
                    with source_read_scope(rpc,batch_preflight=True) as read_proof:
                        result=refresh(rpc,root,readiness,target_routes=targets,
                            source_read_proof=read_proof,**config)
                        slot=observed_source_slot(rpc)
                    if result["capture_attempts"]<1 or result["unattempted_pricing_candidates"]:
                        raise RuntimeError("watch epoch made no progress or left pricing work unattempted")
                    folder=root/result["evidence_folder"]
                    stamp=int(time.time())
                    current=report(folder,current_slot=slot,now_unix=stamp)
                    publish_handoff(root,folder,current,stamp)
                    save(root/"watch-latest.json",{**current,"published_unix":stamp,
                        "evidence_folder":folder.name,"current_observation_only":True})
                    consecutive_failures=0
                    state.update(last_epoch=folder.name,last_publication_slot=slot)
                except Exception as exc:
                    consecutive_failures+=1;state["failures"]+=1
                    state.update(last_error_class=type(exc).__name__,last_diagnostic=str(exc)[:320])
                    save(root/"watch-state.json",state)
                    if consecutive_failures>=failure_limit:
                        raise RuntimeError("recurrent refresh stopped after consecutive failures") from exc
                save(root/"watch-state.json",state)
                if pause_seconds and (max_epochs is None or attempts<max_epochs):
                    time.sleep(pause_seconds)
            state["status"]="BOUNDED_RUN_COMPLETE"
        except KeyboardInterrupt:
            state["status"]="STOPPED_BY_OPERATOR"
        except Exception:
            state["status"]="FAILED";save(root/"watch-state.json",state)
            raise
        save(root/"watch-state.json",state)
        return audit_watch(root)


def audit_watch(directory):
    """Reopen epochs and count unique topology coverage, including temporary loss."""
    from arb.m5_costed_watchlist import topology_keys
    from arb.rpc import SOURCE_READ_POLICY
    root=Path(directory)
    targets,catalog,_,state=watch_inputs(root)
    refresh_config=state.get("refresh_config")
    if refresh_config is not None:
        if not isinstance(refresh_config,dict):
            raise ValueError("watch refresh configuration is invalid")
        check={**refresh_config,"route_offset":0,"fee_batch_offset":0}
        validate_config(check)
    known={topology_keys(r)[0]:topology_keys(r)[1] for r in targets}
    session=load(root/"session.json")[0] if (root/"session.json").exists() else {"epoch_folders":[],"route_offset":0}
    folders=session.get("epoch_folders",[])
    if any(not isinstance(name,str) or re.fullmatch(r"epoch-[0-9a-f]{32}",name) is None for name in folders):
        raise ValueError("invalid watch epoch folder")
    preliminary_reads=preliminary_reuses=0
    for name in folders:
        epoch_state=load(root/name/"epoch.json")[0]
        if not epoch_state.get("source_read_proof_sha256"):
            raise ValueError("watch epoch lacks upstream read provenance")
        if refresh_config is not None:
            epoch_config=epoch_state.get("config")
            if (not isinstance(epoch_config,dict)
                    or {k:v for k,v in epoch_config.items() if k not in ("route_offset","fee_batch_offset")}
                        != refresh_config):
                raise ValueError("watch epoch refresh configuration differs from session")
        read_proof=load(root/name/"source-read-proof.json")[0]
        for batch in read_proof.get("preflight_batches",[]):
            preliminary_reads+=len(batch["reads"])
            preliminary_reuses+=len(batch["served"])
    if folders:
        series=audit_series(root)
        totals=series["totals"]
    else:
        totals={k:0 for k in ("capture_attempts","source_captured","captured_fee_paths",
            "complete_model_samples","costed_model_samples","positive_model_count")}
    attempted=set();captured=set();latest={}
    for name in folders:
        source,_=load(root/name/"source/economic-source-inventory.json")
        priced,_=load(root/name/"source/shadow-economic-report.json")
        by_id={r["id"]:r for r in priced["pricing_rows"]}
        for row in source["routes"]:
            variant,cycle=topology_keys(row)
            if known.get(variant)!=cycle:
                raise ValueError("watch epoch contains a route outside its catalog")
            attempted.add(variant)
            if row["status"]=="SOURCE_CAPTURED":captured.add(variant)
            plan=by_id.get(row["id"],{}).get("size_plan") or {}
            samples=[s for s in plan.get("samples",[]) if s["status"]=="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"]
            latest[variant]={"variant_id":variant,"cycle_id":cycle,"status":row["status"],
                "evidence_folder":name,"source_slot":row.get("source_slot"),
                "native_complete":bool(samples),
                "costed":any(type(s.get("estimated_net")) is int for s in samples),**SAFE}
    handoffs=[]
    for path in sorted((root/"handoffs").glob("*.json")):
        request=verify_handoff(root,path)
        consumed=(root/"handoff-results"/path.name).exists()
        if consumed:audit_handoff_result(root,path)
        handoffs.append({"request":path.name,"requests":len(request["candidates"]),
            "consumed":consumed})
    result=dict(policy=WATCH_POLICY,status=state["status"],historical_unique_cycles=catalog["unique_directed_cycles"],
        source_read_policy=SOURCE_READ_POLICY,
        preliminary_network_reads=preliminary_reads,preliminary_requests_reused=preliminary_reuses,
        historical_start_variants=len(targets),audited_epochs=len(folders),
        distinct_attempted_variants=len(attempted),distinct_captured_variants=len(captured),
        distinct_attempted_cycles=len({known[v] for v in attempted}),
        unattempted_watchlist_variants=len(targets)-len(attempted),
        refresh_config=refresh_config,
        completed_attempt_passes=session["route_offset"]//len(targets),
        latest_native_model_variants=sum(r["native_complete"] for r in latest.values()),
        latest_costed_model_variants=sum(r["costed"] for r in latest.values()),
        latest_observations=list(latest.values()),handoffs=handoffs,
        unconsumed_handoff_epochs=sum(not h["consumed"] for h in handoffs),
        totals=totals,source_failures=state["failures"],
        recovered_interrupted_epochs=state.get("recovered_interrupted_epochs",0),
        current_cost_verified=False,net_profit_verified=False,**SAFE)
    save(root/"watch-summary.json",result)
    return result


def handoff_request(directory,folder_name,current,stamp):
    from arb.m5_costed_watchlist import topology_keys
    root=Path(directory)
    if not isinstance(folder_name,str) or re.fullmatch(r"epoch-[0-9a-f]{32}",folder_name) is None:
        raise ValueError("invalid handoff epoch folder")
    folder=root/folder_name
    rebuilt=report(folder,current_slot=current["publication_slot"],now_unix=stamp)
    if rebuilt!=current:
        raise ValueError("handoff current observation does not reproduce")
    state,_=load(folder/"epoch.json")
    source,_=load(folder/"source/economic-source-inventory.json")
    rows={r["id"]:r for r in source["routes"] if r["status"]=="SOURCE_CAPTURED"}
    candidates=[]
    for candidate in current["current_model_candidates"]:
        row=rows[candidate["id"]]
        variant,cycle=topology_keys(row)
        candidates.append({"variant_id":variant,"cycle_id":cycle,"model":candidate})
    return dict(policy=HANDOFF_POLICY,purpose="ISOLATED_HISTORICAL_RESEARCH_REPLAY",
        evidence_folder=folder_name,epoch_id=state["epoch_id"],published_unix=stamp,
        publication_slot=current["publication_slot"],native_audit_sha256=state["native_audit_sha256"],
        source_read_proof_sha256=state.get("source_read_proof_sha256"),
        source_artifacts_sha256=digest(json.dumps(state["source_artifacts"],sort_keys=True).encode()),
        candidates=candidates,net_profit_verified=False,**SAFE)


def publish_handoff(directory,folder,current,stamp):
    root=Path(directory)
    request=handoff_request(root,Path(folder).name,current,stamp)
    if not request["candidates"]:return None
    queue=root/"handoffs";queue.mkdir(exist_ok=True)
    path=queue/(request["evidence_folder"]+".json")
    if path.exists():
        if load(path)[0]!=request:
            raise ValueError("epoch already has a different handoff publication")
    else:save(path,request)
    return path


def verify_handoff(directory,path):
    root=Path(directory);path=Path(path)
    request,_=load(path)
    if (request.get("policy")!=HANDOFF_POLICY or not request.get("candidates")
            or any(request.get(k) is not False for k in (*SAFE,"net_profit_verified"))
            or path.name!=request.get("evidence_folder","")+".json"
            or re.fullmatch(r"epoch-[0-9a-f]{32}",request.get("evidence_folder","")) is None):
        raise ValueError("invalid isolated handoff request")
    folder=root/request["evidence_folder"]
    audit(folder)
    current=report(folder,current_slot=request["publication_slot"],now_unix=request["published_unix"])
    if handoff_request(root,folder.name,current,request["published_unix"])!=request:
        raise ValueError("handoff source, freshness or candidate binding changed")
    return request


def audit_handoff_result(directory,path):
    root=Path(directory);path=Path(path)
    request=verify_handoff(root,path)
    result,_=load(root/"handoff-results"/path.name)
    proof=audit_simulation(root/request["evidence_folder"])
    if result!=dict(policy=HANDOFF_POLICY,request_sha256=load(path)[1],
            audit_sha256=digest(json.dumps(proof,sort_keys=True).encode()),
            signed_attempts=proof["signed_attempts"],independently_accepted=proof["independently_accepted"],**SAFE):
        raise ValueError("handoff completion receipt does not reproduce")
    return proof


def simulate_handoffs(rpc,directory,*,pricing_seconds=600,signing_seconds=600):
    """Consume each source-model request once through existing isolated simulation."""
    from arb.pumpswap_local_simulation import local_rpc_only
    local_rpc_only(rpc)
    if os.environ.get("SURFPOOL_EXPLICITLY_OFFLINE")!="1" or os.environ.get("SURFPOOL_DATASOURCE_RPC_URL"):
        raise ValueError("handoff consumer requires explicitly isolated offline environment")
    root=Path(directory)
    watch_inputs(root)
    results=root/"handoff-results";results.mkdir(exist_ok=True)
    proofs=[]
    with operation(results):
        for path in sorted((root/"handoffs").glob("*.json")):
            request=verify_handoff(root,path)
            if (results/path.name).exists():
                proof=audit_handoff_result(root,path)
            else:
                folder=root/request["evidence_folder"]
                state,_=load(folder/"epoch.json")
                if state["status"]!="SIMULATED":
                    simulate(rpc,folder,pricing_seconds=pricing_seconds,signing_seconds=signing_seconds)
                proof=audit_simulation(folder)
                save(results/path.name,dict(policy=HANDOFF_POLICY,request_sha256=load(path)[1],
                    audit_sha256=digest(json.dumps(proof,sort_keys=True).encode()),
                    signed_attempts=proof["signed_attempts"],independently_accepted=proof["independently_accepted"],**SAFE))
            proofs.append(proof)
    return dict(policy=HANDOFF_POLICY,consumed_epochs=len(proofs),
        signed_attempts=sum(p["signed_attempts"] for p in proofs),
        independently_accepted=sum(p["independently_accepted"] for p in proofs),**SAFE)


def watch_control_plan(directory):
    """Reuse existing nonpositive coverage selection; never create a positive lead."""
    from copy import deepcopy
    from arb.m5_economic_campaign import select_nonpositive_coverage_controls,validate_source_inventory
    root=Path(directory)
    audit_watch(root)
    session=load(root/"session.json")[0]
    rows=[];originals={};bindings=[]
    for name in session["epoch_folders"]:
        folder=root/name
        state=load(folder/"epoch.json")[0]
        inventory=load(folder/"source/economic-source-inventory.json")[0]
        captured={r["id"]:r for r in validate_source_inventory(inventory)}
        observed=load(folder/"source/shadow-economic-report.json")[0]
        fresh={o["id"] for o in observed["slot_observations"] if o["freshness"]["within_slot_lag_budget"]}
        bindings.append(dict(evidence_folder=name,native_audit_sha256=state["native_audit_sha256"],
            source_read_proof_sha256=state["source_read_proof_sha256"],
            source_artifacts_sha256=digest(json.dumps(state["source_artifacts"],sort_keys=True).encode())))
        for row in observed["pricing_rows"]:
            if row["id"] not in fresh or row["hops"] not in (4,5,6):continue
            key=name+":"+row["id"]
            originals[key]=(name,captured[row["id"]],row)
            value=deepcopy(row);value["id"]=key;rows.append(value)
    selection=select_nonpositive_coverage_controls(rows)
    chosen=[]
    for item in selection["selected"]:
        name,original,row=originals[item["id"]]
        sample=next(s for s in row["size_plan"]["samples"] if s["amount"]==item["amount"])
        selected={k:original[k] for k in ("id","hops","start_mint","source_slot","manifest_sha256","fixture_sha256")}
        selected.update(control="watch-nonpositive-"+str(original["hops"]),amount=sample["amount"],
            output=sample["output"],gross=sample["gross"],estimated_net=sample["estimated_net"],
            nonpositive=True,net_profit_verified=False,**SAFE)
        if item.get("campaign_native_pricing_policy") is not None:
            selected["campaign_native_pricing_policy"]=item["campaign_native_pricing_policy"]
        chosen.append(dict(evidence_folder=name,selected=selected))
    return dict(policy=WATCH_CONTROL_POLICY,bindings=bindings,controls=chosen,
        eligible_counts_by_hops=selection["eligible_counts_by_hops"],
        missing_hop_counts=selection["missing_hop_counts"],cross_mint_net_ranked=False,
        excluded_from_positive_economic_inventory=True,net_profit_verified=False,**SAFE)


def _watch_control_binding(root,choice):
    from arb.m5_economic_campaign import _fixture,validate_source_inventory
    from arb.m5_source_indicative_route_chain import campaign_contextual_economic_model
    selected=choice["selected"];folder=Path(root)/choice["evidence_folder"]
    inventory=load(folder/"source/economic-source-inventory.json")[0]
    original=next(r for r in validate_source_inventory(inventory) if r["id"]==selected["id"])
    fixture=_fixture(folder/"source",original)
    model=campaign_contextual_economic_model(fixture,amount_in=selected["amount"],
        native_pricing_policy=selected.get("campaign_native_pricing_policy"))
    if (model.get("status")!="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
            or model.get("output_base_units")!=selected["output"]
            or model.get("gross_delta")!=selected["gross"]
            or model.get("estimated_net_delta")!=selected["estimated_net"]
            or selected.get("nonpositive") is not True or selected["estimated_net"]>0):
        raise ValueError("nonpositive watch control does not reproduce its native source model")
    return fixture,original,selected,model


def _watch_control_prior_packets(root):
    seen=set()
    for path in sorted((Path(root)/"handoff-results").glob("*.json")):
        proof=audit_handoff_result(root,Path(root)/"handoffs"/path.name)
        for field in ("packet_signatures","rejected_packet_signatures","rejected_prefix_packet_signatures"):
            values=set(proof.get(field,[]))
            if seen&values:raise ValueError("duplicate prior handoff control packet")
            seen.update(values)
    return seen


def _audit_watch_control(root,choice,record,seen,containers):
    from arb.continuous_source_scanner import shadow_native_scope
    from arb.m5_economic_campaign import reconcile_archived_dlmm_receipt
    from arb.m5_offline_candidate_fork import POLICY as FORK_POLICY
    from arb.dlmm_offline_clock import contextual_replay_target
    name=record.get("attempt_folder","")
    if (any(record.get(k) is not False for k in SAFE) or not isinstance(name,str)
            or re.fullmatch(r"attempt-[0-9a-f]{32}",name) is None):
        raise ValueError("invalid watch control attempt path")
    folder=Path(root)/"nonpositive-controls"/choice["selected"]["control"]/name
    if record.get("artifacts")!=artifacts(folder):raise ValueError("watch control artifacts changed")
    with shadow_native_scope(VALIDATED_NATIVE_POLICY):
        fixture,original,selected,model=_watch_control_binding(root,choice)
        row=load(folder/"control-result.json")[0]
        if (row.get("selected")!=selected or row.get("control")!=selected["control"]
                or load(folder/"source-model.json")[0]!=model
                or any(row.get(k) is not False for k in (*SAFE,"net_profit_verified","independent_svm_replay"))
                or row.get("excluded_from_primary_inventory") is not True
                or row.get("excluded_from_positive_economic_inventory") is not True):
            raise ValueError("watch control source model or safety binding differs")
        claim=record.get("isolated_signing_fork",{})
        if not isinstance(claim,dict):raise ValueError("invalid watch control fork claim")
        cid=claim.get("container_id");clock=claim.get("initial_clock",{})
        if not isinstance(clock,dict):raise ValueError("invalid watch control initial Clock")
        if (claim.get("policy")!=FORK_POLICY or claim.get("candidate_id")!=original["id"]
                or any(claim.get(k) is not False for k in (*SAFE,"source_rpc_configured","independent_svm_replay"))
                or not isinstance(cid,str) or re.fullmatch(r"[0-9a-f]{64}",cid) is None or cid in containers
                or type(clock.get("slot")) is not int or clock["slot"]<0
                or type(clock.get("unix_timestamp")) is not int or clock["unix_timestamp"]<0
                or clock["slot"]>contextual_replay_target(fixture)["clock"]["slot"]):
            raise ValueError("watch control offline fork identity or Clock differs")
        containers.add(cid)
        receipt=folder/"signed-receipt.json"
        if row["receipt_sha256"] is None:
            if receipt.exists() or row["status"]!="SIGNED_PREPARATION_BLOCKED" or row["new_packets"]!=[]:
                raise ValueError("watch control preparation failure differs")
        else:
            packet,receipt_hash=load(receipt)
            if receipt_hash!=row["receipt_sha256"]:raise ValueError("watch control receipt changed")
            rebuilt=reconcile_archived_dlmm_receipt(fixture,original,selected,model,packet,seen)
            if any(row.get(k)!=v for k,v in rebuilt.items()):
                raise ValueError("watch control signed audit differs")
        packets=set(row["new_packets"])
        if len(packets)!=len(row["new_packets"]) or seen&packets:
            raise ValueError("duplicate watch control packet")
        seen.update(packets)
    return row


def audit_watch_controls(directory):
    root=Path(directory);controls=root/"nonpositive-controls"
    plan,plan_hash=load(controls/"plan.json")
    if plan!=watch_control_plan(root):raise ValueError("watch control selection changed")
    seen=_watch_control_prior_packets(root);prior=set(seen);containers=set();rows=[]
    for choice in plan["controls"]:
        record=load(controls/(choice["selected"]["control"]+".json"))[0]
        if record.get("plan_sha256")!=plan_hash:raise ValueError("watch control plan binding changed")
        rows.append(_audit_watch_control(root,choice,record,seen,containers))
    return dict(policy=WATCH_CONTROL_POLICY,controls=len(rows),
        signed_receipts=sum(r["receipt_sha256"] is not None for r in rows),
        independently_accepted=sum(r["status"]=="INDEPENDENT_SIGNED_ROLLBACK_ACCEPTED" for r in rows),
        exact_native_terminal_matches=sum(r.get("source_terminal_matches") is True for r in rows),
        exact_native_leg_matches=sum(r.get("source_terminal_matches") is True and
            r.get("comparison",{}).get("all_execution_leg_outputs_match") is True for r in rows),
        rows=rows,distinct_new_packets=len(seen-prior),packet_signatures=sorted(seen-prior),
        excluded_from_positive_economic_inventory=True,net_profit_verified=False,**SAFE)


def simulate_watch_controls(rpc,directory):
    """Explicit offline rehearsal of nonpositive routes, separate from handoffs."""
    from arb.m5_offline_candidate_fork import require_offline_environment,fresh_candidate_fork
    from arb.m5_economic_campaign import run_bound_native_control
    from arb.continuous_source_scanner import shadow_native_scope
    from arb.pumpswap_local_simulation import local_rpc_only
    local_rpc_only(rpc);require_offline_environment()
    root=Path(directory);controls=root/"nonpositive-controls";controls.mkdir(exist_ok=True)
    with operation(controls):
        plan=watch_control_plan(root)
        if (controls/"plan.json").exists():
            if load(controls/"plan.json")[0]!=plan:raise ValueError("watch control inputs changed")
        else:save(controls/"plan.json",plan)
        plan_hash=load(controls/"plan.json")[1]
        seen=_watch_control_prior_packets(root);containers=set()
        for choice in plan["controls"]:
            selected=choice["selected"];path=controls/(selected["control"]+".json")
            if path.exists():
                record=load(path)[0]
                if record.get("plan_sha256")!=plan_hash:raise ValueError("watch control plan binding changed")
                _audit_watch_control(root,choice,record,seen,containers)
                continue
            attempt="attempt-"+uuid.uuid4().hex
            parent=controls/selected["control"];parent.mkdir(exist_ok=True)
            with shadow_native_scope(VALIDATED_NATIVE_POLICY):
                fixture,original,selected,model=_watch_control_binding(root,choice)
                with fresh_candidate_fork(rpc,original["id"],parent/"fork-logs") as fork:
                    run_bound_native_control(rpc,fixture,original,selected,model,seen,parent/attempt,
                        control=selected["control"])
            record=dict(plan_sha256=plan_hash,attempt_folder=attempt,
                isolated_signing_fork=fork,artifacts=artifacts(parent/attempt),**SAFE)
            _audit_watch_control(root,choice,record,seen,containers)
            save(path,record)
        result=audit_watch_controls(root)
        save(controls/"independent-audit.json",result)
        return result


def audit_recovery_simulations(directory,*,prior_packets=()):
    """Check every recovery epoch's isolated outcome without promoting its profit."""
    root=Path(directory)
    series=audit_series(root)
    session=load(root/"session.json")[0]
    seen=set(prior_packets);prior=set(seen);epochs=[]
    for name in session["epoch_folders"]:
        state=load(root/name/"epoch.json")[0]
        if not state.get("source_read_proof_sha256"):
            raise ValueError("recovery execution lacks direct upstream source binding")
        native=evidence(root/name,state)
        proof=audit_simulation(root/name)
        if proof["captured_fixtures_rechecked"]!=native["source_captured"]:
            raise ValueError("recovery offline pricing omits captured source")
        for field in ("packet_signatures","rejected_packet_signatures","rejected_prefix_packet_signatures"):
            values=proof.get(field,[])
            if (not isinstance(values,list) or len(set(values))!=len(values)
                    or any(not isinstance(v,str) or not v for v in values) or set(values)&seen):
                raise ValueError("recovery packet partition repeats another signed attempt")
            seen.update(values)
        epochs.append(dict(evidence_folder=name,signed_attempts=proof["signed_attempts"],
            independently_accepted=proof["independently_accepted"],**SAFE))
    return dict(policy="COST_RECOVERY_ISOLATED_EPOCH_AUDIT_V1",epochs=epochs,
        audited_epochs=len(epochs),source_totals=series["totals"],
        signed_attempts=sum(e["signed_attempts"] for e in epochs),
        independently_accepted=sum(e["independently_accepted"] for e in epochs),
        distinct_new_packets=len(seen-prior),packet_signatures=sorted(seen-prior),
        current_cost_verified=False,net_profit_verified=False,**SAFE)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("capture", "refresh", "audit", "audit-series", "audit-simulation", "report", "simulate",
        "watch","audit-watch","simulate-handoffs","simulate-watch-controls","audit-watch-controls"))
    parser.add_argument("--directory", required=True)
    parser.add_argument("--rpc", default="http://127.0.0.1:8899")
    parser.add_argument("--readiness", help="seven-venue discovery hint artifact for fresh reauthentication")
    parser.add_argument("--targets",help="source inventory or explicit route list to refresh")
    parser.add_argument("--catalog",help="validated costed-watchlist catalog for recurrent refresh")
    parser.add_argument("--historical-readiness",action="append",default=[],help="older pool hints to merge with --readiness")
    parser.add_argument("--max-epochs",type=int,default=1)
    parser.add_argument("--until-stopped",action="store_true")
    parser.add_argument("--pause-seconds",type=int,default=0)
    parser.add_argument("--failure-limit",type=int,default=3)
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
    parser.add_argument("--read-upstream",action="store_true",
        help="capture/refresh reads the configured HTTPS upstream with preliminary batching")
    args = parser.parse_args()
    if args.read_upstream and args.command not in ("capture","refresh"):
        parser.error("--read-upstream applies only to capture or refresh")
    if args.command=="watch":
        if not args.catalog or not args.readiness:
            parser.error("watch requires --catalog and --readiness")
        if args.targets or args.candidate_ids or args.route_offset is not None or args.fee_batch_offset is not None:
            parser.error("watch owns its complete catalog and restart-safe cursors")
        readiness=load(args.readiness)[0]
        from arb.m5_replacement_refresh import merge_topology
        for old in args.historical_readiness:
            readiness,_=merge_topology(load(old)[0],readiness)
        options={k:v for k,v in (("fee_terminal_page",args.fee_terminal_page),
                                 ("fee_entry_rotation",args.fee_entry_rotation)) if v is not None}
        result=watch(args.rpc,args.directory,load(args.catalog)[0],readiness,
            max_epochs=None if args.until_stopped else args.max_epochs,
            pause_seconds=args.pause_seconds,failure_limit=args.failure_limit,
            capture_limit=args.capture_limit,capture_seconds=args.capture_seconds,
            pricing_seconds=args.pricing_seconds,max_slot_lag=args.max_slot_lag,
            max_age_seconds=args.max_age_seconds,**options)
    elif args.command=="audit-watch":
        result=audit_watch(args.directory)
    elif args.command=="simulate-handoffs":
        result=simulate_handoffs(args.rpc,args.directory,
            pricing_seconds=args.pricing_seconds,signing_seconds=args.signing_seconds)
    elif args.command=="simulate-watch-controls":
        result=simulate_watch_controls(args.rpc,args.directory)
    elif args.command=="audit-watch-controls":
        result=audit_watch_controls(args.directory)
    elif args.command in ("capture", "refresh"):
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
            if isinstance(supplied,dict) and supplied.get("policy")=="UNCOSTED_NATIVE_CYCLE_RECOVERY_TARGETS_V1":
                from arb.m5_costed_watchlist import validate_recovery
                validate_recovery(supplied)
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
        from contextlib import nullcontext
        from arb.rpc import source_read_scope
        scope=source_read_scope(args.rpc,batch_preflight=True) if args.read_upstream else nullcontext(None)
        with scope as proof:
            result = runner(args.rpc, args.directory, load(args.readiness)[0],
            capture_limit=args.capture_limit, capture_seconds=args.capture_seconds,
            pricing_seconds=args.pricing_seconds, max_slot_lag=args.max_slot_lag,
            max_age_seconds=args.max_age_seconds,
            **({"source_read_proof":proof} if proof is not None else {}),**offsets)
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
