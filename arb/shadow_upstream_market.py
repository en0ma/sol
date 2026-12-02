"""Read-only upstream market evidence for a retained shadow source fixture.

Only the explicitly configured source provider is used, with a three-method
read allowlist. No signing, account writes, funding, or transaction submission.
An RPC observation is not a proof of consensus, bank identity or fee payment.
"""
import base64
import hashlib
import json
import os
import time
from urllib.parse import urlparse

SAFE={"actionable":False,"broadcast":False,"live_execution_approved":False}
POLICY="SOURCE_PROVIDER_STATE_RECHECK_AND_RECENT_WRITABLE_FEE_SAMPLES_V1"
FEE_WINDOW_SLOTS=32
MINIMUM_FEE_SAMPLES=8
U64=2**64
READ_METHODS=frozenset(("getMultipleAccounts","getRecentPrioritizationFees","getSlot"))


def _u64(value):
    return type(value) is int and 0<=value<U64


def _digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":"),
        ensure_ascii=True).encode()).hexdigest()


def source_provider_endpoint():
    """Read the existing source credential without ever serializing it."""
    value=os.environ.get("SURFPOOL_DATASOURCE_RPC_URL","")
    if os.environ.get("SURFPOOL_EXPLICITLY_OFFLINE")=="1":
        raise ValueError("upstream market observations prohibited in offline simulation")
    try:
        parsed=urlparse(value)
        if (parsed.scheme!="https" or not parsed.hostname or parsed.username or parsed.password
                or parsed.fragment or parsed.hostname in ("localhost","127.0.0.1","::1")):
            raise ValueError("not a remote HTTPS provider")
        _=parsed.port
    except (ValueError,TypeError) as exc:
        raise ValueError("explicit HTTPS source provider required") from None
    return value


def upstream_read(method,params):
    """Read-only method allowlist and credential-redacted errors.

    Use the existing shared request pacing and retry logic. The endpoint and
    arbitrary RPC error messages are never retained in the research artifact.
    """
    from arb.rpc import call
    if method not in READ_METHODS:
        raise ValueError("method not allowed for read-only market observation")
    endpoint=source_provider_endpoint()
    try:
        value=call(endpoint,method,params)
        if method=="getMultipleAccounts":
            if (not isinstance(value,dict) or not isinstance(value.get("context"),dict)
                    or not _u64(value["context"].get("slot")) or not isinstance(value.get("value"),list)
                    or len(value["value"])!=len(params[0])):
                raise ValueError("malformed upstream state response")
            accounts=[]
            for account in value["value"]:
                account_fingerprint(account)
                accounts.append(None if account is None else {k:account[k] for k in
                    ("owner","executable","lamports","data")})
            value={"context":{"slot":value["context"]["slot"]},"value":accounts}
        elif method=="getRecentPrioritizationFees":
            if (not isinstance(value,list) or len(value)>150 or any(
                    not isinstance(row,dict) or not _u64(row.get("slot"))
                    or not _u64(row.get("prioritizationFee")) for row in value)):
                raise ValueError("malformed upstream fee samples")
            value=[{"slot":row["slot"],"prioritizationFee":row["prioritizationFee"]} for row in value]
        elif not _u64(value):
            raise ValueError("malformed upstream head slot")
        return {"status":"RPC_READ_OK","value":value}
    except (ValueError,RuntimeError,TypeError,OSError,KeyError) as exc:
        return {"status":"RPC_READ_UNAVAILABLE","error_class":type(exc).__name__}


def account_fingerprint(account):
    """Compare real account owner, executable flag, lamports and data bytes.

    RPC decoration such as space/rentEpoch is not part of this comparison.
    Null is genuine absence, not an empty initialized account.
    """
    if account is None:
        return None
    if (not isinstance(account,dict) or not isinstance(account.get("owner"),str)
            or not account["owner"] or type(account.get("executable")) is not bool
            or not _u64(account.get("lamports"))):
        raise ValueError("invalid upstream account identity")
    from solders.pubkey import Pubkey
    if str(Pubkey.from_string(account["owner"]))!=account["owner"]:
        raise ValueError("noncanonical upstream account owner")
    data=account.get("data")
    if not isinstance(data,list) or len(data)!=2 or data[1]!="base64" or not isinstance(data[0],str):
        raise ValueError("invalid upstream account data encoding")
    raw=base64.b64decode(data[0],validate=True)
    return {"owner":account["owner"],"executable":account["executable"],
        "lamports":account["lamports"],"data_sha256":hashlib.sha256(raw).hexdigest(),
        "data_length":len(raw)}


