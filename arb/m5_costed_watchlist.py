"""Topology-deduplicated historical cost capability for fresh route refresh.

Historical costs select a watchlist; they never authorize current quotes or signing.
"""
import argparse
from copy import deepcopy
from pathlib import Path

from arb.m5_economic_campaign import SAFE,candidate_manifest,identity,refresh_target_manifest
from arb.m5_economic_continuation import canonical_digest,validate_progress
from arb.m5_refresh_epoch import load,save,audit,evidence,audit_series

POLICY="UNIQUE_DIRECTED_CYCLE_COSTED_WATCHLIST_V1"
RECOVERY_POLICY="UNCOSTED_NATIVE_CYCLE_RECOVERY_TARGETS_V1"


def validate_reference(proof):
    if (not isinstance(proof,dict) or type(proof.get("source_slot")) is not int
            or type(proof.get("costed_model")) is not bool
            or proof["source_slot"]<0 or any(not isinstance(proof.get(k),str) or not proof[k]
                for k in ("campaign","candidate_id"))
            or any(not isinstance(proof.get(k),str) or len(proof[k])!=64
                or any(c not in "0123456789abcdef" for c in proof[k])
                for k in ("evidence_sha256","fixture_sha256","manifest_sha256"))):
        raise ValueError("costed route evidence reference is missing or malformed")


def topology_keys(route):
    canonical,_=candidate_manifest([route])
    legs=identity(canonical[0]["legs"])
    cycle=min(legs[i:]+legs[:i] for i in range(len(legs)))
    return canonical_digest(legs),canonical_digest(cycle)


def campaign_records(name,inventory,progress,*,inventory_sha256,evidence_sha256,require_costed=True):
    """Consume retained audited disposition rows, not row-hash uniqueness claims."""
    rows,checksum=candidate_manifest(inventory["candidate_routes"])
    if rows!=inventory["candidate_routes"] or checksum!=inventory["candidate_inventory_sha256"]:
        raise ValueError("costed watchlist candidate inventory differs")
    if "attempts" in progress:
        validate_progress(inventory,progress,base_sha256=inventory_sha256)
        attempts=progress["attempts"]
    else:
        attempts=progress["rows"]
        if (progress.get("candidate_inventory_sha256")!=checksum or len(attempts)!=len(rows)
                or progress.get("coverage_complete") is not True
                or any(progress.get(k) is not False for k in (*SAFE,"net_profit_verified"))
                or progress.get("costed_model")!=sum(r.get("costed_model") is True for r in attempts)):
            raise ValueError("costed replacement terminal coverage differs")
    result=[]
    for route,row in zip(rows,attempts):
        if (row.get("id")!=route["id"] or row.get("route_sha256")!=canonical_digest(route)
                or type(row.get("costed_model")) is not bool
                or type(row.get("complete_model")) is not bool
                or any(row.get(k) is not False for k in SAFE)):
            raise ValueError("costed watchlist source route differs")
        if not (row["costed_model"] if require_costed else row["complete_model"]):
            continue
        if (not row["complete_model"] or row.get("pricing_attempted") is not True
                or row.get("status")!="SOURCE_CAPTURED"
                or type(row.get("source_slot")) is not int or row["source_slot"]<0
                or any(not isinstance(row.get(k),str) or len(row[k])!=64
                       for k in ("fixture_sha256","manifest_sha256"))):
            raise ValueError("costed capability lacks captured native provenance")
        result.append((route,{"campaign":name,"evidence_sha256":evidence_sha256,
            "candidate_id":row["id"],"source_slot":row["source_slot"],
            "costed_model":row["costed_model"],
            "fixture_sha256":row["fixture_sha256"],"manifest_sha256":row["manifest_sha256"]}))
    return result


