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
RECENT_BASELINE_RUN=46254471120
RECENT_BASELINE_SHA="847a8d01727129fd00811b045c051fa85829df26"
RECENT_ORIGINAL_SHA256="d4900b996a49c8f542b20b716e2c22c4b4a16d580b50d48a7b2508d63782830e"
RECENT_METRIC_SHA256=(
    "d307c14a236e85729c63592ba54c0d9d9a8ba12a0a999ae382aec5751766774f",
    "8609faced881d04d54430e4a5c380f46e191feac778f0c5461141a9115c7f64c",
    "211405fab9e7bec75d398d535231970ad67dcfe22efde1feae02550982693a34",
    "50fbe99067dffc4ada24e9d6c9870e8b1c05c9a27a307e7f79514973e7581513",
    "1ba13ebe21b61b72b78100bbd8856faa7ea9fde6f077125900c9d6e83212a9cb",
    "4079567faf8842ba71135f9c22771a600efe60ac9949f8dc0f6433a67aa1dbdb",
    "df5ca731c563d748377813cbb72f86c7e4ffd96bf2ae2de2462bbe4c49945682",
    "2805ed2d4f4cd3dfd964c9fc158850690f3f559698dea77f7ce37d628fa9106a",
    "201a90128e2e88fc3b9a3553ffd6164ec0407c990cf57a92ee15ebae19e67fb0",
    "4e25c1014441bd893318afa8516e66b90ee60a09dffe10f40e2b35f4e9fba8e3")


PRIMARY_325_RUN=46296481123
PRIMARY_325_SHA="46b5fb9f5a6efd1f5fe74ea736f3ebfe53c3eb9c"
PRIMARY_325_ORIGINAL_SHA256="241c74bf199e62194534d0fa1a34c0ffbbd999d5a3c93c9f76f236a8ee06a2de"
PRIMARY_325_METRIC_SHA256=(
    "6142103bde8458373796b29cb4f54e97a6155315462fe493c3b12b4c2494c58d",
    "20c3b60e336a65b3693f01532677ae37a7928ce316ba0d9685bb58b3a779458c",
    "0d2f83a6ebad61368e075411b28be0630c03b4e761f538b8110651564f279b7b",
    "44cf21cc98aed051bf03950b5c0b75f74712dc0b4e955667609043828a93e6e9",
    "a9ba8a314854c61dbdbbaa2752f586d0496f341af8398234ba77e78ff3e94d98",
    "21eb689e98e16425fa240b1c93371e71a45ce3791149ee816e21fe6a7078febe",
    "1a9a37cf1e346086440940bb0c62b49348fa369cf94b0aa460f14714feddc025",
    "3c0110a2adbef0ee129029d8e06a48de96d2a6eba7edb1493c092ab9f821b85e",
    "a4b01be4ad1943f55c28c760cf7b79798c1831aadda6964a913fc3cf916112b8",
    "85940c456d7ae7dccdec3abb222de131e4f03fc3ab02fa072c40ec81d3d96b27")


PRIMARY_326_RUN=46364564103
PRIMARY_326_SHA="78019245f4dac19f9e471bfad6b4f65bf1ef7aa6"
PRIMARY_326_ORIGINAL_SHA256="c6253f09ff82d305508a6173a0ba1102c887f6f6ec5361a0c42ef1694f4d89e8"
PRIMARY_326_METRIC_SHA256=(
    "77e283325eae75149e3358b6ed66525829c8c806903f5367f29635e920192882",
    "8fe5f7deb44297700ec94fb960db47d5286bb3e8c5d38b816f451ea6962bb918",
    "918c3489fce17ce4cee8770a7010b79fb4cfb522bb0143449e0cd0e61eee325c",
    "54dc893af9e282415e658180411a26c8006ac2619a73af0e93fae0b8b36fa21c",
    "727f4a9832ff3afaabb7c67e4f639ff2bf7a4f4a6a851091080572c91554f192",
    "f51ac85de44a36739f0f993eb77f07920fb6b3bc548e4099d4c440f5a68ede5f",
    "e7d07b44521484e2ca4d7bb91051e7c15942656d87fe75052e50d885dda3f3eb",
    "6992823f525cb0ac5d3cd516149f757f78405b0084b92434c7af3f72f3aa5a53",
    "fbf63049e2da7c119d57b6f2be937975dba543b94fce27f1ea10f5a38183d30d",
    "2011ea79d4ec4aadc0f056834d5aef2cb54d67da6335bead0584e5c29b44d1ff")


