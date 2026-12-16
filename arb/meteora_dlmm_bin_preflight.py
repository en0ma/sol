"""Read-only Meteora DLMM active-bin array evidence for verified pools.

This preflight is NOT a swap quote or an executable adapter. It verifies the
program-owned active bin array PDA and refuses to infer adjacent liquidity.
No RPC method here may mutate account state.
"""
import base64
import hashlib
from solders.pubkey import Pubkey
from arb.meteora_dlmm import PROGRAM, decode
from arb.rpc import call
from arb.orca_swap_v2_local_token_accounts import require_loopback_rpc

BIN_ARRAY_SIZE=70
BIN_ARRAY_DISC=hashlib.sha256(b"account:BinArray").digest()[:8]
ORACLE_DISC=bytes([139,194,131,179,140,179,229,244])

def active_bin_array_index(active_id):
    if type(active_id) is not int or not -(1<<31)<=active_id<(1<<31):
        raise ValueError("invalid signed active bin id")
    return active_id//BIN_ARRAY_SIZE

def bin_array_pda(pool, index):
    if type(index) is not int or not -(1<<63)<=index<(1<<63):
        raise ValueError("invalid bin array index")
    program=Pubkey.from_string(PROGRAM)
    pair=Pubkey.from_string(pool)
    return str(Pubkey.find_program_address([
        b"bin_array",bytes(pair),index.to_bytes(8,"little",signed=True)],program)[0])

BITMAP_EXTENSION_DISC=bytes([80,111,124,113,55,237,18,5])
BITMAP_EXTENSION_SIZE=8+32+2*12*8*8

def bitmap_extension_pda(pool):
    """Canonical PDA from MeteoraAg/dlmm-sdk commons/src/pda.rs and seeds.rs."""
    program=Pubkey.from_string(PROGRAM)
    return str(Pubkey.find_program_address([b"bitmap",bytes(Pubkey.from_string(pool))],program)[0])

def decode_bitmap_extension(pool,address,account):
    """Validate real BinArrayBitmapExtension bytes, not a synthesized bitmap."""
    if address!=bitmap_extension_pda(pool):
        raise ValueError("DLMM bitmap extension PDA mismatch")
    if (not isinstance(account,dict) or account.get("owner")!=PROGRAM
            or account.get("executable") is not False):
        raise ValueError("DLMM bitmap extension owner/executable mismatch")
    data=account.get("data")
    if not isinstance(data,list) or len(data)!=2 or data[1]!="base64":
        raise ValueError("DLMM bitmap extension encoding mismatch")
    raw=base64.b64decode(data[0],validate=True)
    if (len(raw)!=BITMAP_EXTENSION_SIZE or raw[:8]!=BITMAP_EXTENSION_DISC
            or str(Pubkey.from_bytes(raw[8:40]))!=pool):
        raise ValueError("DLMM bitmap extension layout or parent mismatch")
    positive=int.from_bytes(raw[40:808],"little")
    negative=int.from_bytes(raw[808:1576],"little")
    return {"address":address,"pool":pool,"status":"SOURCE_BITMAP_EXTENSION_AUTHENTICATED",
            "positive_initialized_array_count":positive.bit_count(),
            "negative_initialized_array_count":negative.bit_count(),
            "byte_length":len(raw),"actionable":False,"broadcast":False,
            "live_execution_approved":False}

def contextual_bitmap_extension(pool,accounts):
    address=bitmap_extension_pda(pool)
    if address not in accounts:
        return {"address":address,"pool":pool,"status":"SOURCE_BITMAP_EXTENSION_ABSENT",
                "actionable":False,"broadcast":False,"live_execution_approved":False}
    return decode_bitmap_extension(pool,address,accounts[address])

def verified_bitmap_extension_address(pool,proof,fixture):
    """Recompute present/absent evidence using the existing source manifest inventory.

    Historical fixtures have no extension claim; they retain their original
    optional-account behavior. A fresh present claim must bind a captured key.
    The outer caller verifies the source manifest before invoking this helper.
    """
    claim=proof.get("bitmap_extension_source")
    if claim is None:
        return None
    accounts=fixture["accounts"]
    actual=contextual_bitmap_extension(pool,accounts)
    if actual!=claim:
        raise ValueError("DLMM bitmap extension source claim differs from contextual bytes")
    address=actual["address"]
    if actual["status"]=="SOURCE_BITMAP_EXTENSION_AUTHENTICATED":
        if address not in fixture["state_account_addresses"]:
            raise ValueError("DLMM bitmap extension outside authenticated source manifest")
        return address
    if address in fixture["state_account_addresses"]:
        raise ValueError("absent DLMM bitmap extension listed as captured source")
    return None


