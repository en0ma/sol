"""Strict replay of a previously independently accepted economic candidate.

No source RPC, newly discovered candidate, or second independent SVM is
claimed. Reuse the common native model, signed runner, and receipt auditor.
The original source and receipt remain immutable, with separate replay packets.
"""
import hashlib
import json
from pathlib import Path

from arb.m5_economic_campaign import (
    SAFE, _fixture, _write, validate_source_inventory, verify_capture_journal,
    rank_positive, pricing_coverage, verified_economic_packet_partition,
    reconcile_economic_signed_model, verify_economic_clock_selection,
    reconcile_archived_dlmm_receipt, run_bound_native_control)
from arb.blockzilla_multihop import audit_signed_core, reserve_receipt_signatures
from arb.m5_source_indicative_route_chain import campaign_contextual_economic_model
from arb.next_ten_fork_pool_probe import contextual_pricing_clock
from arb.m5_signed_start_mint_economics import signed_net_economics, signed_priority_fee_sensitivity

DEC15_RUN=49496468555
DEC15_ID="EC-00137"
DEC15_DIGESTS={
    "economic-source-inventory.json":"22a89e9a794b7b3cb1e483fb9a435bc4ab8a76574f1ebe63c1a73985727e5aa3",
    "economic-offline-report.json":"7e971802cdec82020a73e875b3522e49eb424097b14ab53f71bdfde70a1ce83e",
    "economic-independent-audit.json":"3e6f5b4b8688e858d8cfea5bfa2bac402fb9cf1a954802d0364384c28b7e7294",
    "receipt-EC-00137.json":"b13000a4147a0f839048d323dbda0165916adb68aa4ebfccdc91d72f3744d589"}


DEC15_LATER_RUN=49576845841
DEC15_LATER_ID="EC-00127"
DEC15_LATER_DIGESTS={
    "economic-source-inventory.json":"3caf815c3b46be2fa07cacb7d9d397021ad28575a8b068224abc3032ba8e708b",
    "economic-offline-report.json":"fedbadf41aabfbc6831d614b3e97140a96a7465db38830ab6f86862c001ee539",
    "economic-independent-audit.json":"b39afaa6cc033c448467e31120aff30147fd55d50be418d852f72f6a7dd9cbaa",
    "receipt-EC-00127.json":"f15601215c9e1e46ccf72c40e30df7fe98d6e426a2b804de78feaa3931bfcf99"}


def retained_positive_baseline(run):
    """Only independently accepted, digest-pinned source observations."""
    if type(run) is not int:
        raise ValueError("invalid retained positive baseline run")
    if run==DEC15_RUN:
        return {"id":DEC15_ID,"digests":dict(DEC15_DIGESTS),"captured":220,
                "source_slot":481767762,"amount":3162,"output":117320,
                "gross":114158,"fee":107140,"net":7018,
                "fixture_sha256":"816bc04589fc9e1f23c417a94a2f039f7a9194922129d6171a344b65abfe9f58",
                "manifest_sha256":"8e67f495ad93d56b53897b5711f44f45199a952dc6c1063d0bfe6cf587fe55c4"}
    if run==DEC15_LATER_RUN:
        return {"id":DEC15_LATER_ID,"digests":dict(DEC15_LATER_DIGESTS),"captured":222,
                "source_slot":481884392,"amount":3162,"output":117320,
                "gross":114158,"fee":109503,"net":4655,
                "fixture_sha256":"45e1ada287de528538e41b89959066c8bf0095015b51c1f15a18143134cb2ed1",
                "manifest_sha256":"0e430358566f7bb9a0619112e6b4d3f40d6ad85aa6967a9ab7e49e6c0e24c148"}
    raise ValueError("unrecognized retained positive replay baseline")


def read_pinned_json(path,expected):
    raw=Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("retained positive replay artifact digest differs: "+Path(path).name)
    return json.loads(raw)