PRIMARY_329_RUN=46501401372
PRIMARY_329_SHA="7cd7218188fa3783e364f4d587a94540cb8daf98"
PRIMARY_329_ORIGINAL_SHA256="a224742961ae2287717f9d9ca2072ad16e529f06f034ff0cd0d20494d90a789b"
PRIMARY_329_METRIC_SHA256=(
    "45255bc5f79b0977d33571a2e0a30e97fadd8fb76ff7e51ff4caab3a099acc63",
    "b77e175946abc434a1fdc99783db4e16930f4e46a4e40794e52ce60eecb2a2f2",
    "aa0af24e57f48fded43a8a6a2cb8a875bede73697f6b911dc5a28c5472794836",
    "cc482f78da37522a7a8079c209706b14240ff792de2c5928f9638d01bb2589eb",
    "bf5cb9264da94b31ac059ed5c0c6445d54f8084686b3603b27e29232b8d44024",
    "a020dad8d6e47d8d947c130589ef7cef248d37a391a2d56f7a7b4ccaac8e2917",
    "36bf4f1efd30e427f1e020d0a29dbf5ec165edf2c4861c4b750bfaae24fff14f",
    "c57da0c6e5642e2c7b48c4b1dd930a428a89e3c93e61da53113dc822be592751",
    "6ead0d119ef412f2610ce326dfdfada369ceeffa945f8acde3f52d763607a409",
    "49a996d1b507ec4222d92e639164e5209d9c86b568478c5c0bdbe95cae75cc6d")


def baseline_spec(run):
    if type(run) is not int:
        raise ValueError("invalid historical baseline run")
    if run==BASELINE_RUN:
        return BASELINE_SHA,BASELINE_ACCEPTED
    if run==RECENT_BASELINE_RUN:
        return RECENT_BASELINE_SHA,117
    if run==PRIMARY_325_RUN:
        return PRIMARY_325_SHA,132
    if run==PRIMARY_326_RUN:
        return PRIMARY_326_SHA,133
    if run==PRIMARY_329_RUN:
        return PRIMARY_329_SHA,130
    raise ValueError("historical baseline run not pinned")


def baseline_artifacts(original_path,metrics_directory,run):
    """Pin the newer original inventory and every raw metric artifact."""
    baseline_spec(run)
    paths=sorted(Path(metrics_directory).glob("*/three-hop-shard-metrics.json"))
    identity={"original_sha256":file_sha(original_path),
        "metrics_sha256":{p.parent.name:file_sha(p) for p in paths}}
    if run==RECENT_BASELINE_RUN:
        expected={"m5-three-hop-metrics-%d"%i:sha for i,sha in enumerate(RECENT_METRIC_SHA256)}
        if identity["original_sha256"]!=RECENT_ORIGINAL_SHA256 or identity["metrics_sha256"]!=expected:
            raise ValueError("pinned recent baseline artifact digest differs")
    if run==PRIMARY_325_RUN:
        expected={"m5-three-hop-metrics-%d"%i:sha for i,sha in enumerate(PRIMARY_325_METRIC_SHA256)}
        if identity["original_sha256"]!=PRIMARY_325_ORIGINAL_SHA256 or identity["metrics_sha256"]!=expected:
            raise ValueError("pinned primary 325 baseline artifact digest differs")
    if run==PRIMARY_326_RUN:
        expected={"m5-three-hop-metrics-%d"%i:sha for i,sha in enumerate(PRIMARY_326_METRIC_SHA256)}
        if identity["original_sha256"]!=PRIMARY_326_ORIGINAL_SHA256 or identity["metrics_sha256"]!=expected:
            raise ValueError("pinned primary 326 baseline artifact digest differs")
    if run==PRIMARY_329_RUN:
        expected={"m5-three-hop-metrics-%d"%i:sha for i,sha in enumerate(PRIMARY_329_METRIC_SHA256)}
        if identity["original_sha256"]!=PRIMARY_329_ORIGINAL_SHA256 or identity["metrics_sha256"]!=expected:
            raise ValueError("pinned primary 329 baseline artifact digest differs")
    return paths,identity


def read_json(path):
    return json.loads(Path(path).read_bytes())


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path,value):
    Path(path).write_text(json.dumps(value,sort_keys=True,indent=2)+"\n")