def inspect_adjacent_bin_arrays(rpc, pool, active_index):
    """Read-only authentication for nearby arrays; presence is not a quote."""
    require_loopback_rpc(rpc)
    if type(active_index) is not int or not -(1<<63)+1 <= active_index < (1<<63)-1:
        raise ValueError("active array index outside safe neighbor range")
    indexes=(active_index-1, active_index, active_index+1)
    addresses=[bin_array_pda(pool,i) for i in indexes]
    response=call(rpc,"getMultipleAccounts",[
        addresses,{"encoding":"base64","commitment":"confirmed"}])
    values=response.get("value")
    if not isinstance(values,list) or len(values)!=3:
        raise ValueError("incomplete neighboring bin array read")
    evidence=[]
    for idx,address,account in zip(indexes,addresses,values):
        row={"index":idx,"pda":address,"present":account is not None}
        if account is None:
            evidence.append(row)
            continue
        if account.get("owner")!=PROGRAM or account.get("executable"):
            raise ValueError("neighboring bin array owner/executable mismatch")
        raw=base64.b64decode(account["data"][0],validate=True)
        if len(raw)<56 or raw[:8]!=BIN_ARRAY_DISC:
            raise ValueError("neighboring bin array discriminator mismatch")
        if int.from_bytes(raw[8:16],"little",signed=True)!=idx or (
            str(Pubkey.from_bytes(raw[24:56]))!=pool):
            raise ValueError("neighboring bin array index/parent mismatch")
        if raw[16] not in (0,1,2):
            raise ValueError("unsupported neighboring array layout version")
        row.update(authenticated=True,byte_length=len(raw))
        evidence.append(row)
    return evidence


def inspect_directional_bin_arrays(rpc,pool,active_index,*,input_is_x,
                                   max_arrays=8):
    """Read-only, source-authenticated DLMM directional bin-array window.

    The legacy swap walks initialized arrays beyond the active neighborhood.
    Candidate addresses are PDAs, but only present accounts with matching
    program owner, discriminator, signed array index and pool are accepted.
    Absent accounts never become fixture records or executable proof.
    """
    require_loopback_rpc(rpc)
    if (type(active_index)is not int or
            type(input_is_x)is not bool or
            type(max_arrays)is not int or not 1<=max_arrays<=8 or
            not -(1<<63)+max_arrays<active_index<(1<<63)-max_arrays):
        raise ValueError("invalid bounded DLMM directional source window")
    direction=-1 if input_is_x else 1
    indexes=[active_index+direction*i for i in range(max_arrays)]
    addresses=[bin_array_pda(pool,i) for i in indexes]
    response=call(rpc,"getMultipleAccounts",[
        addresses,{"encoding":"base64","commitment":"confirmed"}])
    values=response.get("value")
    if (not isinstance(values,list) or len(values)!=len(addresses) or
            type(response.get("context",{}).get("slot")) is not int or
            response["context"]["slot"]<0):
        raise ValueError("incomplete contextual DLMM directional source read")
    verified=[]
    observations=[]
    for index,address,account in zip(indexes,addresses,values):
        if account is None:
            observations.append({"index":index,"address":address,
                                 "present":False})
            continue
        if (not isinstance(account,dict) or
                account.get("owner")!=PROGRAM or
                account.get("executable") is not False):
            raise ValueError("directional DLMM bin array owner mismatch")
        data=account.get("data")
        if not isinstance(data,list) or len(data)!=2 or data[1]!="base64":
            raise ValueError("directional DLMM bin array encoding invalid")
        raw=base64.b64decode(data[0],validate=True)
        if (len(raw)<56 or raw[:8]!=BIN_ARRAY_DISC or
                int.from_bytes(raw[8:16],"little",signed=True)!=index or
                str(Pubkey.from_bytes(raw[24:56]))!=pool or
                raw[16] not in (0,1,2)):
            raise ValueError("directional DLMM bin array identity mismatch")
        verified.append(address)
        observations.append({"index":index,"address":address,
                             "present":True,"authenticated":True,
                             "byte_length":len(raw)})
    if not observations[0].get("authenticated"):
        raise ValueError("DLMM active directional bin array absent")
    return {"pool":pool,"active_bin_array_index":active_index,
            "input_is_x":input_is_x,
            "max_arrays_checked":max_arrays,
            "source_context_slot":response["context"]["slot"],
            "bin_arrays":verified,"observations":observations,
            "source_authenticated":True,
            "executable_liquidity_or_quote_verified":False,
            "actionable":False,"broadcast":False}



