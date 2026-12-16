"""Pinned #331 source-bound positive replays; no live execution or new opportunity claim."""
import argparse
import hashlib
import json
from pathlib import Path

from arb.m5_economic_campaign import (
    SAFE,_fixture,validate_source_inventory,rank_positive,verified_economic_packet_partition,
    reconcile_economic_signed_model,verify_economic_clock_selection,
    signed_contextual_economic_replay,audit_contextual_positive_replay,
    audit_economic_rejected_packet)
from arb.blockzilla_multihop import audit_signed_core,reserve_receipt_signatures
from arb.m5_source_indicative_route_chain import campaign_contextual_economic_model
from arb.m5_signed_start_mint_economics import signed_priority_fee_sensitivity

RUN=46540030543
SOURCE_HASH="a81a44ee47d41116e11dc1dccbdaf1ce8e444c666ba38c459edcf6d5d624fb0c"
REPORT_HASH="d48eeed9ff552909797878be3d4d08d6d25bf469ff2aae9a5913cb3985e40075"
AUDIT_HASH="c440e40d967e551fab80200dae0362429c1f8a15b9b1ae16c20ce4d41c6e65ca"
CONTROLS={
    "EC-00032":(568750000,572504514,2353529,475987578,
        "2b305e0f66a6a2e81f10aa8bf7c25637a60ef2f9c65bf054ed69050c4475f95f",
        "ed07c5fd2b4f8a40797fde62687a09e6f1ec1568134df32f5d14eef0e88c7d5e"),
    "EC-00094":(880573583,949623621,67413987,475990025,
        "0dc92d711b172f5fb397c726dc98d0b9f0cc1c271eca592e9396b6ba369e4a7f",
        "9971fa38493eb07aa10ff2de0bb03834ca0cd87efc18cb779531eb056fb2b389"),
}


def pinned(path,digest):
    raw=Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=digest:
        raise ValueError("pinned archived artifact digest differs: "+str(path))
    return json.loads(raw)


def write(path,value):
    path=Path(path)
    if path.exists():
        raise ValueError("archived replay output already exists: "+str(path))
    path.write_text(json.dumps(value,sort_keys=True,indent=2)+"\n")


def baseline(source,prior,audit_directory):
    source,prior,audit_directory=map(Path,(source,prior,audit_directory))
    inventory=pinned(source/"economic-source-inventory.json",SOURCE_HASH)
    report=pinned(prior/"economic-offline-report.json",REPORT_HASH)
    audit=pinned(audit_directory/"economic-independent-audit.json",AUDIT_HASH)
    if (report.get("source_inventory_sha256")!=SOURCE_HASH
            or audit.get("source_inventory_sha256")!=SOURCE_HASH
            or audit.get("offline_report_sha256")!=REPORT_HASH
            or report.get("ranked_positive")!=rank_positive(report["pricing_rows"])
            or {r["id"] for r in report["ranked_positive"]}!=set(CONTROLS)):
        raise ValueError("archived #331 source and ranking binding differs")
    originals={r["id"]:r for r in validate_source_inventory(inventory)}
    if len(originals)!=215 or audit.get("captured_fixtures_rechecked")!=215:
        raise ValueError("archived #331 source population differs")
    seen=verified_economic_packet_partition(report,audit)
    if len(seen)!=4 or audit.get("positive_estimated_net_accepted")!=2:
        raise ValueError("archived #331 original signature partition differs")
    controls={};decoded=set()
    for candidate in report["ranked_positive"]:
        rid=candidate["id"]
        amount,terminal,net,slot,fixture_hash,receipt_hash=CONTROLS[rid]
        original=originals[rid]
        priced=next(r for r in report["pricing_rows"] if r["id"]==rid)
        attempt=next(r for r in report["attempts"] if r["id"]==rid)
        if (original["fixture_sha256"]!=fixture_hash or original["source_slot"]!=slot
                or candidate["amount"]!=amount or candidate["modeled_net"]!=net
                or any(priced.get(k)!=v for k,v in original.items())
                or attempt.get("status")!="INDEPENDENT_SIGNED_ROLLBACK_ACCEPTED"
                or attempt.get("receipt_sha256")!=receipt_hash):
            raise ValueError("archived #331 selected source identity differs")
        fixture=_fixture(source,original)
        receipt=pinned(prior/("receipt-"+rid+".json"),receipt_hash)
        core=audit_signed_core(receipt,fixture,original,amount)
        verify_economic_clock_selection(fixture,attempt,receipt)
        reserve_receipt_signatures(receipt,decoded)
        reconciliation=reconcile_economic_signed_model(fixture,receipt,core,candidate,priced["size_plan"])
        if (core!=attempt.get("audit") or reconciliation!=attempt.get("source_signed_model_reconciliation")
                or core["positive_post_balances"][-1]!=terminal):
            raise ValueError("archived #331 original receipt reconciliation differs")
        model=campaign_contextual_economic_model(fixture,amount_in=amount,
            native_pricing_policy=priced["size_plan"].get("native_pricing_policy"))
        if (model.get("output_base_units")!=terminal or model.get("estimated_net_delta")!=net
                or model.get("campaign_native_pricing_policy") is not None):
            raise ValueError("archived #331 source price or mode differs")
        pair=set()
        reserve_receipt_signatures(receipt,pair)
        controls[rid]=(fixture,original,receipt,model,pair)
    if decoded!=seen:
        raise ValueError("archived #331 raw signatures differ from independent partition")
    return originals,controls,seen