def source_recheck_inventory(fixture):
    """Include every retained pricing account and proven absent optional PDA.

    A fee-only partition, when present, is part of the same contextual read.
    Do not add program binaries read separately to the single-context claim.
    """
    from arb.source_snapshot_manifest import verify
    from arb.whirlpool_ticks import verify_sparse_tick_fixture
    from arb.meteora_dlmm_bin_preflight import verified_bitmap_extension_address
    from arb.next_ten_fork_pool_probe import CLOCK_SYSVAR,contextual_pricing_clock
    from arb.m5_fee_conversion_source import verify_fee_capture
    verify(fixture)
    if (fixture.get("source")!="READ_ONLY_MAINNET_BACKED_SURFPOOL"
            or any(fixture.get(k) is not False for k in SAFE)):
        raise ValueError("upstream recheck requires safe source fixture")
    partitions=[fixture]
    envelope=fixture.get("fee_conversion_source") or {}
    if envelope.get("status")=="FEE_ONLY_CONTEXTUAL_SOURCE_CAPTURED":
        partitions.append(verify_fee_capture(fixture,envelope))
    expected={}
    absent=set()
    for part in partitions:
        for address in part["state_account_addresses"]:
            value=account_fingerprint(part["accounts"][address])
            if value is None or (address in expected and expected[address]!=value):
                raise ValueError("source recheck partition account differs")
            expected[address]=value
        absent.update(verify_sparse_tick_fixture(part))
        for proof in part["leg_evidence_by_index"]:
            if proof["venue"]!="meteora_dlmm":
                continue
            aux=proof["auxiliary"]
            extension=aux.get("bitmap_extension_source")
            if extension is None:
                raise ValueError("source recheck requires contextual DLMM bitmap proof")
            address=verified_bitmap_extension_address(proof["pool"],aux,part)
            if address is None:
                absent.add(extension["address"])
    if absent&set(expected) or CLOCK_SYSVAR in set(expected)|absent:
        raise ValueError("source recheck presence partition differs")
    expected.update({address:None for address in absent})
    # Clock is observed rather than assumed to match. Retain its raw response.
    addresses=sorted(expected)
    if len(addresses)<100:
        addresses.append(CLOCK_SYSVAR)
    if not 1<=len(addresses)<=100:
        raise ValueError("upstream recheck exceeds single-context read budget")
    if len(partitions)==2 and set(addresses)!=set(envelope["combined_requested_addresses"]):
        raise ValueError("upstream recheck combined source inventory differs")
    return {"addresses":addresses,"expected_fingerprints":expected,
        "clock_requested":CLOCK_SYSVAR in addresses,
        "source_pricing_clock":contextual_pricing_clock(fixture),
        "source_slot":fixture["state_accounts_observed_slot"],
        "manifest_sha256":fixture["state_account_manifest_sha256"],
        "fee_only_partition_included":len(partitions)==2,**SAFE}


def market_lock_scope(fixture):
    from arb.blockzilla_source_footprint import source_footprint
    try:
        proof=source_footprint(fixture,contextual_v2=True,include_market_locks=True)
    except (ValueError,RuntimeError,KeyError,TypeError,ArithmeticError,OSError) as exc:
        return {"status":"MARKET_LOCK_SCOPE_UNAVAILABLE","error_class":type(exc).__name__,**SAFE}
    addresses=proof.get("source_writable_accounts")
    if proof["status"]!="SOURCE_UNSIGNED_INSTRUCTION_KEY_UNION" or not addresses:
        return {"status":"MARKET_LOCK_SCOPE_UNAVAILABLE","unsigned_source_footprint":proof,**SAFE}
    if (not isinstance(addresses,list) or addresses!=sorted(set(addresses))
            or len(addresses)>128 or proof.get("full_transaction_lock_set_verified") is not False):
        raise ValueError("invalid source writable fee scope")
    return {"status":"PUBLIC_WRITABLE_LOCK_SUBSET_DERIVED",
        "addresses":addresses,"unsigned_source_footprint":proof,**SAFE}