BITMAP_PATH_MODE="SOURCE_INITIALIZED_BITMAP_PATH"

def _source_account_bytes(account,label):
    if (not isinstance(account,dict) or account.get("owner")!=PROGRAM
            or account.get("executable") is not False):
        raise ValueError("DLMM "+label+" owner/executable mismatch")
    data=account.get("data")
    if not isinstance(data,list) or len(data)!=2 or data[1]!="base64":
        raise ValueError("DLMM "+label+" encoding mismatch")
    return base64.b64decode(data[0],validate=True)


def initialized_bitmap_path(pool,accounts,*,input_is_x,max_arrays=8):
    """Select first initialized array PDAs, including beyond adjacent positions.

    Absent extension is unknown external coverage, never an all-zero bitmap.
    The existing eight-array instruction budget remains unchanged.
    """
    from arb.meteora_dlmm_bitmap_path import valid_bitmap_budget,EXTENDED_BITMAP_ARRAY_BUDGET,EXTENDED_BITMAP_POLICY
    if type(input_is_x) is not bool or not valid_bitmap_budget(max_arrays):
        raise ValueError("invalid DLMM bitmap path budget")
    raw=_source_account_bytes(accounts.get(pool),"bitmap pool")
    state=decode(raw)
    active=active_bin_array_index(state["active_id"])
    address=bitmap_extension_pda(pool)
    ext=accounts.get(address)
    ext_raw=None
    if ext is not None:
        decode_bitmap_extension(pool,address,ext)
        ext_raw=_source_account_bytes(ext,"bitmap extension")
    from arb.meteora_dlmm_bitmap_path import select_initialized_indexes
    indexes,coverage,stop=select_initialized_indexes(
        int.from_bytes(raw[584:712],"little"),
        int.from_bytes(ext_raw[40:808],"little") if ext_raw is not None else None,
        int.from_bytes(ext_raw[808:1576],"little") if ext_raw is not None else None,
        active_index=active,input_is_x=input_is_x,max_arrays=max_arrays)
    return {"mode":BITMAP_PATH_MODE,"active_bin_array_index":active,
            "input_is_x":input_is_x,"max_arrays_checked":max_arrays,
            "initialized_indexes":indexes,"bitmap_coverage":coverage,
            "bitmap_extension_address":address if ext_raw is not None else None,
            "stop_reason":stop,
            **({"extended_bitmap_policy":EXTENDED_BITMAP_POLICY} if max_arrays==EXTENDED_BITMAP_ARRAY_BUDGET else {})}


def _authenticated_bitmap_array(pool,index,address,account):
    raw=_source_account_bytes(account,"initialized bin array")
    from arb.meteora_dlmm_source_bin_decoder import EXPECTED_SIZE
    if len(raw)!=EXPECTED_SIZE:
        raise ValueError("DLMM initialized bin array canonical layout size mismatch")
    if (address!=bin_array_pda(pool,index) or raw[:8]!=BIN_ARRAY_DISC
            or int.from_bytes(raw[8:16],"little",signed=True)!=index
            or str(Pubkey.from_bytes(raw[24:56]))!=pool or raw[16] not in (0,1,2)):
        raise ValueError("DLMM initialized bin array identity mismatch")
    return {"index":index,"address":address,"present":True,
            "authenticated":True,"byte_length":len(raw)}


