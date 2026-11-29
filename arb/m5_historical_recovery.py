"""Reproduce rejected historical primary controls without any source RPC.

This experiment is not a new source scan or a primary acceptance numerator.
Inputs are original source and independent per-shard metrics from one pinned
completed run. The generic primary simulator and auditor remain authoritative.
"""
import argparse
import hashlib
import json
from pathlib import Path
from arb.m5_primary_source_identity import source_identity
from arb.source_snapshot_manifest import verify

SAFE={"actionable":False,"broadcast":False,"live_execution_approved":False}
BASELINE_RUN=46237795298
BASELINE_SHA="63d0d8da3f4c7c7c2bbe8c2c5bc448a85c859e6f"
BASELINE_ACCEPTED=111
BASELINE_COUNT=140
REPLAY_SHARDS=3


def read_json(path):
    return json.loads(Path(path).read_bytes())


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path,value):
    Path(path).write_text(json.dumps(value,sort_keys=True,indent=2)+"\n")


def validate_baseline(original,metrics):
    """Require the exact old primary denominator, assignments and receipt IDs."""
    if (not isinstance(original,dict) or original.get("status")!="SOURCE_THREE_HOP_INVENTORY"
            or any(original.get(k) is not False for k in SAFE)
            or not isinstance(original.get("routes"),list)
            or len(original["routes"])!=BASELINE_COUNT
            or not isinstance(metrics,list) or len(metrics)!=10
            or any(not isinstance(r,dict) or type(r.get("shard")) is not int for r in metrics)
            or {r["shard"] for r in metrics}!=set(range(10))):
        raise ValueError("invalid historical primary inventory")
    ids=[source_identity(r)[0] for r in original["routes"]]
    if len(set(ids))!=BASELINE_COUNT:
        raise ValueError("duplicate historical source identity")
    accepted=set();signatures=set();failures={}
    for r in metrics:
        expected=original["routes"][r["shard"]::10]
        expected_ids=[v["id"] for v in expected]
        verified=r.get("verified_route_ids")
        if (r.get("route_ids")!=expected_ids or r.get("attempted")!=14
                or not isinstance(verified,list) or len(verified)!=len(set(verified))
                or not set(verified)<=set(expected_ids)
                or r.get("verified")!=len(verified) or r.get("independently_audited")!=len(verified)):
            raise ValueError("historical shard assignment or acceptance mismatch")
        packet_ids=r.get("distinct_packet_signatures")
        if (not isinstance(packet_ids,list) or len(packet_ids)!=2*len(verified)
                or any(not isinstance(s,str) or not s for s in packet_ids)
                or len(set(packet_ids))!=len(packet_ids) or signatures.intersection(packet_ids)):
            raise ValueError("invalid historical accepted signature inventory")
        signatures.update(packet_ids);accepted.update(verified)
        by_id={v["id"]:v for v in expected}
        bindings=r.get("audited_source_bindings")
        if not isinstance(bindings,list) or [v["id"] for v in bindings]!=verified:
            raise ValueError("historical accepted source binding coverage differs")
        for v in bindings:
            source=by_id[v["id"]]
            if (v.get("fixture_sha256")!=source["source_fixture_sha256"]
                    or v.get("pools")!=source["pools"] or v.get("start_mint")!=source["mints"][0]):
                raise ValueError("historical accepted source differs")
        blocked=r.get("failures")
        if (not isinstance(blocked,list) or [v["id"] for v in blocked]!=[i for i in expected_ids if i not in set(verified)]):
            raise ValueError("historical failure inventory differs")
        for f in blocked:
            if f["start_mint"]!=by_id[f["id"]]["mints"][0]:
                raise ValueError("historical rejected start mint differs")
            failures[f["id"]]=f
    if len(accepted)!=BASELINE_ACCEPTED or len(failures)!=BASELINE_COUNT-BASELINE_ACCEPTED or accepted.intersection(failures):
        raise ValueError("historical primary denominator differs")
    return [r for r in original["routes"] if r["id"] in failures],failures,signatures


def load_baseline(source_directory,original_path,metrics_directory):
    root=Path(source_directory);original_path=Path(original_path)
    original=read_json(original_path)
    if (root/"three-hop-inventory.json").read_bytes()!=original_path.read_bytes():
        raise ValueError("historical original source artifact differs")
    paths=sorted(Path(metrics_directory).glob("*/three-hop-shard-metrics.json"))
    rejected,failures,signatures=validate_baseline(original,[read_json(p) for p in paths])
    return rejected,failures,signatures,{"original_sha256":file_sha(original_path),
        "metrics_sha256":{p.parent.name:file_sha(p) for p in paths}}


