"""Independent verification of rejected signed prefix packets.

A prefix is deliberately shorter than the original cycle. The retained
simulation response is not cryptographically attested; only the message
and signer are. Never promote prefix rejection to atomic rollback proof.
"""
import base64
import hashlib
import json
from pathlib import Path

SAFE={"actionable":False,"broadcast":False,"live_execution_approved":False}


def audit_prefix_failure(packet,fixture,amount):
    from arb.source_snapshot_manifest import verify
    from arb.blockzilla_multihop import decode_packet
    from arb.next_ten_fork_pool_probe import PROGRAMS
    from arb.next_ten_signed_atomic_offline import top_level_events
    from arb.fixture_quote_execution_pipeline import extract_pool_states
    from arb.venue_swap_adapter import audit_exact_input_payload
    verify(fixture)
    venues=fixture["route_venues"];pools=fixture["route_pool_addresses"];mints=fixture["route_mints"]
    n=len(venues)
    length=packet.get("prefix_length")
    inputs=packet.get("planned_inputs")
    accounts=packet.get("ephemeral_token_accounts")
    owner=packet.get("ephemeral_authority")
    if (packet.get("status")!="SIGNED_PREFIX_REJECTED_NOT_ATOMIC_ACCEPTANCE"
            or packet.get("execution_environment")!="ISOLATED_SURFPOOL_OFFLINE"
            or any(packet.get(k) is not False for k in (*SAFE,"signed_atomic_simulation_verified","rollback_failure_case_verified"))
            or any(fixture.get(k) is not False for k in SAFE)
            or packet.get("route_venues")!=venues or packet.get("route_pool_addresses")!=pools
            or packet.get("route_mints")!=mints
            or packet.get("state_accounts_observed_slot")!=fixture["state_accounts_observed_slot"]
            or packet.get("state_account_manifest_sha256")!=fixture["state_account_manifest_sha256"]
            or type(length) is not int or not 1<=length<n
            or type(amount) is not int or not 0<amount<2**64
            or not isinstance(inputs,list) or len(inputs)!=length or inputs[0]!=amount
            or any(type(a) is not int or not 0<a<2**64 for a in inputs)
            or not isinstance(accounts,list) or len(accounts)!=n+1 or len(set(accounts))!=n+1
            or packet.get("persistent_before")!=[amount]+[0]*n
            or packet.get("persistent_after_rejected")!=packet["persistent_before"]):
        raise ValueError("rejected prefix source or amount identity differs")
    response=packet["response"]
    error=response.get("err")
    if error is None:
        raise ValueError("recorded prefix rejection lacks error")
    raw=base64.b64decode(packet["signed_transaction_wire_base64"],validate=True)
    if type(packet.get("signed_packet_bytes")) is not int or packet["signed_packet_bytes"]!=len(raw):
        raise ValueError("rejected prefix packet size differs")
    tx,_,keys=decode_packet(packet["signed_transaction_wire_base64"],packet["signed_transaction_sha256"],
        packet["signed_transaction_signature"],packet["isolated_lookup_account"])
    if len(tx.message.instructions)!=length or len(keys)!=len(set(keys)) or str(keys[0])!=owner:
        raise ValueError("rejected prefix compiled account identity differs")
    rows=extract_pool_states(fixture)
    for i,ix in enumerate(tx.message.instructions):
        metas=[str(keys[k]) for k in ix.accounts]
        row=rows[i]
        if (row["venue"]!=venues[i] or row["address"]!=pools[i]
                or str(keys[ix.program_id_index])!=PROGRAMS[venues[i]]
                or pools[i] not in metas or not set(accounts[i:i+2])<=set(metas)):
            raise ValueError("rejected prefix route account binding differs")
        payload=bytes(ix.data)
        audit_exact_input_payload(venues[i],row["decoded_pool_state"],mints[i],mints[i+1],
            payload,payload,inputs[i],final_leg=False)
        aux=fixture["leg_evidence_by_index"][i]["auxiliary"]
        if venues[i]=="orca" and aux.get("orca_tick_array_policy") is not None:
            from arb.whirlpool_ticks import audit_canonical_whirlpool_instruction
            audit_canonical_whirlpool_instruction(fixture,i,metas,
                authority=owner,user_input=accounts[i],user_output=accounts[i+1])
        if venues[i]=="meteora_dlmm":
            from arb.meteora_dlmm_bin_preflight import BITMAP_PATH_MODE,audit_initialized_bitmap_instruction
            directional=aux.get("directional_bin_source")
            if isinstance(directional,dict) and directional.get("mode")==BITMAP_PATH_MODE:
                audit_initialized_bitmap_instruction(fixture,leg_index=i,ordered_metas=metas,
                    authority=owner,user_input=accounts[i],user_output=accounts[i+1])
        if venues[i]=="raydium_clmm":
            from arb.raydium_clmm_ticks import verify_captured_direction
            extension,directional=verify_captured_direction(pools[i],mints[i],aux,fixture)
            if extension is not None and not {extension,*aux["extended_tick_source"]["ordered_arrays"]}<=set(metas):
                raise ValueError("rejected prefix CLMM extension differs")
            if directional is not None and [k for k in metas if k in set(directional)]!=directional:
                raise ValueError("rejected prefix CLMM direction differs")
    index=None;code=None
    details=error.get("InstructionError") if isinstance(error,dict) else None
    if isinstance(details,list) and len(details)==2 and type(details[0]) is int:
        index=details[0]
        if not 0<=index<length:
            raise ValueError("rejected prefix failure index differs")
        if isinstance(details[1],dict) and type(details[1].get("Custom")) is int:
            code=details[1]["Custom"]
            programs=[PROGRAMS[v] for v in venues[:length]]
            expected=[e for p in programs[:index] for e in ([p,"invoke"],[p,"success"])]
            expected.extend(([programs[index],"invoke"],[programs[index],"failed"]))
            if top_level_events(response.get("logs") or [],set(programs))!=expected:
                raise ValueError("rejected prefix custom failure trace differs")
    tail=[str(line)[:180] for line in (response.get("logs") or [])[-6:]]
    diagnostic="signed prefix simulation failed: "+str(error)[:160]+(
        "; program_log_tail="+repr(tail)[:600] if tail else "")
    if packet.get("diagnostic")!=diagnostic:
        raise ValueError("rejected prefix recorded diagnostic differs")
    return {"status":"SIGNED_REJECTED_PREFIX_PACKET_INDEPENDENTLY_RECHECKED",
        "source_slot":fixture["state_accounts_observed_slot"],"amount":amount,
        "signature":packet["signed_transaction_signature"],"prefix_length":length,
        "failed_instruction_index":index,"program_error_code":code,
        "persistent_user_balances_unchanged":True,"rpc_response_cryptographically_attested":False,
        "signed_atomic_simulation_verified":False,"rollback_failure_case_verified":False,**SAFE}


