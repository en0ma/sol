"""Read-only hydrated Surfpool state audit before offline signing.

Compare each captured non-program state account to the actual local fork bytes
after hydration. A fork slot is not the original source slot; byte equality
does not establish independently authenticated mainnet provenance.
"""
import base64,hashlib
from arb.source_snapshot_manifest import verify
from arb.rpc import call
from arb.pumpswap_local_simulation import local_rpc_only
SAFE={"actionable":False,"live_execution_approved":False,"broadcast":False}
def verify_hydrated_state(rpc,fixture,*,batch_size=64):
    local_rpc_only(rpc)
    verify(fixture)
    if type(batch_size)is not int or not 1<=batch_size<=100:
        raise ValueError("invalid bounded readback batch")
    selected=[]
    for address in fixture["state_account_addresses"]:
        src=fixture["accounts"][address]
        if src.get("executable") is False and src.get("owner")!="BPFLoaderUpgradeab1e11111111111111111111111":
            selected.append(address)
    if not selected:
        raise ValueError("no captured nonprogram accounts for readback")
    slots=[]
    for start in range(0,len(selected),batch_size):
        names=selected[start:start+batch_size]
        result=call(rpc,"getMultipleAccounts",[names,{"encoding":"base64","commitment":"confirmed"}])
        slot=result.get("context",{}).get("slot") if isinstance(result,dict) else None
        actual=result.get("value") if isinstance(result,dict) else None
        if type(slot)is not int or not isinstance(actual,list) or len(actual)!=len(names):
            raise ValueError("fork account readback missing contextual slot")
        slots.append(slot)
        for address,observed in zip(names,actual):
            source=fixture["accounts"][address]
            if not isinstance(observed,dict):
                raise ValueError("hydrated account absent")
            for field in ("owner","executable","lamports"):
                if observed.get(field)!=source.get(field):
                    raise ValueError("hydrated account metadata differs: "+address)
            a=observed.get("data");b=source.get("data")
            if (not isinstance(a,list) or len(a)!=2 or a[1]!="base64"
                or not isinstance(b,list) or len(b)!=2 or b[1]!="base64"
                or base64.b64decode(a[0],validate=True)!=base64.b64decode(b[0],validate=True)):
                raise ValueError("hydrated account bytes differ: "+address)
    if len(set(slots))!=1:
        raise ValueError("fork readback spans different slots")
    return {"status":"HYDRATED_FORK_ACCOUNT_BYTES_MATCH",
            "accounts_checked":len(selected),"fork_readback_slot":slots[0],
            "captured_source_slot":fixture["state_accounts_observed_slot"],
            "source_mainnet_slot_independently_attested":False,
            "signed_quote_accuracy_verified":False,**SAFE}


PERSISTENCE_POLICY="POST_SIMULATION_SOURCE_ACCOUNT_BYTES_V2"
LEGACY_PERSISTENCE_POLICY="POST_SIMULATION_SOURCE_ACCOUNT_BYTES_V1"


def persistent_source_addresses(fixture):
    """Only retained nonprogram account state, never ephemeral user accounts."""
    verify(fixture)
    if any(fixture.get(k) is not False for k in SAFE):
        raise ValueError("unsafe persistent source readback fixture")
    selected=[address for address in fixture["state_account_addresses"]
              if fixture["accounts"][address].get("executable") is False
              and fixture["accounts"][address].get("owner")!="BPFLoaderUpgradeab1e11111111111111111111111"]
    if not 1<=len(selected)<=100 or len(set(selected))!=len(selected):
        raise ValueError("persistent source readback exceeds contextual account budget")
    from arb.fixture_pool_fundamentals import VAULTS
    from arb.fixture_quote_execution_pipeline import extract_pool_states
    required=set()
    for row in extract_pool_states(fixture):
        required.add(row["address"])
        required.update(row["decoded_pool_state"][key] for key in VAULTS[row["venue"]])
    if not required<=set(selected):
        raise ValueError("persistent source readback omits authenticated pool or vault")
    return selected