def source_fixture(root,row):
    _,name=source_identity(row)
    path=Path(root)/name
    if file_sha(path)!=row.get("source_fixture_sha256"):
        raise ValueError("historical replay fixture differs from original source hash")
    fixture=read_json(path);verify(fixture)
    if (fixture.get("route_mints")!=row["mints"] or fixture.get("route_venues")!=row["venues"]
            or fixture.get("route_pool_addresses")!=row["pools"]
            or any(fixture.get(k) is not False for k in SAFE)):
        raise ValueError("historical replay source topology differs")
    return path


def replay(rpc,source_directory,original_path,metrics_directory,output,*,shard):
    from arb.m5_three_hop_atomic_inventory import offline_simulate,_audit_primary_inventory
    from arb.pumpswap_local_simulation import local_rpc_only
    import os
    local_rpc_only(rpc)
    if os.environ.get("SURFPOOL_EXPLICITLY_OFFLINE")!="1" or os.environ.get("SURFPOOL_DATASOURCE_RPC_URL"):
        raise ValueError("historical recovery requires isolated offline fork")
    if type(shard) is not int or not 0<=shard<REPLAY_SHARDS:
        raise ValueError("invalid historical recovery shard")
    rejected,failures,old_signatures,identity=load_baseline(source_directory,original_path,metrics_directory)
    rows=rejected[shard::REPLAY_SHARDS]
    if not 1<=len(rows)<=14:
        raise ValueError("historical recovery shard exceeds ordinary audit workload")
    root=Path(output);root.mkdir(parents=True,exist_ok=False)
    for row in rows:
        path=source_fixture(source_directory,row)
        (root/path.name).write_bytes(path.read_bytes())
    expected_ids=[r["id"] for r in rows]
    write_json(root/"three-hop-inventory.json",{"status":"SOURCE_THREE_HOP_INVENTORY",
        "routes":rows,"historical_replay_only":True,**SAFE})
    report=offline_simulate(rpc,root,amount=100000)
    audit=_audit_primary_inventory(root,expected_count=len(rows),expected_ids=expected_ids)
    if [r["id"] for r in report["routes"]]!=expected_ids:
        raise ValueError("historical recovery attempted route inventory differs")
    fresh=set(audit["distinct_packet_signatures"])|set(audit["distinct_rejected_retry_packet_signatures"])
    if fresh&old_signatures:
        raise ValueError("historical recovery reuses accepted prior signature")
    write_json(root/"historical-independent-audit.json",audit)
    accepted=set(audit["verified_route_ids"])
    result={"status":"HISTORICAL_REJECTED_CONTROL_REPLAY_ONLY",
        "baseline_run":BASELINE_RUN,"baseline_sha":BASELINE_SHA,**identity,
        "shard":shard,"expected_ids":expected_ids,"attempted":len(rows),
        "independently_recovered":len(accepted),"accepted_ids":audit["verified_route_ids"],
        "new_accepted_packet_signatures":audit["distinct_packet_signatures"],
        "new_rejected_retry_packet_signatures":audit["distinct_rejected_retry_packet_signatures"],
        "rows":[{"id":r["id"],"prior_failure":failures[r["id"]],
            "fixture_sha256":r["source_fixture_sha256"],
            "replay_status":r["simulation_status"],
            "attempted_amounts":[a["amount_base_units"] for a in r.get("signed_exact_input_attempts",[])],
            "recovered":r["id"] in accepted} for r in report["routes"]],
        "excluded_from_primary_inventory":True,"fresh_source_capture":False,
        "net_profit_verified":False,**SAFE}
    write_json(root/"historical-recovery-summary.json",result)
    return result


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--source",required=True);p.add_argument("--original",required=True)
    p.add_argument("--metrics",required=True);p.add_argument("--output",required=True)
    p.add_argument("--shard",type=int,required=True)
    a=p.parse_args()
    result=replay("http://127.0.0.1:8899",a.source,a.original,a.metrics,a.output,shard=a.shard)
    print(json.dumps({k:v for k,v in result.items() if k not in ("rows","new_accepted_packet_signatures","new_rejected_retry_packet_signatures")}))


if __name__=="__main__":main()