def inspect_initialized_bitmap_path(rpc,pool,*,input_is_x,max_arrays=8,linked_oracle=None):
    require_loopback_rpc(rpc)
    ext=bitmap_extension_pda(pool)
    if linked_oracle is not None:
        Pubkey.from_string(linked_oracle)
    def read_plan():
        response=call(rpc,"getMultipleAccounts",[[pool,ext],
            {"encoding":"base64","commitment":"confirmed"}])
        values=response.get("value")
        if not isinstance(values,list) or len(values)!=2:
            raise ValueError("incomplete DLMM pool/bitmap source read")
        accounts={pool:values[0]}
        if linked_oracle is not None and decode(_source_account_bytes(values[0],"bitmap pool"))["oracle"]!=linked_oracle:
            raise ValueError("DLMM linked oracle changed during bitmap preflight")
        if values[1] is not None:
            accounts[ext]=values[1]
        return initialized_bitmap_path(pool,accounts,input_is_x=input_is_x,max_arrays=max_arrays)
    def read_arrays(plan):
        indexes=plan["initialized_indexes"]
        addresses=[bin_array_pda(pool,i) for i in indexes]
        keys=addresses if linked_oracle is None else [*addresses,linked_oracle]
        if len(set(keys))!=len(keys):
            raise ValueError("DLMM oracle aliases bin array")
        response=call(rpc,"getMultipleAccounts",[keys,
            {"encoding":"base64","commitment":"confirmed"}])
        values=response.get("value");slot=response.get("context",{}).get("slot")
        if (not isinstance(values,list) or len(values)!=len(keys)
                or type(slot) is not int or slot<0):
            raise ValueError("incomplete DLMM initialized array source read")
        oracle_proof=None
        if linked_oracle is not None:
            oracle_proof=authenticate_pool_oracle_account(linked_oracle,values[-1])
            values=values[:-1]
        # Malformed present accounts never trigger recovery.
        for i,a,v in zip(indexes,addresses,values):
            if v is not None:
                _authenticated_bitmap_array(pool,i,a,v)
        return addresses,values,slot,oracle_proof
    plan=read_plan()
    addresses,values,slot,oracle_proof=read_arrays(plan)
    if any(v is None for v in values):
        # A set bitmap bit followed by a null PDA can be a race, not proof
        # of emptiness. Only a changed authenticated plan permits one retry.
        refreshed=read_plan()
        if refreshed==plan:
            raise ValueError("DLMM initialized bitmap array missing with unchanged path")
        plan=refreshed
        addresses,values,slot,oracle_proof=read_arrays(plan)
        if any(v is None for v in values):
            raise ValueError("DLMM initialized bitmap array missing after path refresh")
    indexes=plan["initialized_indexes"]
    observations=[_authenticated_bitmap_array(pool,i,a,v)
                  for i,a,v in zip(indexes,addresses,values)]
    return {**plan,"pool":pool,"source_context_slot":slot,
            "bin_arrays":addresses,"observations":observations,
            **({"batched_oracle_observation":oracle_proof} if oracle_proof is not None else {}),
            "source_authenticated":True,"executable_liquidity_or_quote_verified":False,
            "actionable":False,"broadcast":False,"live_execution_approved":False}


def verify_initialized_bitmap_snapshot(pool,source,accounts):
    if (not isinstance(source,dict) or not isinstance(accounts,dict)
            or source.get("mode")!=BITMAP_PATH_MODE
            or type(source.get("source_context_slot")) is not int
            or source["source_context_slot"]<0
            or source.get("pool")!=pool or source.get("source_authenticated") is not True
            or any(source.get(k) is not False for k in ("actionable","broadcast",
                   "live_execution_approved","executable_liquidity_or_quote_verified"))):
        raise ValueError("invalid DLMM initialized bitmap source claim")
    plan=initialized_bitmap_path(pool,accounts,input_is_x=source.get("input_is_x"),
                                 max_arrays=source.get("max_arrays_checked"))
    if any(source.get(k)!=v for k,v in plan.items()):
        raise ValueError("DLMM initialized bitmap path changed across source snapshot")
    indexes=plan["initialized_indexes"]
    addresses=[bin_array_pda(pool,i) for i in indexes]
    observations=[_authenticated_bitmap_array(pool,i,a,accounts.get(a))
                  for i,a in zip(indexes,addresses)]
    if source.get("bin_arrays")!=addresses or source.get("observations")!=observations:
        raise ValueError("DLMM initialized array source evidence mismatch")
    if "batched_oracle_observation" in source:
        state=decode(_source_account_bytes(accounts.get(pool),"bitmap pool"))
        oracle=state["oracle"]
        prior=source["batched_oracle_observation"]
        if not isinstance(prior,dict) or prior.get("oracle")!=oracle or prior.get("authenticated") is not True:
            raise ValueError("DLMM linked oracle changed across source snapshot")
        # The observation index may advance naturally between preflight
        # and capture. Reauthenticate the complete current account.
        authenticate_pool_oracle_account(oracle,accounts.get(oracle))
    return True