def run_replay(source,prior,audit_directory,output,rid):
    _,controls,_=baseline(source,prior,audit_directory)
    fixture,original,old,model,pair=controls[rid]
    amount=CONTROLS[rid][0]
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    core=audit_signed_core(old,fixture,original,amount)
    sensitivity=signed_priority_fee_sensitivity(fixture,old,core)
    write(output/"source-model.json",model)
    result=signed_contextual_economic_replay("http://127.0.0.1:8899",fixture,original,amount,
        model=model,retain_receipt=lambda receipt:write(output/"signed-receipt.json",receipt),
        prior_signatures=pair)
    recorded={**result,"source_fixture_sha256":original["fixture_sha256"],
        "original_priority_fee_sensitivity":sensitivity}
    write(output/"positive-replay-audit.json",recorded)
    return audit_contextual_positive_replay(fixture,original,old,
        json.loads((output/"signed-receipt.json").read_bytes()),recorded,amount=amount)


def reserve_replay_partition(original_signatures,pair_audits):
    seen=set(original_signatures)
    if len(seen)!=4 or set(pair_audits)!=set(CONTROLS):
        raise ValueError("archived #331 replay partition incomplete")
    for rid,(original_pair,result) in pair_audits.items():
        signatures=result.get("packet_signatures")
        if (not isinstance(signatures,list) or len(signatures)!=4 or len(set(signatures))!=4
                or len(original_pair)!=2 or not original_pair<=set(signatures)
                or not original_pair<=set(original_signatures)):
            raise ValueError("archived #331 per-route signature partition differs")
        new=set(signatures)-original_pair
        if new&seen:
            raise ValueError("archived #331 replay reused another campaign packet")
        seen.update(new)
    if len(seen)!=8:
        raise ValueError("archived #331 cross-replay signature count differs")
    return seen


def independent_audit(source,prior,audit_directory,replays,lock_directory):
    originals,controls,original_signatures=baseline(source,prior,audit_directory)
    results={};pairs={}
    for rid,(fixture,original,old,model,pair) in controls.items():
        root=Path(replays)/("replay-"+rid)
        if json.loads((root/"source-model.json").read_bytes())!=model:
            raise ValueError("archived #331 replay persisted source model differs")
        recorded=json.loads((root/"positive-replay-audit.json").read_bytes())
        receipt=json.loads((root/"signed-receipt.json").read_bytes())
        result=audit_contextual_positive_replay(fixture,original,old,receipt,recorded,
            amount=CONTROLS[rid][0])
        results[rid]=result
        pairs[rid]=(pair,result)
    seen=reserve_replay_partition(original_signatures,pairs)
    original=originals["EC-00034"]
    fixture=_fixture(Path(source),original)
    lock=pinned(Path(lock_directory)/"signed-receipt.json",
        "c919c3d72ea7020b0af7c0e3aed340c566e121fab2b3ca7176260c03bec10c7f")
    rejection=audit_economic_rejected_packet(lock,fixture,original,100000)
    if (rejection.get("packet_sha256")!="913ed8a0ba1b5de8c14fa7e8889aae8b0b6d6066b0667511f601245ed3b18721"
            or rejection.get("resolved_account_key_count")!=68
            or rejection.get("signature") in seen):
        raise ValueError("archived #331 account lock packet identity differs")
    from arb.m5_economic_campaign import fresh_coverage_inputs
    _,binding,_,_=fresh_coverage_inputs(source,prior,audit_directory)
    footprints=binding["selection"]["six_hop_footprints"]
    return {"status":"ARCHIVED_331_REPLAYS_INDEPENDENTLY_RECHECKED","baseline_run":RUN,
        "archived_six_hop_footprint_selection":binding["selection"],
        "archived_rejected_route_unsigned_estimate":footprints.get("EC-00034"),
        "results":results,"distinct_original_and_replay_packets":len(seen),
        "archived_account_lock_rejection":rejection,
        "distinct_packets_in_this_audit":len(seen)+1,
        "new_economic_candidates":0,"fresh_source_capture":False,
        "independent_svm_replay":False,"net_profit_verified":False,**SAFE}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=("replay","audit"))
    parser.add_argument("--source",required=True)
    parser.add_argument("--prior",required=True)
    parser.add_argument("--audit-directory",required=True)
    parser.add_argument("--output",required=True)
    parser.add_argument("--rid",choices=sorted(CONTROLS))
    parser.add_argument("--replays")
    parser.add_argument("--lock-directory")
    args=parser.parse_args()
    if args.mode=="replay":
        if args.rid is None:parser.error("--rid required for replay")
        result=run_replay(args.source,args.prior,args.audit_directory,args.output,args.rid)
    else:
        if args.replays is None or args.lock_directory is None:parser.error("replay and lock directories required")
        result=independent_audit(args.source,args.prior,args.audit_directory,args.replays,args.lock_directory)
        write(args.output,result)
    print(json.dumps({"status":result["status"],"net_profit_verified":False,**SAFE}))


if __name__=="__main__":
    main()