def validate_baseline(original,metrics,*,baseline_run=BASELINE_RUN):
    """Require the pinned primary denominator, assignments and receipt IDs."""
    _,expected_accepted=baseline_spec(baseline_run)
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
    accepted=set();signatures=set();prior_rejected=set();failures={}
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
        for field in ("distinct_rejected_retry_packet_signatures","distinct_final_rejected_packet_signatures",
                "distinct_rejected_prefix_packet_signatures"):
            rejected_ids=r.get(field,[])
            if (not isinstance(rejected_ids,list) or any(not isinstance(s,str) or not s for s in rejected_ids)
                    or len(set(rejected_ids))!=len(rejected_ids)
                    or set(rejected_ids)&(signatures|prior_rejected)):
                raise ValueError("invalid historical rejected signature partition")
            prior_rejected.update(rejected_ids)
        if signatures&prior_rejected:
            raise ValueError("historical accepted signature reuses rejected packet")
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
    if len(accepted)!=expected_accepted or len(failures)!=BASELINE_COUNT-expected_accepted or accepted.intersection(failures):
        raise ValueError("historical primary denominator differs")
    return [r for r in original["routes"] if r["id"] in failures],failures,signatures|prior_rejected


def load_baseline(source_directory,original_path,metrics_directory,*,baseline_run=BASELINE_RUN):
    root=Path(source_directory);original_path=Path(original_path)
    original=read_json(original_path)
    if (root/"three-hop-inventory.json").read_bytes()!=original_path.read_bytes():
        raise ValueError("historical original source artifact differs")
    paths,identity=baseline_artifacts(original_path,metrics_directory,baseline_run)
    rejected,failures,signatures=validate_baseline(original,[read_json(p) for p in paths],baseline_run=baseline_run)
    return rejected,failures,signatures,identity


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


def replay(rpc,source_directory,original_path,metrics_directory,output,*,shard,baseline_run=BASELINE_RUN):
    from arb.m5_three_hop_atomic_inventory import offline_simulate,_audit_primary_inventory
    from arb.pumpswap_local_simulation import local_rpc_only
    import os
    local_rpc_only(rpc)
    if os.environ.get("SURFPOOL_EXPLICITLY_OFFLINE")!="1" or os.environ.get("SURFPOOL_DATASOURCE_RPC_URL"):
        raise ValueError("historical recovery requires isolated offline fork")
    if type(shard) is not int or not 0<=shard<REPLAY_SHARDS:
        raise ValueError("invalid historical recovery shard")
    baseline_sha,_=baseline_spec(baseline_run)
    rejected,failures,old_signatures,identity=load_baseline(source_directory,original_path,metrics_directory,
        baseline_run=baseline_run)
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
    report=offline_simulate(rpc,root,amount=100000,contextual_clock=baseline_run==PRIMARY_329_RUN)
    audit=_audit_primary_inventory(root,expected_count=len(rows),expected_ids=expected_ids)
    if [r["id"] for r in report["routes"]]!=expected_ids:
        raise ValueError("historical recovery attempted route inventory differs")
    fresh=(set(audit["distinct_packet_signatures"])|set(audit["distinct_rejected_retry_packet_signatures"])
           |set(audit["distinct_final_rejected_packet_signatures"])
           |set(audit["distinct_rejected_prefix_packet_signatures"]))
    if fresh&old_signatures:
        raise ValueError("historical recovery reuses accepted prior signature")
    write_json(root/"historical-independent-audit.json",audit)
    accepted=set(audit["verified_route_ids"])
    result={"status":"HISTORICAL_REJECTED_CONTROL_REPLAY_ONLY",
        "baseline_run":baseline_run,"baseline_sha":baseline_sha,**identity,
        "shard":shard,"expected_ids":expected_ids,"attempted":len(rows),
        "independently_recovered":len(accepted),"accepted_ids":audit["verified_route_ids"],
        "new_accepted_packet_signatures":audit["distinct_packet_signatures"],
        "new_rejected_retry_packet_signatures":audit["distinct_rejected_retry_packet_signatures"],
        "new_final_rejected_packet_signatures":audit["distinct_final_rejected_packet_signatures"],
        "new_rejected_prefix_packet_signatures":audit["distinct_rejected_prefix_packet_signatures"],
        "rows":[{"id":r["id"],"prior_failure":failures[r["id"]],
            "fixture_sha256":r["source_fixture_sha256"],
            "replay_status":r["simulation_status"],
            "attempted_amounts":[a["amount_base_units"] for a in r.get("signed_exact_input_attempts",[])],
            "recovered":r["id"] in accepted} for r in report["routes"]],
        "excluded_from_primary_inventory":True,"fresh_source_capture":False,
        "net_profit_verified":False,**SAFE}
    write_json(root/"historical-recovery-summary.json",result)
    return result