def epoch_records(directory):
    """Requote retained epoch bytes through the existing independent native audit."""
    root=Path(directory)
    audit(root)
    state,_=load(root/"epoch.json")
    report=evidence(root,state)
    source,_=load(root/"source/economic-source-inventory.json")
    captured={r["id"]:r for r in source["routes"] if r["status"]=="SOURCE_CAPTURED"}
    result=[]
    for priced in report["pricing_rows"]:
        row=captured[priced["id"]]
        if (identity(row["legs"])!=identity(priced["legs"])
                or any(row[k]!=priced[k] for k in ("source_slot","fixture_sha256","manifest_sha256"))):
            raise ValueError("costed epoch price/source identity differs")
        costed=[]
        for sample in (priced.get("size_plan") or {}).get("samples",[]):
            if sample["status"]!="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY" or sample.get("estimated_net") is None:
                continue
            if (any(type(sample.get(k)) is not int for k in
                    ("amount","output","gross","estimated_message_fee","estimated_net"))
                    or sample["amount"]<=0 or sample["output"]<=0 or sample["estimated_message_fee"]<0
                    or sample["gross"]!=sample["output"]-sample["amount"]
                    or sample["estimated_net"]!=sample["gross"]-sample["estimated_message_fee"]):
                raise ValueError("costed epoch amount or fee arithmetic differs")
            costed.append(sample)
        if costed:
            result.append((row,{"campaign":"refresh-epoch","epoch_id":state["epoch_id"],
                "costed_model":True,
                "evidence_sha256":state["source_artifacts"]["shadow-economic-report.json"],
                "candidate_id":row["id"],"source_slot":row["source_slot"],
                "fixture_sha256":row["fixture_sha256"],"manifest_sha256":row["manifest_sha256"]}))
    return result


def build(records):
    """One cycle identity, explicit start-asset variants, no profitability filter."""
    variants={};proofs={};cycles={}
    for route,proof in records:
        variant,cycle=topology_keys(route)
        normalized,_=candidate_manifest([route])
        clean={k:normalized[0][k] for k in ("hops","start_mint","legs",*SAFE)}
        if variant in variants and variants[variant]!=clean:
            raise ValueError("costed route identity collision")
        validate_reference(proof)
        if proof["costed_model"] is not True:
            raise ValueError("uncosted evidence cannot enter the costed watchlist")
        variants[variant]=clean
        proofs.setdefault(variant,{})[canonical_digest(proof)]=deepcopy(proof)
        cycles.setdefault(cycle,set()).add(variant)
    if not variants:
        raise ValueError("costed watchlist has no evidenced routes")
    ordered=sorted(variants)
    candidates,checksum=candidate_manifest([variants[k] for k in ordered])
    references={k:{"variant_id":k,"candidate_id":row["id"],
        "evidence":[proofs[k][p] for p in sorted(proofs[k])]} for k,row in zip(ordered,candidates)}
    result={"policy":POLICY,"capability":"HISTORICALLY_COSTED_MODEL_ONLY",
        "unique_directed_cycles":len(cycles),"costed_start_variants":len(variants),
        "candidate_routes":candidates,"candidate_inventory_sha256":checksum,
        "cycles":[{"cycle_id":k,"start_variants":[references[v] for v in sorted(cycles[k])]}
                  for k in sorted(cycles)],
        "current_cost_verified":False,"net_profit_verified":False,**SAFE}
    validate(result)
    return result


def validate(watchlist):
    if (not isinstance(watchlist,dict) or watchlist.get("policy")!=POLICY
            or watchlist.get("capability")!="HISTORICALLY_COSTED_MODEL_ONLY"
            or any(watchlist.get(k) is not False for k in (*SAFE,"net_profit_verified","current_cost_verified"))):
        raise ValueError("invalid costed watchlist policy")
    routes,checksum=candidate_manifest(watchlist["candidate_routes"])
    if routes!=watchlist["candidate_routes"] or checksum!=watchlist["candidate_inventory_sha256"]:
        raise ValueError("costed watchlist route manifest differs")
    keys={};expected={}
    for route in routes:
        variant,cycle=topology_keys(route)
        keys[variant]=route["id"]
        expected.setdefault(cycle,set()).add(variant)
    groups=watchlist.get("cycles")
    if (not isinstance(groups,list) or type(watchlist.get("unique_directed_cycles")) is not int
            or type(watchlist.get("costed_start_variants")) is not int
            or watchlist["unique_directed_cycles"]!=len(expected)
            or watchlist["costed_start_variants"]!=len(routes)
            or [g.get("cycle_id") for g in groups]!=sorted(expected)):
        raise ValueError("costed watchlist cycle counts or partition differ")
    for group in groups:
        variants=group["start_variants"]
        if (not isinstance(variants,list) or any(not isinstance(v,dict) for v in variants)
                or [v.get("variant_id") for v in variants]!=sorted(expected[group["cycle_id"]])):
            raise ValueError("costed watchlist repeats or omits a start variant")
        for item in variants:
            proof=item.get("evidence")
            if (item.get("candidate_id")!=keys[item["variant_id"]] or not isinstance(proof,list) or not proof
                    or len({canonical_digest(p) for p in proof})!=len(proof)):
                raise ValueError("costed watchlist candidate or evidence binding differs")
            for reference in proof:
                validate_reference(reference)
                if reference["costed_model"] is not True:
                    raise ValueError("costed watchlist contains an uncosted evidence claim")
    refresh_target_manifest(routes)
    return routes