def capture_post_simulation_source_state(rpc,fixture,receipt):
    """Retain actual contextual account records after both signed simulations."""
    local_rpc_only(rpc)
    import os
    if os.environ.get("SURFPOOL_EXPLICITLY_OFFLINE")!="1" or os.environ.get("SURFPOOL_DATASOURCE_RPC_URL"):
        raise ValueError("persistent state verification requires explicitly offline fork")
    if (receipt.get("signed_atomic_simulation_verified") is not True
            or receipt.get("rollback_failure_case_verified") is not True
            or any(receipt.get(k) is not False for k in SAFE)):
        raise ValueError("persistent state readback requires accepted signed pair")
    selected=persistent_source_addresses(fixture)
    from arb.next_ten_fork_pool_probe import source_clock
    before_clock=source_clock(rpc)
    response=call(rpc,"getMultipleAccounts",[selected,{"encoding":"base64","commitment":"confirmed"}])
    after_clock=source_clock(rpc)
    slot=response.get("context",{}).get("slot") if isinstance(response,dict) else None
    values=response.get("value") if isinstance(response,dict) else None
    if type(slot) is not int or slot<0 or not isinstance(values,list) or len(values)!=len(selected):
        raise ValueError("post-simulation persistent readback lacks contextual inventory")
    records=[]
    for address,account in zip(selected,values):
        if not isinstance(account,dict):
            raise ValueError("post-simulation persistent source account absent")
        records.append({"address":address,"owner":account.get("owner"),
            "executable":account.get("executable"),"lamports":account.get("lamports"),
            "data":account.get("data")})
    return {"policy":PERSISTENCE_POLICY,"status":"POST_SIMULATION_SOURCE_STATE_RECORDED",
            "source_slot":fixture["state_accounts_observed_slot"],
            "manifest_sha256":fixture["state_account_manifest_sha256"],
            "fork_readback_slot":slot,"rpc_context_slot_domain":"LOCAL_RPC_BANK_CONTEXT",
            "clock_sysvar_before_readback":before_clock,"clock_sysvar_after_readback":after_clock,
            "positive_signature":receipt["signed_transaction_signature"],
            "negative_signature":receipt["negative_signed_transaction_signature"],
            "accounts":records,"rpc_response_cryptographically_attested":False,**SAFE}