def aggregate_replays(original_path,metrics_directory,replays_directory,*,baseline_run=BASELINE_RUN):
    """Reconcile every original rejection with independently audited shards.

    Reopen downloaded source fixtures and accepted/terminal receipt hashes;
    the shard-local auditor already decoded and checked the signed messages.
    No fresh source, RPC or replay acceptance is inferred from aggregation.
    """
    from collections import Counter
    original=read_json(original_path)
    baseline_sha,_=baseline_spec(baseline_run)
    paths,identity=baseline_artifacts(original_path,metrics_directory,baseline_run)
    rejected,failures,prior_signatures=validate_baseline(original,[read_json(p) for p in paths],baseline_run=baseline_run)
    roots=sorted(Path(replays_directory).glob("*/historical-replay"))
    if len(roots)!=REPLAY_SHARDS:
        raise ValueError("missing historical recovery artifact shards")
    seen_shards=set();seen=set();accepted=[];rows=[];venue_counts=Counter();recovered_counts=Counter()
    slots=[];packet_counts=Counter()
    for root in roots:
        summary=read_json(root/"historical-recovery-summary.json")
        audit=read_json(root/"historical-independent-audit.json")
        report=read_json(root/"three-hop-inventory.json")
        shard=summary.get("shard")
        if (type(shard) is not int or not 0<=shard<REPLAY_SHARDS or shard in seen_shards
                or summary.get("status")!="HISTORICAL_REJECTED_CONTROL_REPLAY_ONLY"
                or summary.get("baseline_run")!=baseline_run or summary.get("baseline_sha")!=baseline_sha
                or summary.get("excluded_from_primary_inventory") is not True
                or any(summary.get(k) is not False for k in (*SAFE,"fresh_source_capture","net_profit_verified"))
                or any(summary.get(k)!=v for k,v in identity.items())
                or audit.get("status")!="PRIMARY_SHARD_RECORDED_PACKETS_INDEPENDENTLY_RECHECKED"
                or any(audit.get(k) is not False for k in SAFE)):
            raise ValueError("historical replay artifact identity mismatch")
        seen_shards.add(shard)
        expected=rejected[shard::REPLAY_SHARDS]
        ids=[r["id"] for r in expected]
        if (summary.get("expected_ids")!=ids or summary.get("attempted")!=len(ids)
                or [r["id"] for r in summary["rows"]]!=ids
                or [r["id"] for r in report["routes"]]!=ids):
            raise ValueError("historical replay artifact route coverage differs")
        verified=audit["verified_route_ids"]
        if (summary.get("accepted_ids")!=verified or summary.get("independently_recovered")!=len(verified)
                or audit.get("audited")!=len(verified) or len(set(verified))!=len(verified)
                or not set(verified)<=set(ids) or [r["id"] for r in audit["attempts"]]!=verified):
            raise ValueError("historical replay acceptance coverage differs")
        accepted.extend(verified)
        signature_sets={}
        for kind,field in (("accepted","distinct_packet_signatures"),
                ("rejected_retry","distinct_rejected_retry_packet_signatures"),
                ("final_rejected","distinct_final_rejected_packet_signatures"),
                ("rejected_prefix","distinct_rejected_prefix_packet_signatures")):
            sigs=audit[field]
            summary_field={"accepted":"new_accepted_packet_signatures",
                "rejected_retry":"new_rejected_retry_packet_signatures",
                "final_rejected":"new_final_rejected_packet_signatures",
                "rejected_prefix":"new_rejected_prefix_packet_signatures"}[kind]
            if (not isinstance(sigs,list) or any(not isinstance(s,str) or not s for s in sigs)
                    or len(sigs)!=len(set(sigs)) or summary.get(summary_field)!=sigs
                    or set(sigs)&(seen|prior_signatures)
                    or (kind=="accepted" and len(sigs)!=2*len(verified))):
                raise ValueError("historical replay cross-shard packet signature mismatch")
            signature_sets[kind]=set(sigs);seen.update(sigs);packet_counts[kind]+=len(sigs)
        accepted_by_id={r["id"]:r for r in audit["attempts"]}
        terminal_by_id={r["id"]:r for r in audit["final_rejected_packet_evidence"]}
        if (len(terminal_by_id)!=len(audit["final_rejected_packet_evidence"])
                or set(terminal_by_id)&set(verified) or not set(terminal_by_id)<=set(ids)
                or {r["signature"] for r in terminal_by_id.values()}!=signature_sets["final_rejected"]):
            raise ValueError("historical terminal rejection coverage differs")
        prefix_by_key={(r["id"],r["attempt_index"]):r for r in audit["rejected_prefix_packet_evidence"]}
        if (len(prefix_by_key)!=len(audit["rejected_prefix_packet_evidence"])
                or {r["signature"] for r in prefix_by_key.values()}!=signature_sets["rejected_prefix"]
                or not {rid for rid,_ in prefix_by_key}<=set(ids)):
            raise ValueError("historical rejected prefix evidence coverage differs")
        observed_accepted=set();observed_retry=set();observed_prefix=set()
        for source,result,recorded in zip(expected,summary["rows"],report["routes"]):
            rid=source["id"];path=source_fixture(root,source);fixture=read_json(path)
            slot=fixture["state_accounts_observed_slot"];slots.append(slot)
            success=rid in accepted_by_id
            if (result.get("prior_failure")!=failures[rid] or result.get("fixture_sha256")!=source["source_fixture_sha256"]
                    or result.get("recovered") is not success
                    or result.get("replay_status")!=recorded["simulation_status"]
                    or success!=(recorded["simulation_status"]=="SIGNED_SIMULATION_AND_ROLLBACK_VERIFIED")
                    or result.get("attempted_amounts")!=[a["amount_base_units"] for a in recorded.get("signed_exact_input_attempts",[])]):
                raise ValueError("historical recovery row differs from original or audited result")
            if success or rid in terminal_by_id:
                binding=accepted_by_id[rid] if success else terminal_by_id[rid]
                receipt_path=root/("receipt-"+rid+".json")
                receipt=read_json(receipt_path)
                if (binding.get("fixture_sha256")!=source["source_fixture_sha256"]
                        or binding.get("receipt_sha256")!=file_sha(receipt_path)
                        or binding.get("source_slot")!=slot or binding.get("amount")!=recorded["signed_exact_input_base_units"]):
                    raise ValueError("historical audited receipt differs from retained evidence")
                if success:
                    if not (receipt.get("signed_atomic_simulation_verified") is True and receipt.get("rollback_failure_case_verified") is True):
                        raise ValueError("historical accepted packet flags differ")
                    observed_accepted.update((receipt["signed_transaction_signature"],receipt["negative_signed_transaction_signature"]))
                elif receipt["signed_transaction_signature"]!=binding["signature"]:
                    raise ValueError("historical terminal rejected signature differs")
            for i,attempt in enumerate(recorded.get("signed_exact_input_attempts",[])):
                if "rejected_prefix_receipt" in attempt:
                    name="rejected-prefix-%s-%02d.json"%(rid,i+1)
                    prefix_path=root/name
                    binding=prefix_by_key[(rid,i)]
                    packet=read_json(prefix_path)
                    if (attempt.get("status")!="PREFIX_OR_PREPARATION_REJECTED"
                            or attempt["rejected_prefix_receipt"]!=name
                            or attempt.get("rejected_prefix_receipt_sha256")!=file_sha(prefix_path)
                            or binding.get("receipt_sha256")!=file_sha(prefix_path)
                            or binding.get("fixture_sha256")!=source["source_fixture_sha256"]
                            or binding.get("source_slot")!=slot
                            or binding.get("amount")!=attempt["amount_base_units"]
                            or binding.get("signature")!=packet["signed_transaction_signature"]
                            or binding["signature"] in observed_prefix):
                        raise ValueError("historical retained prefix receipt differs")
                    observed_prefix.add(binding["signature"])
                if attempt.get("status")!="RECEIPT_REJECTED_RETRY":
                    continue
                name="rejected-retry-%s-%02d.json"%(rid,i+1)
                retry_path=root/name
                if attempt.get("rejected_receipt")!=name or attempt.get("rejected_receipt_sha256")!=file_sha(retry_path):
                    raise ValueError("historical retained retry receipt differs")
                signature=read_json(retry_path)["signed_transaction_signature"]
                if signature in observed_retry:
                    raise ValueError("historical duplicate raw retry signature")
                observed_retry.add(signature)
            venue=failures[rid].get("venue") or "UNATTRIBUTED"
            venue_counts[venue]+=1;recovered_counts[venue]+=int(success)
            rows.append({**result,"source_slot":slot,**SAFE})
        if (observed_accepted!=signature_sets["accepted"] or observed_retry!=signature_sets["rejected_retry"]
                or observed_prefix!=signature_sets["rejected_prefix"]):
            raise ValueError("historical retained packet signature inventory differs")
    if len(rows)!=len(rejected) or len({r["id"] for r in rows})!=len(rejected):
        raise ValueError("historical replay global rejected route coverage differs")
    return {"status":"HISTORICAL_REPLAY_ARTIFACT_PARTITIONS_RECONCILED",
        "baseline_run":baseline_run,"baseline_sha":baseline_sha,**identity,
        "attempted":len(rows),"independently_recovered":len(accepted),
        "accepted_ids":sorted(accepted),"source_slot_range":[min(slots),max(slots)],
        "packet_counts":dict(packet_counts),"distinct_audited_signatures":len(seen),
        "prior_failed_venue_counts":dict(venue_counts),"recovered_by_prior_venue":dict(recovered_counts),
        "rows":sorted(rows,key=lambda r:r["id"]),"excluded_from_primary_inventory":True,
        "fresh_source_capture":False,"independent_svm_replay":False,"net_profit_verified":False,**SAFE}