def audit_initialized_bitmap_instruction(fixture,*,leg_index,ordered_metas,
                                         authority,user_input,user_output):
    """Bind the compiled DLMM account order to original contextual source bytes.

    Independent of builder-produced instructions and signer assertions. The
    caller checks positive/negative packet signatures, equal account indices,
    instruction payloads, CPI and rollback separately. This proves account
    binding, not effective liquidity or a protocol-exact quote.
    """
    from arb.source_snapshot_manifest import verify
    from arb.token_vaults import TOKEN_PROGRAM
    verify(fixture)
    safe=("actionable","broadcast","live_execution_approved")
    if (any(fixture.get(k) is not False for k in safe)
            or type(leg_index) is not int or leg_index<0):
        raise ValueError("safe DLMM signed bitmap audit fixture required")
    venues=fixture["route_venues"];pools=fixture["route_pool_addresses"]
    mints=fixture["route_mints"];proofs=fixture["leg_evidence_by_index"]
    if (not len(venues)==len(pools)==len(proofs)==len(mints)-1
            or leg_index>=len(venues) or venues[leg_index]!="meteora_dlmm"):
        raise ValueError("DLMM signed bitmap audit route identity mismatch")
    pool=pools[leg_index];proof=proofs[leg_index]
    if proof.get("venue")!="meteora_dlmm" or proof.get("pool")!=pool:
        raise ValueError("DLMM signed bitmap audit leg identity mismatch")
    aux=proof.get("auxiliary")
    if not isinstance(aux,dict):
        raise ValueError("DLMM signed bitmap audit source auxiliary missing")
    source=aux.get("directional_bin_source")
    if not isinstance(source,dict) or source.get("mode")!=BITMAP_PATH_MODE:
        raise ValueError("DLMM initialized bitmap path required")
    from arb.meteora_dlmm_bitmap_path import EXTENDED_BITMAP_ARRAY_BUDGET,EXTENDED_BITMAP_POLICY
    budget=source.get("max_arrays_checked")
    if (budget not in (8,EXTENDED_BITMAP_ARRAY_BUDGET)
            or (budget==EXTENDED_BITMAP_ARRAY_BUDGET and source.get("extended_bitmap_policy")!=EXTENDED_BITMAP_POLICY)
            or (budget==8 and source.get("extended_bitmap_policy") is not None)):
        raise ValueError("DLMM signed bitmap audit array budget mismatch")
    accounts=fixture["accounts"]
    verify_initialized_bitmap_snapshot(pool,source,accounts)
    state=decode(_source_account_bytes(accounts.get(pool),"signed bitmap pool"))
    x,y=state["token_x_mint"],state["token_y_mint"]
    direction=(mints[leg_index],mints[leg_index+1])
    if (direction not in ((x,y),(y,x)) or source["input_is_x"] is not (direction==(x,y))
            or aux.get("active_bin_array_index")!=source["active_bin_array_index"]
            or aux.get("bin_arrays")!=source["bin_arrays"]):
        raise ValueError("DLMM signed bitmap audit direction or array binding mismatch")
    extension=verified_bitmap_extension_address(pool,aux,fixture)
    if aux.get("bitmap_extension_source") is None or source["bitmap_extension_address"]!=extension:
        raise ValueError("DLMM signed bitmap audit extension binding mismatch")
    arrays=source["bin_arrays"]
    required={pool,x,y,state["reserve_x"],state["reserve_y"],state["oracle"],*arrays}
    if extension is not None:
        required.add(extension)
    if not required<=set(fixture["state_account_addresses"]):
        raise ValueError("DLMM signed bitmap accounts outside contextual manifest")
    if (not isinstance(ordered_metas,list) or
            any(not isinstance(k,str) or not k for k in
                [authority,user_input,user_output,*ordered_metas])
            or len({authority,user_input,user_output})!=3
            or {authority,user_input,user_output}&required):
        raise ValueError("invalid DLMM signed bitmap account inventory")
    program=Pubkey.from_string(PROGRAM)
    event_authority=str(Pubkey.find_program_address([b"__event_authority"],program)[0])
    expected=[pool,extension or PROGRAM,state["reserve_x"],state["reserve_y"],
        user_input,user_output,x,y,state["oracle"],PROGRAM,authority,
        TOKEN_PROGRAM,TOKEN_PROGRAM,event_authority,PROGRAM,*arrays]
    if ordered_metas!=expected:
        raise ValueError("DLMM signed bitmap account order or role mismatch")
    return {"status":"DLMM_SIGNED_BITMAP_SOURCE_ACCOUNTS_RECHECKED",
        "leg_index":leg_index,"pool":pool,"source_slot":fixture["state_accounts_observed_slot"],
        "manifest_sha256":fixture["state_account_manifest_sha256"],
        "input_mint":direction[0],"output_mint":direction[1],
        "active_bin_array_index":source["active_bin_array_index"],
        "initialized_indexes":source["initialized_indexes"],
        "ordered_arrays":arrays,"bitmap_extension":extension,
        **({"contextual_oracle_account":authenticate_pool_oracle_account(state["oracle"],accounts[state["oracle"]]),
            "oracle_instruction_position":8,"oracle_preflight_batched_with_arrays":True,
            "preflight_rpc_origin_independently_attested":False}
            if "batched_oracle_observation" in source else {}),
        **({"extended_bitmap_policy":EXTENDED_BITMAP_POLICY,"max_arrays_checked":budget} if budget==EXTENDED_BITMAP_ARRAY_BUDGET else {}),
        "ordered_meta_count":len(expected),"source_account_binding_verified":True,
        "protocol_exact_verified":False,"net_profit_verified":False,
        "actionable":False,"broadcast":False,"live_execution_approved":False}