def audit_post_simulation_source_state(fixture,receipt):
    """Independently recompare recorded source bytes, metadata and packet IDs.

    This does not assert that the retained RPC response is cryptographically
    attested, that the source bank was replayed, or that the local SVM has
    been independently rerun. Positive simulation and negative simulation
    are nonpersistent operations; both must leave these accounts unchanged.
    """
    claim=receipt.get("post_simulation_source_state")
    if (not isinstance(claim,dict) or claim.get("policy") not in (PERSISTENCE_POLICY,LEGACY_PERSISTENCE_POLICY)
            or claim.get("status")!="POST_SIMULATION_SOURCE_STATE_RECORDED"
            or claim.get("source_slot")!=fixture["state_accounts_observed_slot"]
            or claim.get("manifest_sha256")!=fixture["state_account_manifest_sha256"]
            or claim.get("positive_signature")!=receipt.get("signed_transaction_signature")
            or claim.get("negative_signature")!=receipt.get("negative_signed_transaction_signature")
            or claim.get("rpc_response_cryptographically_attested") is not False
            or any(claim.get(k) is not False for k in SAFE)
            or type(claim.get("fork_readback_slot")) is not int or claim["fork_readback_slot"]<0):
        raise ValueError("post-simulation source state identity differs")
    selected=persistent_source_addresses(fixture)
    records=claim.get("accounts")
    if not isinstance(records,list) or len(records)!=len(selected):
        raise ValueError("post-simulation source state account coverage differs")
    entries=[]
    for address,record in zip(selected,records):
        src=fixture["accounts"][address]
        if (not isinstance(record,dict) or set(record)!={"address","owner","executable","lamports","data"}
                or record["address"]!=address or record["owner"]!=src["owner"]
                or record["executable"] is not False or type(record["lamports"]) is not int
                or record["lamports"]!=src["lamports"]):
            raise ValueError("post-simulation persistent account metadata changed: "+address)
        encoded=record["data"];expected=src["data"]
        if (not isinstance(encoded,list) or len(encoded)!=2 or encoded[1]!="base64"
                or not isinstance(expected,list) or len(expected)!=2 or expected[1]!="base64"):
            raise ValueError("post-simulation persistent account encoding differs")
        raw=base64.b64decode(encoded[0],validate=True)
        if raw!=base64.b64decode(expected[0],validate=True):
            raise ValueError("post-simulation persistent account bytes changed: "+address)
        entries.append({"address":address,"owner":record["owner"],"lamports":record["lamports"],
                        "data_sha256":hashlib.sha256(raw).hexdigest()})
    import json
    checksum=hashlib.sha256(json.dumps(entries,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    evidence=receipt.get("recorded_n_leg_audit_evidence",{})
    before=evidence.get("positive_execution_clock_before")
    after=evidence.get("positive_execution_clock_after")
    # Surfpool time travel updates the Clock sysvar independently of the
    # getMultipleAccounts RPC context. Compare only like slot domains.
    hydration=receipt.get("hydrated_fork_state_readback")
    if (not isinstance(hydration,dict)
            or hydration.get("status")!="HYDRATED_FORK_ACCOUNT_BYTES_MATCH"
            or hydration.get("captured_source_slot")!=claim["source_slot"]
            or hydration.get("accounts_checked")!=len(selected)
            or type(hydration.get("fork_readback_slot")) is not int
            or not 0<=hydration["fork_readback_slot"]<=claim["fork_readback_slot"]):
        raise ValueError("post-simulation readback precedes hydrated local RPC context or lacks binding")
    new_policy=claim["policy"]==PERSISTENCE_POLICY
    post_clock=None
    if new_policy:
        if claim.get("rpc_context_slot_domain")!="LOCAL_RPC_BANK_CONTEXT":
            raise ValueError("post-simulation RPC context domain missing")
        clocks=(before,after,claim.get("clock_sysvar_before_readback"),claim.get("clock_sysvar_after_readback"))
        if any(not isinstance(c,dict) or type(c.get("slot")) is not int or not 0<=c["slot"]<2**64
               or type(c.get("unix_timestamp")) is not int or c["unix_timestamp"]<0 for c in clocks):
            raise ValueError("post-simulation Clock sysvar observations invalid")
        if any(b["slot"]<a["slot"] for a,b in zip(clocks,clocks[1:])):
            raise ValueError("post-simulation Clock sysvar precedes signed execution Clock")
        if "contextual_clock_replay" in receipt and any(c!=clocks[0] for c in clocks):
            raise ValueError("post-simulation contextual Clock not stable through readback")
        post_clock=clocks[-1]
    else:
        if any(k in claim for k in ("rpc_context_slot_domain","clock_sysvar_before_readback","clock_sysvar_after_readback")):
            raise ValueError("legacy persistence evidence contains unversioned Clock observations")
    return {"status":"POST_SIMULATION_PERSISTENT_SOURCE_STATE_RECHECKED",
            "policy":claim["policy"],"source_slot":claim["source_slot"],
            "manifest_sha256":claim["manifest_sha256"],"fork_readback_slot":claim["fork_readback_slot"],
            "accounts_checked":len(entries),"account_state_digest_sha256":checksum,
            "hydrated_rpc_context_slot":hydration["fork_readback_slot"],
            "rpc_context_and_clock_domains_separate":True,
            "post_readback_clock_sysvar":post_clock,"post_readback_clock_observed":new_policy,
            "positive_signature":claim["positive_signature"],"negative_signature":claim["negative_signature"],
            "persistent_pool_and_vault_state_unchanged":True,
            "rpc_response_cryptographically_attested":False,"independent_svm_replay":False,**SAFE}