def bind_accepted_positive(source_directory,results_directory,audit_directory,*,baseline_run=DEC15_RUN):
    """Reopen the accepted source model and original signed evidence before replay."""
    spec=retained_positive_baseline(baseline_run)
    rid=spec["id"];digests=spec["digests"]
    source=Path(source_directory);results=Path(results_directory);audit_root=Path(audit_directory)
    files=(source/"economic-source-inventory.json",results/"economic-offline-report.json",
           audit_root/"economic-independent-audit.json",results/("receipt-"+rid+".json"))
    inventory,report,audit,receipt=(read_pinned_json(p,digests[p.name]) for p in files)
    captured=validate_source_inventory(inventory)
    journal=verify_capture_journal(source,inventory)
    if (len(captured)!=spec["captured"] or report.get("source_inventory_sha256")!=digests[files[0].name]
            or audit.get("offline_report_sha256")!=digests[files[1].name]
            or audit.get("source_inventory_sha256")!=digests[files[0].name]
            or report.get("capture_journal_audit")!=journal or audit.get("capture_journal_audit")!=journal
            or report.get("candidate_inventory_sha256")!=inventory["candidate_inventory_sha256"]
            or audit.get("candidate_inventory_sha256")!=inventory["candidate_inventory_sha256"]
            or report.get("primary_exclusion_rechecked") is not True
            or audit.get("captured_fixtures_rechecked")!=len(captured)
            or audit.get("size_plans_recomputed")!=len(captured)
            or any(r.get(k) is not False for r in (report,audit) for k in (*SAFE,"net_profit_verified"))):
        raise ValueError("retained positive replay campaign binding differs")
    coverage=pricing_coverage(captured,report["pricing_rows"])
    if any(report.get(k)!=v for k,v in coverage.items()):
        raise ValueError("retained positive replay pricing population differs")
    ranked=rank_positive(report["pricing_rows"])
    if (ranked!=report["ranked_positive"] or len(ranked)!=1
            or len(report["attempts"])!=1 or len(audit["accepted"])!=1
            or report.get("independently_accepted")!=1 or audit.get("independently_accepted")!=1
            or audit.get("positive_estimated_net_accepted")!=1):
        raise ValueError("retained positive replay accepted inventory differs")
    candidate=ranked[0];attempt=report["attempts"][0];accepted=audit["accepted"][0]
    if (candidate["id"]!=rid or candidate["amount"]!=spec["amount"] or candidate["modeled_net"]!=spec["net"]
            or attempt.get("status")!="INDEPENDENT_SIGNED_ROLLBACK_ACCEPTED"
            or any(attempt.get(k)!=v for k,v in candidate.items())
            or accepted.get("id")!=rid or accepted.get("amount")!=candidate["amount"]
            or attempt.get("receipt_sha256")!=digests[files[3].name]
            or accepted.get("receipt_sha256")!=attempt["receipt_sha256"]):
        raise ValueError("retained positive replay original acceptance differs")
    original=next(r for r in captured if r["id"]==rid)
    priced=next(r for r in report["pricing_rows"] if r["id"]==rid)
    if (any(priced.get(k)!=v for k,v in original.items())
            or original["source_slot"]!=spec["source_slot"] or original["hops"]!=4
            or original["fixture_sha256"]!=spec["fixture_sha256"]
            or original["manifest_sha256"]!=spec["manifest_sha256"]):
        raise ValueError("retained positive replay fixture identity differs")
    fixture=_fixture(source,original)
    clock=contextual_pricing_clock(fixture)
    amount=candidate["amount"]
    policy=candidate.get("campaign_native_pricing_policy")
    # The plan's selected sample is checked against the same native adapters,
    # including supplemental fee conversion and the source Clock.
    model=campaign_contextual_economic_model(fixture,amount_in=amount,native_pricing_policy=policy)
    if (model.get("status")!="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
            or model.get("pricing_clock")!=clock or clock is None
            or model.get("output_base_units")!=spec["output"]
            or model.get("gross_delta")!=spec["gross"] or model.get("estimated_net_delta")!=spec["net"]
            or model.get("estimated_message_fee_base_units")!=spec["fee"]
            or any(model.get(k) is not False for k in (*SAFE,"net_profit_verified"))):
        raise ValueError("retained positive replay source model differs")
    prior=verified_economic_packet_partition(report,audit)
    seen=set()
    core=audit_signed_core(receipt,fixture,original,amount)
    reserve_receipt_signatures(receipt,seen)
    if len(prior)!=2 or seen!=prior or core!=attempt.get("audit"):
        raise ValueError("retained positive replay original packet audit differs")
    verify_economic_clock_selection(fixture,attempt,receipt)
    reconciliation=reconcile_economic_signed_model(fixture,receipt,core,candidate,priced["size_plan"])
    options={"native_pricing_policy":policy} if policy is not None else {}
    costs=signed_net_economics(receipt,start_mint=original["start_mint"],
        source_slot=original["source_slot"],fixture=fixture,
        observed_unix=clock["clock"]["unix_timestamp"],**options)
    sensitivity=signed_priority_fee_sensitivity(fixture,receipt,core,**options)
    for key,value in (("source_signed_model_reconciliation",reconciliation),
                      ("economics",costs),("priority_fee_sensitivity",sensitivity)):
        if attempt.get(key)!=value or accepted.get(key)!=value:
            raise ValueError("retained positive replay original economic audit differs: "+key)
    if (reconciliation.get("source_execution_time_comparison",{}).get("all_execution_leg_outputs_match") is not True
            or reconciliation.get("terminal_delta")!=0 or costs.get("estimated_net_delta_start_mint_base_units")!=spec["net"]):
        raise ValueError("retained positive replay original native parity differs")
    selected={k:original[k] for k in ("id","hops","start_mint","source_slot","manifest_sha256","fixture_sha256")}
    selected.update(control="retained-"+rid,amount=amount,output=spec["output"],gross=spec["gross"],
        estimated_net=spec["net"],nonpositive=False,net_profit_verified=False,**SAFE)
    if policy is not None:selected["campaign_native_pricing_policy"]=policy
    return fixture,original,selected,model,prior,{"source_model":model,"original_core":core,
        "original_reconciliation":reconciliation,"original_economics":costs,
        "original_priority_sensitivity":sensitivity}