def retain_prefix_failure(root,row,attempt,index,packet,fixture):
    audit_prefix_failure(packet,fixture,attempt["amount_base_units"])
    name="rejected-prefix-%s-%02d.json"%(row["id"],index+1)
    raw=(json.dumps(packet,indent=2)+"\n").encode()
    (Path(root)/name).write_bytes(raw)
    attempt["rejected_prefix_receipt"]=name
    attempt["rejected_prefix_receipt_sha256"]=hashlib.sha256(raw).hexdigest()


def audit_prefix_failures(root,report):
    from arb.m5_primary_source_identity import source_identity
    root=Path(root);seen=set();results=[];names=set()
    for row in report["routes"]:
        rid,name=source_identity(row)
        for i,attempt in enumerate(row.get("signed_exact_input_attempts",[])):
            if "rejected_prefix_receipt" not in attempt:
                if "rejected_prefix_receipt_sha256" in attempt:
                    raise ValueError("orphaned rejected prefix digest")
                continue
            expected="rejected-prefix-%s-%02d.json"%(rid,i+1)
            raw=(root/expected).read_bytes()
            source=(root/name).read_bytes()
            if (attempt.get("status")!="PREFIX_OR_PREPARATION_REJECTED"
                    or attempt["rejected_prefix_receipt"]!=expected
                    or hashlib.sha256(raw).hexdigest()!=attempt.get("rejected_prefix_receipt_sha256")
                    or hashlib.sha256(source).hexdigest()!=row["source_fixture_sha256"]):
                raise ValueError("rejected prefix artifact identity differs")
            packet=json.loads(raw);fixture=json.loads(source)
            if (fixture["route_mints"]!=row["mints"] or fixture["route_venues"]!=row["venues"]
                    or fixture["route_pool_addresses"]!=row["pools"]
                    or packet["diagnostic"][:450]!=attempt.get("diagnostic")):
                raise ValueError("rejected prefix attempt binding differs")
            audit=audit_prefix_failure(packet,fixture,attempt["amount_base_units"])
            if audit["signature"] in seen:
                raise ValueError("duplicate rejected prefix signature")
            seen.add(audit["signature"]);names.add(expected)
            results.append({"id":rid,"attempt_index":i,"fixture_sha256":row["source_fixture_sha256"],
                "receipt_sha256":attempt["rejected_prefix_receipt_sha256"],**audit})
    if names!={p.name for p in root.glob("rejected-prefix-*.json")}:
        raise ValueError("orphaned rejected prefix artifact")
    return results