def compare_historical_replays(previous,current):
    """Compare only identical original fixtures and baseline assignments."""
    status="HISTORICAL_REPLAY_ARTIFACT_PARTITIONS_RECONCILED"
    for report in (previous,current):
        if (not isinstance(report,dict) or report.get("status")!=status
                or report.get("baseline_run")!=BASELINE_RUN
                or report.get("baseline_sha")!=BASELINE_SHA
                or report.get("excluded_from_primary_inventory") is not True
                or report.get("attempted")!=BASELINE_COUNT-BASELINE_ACCEPTED
                or any(report.get(k) is not False for k in (*SAFE,"fresh_source_capture","net_profit_verified"))):
            raise ValueError("invalid historical replay comparison report")
    for key in ("original_sha256","metrics_sha256","source_slot_range"):
        if previous[key]!=current[key]:
            raise ValueError("historical replay comparison baseline differs")
    def index(report):
        rows=report["rows"]
        if (not isinstance(rows,list) or len(rows)!=report["attempted"]
                or len({r["id"] for r in rows})!=len(rows)
                or any(type(r.get("recovered")) is not bool for r in rows)):
            raise ValueError("invalid historical comparison route inventory")
        by={r["id"]:r for r in rows}
        accepted=sorted(rid for rid,r in by.items() if r["recovered"])
        if accepted!=report["accepted_ids"] or len(accepted)!=report["independently_recovered"]:
            raise ValueError("historical comparison acceptance differs")
        return by
    before=index(previous);after=index(current)
    if set(before)!=set(after):
        raise ValueError("historical comparison route IDs differ")
    for rid,r in before.items():
        if any(r[k]!=after[rid][k] for k in ("fixture_sha256","source_slot","prior_failure")):
            raise ValueError("historical comparison source identity differs")
    gains=sorted(rid for rid,r in after.items() if r["recovered"] and not before[rid]["recovered"])
    losses=sorted(rid for rid,r in after.items() if not r["recovered"] and before[rid]["recovered"])
    retained=sorted(rid for rid,r in after.items() if r["recovered"] and before[rid]["recovered"])
    return {"status":"SAME_SOURCE_HISTORICAL_RECOVERY_COMPARISON_ONLY",
        "baseline_run":BASELINE_RUN,"previous_accepted":len(retained)+len(losses),
        "current_accepted":len(retained)+len(gains),"newly_recovered_ids":gains,
        "no_longer_recovered_ids":losses,"retained_recovered_ids":retained,
        "runtime_variability_excluded":False,"fresh_source_capture":False,
        "excluded_from_primary_inventory":True,"net_profit_verified":False,**SAFE}


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--source",required=True);p.add_argument("--original",required=True)
    p.add_argument("--metrics",required=True);p.add_argument("--output",required=True)
    p.add_argument("--shard",type=int,required=True)
    p.add_argument("--baseline-run",type=int,choices=(BASELINE_RUN,RECENT_BASELINE_RUN,PRIMARY_325_RUN,PRIMARY_326_RUN,PRIMARY_329_RUN),default=BASELINE_RUN)
    a=p.parse_args()
    result=replay("http://127.0.0.1:8899",a.source,a.original,a.metrics,a.output,
        shard=a.shard,baseline_run=a.baseline_run)
    print(json.dumps({k:v for k,v in result.items() if k not in ("rows","new_accepted_packet_signatures","new_rejected_retry_packet_signatures")}))


if __name__=="__main__":main()