def _rpc_value(record):
    if not isinstance(record,dict):
        raise ValueError("invalid recorded upstream read")
    if record.get("status")=="RPC_READ_OK" and set(record)=={"status","value"}:
        return True,record["value"]
    if (record.get("status")=="RPC_READ_UNAVAILABLE"
            and set(record)=={"status","error_class"} and isinstance(record["error_class"],str)
            and record["error_class"] and len(record["error_class"])<=80):
        return False,None
    raise ValueError("invalid recorded upstream result envelope")


def account_recheck(inventory,record,head_slot,max_slot_lag):
    from arb.next_ten_fork_pool_probe import CLOCK_SYSVAR,decode_source_clock_account
    if (type(max_slot_lag) is not int or not 0<=max_slot_lag<=10000
            or (head_slot is not None and not _u64(head_slot))):
        raise ValueError("invalid upstream slot budget")
    base={"source_slot":inventory["source_slot"],"manifest_sha256":inventory["manifest_sha256"],
        "requested_accounts":len(inventory["addresses"]),"expected_state_accounts":len(inventory["expected_fingerprints"]),
        "observed_context_slot":None,"observed_clock":None,"observed_head_slot":head_slot,
        "source_to_head_slot_lag":None,"recheck_to_head_slot_lag":None,
        "maximum_slot_lag":max_slot_lag,"source_account_bytes_match":False,
        "source_pricing_clock_matches":False,"upstream_clock_context_matches":False,
        "source_within_upstream_slot_budget":False,
        "source_context_still_matches":False,"same_bank_attested":False,**SAFE}
    ok,value=_rpc_value(record)
    if not ok:
        return {**base,"status":"UPSTREAM_STATE_READ_UNAVAILABLE"}
    if (not isinstance(value,dict) or not isinstance(value.get("context"),dict)
            or not _u64(value["context"].get("slot")) or not isinstance(value.get("value"),list)
            or len(value["value"])!=len(inventory["addresses"])):
        raise ValueError("malformed upstream contextual response")
    slot=value["context"]["slot"]
    accounts=dict(zip(inventory["addresses"],value["value"]))
    clock_account=accounts.pop(CLOCK_SYSVAR,None)
    clock=decode_source_clock_account(clock_account) if clock_account is not None else None
    expected=inventory["expected_fingerprints"]
    if set(accounts)!=set(expected):
        raise ValueError("upstream recheck account response inventory differs")
    actual={k:account_fingerprint(v) for k,v in accounts.items()}
    changed=sorted(k for k in actual if actual[k]!=expected[k])
    appeared=sorted(k for k in changed if expected[k] is None)
    missing=sorted(k for k in changed if actual[k] is None)
    original_clock=(inventory["source_pricing_clock"] or {}).get("clock")
    clock_matches=original_clock is not None and original_clock==clock
    clock_context_matches=clock is not None and clock["slot"]==slot
    source_lag=head_slot-inventory["source_slot"] if head_slot is not None else None
    read_lag=head_slot-slot if head_slot is not None else None
    ordered=(head_slot is not None and inventory["source_slot"]<=slot<=head_slot)
    fresh=ordered and 0<=source_lag<=max_slot_lag and 0<=read_lag<=max_slot_lag
    state_matches=not changed
    return {**base,"status":"UPSTREAM_STATE_RECHECKED","observed_context_slot":slot,"observed_clock":clock,
        "source_to_head_slot_lag":source_lag,"recheck_to_head_slot_lag":read_lag,
        "source_account_bytes_match":state_matches,"source_pricing_clock_matches":clock_matches,
        "upstream_clock_context_matches":clock_context_matches,
        "source_within_upstream_slot_budget":fresh,
        "source_context_still_matches":fresh and state_matches and clock_matches and clock_context_matches,
        "changed_addresses":changed,"appeared_addresses":appeared,"missing_addresses":missing,
        "observed_state_fingerprints_sha256":_digest(actual),"matching_state_accounts":len(actual)-len(changed)}