def run_retained_positive_replay(rpc,source,results,audit,output,*,baseline_run=DEC15_RUN):
    fixture,original,selected,model,prior,_=bind_accepted_positive(source,results,audit,baseline_run=baseline_run)
    return run_bound_native_control(rpc,fixture,original,selected,model,prior,output,
        control=selected["control"])


def audit_retained_positive_replay(source,results,audit,replay_directory,*,baseline_run=DEC15_RUN):
    """Audit original and replay independently; never count a replay as fresh."""
    fixture,original,selected,model,prior,baseline=bind_accepted_positive(source,results,audit,baseline_run=baseline_run)
    root=Path(replay_directory)
    recorded=json.loads((root/"control-result.json").read_bytes())
    if (recorded.get("control")!=selected["control"] or recorded.get("selected")!=selected
            or json.loads((root/"source-model.json").read_bytes())!=model
            or any(recorded.get(k) is not False for k in (*SAFE,"fresh_source_capture","net_profit_verified",
                    "independent_svm_replay"))
            or recorded.get("excluded_from_primary_inventory") is not True
            or recorded.get("excluded_from_positive_economic_inventory") is not True):
        raise ValueError("retained positive replay control identity differs")
    raw=(root/"signed-receipt.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=recorded.get("receipt_sha256"):
        raise ValueError("retained positive replay signed receipt digest differs")
    evidence=reconcile_archived_dlmm_receipt(fixture,original,selected,model,json.loads(raw),prior)
    if (any(recorded.get(k)!=v for k,v in evidence.items())
            or evidence.get("status")!="INDEPENDENT_SIGNED_ROLLBACK_ACCEPTED"
            or evidence.get("source_terminal_matches") is not True
            or evidence["comparison"].get("all_execution_leg_outputs_match") is not True
            or evidence["economics"].get("estimated_net_delta_start_mint_base_units")!=selected["estimated_net"]
            or len(evidence["new_packets"])!=2 or set(evidence["new_packets"])&prior):
        raise ValueError("retained positive replay independent signed parity differs")
    return {"status":"RETAINED_POSITIVE_REPLAY_INDEPENDENTLY_RECHECKED","baseline_run":baseline_run,
        "baseline_artifact_digests":retained_positive_baseline(baseline_run)["digests"],"selected":selected,**baseline,
        "replay_evidence":evidence,"replay_receipt_sha256":recorded["receipt_sha256"],
        "distinct_audited_packets":len(prior|set(evidence["new_packets"])),
        "packet_signatures":sorted(prior|set(evidence["new_packets"])),
        "fresh_source_capture":False,"new_economic_candidate":False,
        "excluded_from_primary_inventory":True,"excluded_from_positive_economic_inventory":True,
        "independent_svm_replay":False,"net_profit_verified":False,**SAFE}


def audit_retained_positive_observation(source,results,audit,replay_directory,*,baseline_run):
    """Independent original and new signed receipt audit plus measured fee transitions."""
    from arb.m5_signed_start_mint_economics import source_priority_transition_research
    accepted=audit_retained_positive_replay(source,results,audit,replay_directory,baseline_run=baseline_run)
    fixture,original,selected,model,prior,baseline=bind_accepted_positive(source,results,audit,baseline_run=baseline_run)
    boundary=source_priority_transition_research(fixture,baseline["original_priority_sensitivity"],
        native_pricing_policy=selected.get("campaign_native_pricing_policy"))
    return {"status":"RETAINED_POSITIVE_OBSERVATION_INDEPENDENTLY_RECHECKED",
        "baseline_run":baseline_run,"route_legs":original["legs"],"source_slot":selected["source_slot"],
        "priority_boundary":boundary,"replay_audit":accepted,"fresh_source_capture":False,
        "new_economic_candidate":False,"net_profit_verified":False,**SAFE}


def compare_retained_positive_observations(observations):
    """Compare two separate pinned source observations, not a time-series guarantee."""
    if not isinstance(observations,list) or len(observations)!=2:
        raise ValueError("two retained positive observations required")
    ordered=sorted(observations,key=lambda r:r["source_slot"])
    seen=set();rows=[];identity=None
    for expected,observation in zip((DEC15_RUN,DEC15_LATER_RUN),ordered):
        spec=retained_positive_baseline(expected)
        audit=observation["replay_audit"];selected=audit["selected"]
        proof=observation["priority_boundary"];core=audit["original_core"]
        model=audit["source_model"];replay=audit["replay_evidence"]
        if (observation.get("status")!="RETAINED_POSITIVE_OBSERVATION_INDEPENDENTLY_RECHECKED"
                or observation.get("baseline_run")!=expected or audit.get("baseline_run")!=expected
                or audit.get("status")!="RETAINED_POSITIVE_REPLAY_INDEPENDENTLY_RECHECKED"
                or audit.get("baseline_artifact_digests")!=spec["digests"]
                or selected.get("id")!=spec["id"]
                or any(selected.get(k)!=spec[v] for k,v in (
                    ("source_slot","source_slot"),("fixture_sha256","fixture_sha256"),
                    ("manifest_sha256","manifest_sha256"),("amount","amount"),
                    ("output","output"),("gross","gross"),("estimated_net","net")))
                or proof.get("source_slot")!=spec["source_slot"]
                or proof.get("manifest_sha256")!=spec["manifest_sha256"]
                or proof.get("start_mint")!=selected["start_mint"]
                or proof.get("signed_gross")!=spec["gross"]
                or proof.get("global_break_even_verified") is not False
                or proof.get("monotonicity_assumed") is not False
                or replay.get("status")!="INDEPENDENT_SIGNED_ROLLBACK_ACCEPTED"
                or replay.get("source_terminal_matches") is not True
                or replay["comparison"].get("all_execution_leg_outputs_match") is not True
                or any(any(r.get(k) is not False for k in (*SAFE,"net_profit_verified"))
                       for r in (observation,audit,selected,model,proof,replay))):
            raise ValueError("retained positive cross-slot observation identity differs")
        legs=observation["route_legs"]
        if (len(legs)!=4 or legs[0]["input"]!=selected["start_mint"]
                or legs[-1]["output"]!=selected["start_mint"]
                or any(a["output"]!=b["input"] for a,b in zip(legs,legs[1:]))
                or [(r["venue"],r["pool"]) for r in legs]!=
                   [(r["venue"],r["pool"]) for r in model["native_chain"]["quoted_legs"]]):
            raise ValueError("retained positive route topology differs")
        key=tuple((r["venue"],r["pool"],r["input"],r["output"]) for r in legs)
        if identity is not None and key!=identity:
            raise ValueError("retained positive observations describe different directed routes")
        identity=key
        signatures=set(audit["packet_signatures"])
        expected_signatures={core["positive_signature"],core["negative_signature"],*replay["new_packets"]}
        if len(signatures)!=4 or signatures!=expected_signatures or seen&signatures:
            raise ValueError("retained positive cross-slot packet reuse")
        seen.update(signatures)
        rows.append({"baseline_run":expected,"id":spec["id"],"source_slot":spec["source_slot"],
            "fixture_sha256":spec["fixture_sha256"],"manifest_sha256":spec["manifest_sha256"],
            "input":spec["amount"],"output":spec["output"],"gross":spec["gross"],
            "modeled_message_fee":spec["fee"],"modeled_net":spec["net"],
            "highest_measured_positive_priority_rate":proof["highest_measured_positive_rate"],
            "observed_sign_transitions":proof["observed_sign_transitions"],
            "unknown_conversion_count":proof["unknown_conversion_count"],
            "packet_signatures":sorted(signatures),"net_profit_verified":False,**SAFE})
    earlier,later=rows
    return {"status":"TWO_RETAINED_POSITIVE_SOURCE_OBSERVATIONS_INDEPENDENTLY_COMPARED",
        "route_legs":ordered[0]["route_legs"],"start_mint":ordered[0]["replay_audit"]["selected"]["start_mint"],
        "source_slot_distance":later["source_slot"]-earlier["source_slot"],
        "gross_delta_change":later["gross"]-earlier["gross"],
        "modeled_message_fee_change":later["modeled_message_fee"]-earlier["modeled_message_fee"],
        "modeled_net_change":later["modeled_net"]-earlier["modeled_net"],
        "observations":rows,"distinct_audited_packets":len(seen),
        "packet_signatures":sorted(seen),"fresh_source_capture":False,
        "continuous_profitability_verified":False,"global_break_even_verified":False,
        "new_economic_candidate":False,"net_profit_verified":False,**SAFE}