def summary(watchlist):
    validate(watchlist)
    return {k:watchlist[k] for k in ("policy","unique_directed_cycles","costed_start_variants",
        "candidate_inventory_sha256","current_cost_verified","net_profit_verified",*SAFE)}


def recovery_targets(native_records,watchlist):
    """Prioritize native cycles with no costed start variant; do not count as growth."""
    validate(watchlist)
    known={g["cycle_id"] for g in watchlist["cycles"]}
    variants={};cycles=set()
    for route,proof in native_records:
        validate_reference(proof)
        variant,cycle=topology_keys(route)
        if cycle in known:
            continue
        if proof["costed_model"]:
            raise ValueError("cost recovery queue omitted an existing costed cycle")
        variants[variant]=route;cycles.add(cycle)
    routes,checksum=candidate_manifest([variants[k] for k in sorted(variants)])
    result={"policy":RECOVERY_POLICY,
        "candidate_routes":routes,"candidate_inventory_sha256":checksum,
        "unique_directed_cycles":len(cycles),"start_variants":len(routes),
        "costed_routes_admitted":False,"current_cost_verified":False,"net_profit_verified":False,**SAFE}
    validate_recovery(result,watchlist)
    return result


def validate_recovery(queue,watchlist=None):
    if (not isinstance(queue,dict) or queue.get("policy")!=RECOVERY_POLICY
            or any(queue.get(k) is not False for k in
                (*SAFE,"costed_routes_admitted","current_cost_verified","net_profit_verified"))):
        raise ValueError("invalid uncosted native recovery policy")
    routes,checksum=candidate_manifest(queue["candidate_routes"])
    variants=[topology_keys(r)[0] for r in routes]
    cycles={topology_keys(r)[1] for r in routes}
    if (routes!=queue["candidate_routes"] or checksum!=queue["candidate_inventory_sha256"]
            or len(set(variants))!=len(variants) or type(queue.get("start_variants")) is not int
            or queue["start_variants"]!=len(routes) or type(queue.get("unique_directed_cycles")) is not int
            or queue["unique_directed_cycles"]!=len(cycles)):
        raise ValueError("native recovery topology counts or manifest differ")
    if routes:refresh_target_manifest(routes)
    if watchlist is not None:
        validate(watchlist)
        if cycles&{g["cycle_id"] for g in watchlist["cycles"]}:
            raise ValueError("native recovery includes an already costed cycle")
    return routes