def verify_directional_bin_snapshot(pool,source,accounts):
    """Recheck directional arrays from one source-context account inventory."""
    if isinstance(source,dict) and source.get("mode")==BITMAP_PATH_MODE:
        return verify_initialized_bitmap_snapshot(pool,source,accounts)
    if (not isinstance(source,dict) or
            source.get("source_authenticated") is not True or
            source.get("pool")!=pool or
            type(source.get("active_bin_array_index")) is not int or
            type(source.get("input_is_x")) is not bool or
            source.get("max_arrays_checked")!=8 or
            not isinstance(accounts,dict)):
        raise ValueError("invalid contextual DLMM source claim")
    active=source["active_bin_array_index"]
    step=-1 if source["input_is_x"] else 1
    indexes=[active+step*i for i in range(8)]
    entries=source.get("observations")
    if (not isinstance(entries,list) or len(entries)!=8 or
            not isinstance(source.get("bin_arrays"),list)):
        raise ValueError("incomplete directional DLMM source observations")
    captured=[]
    for index,item in zip(indexes,entries):
        address=bin_array_pda(pool,index)
        if (not isinstance(item,dict) or item.get("index")!=index or
                item.get("address")!=address):
            raise ValueError("DLMM directional source index mismatch")
        if not item.get("authenticated"):
            if item.get("present") is not False or address in accounts:
                raise ValueError("DLMM unverified directional bin array in snapshot")
            continue
        account=accounts.get(address)
        if (not isinstance(account,dict) or
                account.get("owner")!=PROGRAM or
                account.get("executable") is not False):
            raise ValueError("DLMM contextual directional bin array owner mismatch")
        data=account.get("data")
        if not isinstance(data,list) or len(data)!=2 or data[1]!="base64":
            raise ValueError("DLMM contextual directional bin array encoding invalid")
        raw=base64.b64decode(data[0],validate=True)
        if (len(raw)<56 or raw[:8]!=BIN_ARRAY_DISC or
                int.from_bytes(raw[8:16],"little",signed=True)!=index or
                str(Pubkey.from_bytes(raw[24:56]))!=pool or
                raw[16] not in (0,1,2)):
            raise ValueError("DLMM contextual directional bin array identity mismatch")
        captured.append(address)
    if captured!=source["bin_arrays"] or not captured or captured[0]!=bin_array_pda(pool,active):
        raise ValueError("DLMM contextual bin array path diverged from preflight")
    return True