def recent_fee_window(record,head_slot):
    """Use a recent slot window, not an assumed live price or landing guarantee."""
    base={"head_slot":head_slot,"window_slots":FEE_WINDOW_SLOTS,"minimum_samples":MINIMUM_FEE_SAMPLES,
        "sample_count":0,"p50_micro_lamports_per_cu":None,"p90_micro_lamports_per_cu":None,
        "fee_paid_verified":False,"landing_probability_verified":False,**SAFE}
    ok,value=_rpc_value(record)
    if not ok or head_slot is None:
        return {**base,"status":"UPSTREAM_FEE_WINDOW_UNAVAILABLE"}
    if not _u64(head_slot) or not isinstance(value,list) or len(value)>150:
        raise ValueError("invalid upstream fee sample response")
    by_slot={}
    for row in value:
        if (not isinstance(row,dict) or not _u64(row.get("slot"))
                or not _u64(row.get("prioritizationFee")) or row["slot"] in by_slot):
            raise ValueError("invalid or duplicate upstream fee sample")
        by_slot[row["slot"]]=row["prioritizationFee"]
    if any(slot>head_slot for slot in by_slot):
        return {**base,"status":"UPSTREAM_FEE_WINDOW_AHEAD_OF_HEAD"}
    window={slot:fee for slot,fee in by_slot.items() if head_slot-slot<FEE_WINDOW_SLOTS}
    result={**base,"sample_count":len(window),"observed_sample_count":len(by_slot),
        "first_window_slot":min(window) if window else None,"last_window_slot":max(window) if window else None,
        "zero_fee_sample_count":sum(fee==0 for fee in window.values())}
    if len(window)<MINIMUM_FEE_SAMPLES:
        return {**result,"status":"UPSTREAM_FEE_WINDOW_INSUFFICIENT"}
    fees=sorted(window.values())
    def percentile(p):
        return fees[(len(fees)*p+99)//100-1]
    return {**result,"status":"UPSTREAM_RECENT_FEE_SAMPLES_RESEARCH_ONLY",
        "p50_micro_lamports_per_cu":percentile(50),"p90_micro_lamports_per_cu":percentile(90)}


def market_summary(fixture,priced,raw,max_slot_lag):
    """Independently reconstruct state and cost observations from recorded bytes."""
    from arb.m5_economic_campaign import rank_positive
    from arb.m5_signed_start_mint_economics import modeled_priority_fee_sensitivity
    inventory=source_recheck_inventory(fixture)
    locks=market_lock_scope(fixture)
    if (raw.get("policy")!=POLICY or any(raw.get(k) is not False for k in SAFE)
            or raw.get("inventory")!=inventory or raw.get("market_lock_scope")!=locks
            or raw.get("fixture_sha256")!=priced["fixture_sha256"]
            or raw.get("id")!=priced["id"]):
        raise ValueError("upstream market source binding differs")
    head_ok,head=_rpc_value(raw["head_read"])
    if not head_ok:
        head=None
    elif not _u64(head):
        raise ValueError("invalid observed upstream head slot")
    state=account_recheck(inventory,raw["state_read"],head,max_slot_lag)
    if locks["status"]=="PUBLIC_WRITABLE_LOCK_SUBSET_DERIVED":
        fee=recent_fee_window(raw["fee_read"],head)
    else:
        if raw["fee_read"] is not None:
            raise ValueError("market fee read without authenticated lock scope")
        fee={"status":"UPSTREAM_FEE_LOCK_SCOPE_UNAVAILABLE",**SAFE}
    sensitivity=None
    ranked=rank_positive([priced])
    if ranked and fee["status"]=="UPSTREAM_RECENT_FEE_SAMPLES_RESEARCH_ONLY":
        best=ranked[0];plan=priced["size_plan"]
        sample=next(s for s in plan["samples"] if s["amount"]==best["amount"])
        rates=sorted({0,fee["p50_micro_lamports_per_cu"],fee["p90_micro_lamports_per_cu"]})
        sensitivity=modeled_priority_fee_sensitivity(fixture,sample=sample,
            pricing_clock=plan["pricing_clock"],rates=rates)
    return {"status":"UPSTREAM_MARKET_OBSERVATION_RESEARCH_ONLY","policy":POLICY,
        "id":priced["id"],"source_state":state,"recent_priority_fee_window":fee,
        "public_writable_lock_count":len(locks.get("addresses",[])),
        "source_fee_rate_sensitivity":sensitivity,"same_bank_attested":False,
        "live_fee_quote_verified":False,"net_profit_verified":False,**SAFE}


def observe_upstream_market(fixture,priced,*,max_slot_lag):
    """Three bounded read-only requests, separate from local quote timing."""
    source_provider_endpoint()
    inventory=source_recheck_inventory(fixture)
    locks=market_lock_scope(fixture)
    state=upstream_read("getMultipleAccounts",[inventory["addresses"],
        {"encoding":"base64","commitment":"confirmed"}])
    fee=None
    if locks["status"]=="PUBLIC_WRITABLE_LOCK_SUBSET_DERIVED":
        fee=upstream_read("getRecentPrioritizationFees",[locks["addresses"]])
    head=upstream_read("getSlot",[{"commitment":"processed"}])
    raw={"policy":POLICY,"id":priced["id"],"fixture_sha256":priced["fixture_sha256"],
        "inventory":inventory,"market_lock_scope":locks,
        "state_read":state,"fee_read":fee,"head_read":head,**SAFE}
    summary=market_summary(fixture,priced,raw,max_slot_lag)
    return {"raw":raw,"summary":summary}

DIRECT_CAPTURE_POLICY="UPSTREAM_CONFIRMED_CONTEXTUAL_ROUTE_AND_PROGRAM_CAPTURE_V1"


def direct_contextual_read(addresses):
    """No localhost fallback, no partial merge, and no mutation methods."""
    from solders.pubkey import Pubkey
    if (not isinstance(addresses,list) or not 1<=len(addresses)<=100
            or len(set(addresses))!=len(addresses)
            or any(not isinstance(a,str) or str(Pubkey.from_string(a))!=a for a in addresses)):
        raise ValueError("invalid direct upstream account inventory")
    record=upstream_read("getMultipleAccounts",[addresses,
        {"encoding":"base64","commitment":"confirmed"}])
    ok,response=_rpc_value(record)
    if not ok:
        raise RuntimeError("direct upstream contextual read unavailable: "+record["error_class"])
    return response


def direct_head_slot():
    ok,slot=_rpc_value(upstream_read("getSlot",[{"commitment":"processed"}]))
    if not ok or not _u64(slot):
        raise RuntimeError("direct upstream head slot unavailable")
    return slot


def direct_capture_proof(fixture,addresses,response,program_reads):
    """Bind the chosen entire upstream response, including actual nulls.

    Executable programs are separately read; their slots are not claimed
    to be the contextual pricing bank. Do not include their bytes in a
    single-bank state claim.
    """
    from arb.next_ten_fork_pool_probe import CLOCK_SYSVAR,contextual_pricing_clock
    from arb.source_snapshot_manifest import verify
    from arb.m5_fee_conversion_source import verify_fee_capture
    from arb.next_ten_fork_pool_probe import PROGRAMS
    from arb.next_ten_pair_fixture_export import LOADER
    from solders.pubkey import Pubkey
    verify(fixture)
    slot=fixture["state_accounts_observed_slot"]
    if (not isinstance(addresses,list) or len(set(addresses))!=len(addresses)
            or not 1<=len(addresses)<=100 or CLOCK_SYSVAR not in addresses
            or not isinstance(response,dict) or response.get("context",{}).get("slot")!=slot
            or not isinstance(response.get("value"),list) or len(response["value"])!=len(addresses)):
        raise ValueError("direct upstream source context identity differs")
    state=dict(zip(addresses,response["value"]))
    expected={k:fixture["accounts"][k] for k in fixture["state_account_addresses"]}
    fee=fixture.get("fee_conversion_source") or {}
    if fee.get("status")=="FEE_ONLY_CONTEXTUAL_SOURCE_CAPTURED":
        part=verify_fee_capture(fixture,fee)
        expected.update(part["accounts"])
        if set(addresses)!=set(fee["combined_requested_addresses"]):
            raise ValueError("direct upstream combined source inventory differs")
    clock=fixture.get("contextual_source_clock") or {}
    if (clock.get("account")!=state[CLOCK_SYSVAR] or clock.get("context_slot")!=slot
            or contextual_pricing_clock(fixture) is None
            or contextual_pricing_clock(fixture)["clock"]["slot"]!=slot):
        raise ValueError("direct upstream capture requires exact contextual Clock")
    if not set(expected)<=set(state) or any(state[k]!=v for k,v in expected.items()):
        raise ValueError("direct upstream retained account bytes differ")
    recheck=source_recheck_inventory(fixture)
    if not set(recheck["addresses"])<=set(addresses) or any(
            state[k] is not None for k,v in recheck["expected_fingerprints"].items() if v is None):
        raise ValueError("direct upstream absent auxiliary source account differs")
    if not isinstance(program_reads,list) or not program_reads:
        raise ValueError("missing upstream program captures")
    programs={PROGRAMS[v] for v in fixture["route_venues"]}
    if "pumpswap" in fixture["route_venues"]:
        from arb.pumpswap_fee_account import PROGRAM
        programs.add(PROGRAM)
    actual={}
    program_slots={}
    for read in program_reads:
        keys=read["addresses"];observed=read["response"]
        context=observed.get("context",{}).get("slot")
        values=observed["value"]
        if (not _u64(context) or context>slot or not isinstance(keys,list)
                or not 1<=len(keys)<=100 or len(set(keys))!=len(keys)
                or len(values)!=len(keys) or set(keys)&set(actual)):
            raise ValueError("direct upstream program read identity differs")
        for k,v in zip(keys,values):
            if v is None or account_fingerprint(v) is None:
                raise ValueError("missing upstream program account")
            actual[k]=v;program_slots[k]=context
    required=set(programs)
    for program in programs:
        info=actual[program]
        raw=base64.b64decode(info["data"][0],validate=True)
        if (info["owner"]!=LOADER or info["executable"] is not True
                or len(raw)<36 or raw[:4]!=bytes([2,0,0,0])):
            raise ValueError("direct upstream executable pointer differs")
        pd=str(Pubkey.from_bytes(raw[4:36]))
        required.add(pd)
        data=actual[pd]
        binary=base64.b64decode(data["data"][0],validate=True)
        if (data["owner"]!=LOADER or binary[:4]!=bytes([3,0,0,0])
                or binary[45:49]!=bytes([127,69,76,70])
                or program_slots[pd]<program_slots[program]):
            raise ValueError("direct upstream program data differs")
    if (set(actual)!=required or set(fixture["accounts"])-set(fixture["state_account_addresses"])!=required
            or any(fixture["accounts"][k]!=v for k,v in actual.items())):
        raise ValueError("direct upstream program inventory differs")
    return {"policy":DIRECT_CAPTURE_POLICY,"context_slot":slot,
        "manifest_sha256":fixture["state_account_manifest_sha256"],
        "requested_addresses":addresses,"contextual_response_sha256":_digest(response),
        "absent_addresses":sorted(k for k,v in state.items() if v is None),
        "program_read_slots":dict(sorted(program_slots.items())),
        "oldest_program_read_slot":min(program_slots.values()),
        "program_capture_precedes_contextual_state":True,
        "program_account_fingerprints_sha256":_digest({k:account_fingerprint(v) for k,v in actual.items()}),
        "programs_same_bank_attested":False,"provider_consensus_attested":False,**SAFE}


def verify_direct_capture(fixture):
    record=fixture.get("direct_upstream_capture")
    if record is None:
        return None
    if not isinstance(record,dict) or set(record)!={"proof","addresses","response","program_reads"}:
        raise ValueError("invalid direct upstream capture envelope")
    rebuilt=direct_capture_proof(fixture,record["addresses"],record["response"],record["program_reads"])
    if record["proof"]!=rebuilt:
        raise ValueError("direct upstream capture proof differs")
    return rebuilt