def extend_catalog(watchlist,queue,directory):
    """Admit only newly reaudited costs; native queue membership proves no cost."""
    base_routes=validate(watchlist);targets=validate_recovery(queue,watchlist)
    root=Path(directory)
    series=audit_series(root)
    session,_=load(root/"session.json")
    expected=refresh_target_manifest(targets)
    allowed={topology_keys(r)[0] for r in targets}
    additions=[];attempted=set();captured=set()
    for name in session["epoch_folders"]:
        state,_=load(root/name/"epoch.json")
        if not state.get("source_read_proof_sha256"):
            raise ValueError("new cost recovery lacks upstream read provenance")
        source,_=load(root/name/"source/economic-source-inventory.json")
        if source.get("refresh_targets")!=expected:
            raise ValueError("cost recovery epoch targets differ from the native queue")
        for row in source["routes"]:
            variant,_=topology_keys(row)
            if variant not in allowed:raise ValueError("cost recovery route is outside its queue")
            attempted.add(variant)
            if row["status"]=="SOURCE_CAPTURED":captured.add(variant)
        additions+=epoch_records(root/name)
    records=[];by_id={r["id"]:r for r in base_routes}
    for group in watchlist["cycles"]:
        for variant in group["start_variants"]:
            records.extend((by_id[variant["candidate_id"]],p) for p in variant["evidence"])
    extended=build(records+additions)
    old_variants={topology_keys(r)[0] for r in base_routes}
    new_variants={topology_keys(r)[0] for r in extended["candidate_routes"]}-old_variants
    old_cycles={g["cycle_id"] for g in watchlist["cycles"]}
    new_cycles={g["cycle_id"] for g in extended["cycles"]}-old_cycles
    report=dict(policy="AUDITED_NATIVE_COST_RECOVERY_EXTENSION_V1",
        base_catalog_sha256=canonical_digest(watchlist),queue_sha256=canonical_digest(queue),
        extended_catalog_sha256=canonical_digest(extended),
        attempted_start_variants=len(attempted),captured_start_variants=len(captured),
        unattempted_start_variants=len(targets)-len(attempted),
        added_start_variants=len(new_variants),added_unique_cycles=len(new_cycles),
        added_variant_ids=sorted(new_variants),added_cycle_ids=sorted(new_cycles),
        source_totals=series["totals"],current_cost_verified=False,net_profit_verified=False,**SAFE)
    if not new_variants<=allowed or not new_variants<=captured:
        raise ValueError("costed growth lacks captured native recovery evidence")
    return extended,report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=("build","audit","extend","audit-extension"))
    parser.add_argument("--primary-inventory")
    parser.add_argument("--primary-progress")
    parser.add_argument("--replacement-plan")
    parser.add_argument("--replacement-terminal")
    parser.add_argument("--base-catalog")
    parser.add_argument("--recovery-targets")
    parser.add_argument("--recovery-directory")
    parser.add_argument("--extension-report")
    parser.add_argument("--epochs",action="append",default=[])
    parser.add_argument("--output",required=True)
    parser.add_argument("--recovery-output")
    args=parser.parse_args()
    if args.command in ("extend","audit-extension"):
        if not all((args.base_catalog,args.recovery_targets,args.recovery_directory,args.extension_report)):
            parser.error("extension requires base catalog, native queue, recovery directory and extension report")
        extended,report=extend_catalog(load(args.base_catalog)[0],load(args.recovery_targets)[0],args.recovery_directory)
        if args.command=="extend":
            save(args.output,extended);save(args.extension_report,report)
        elif load(args.output)[0]!=extended or load(args.extension_report)[0]!=report:
            raise ValueError("costed extension does not reproduce from source evidence")
        import json
        print(json.dumps(report,sort_keys=True))
        return
    if not all((args.primary_inventory,args.primary_progress,args.replacement_plan,args.replacement_terminal)):
        parser.error("catalog build/audit requires both canonical campaigns and their dispositions")
    inventory,inventory_hash=load(args.primary_inventory);progress,progress_hash=load(args.primary_progress)
    plan,plan_hash=load(args.replacement_plan);terminal,terminal_hash=load(args.replacement_terminal)
    records=campaign_records("primary",inventory,progress,inventory_sha256=inventory_hash,evidence_sha256=progress_hash)
    replacement=plan["window"]
    replacement={"candidate_routes":replacement["candidate_routes"],
        "candidate_inventory_sha256":replacement["window_candidate_inventory_sha256"]}
    records+=campaign_records("replacement",replacement,terminal,inventory_sha256=plan_hash,evidence_sha256=terminal_hash)
    native=campaign_records("primary",inventory,progress,inventory_sha256=inventory_hash,
        evidence_sha256=progress_hash,require_costed=False)
    native+=campaign_records("replacement",replacement,terminal,inventory_sha256=plan_hash,
        evidence_sha256=terminal_hash,require_costed=False)
    for directory in args.epochs:
        for folder in sorted(Path(directory).glob("epoch-*")):
            records+=epoch_records(folder)
    result=build(records)
    if args.command=="build":
        save(args.output,result)
    elif load(args.output)[0]!=result:
        raise ValueError("costed watchlist does not reproduce from retained evidence")
    recovery=recovery_targets(native,result)
    if args.recovery_output:
        if args.command=="build":save(args.recovery_output,recovery)
        elif load(args.recovery_output)[0]!=recovery:
            raise ValueError("cost recovery targets do not reproduce from native evidence")
    import json
    print(json.dumps(summary(result),sort_keys=True))


if __name__=="__main__":main()