def authenticate_pool_oracle_account(oracle,info):
    """Authenticate oracle bytes from a retained or fresh account read."""
    Pubkey.from_string(oracle)
    if not isinstance(info,dict) or info.get("owner")!=PROGRAM or info.get("executable") is not False:
        raise ValueError("DLMM oracle missing or owner mismatch")
    encoded=info.get("data")
    if not isinstance(encoded,list) or len(encoded)!=2 or encoded[1]!="base64":
        raise ValueError("DLMM oracle encoding mismatch")
    raw=base64.b64decode(encoded[0],validate=True)
    if len(raw)<32 or raw[:8]!=ORACLE_DISC:
        raise ValueError("DLMM oracle discriminator/size mismatch")
    idx=int.from_bytes(raw[8:16],"little")
    active_size=int.from_bytes(raw[16:24],"little")
    length=int.from_bytes(raw[24:32],"little")
    if length==0 or active_size>length or idx>=length:
        raise ValueError("DLMM oracle observation bounds invalid")
    return {"oracle":oracle,"authenticated":True,
            "account_size_bytes":len(raw),
            "observation_index":idx,"active_observation_size":active_size,
            "observation_capacity":length}

def verify_pool_oracle(rpc,oracle):
    """Authenticate the oracle account linked by an on-chain DLMM LbPair."""
    require_loopback_rpc(rpc)
    Pubkey.from_string(oracle)
    info=call(rpc,"getAccountInfo",[
        oracle,{"encoding":"base64","commitment":"confirmed"}])["value"]
    return authenticate_pool_oracle_account(oracle,info)


def check_active_bin_array(rpc,pool):
    require_loopback_rpc(rpc)
    account=call(rpc,"getAccountInfo",[pool,{"encoding":"base64","commitment":"confirmed"}])["value"]
    if not account or account.get("owner")!=PROGRAM or account.get("executable"):
        raise ValueError("missing genuine Meteora DLMM pair account")
    state=decode(base64.b64decode(account["data"][0],validate=True))
    idx=active_bin_array_index(state["active_id"])
    address=bin_array_pda(pool,idx)
    candidate=call(rpc,"getAccountInfo",[address,{"encoding":"base64","commitment":"confirmed"}])["value"]
    report={"venue":"meteora_dlmm","pool":pool,"active_bin_id":state["active_id"],
            "active_bin_array_index":idx,"active_bin_array_pda":address,
            "swap_instruction_supported":False,"atomic_simulation_verified":False,
            "actionable":False,"broadcast":False}
    if not candidate:
        return dict(report,status="ACTIVE_BIN_ARRAY_ABSENT")
    if candidate.get("owner")!=PROGRAM or candidate.get("executable"):
        raise ValueError("active bin array owner/executable mismatch")
    raw=base64.b64decode(candidate["data"][0],validate=True)
    if len(raw)<56 or raw[:8]!=BIN_ARRAY_DISC:
        raise ValueError("active bin array discriminator/length mismatch")
    actual_index=int.from_bytes(raw[8:16],"little",signed=True)
    if raw[16] not in (0,1,2):
        raise ValueError("unsupported bin array layout version")
    actual_pair=str(Pubkey.from_bytes(raw[24:56]))
    if actual_index!=idx or actual_pair!=pool:
        raise ValueError("active bin array index or parent pool mismatch")
    oracle=verify_pool_oracle(rpc,state["oracle"])
    neighboring=inspect_adjacent_bin_arrays(rpc,pool,idx)
    if neighboring[1].get("authenticated") is not True:
        raise ValueError("active array changed during adjacent read")
    return dict(report,status="ACTIVE_BIN_ARRAY_AUTHENTICATED",
                active_bin_array_byte_length=len(raw),
                oracle_evidence=oracle,
                neighboring_bin_arrays=neighboring,
                neighboring_arrays_checked=True,
                executable_liquidity_or_quote_verified=False)

def main():
    import json
    import os
    from pathlib import Path
    readiness=json.loads(Path(os.environ["TOKEN_MIXED_READINESS_REPORT"]).read_text())
    target=readiness.get("first_dlmm_only_offline_target")
    report={"status":"NO_VERIFIED_DLMM_TARGET","actionable":False,"broadcast":False,
            "swap_instruction_supported":False}
    if target:
        legs=[leg for leg in target["legs"] if leg["venue"]=="meteora_dlmm"]
        if len(legs)!=1:
            raise ValueError("expected exactly one DLMM leg in selected target")
        report=check_active_bin_array(
            os.environ.get("SOLANA_RPC_URL","http://127.0.0.1:8899"),legs[0]["pool"])
        report["target_tokens"]=target["tokens"]
    Path(os.environ["TOKEN_DLMM_BIN_PREFLIGHT_REPORT"]).write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))

if __name__=="__main__":
    main()
