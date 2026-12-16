"""Export authenticated paired account + executable fixture from read-only Surfpool.

This is a *fixture*, never signed execution. Hydration is performed only by a
separate --offline process and only after independent program-data validation.
"""
import argparse
import base64
import json
from pathlib import Path
from solders.pubkey import Pubkey
from arb.rpc import call
from arb.pumpswap_local_simulation import local_rpc_only
from arb.next_ten_fork_pool_probe import PROGRAMS, snapshot
from arb.next_ten_atomic_routes import BATCH_10,route_batch
from arb.damm_cpmm_atomic_offline import _fetch, LOADER
from arb.source_snapshot_manifest import digest

PROGRAMDATA_BATCH_POLICY="FRESH_ELF_SIZE_HINT_BATCH_V1"
PROGRAMDATA_BATCH_RAW_LIMIT=4*1024*1024


def programdata_read_groups(addresses,size_hints):
    """Bound expected response bytes, not the inventory or actual account sizes."""
    if (not isinstance(addresses,list) or len(set(addresses))!=len(addresses)
            or not isinstance(size_hints,dict)
            or any(not isinstance(a,str) or not a for a in addresses)
            or any(not isinstance(k,str) or type(v) is not int or not 0<v<=10*1024*1024
                   for k,v in size_hints.items())):
        raise ValueError("invalid program data read planning inventory")
    groups=[];pending=[];size=0
    for address in addresses:
        hint=size_hints.get(address)
        if hint is None or hint>PROGRAMDATA_BATCH_RAW_LIMIT:
            if pending:
                groups.append(pending);pending=[];size=0
            groups.append([address])
        else:
            if pending and (size+hint>PROGRAMDATA_BATCH_RAW_LIMIT or len(pending)>=100):
                groups.append(pending);pending=[];size=0
            pending.append(address);size+=hint
    if pending:
        groups.append(pending)
    return groups


def _programdata_response_too_large(exc):
    from urllib.error import HTTPError
    from arb.rpc import RPCError
    return ((isinstance(exc,HTTPError) and exc.code==413)
        or (isinstance(exc,RPCError) and any(x in str(exc).lower() for x in
            ("response too large","response size limit","response body too large","payload too large"))))


def _programdata_bytes(account,*,executable):
    if (not isinstance(account,dict) or account.get("owner")!=LOADER
            or account.get("executable") is not executable):
        raise ValueError("invalid captured upgradeable program account owner or executable flag")
    encoded=account.get("data")
    if not isinstance(encoded,list) or len(encoded)!=2 or encoded[1]!="base64":
        raise ValueError("invalid captured upgradeable program account encoding")
    raw=base64.b64decode(encoded[0],validate=True)
    if "space" in account and (type(account["space"]) is not int or account["space"]!=len(raw)):
        raise ValueError("captured upgradeable program data size differs")
    if executable:
        if len(raw)<36 or raw[:4]!=bytes([2,0,0,0]):
            raise ValueError("invalid authenticated upgradeable executable")
    elif not 49<=len(raw)<=10*1024*1024 or raw[:4]!=bytes([3,0,0,0]) or raw[45:49]!=b"\x7fELF":
        raise ValueError("missing authenticated venue ELF")
    return raw


def program_data_accounts(rpc, programs, *, size_hints=None, read_evidence=None):
    found={}
    ordered=sorted(set(programs))
    if not ordered or len(ordered)>100:
        raise ValueError("invalid executable program inventory")
    if (size_hints is None)!=(read_evidence is None) or (size_hints is not None and
            (not isinstance(size_hints,dict) or not isinstance(read_evidence,dict))):
        raise ValueError("explicit paired program data batching arguments required")
    # Fresh pointers and full ELF bytes for every fixture; only previous
    # account lengths may influence grouping. No cached executable bytes.
    headers=_fetch(rpc,ordered)
    pointers={}
    for program in ordered:
        account=headers[program]
        raw=_programdata_bytes(account,executable=True)
        pd_address=str(Pubkey.from_bytes(raw[4:36]))
        if pd_address in pointers.values() or pd_address in ordered:
            raise ValueError("duplicate upgradeable ProgramData pointer")
        pointers[program]=pd_address
        found[program]=account
    pd_addresses=list(pointers.values())
    if size_hints is None:
        groups=[[a] for a in pd_addresses]
    else:
        groups=programdata_read_groups(pd_addresses,size_hints)
    observed={};reads=[]
    def read_group(keys):
        result=_fetch(rpc,keys)
        lengths={}
        for address in keys:
            raw=_programdata_bytes(result[address],executable=False)
            lengths[address]=len(raw)
        for address in keys:
            found[address]=result[address]
            observed[address]=lengths[address]
        reads.append({"addresses":keys,"status":"FRESH_FULL_ACCOUNTS","raw_lengths":lengths})
    for group in groups:
        try:
            read_group(group)
        except (RuntimeError,OSError) as exc:
            # A response-size rejection may split once into single reads.
            # Do not retry account/authentication failures or throttling here.
            if len(group)==1 or not _programdata_response_too_large(exc):
                raise
            reads.append({"addresses":group,"status":"RESPONSE_SIZE_REJECTED"})
            for address in group:
                read_group([address])
    if set(observed)!=set(pd_addresses):
        raise ValueError("program data fresh read inventory incomplete")
    if size_hints is not None:
        read_evidence.update(policy=PROGRAMDATA_BATCH_POLICY,
            programdata_addresses=pointers,
            prior_raw_length_hints={a:size_hints[a] for a in pd_addresses if a in size_hints},
            planned_groups=groups,reads=reads,full_account_read_count=len(reads),
            single_read_baseline_count=len(pd_addresses),fresh_raw_lengths=observed,
            reused_program_bytes=False,source_program_slot_attested=False,
            actionable=False,broadcast=False,live_execution_approved=False)
        # Update only after every full program has authenticated.
        size_hints.update(observed)
    return found

def audit_programdata_fresh_reads(fixture):
    """Reconstruct the reported fresh ELF read plan and bind the exact bytes.

    The fixture hash is checked by the caller; its state manifest deliberately
    excludes upgradeable programs. This checks retained executable inventory,
    response plan and byte digests, not upstream RPC or program-slot attestation.
    Legacy fixture formats have no read-plan claim and remain unchanged.
    """
    import hashlib
    proof=fixture.get("programdata_fresh_read_evidence")
    if proof is None:
        return None
    safe={"actionable":False,"broadcast":False,"live_execution_approved":False}
    if (not isinstance(proof,dict) or proof.get("policy")!=PROGRAMDATA_BATCH_POLICY
            or any(proof.get(k) is not False for k in
                (*safe,"reused_program_bytes","source_program_slot_attested"))
            or any(fixture.get(k) is not False for k in safe)
            or fixture.get("source")!="READ_ONLY_MAINNET_BACKED_SURFPOOL"):
        raise ValueError("invalid fresh ProgramData read evidence")
    venues=fixture.get("route_venues")
    if not isinstance(venues,list) or not 2<=len(venues)<=6 or any(v not in PROGRAMS for v in venues):
        raise ValueError("invalid fresh ProgramData route program inventory")
    programs={PROGRAMS[v] for v in venues}
    if "pumpswap" in venues:
        from arb.pumpswap_fee_account import PROGRAM as FEE_PROGRAM
        programs.add(FEE_PROGRAM)
    accounts=fixture["accounts"]
    pointers={};sizes={};digests=[]
    for program in sorted(programs):
        raw=_programdata_bytes(accounts[program],executable=True)
        address=str(Pubkey.from_bytes(raw[4:36]))
        if address in sizes or address in programs:
            raise ValueError("duplicate fresh ProgramData source pointer")
        binary=_programdata_bytes(accounts[address],executable=False)
        pointers[program]=address;sizes[address]=len(binary)
        digests.append({"program":program,"programdata":address,
            "program_header_sha256":hashlib.sha256(raw).hexdigest(),
            "programdata_sha256":hashlib.sha256(binary).hexdigest(),
            "elf_sha256":hashlib.sha256(binary[45:]).hexdigest(),
            "raw_length":len(binary)})
    hints=proof.get("prior_raw_length_hints")
    if not isinstance(hints,dict) or set(hints)-set(sizes):
        raise ValueError("fresh ProgramData size hints differ from route")
    groups=programdata_read_groups(list(pointers.values()),hints)
    if (proof.get("programdata_addresses")!=pointers
            or proof.get("fresh_raw_lengths")!=sizes or proof.get("planned_groups")!=groups
            or type(proof.get("single_read_baseline_count")) is not int
            or proof["single_read_baseline_count"]!=len(sizes)
            or type(proof.get("full_account_read_count")) is not int):
        raise ValueError("fresh ProgramData retained byte inventory differs")
    reads=proof.get("reads")
    if not isinstance(reads,list) or proof["full_account_read_count"]!=len(reads):
        raise ValueError("fresh ProgramData read attempts differ")
    index=0
    def consume(keys,status):
        nonlocal index
        expected={"addresses":keys,"status":status}
        if status=="FRESH_FULL_ACCOUNTS":
            expected["raw_lengths"]={k:sizes[k] for k in keys}
        if index>=len(reads) or reads[index]!=expected:
            raise ValueError("fresh ProgramData response sequence differs")
        index+=1
    for group in groups:
        if (index<len(reads) and reads[index].get("status")=="RESPONSE_SIZE_REJECTED"):
            if len(group)==1:
                raise ValueError("single ProgramData failure cannot be a successful fallback")
            consume(group,"RESPONSE_SIZE_REJECTED")
            for address in group:
                consume([address],"FRESH_FULL_ACCOUNTS")
        else:
            consume(group,"FRESH_FULL_ACCOUNTS")
    if index!=len(reads):
        raise ValueError("unexpected fresh ProgramData read attempts")
    return {"status":"FRESH_PROGRAMDATA_BYTES_AND_READ_PLAN_RECHECKED",
        "policy":PROGRAMDATA_BATCH_POLICY,"programs":digests,
        "recorded_read_attempt_count":len(reads),"single_read_baseline_count":len(sizes),
        "recorded_read_attempt_difference":len(sizes)-len(reads),
        "rpc_request_count_independently_attested":False,
        "source_program_slot_attested":False,"runtime_elf_identity_independently_attested":False,**safe}


def optional_source_accounts(rpc,addresses):
    """One ordered contextual read for optional accounts; preserve explicit nulls.

    The read is preflight only. The final route snapshot must still
    independently capture every chosen account and validate its source.
    """
    local_rpc_only(rpc)
    if (not isinstance(addresses,(list,tuple)) or not 1<=len(addresses)<=100
            or any(not isinstance(a,str) or not a for a in addresses)
            or len(set(addresses))!=len(addresses)):
        raise ValueError("invalid optional source account inventory")
    response=call(rpc,"getMultipleAccounts",[list(addresses),
        {"encoding":"base64","commitment":"confirmed"}])
    if not isinstance(response,dict):
        raise ValueError("malformed optional source account response")
    slot=response.get("context",{}).get("slot")
    values=response.get("value")
    if (type(slot) is not int or slot<0 or not isinstance(values,list)
            or len(values)!=len(addresses)
            or any(v is not None and not isinstance(v,dict) for v in values)):
        raise ValueError("malformed contextual optional source account response")
    return dict(zip(addresses,values)),slot


def authenticate_pumpswap_fee_token(account,*,mint,authority):
    """Check the actual classic SPL destination bytes, not address presence."""
    from arb.token_vaults import TOKEN_PROGRAM,decode_token_account
    if account is None:
        return False
    if not isinstance(account,dict) or account.get("owner")!=TOKEN_PROGRAM or account.get("executable") is not False:
        return False
    encoded=account.get("data")
    if not isinstance(encoded,list) or len(encoded)!=2 or encoded[1]!="base64":
        raise ValueError("malformed PumpSwap fee destination bytes")
    token=decode_token_account(base64.b64decode(encoded[0],validate=True))
    return token["mint"]==mint and token["authority"]==authority


def pumpswap_protocol_recipient_candidates(verified,placeholder):
    """Derive each configured wallet's exact quote-mint ATA in config order."""
    from arb.pumpswap_account_resolver import resolve
    config=verified.get("global_config",{})
    wallets=config.get("protocol_fee_recipients")
    if (not isinstance(wallets,list) or not 1<=len(wallets)<=8
            or len(set(wallets))!=len(wallets)
            or any(not isinstance(w,str) or not w for w in wallets)):
        raise ValueError("invalid source protocol recipient table")
    return [(w,resolve(verified,placeholder,placeholder,placeholder,w)["protocol_fee_recipient_token_account"])
            for w in wallets]


def pumpswap_optional_source_accounts(rpc,derived,wallets,quote_mint,*,protocol_candidates=None):
    """Batch optional fee/volume and buyback ATA preflight in canonical order."""
    from arb.token_vaults import TOKEN_PROGRAM,decode_token_account
    from arb.pumpswap_account_resolver import ATA
    keys=("protocol_fee_recipient_token_account","coin_creator_vault_ata","global_volume_accumulator")
    if (not isinstance(derived,dict) or any(not isinstance(derived.get(k),str) or not derived[k] for k in keys)
            or not isinstance(wallets,(list,tuple)) or not wallets
            or any(not isinstance(w,str) or not w for w in wallets)
            or len(set(wallets))!=len(wallets)):
        raise ValueError("invalid PumpSwap optional account derivation")
    candidates=[(wallet,str(Pubkey.find_program_address(
        [bytes(Pubkey.from_string(wallet)),bytes(Pubkey.from_string(TOKEN_PROGRAM)),
         bytes(Pubkey.from_string(quote_mint))],Pubkey.from_string(ATA))[0]))
        for wallet in wallets]
    if protocol_candidates is not None and (
            not isinstance(protocol_candidates,list) or not 1<=len(protocol_candidates)<=8
            or any(not isinstance(p,(tuple,list)) or len(p)!=2
                   or any(not isinstance(v,str) or not v for v in p) for p in protocol_candidates)
            or len({w for w,_ in protocol_candidates})!=len(protocol_candidates)
            or len({a for _,a in protocol_candidates})!=len(protocol_candidates)
            or protocol_candidates[0][1]!=derived[keys[0]]):
        raise ValueError("invalid PumpSwap protocol destination candidates")
    addresses=list(dict.fromkeys([derived[k] for k in keys]+[a for _,a in candidates]
        +[a for _,a in protocol_candidates or []]))
    found,slot=optional_source_accounts(rpc,addresses)
    optional={k:derived[k] for k in keys if found[derived[k]] is not None}
    protocol_evidence={}
    if protocol_candidates is not None:
        chosen_protocol=next(((w,a) for w,a in protocol_candidates if
            authenticate_pumpswap_fee_token(found[a],mint=quote_mint,authority=w)),None)
        optional.pop(keys[0],None)
        if chosen_protocol is None:
            # Preserve a captured pricing fixture, but never invent a fee ATA
            # or permit it to enter signing via an unverified address.
            protocol_evidence={"protocol_recipient_selection":"NO_AUTHENTICATED_PROTOCOL_FEE_ATA",
                "selected_protocol_recipient":None,"selected_protocol_ata":None}
        else:
            w,a=chosen_protocol
            optional[keys[0]]=a
            protocol_evidence={"protocol_recipient_selection":"SOURCE_CONFIG_ORDER_AUTHENTICATED_ATA",
                "selected_protocol_recipient":w,"selected_protocol_ata":a}
        protocol_evidence["protocol_recipient_candidates_checked"]=len(protocol_candidates)
    chosen=None
    for wallet,address in candidates:
        info=found[address]
        if info is None or info.get("owner")!=TOKEN_PROGRAM:
            continue
        if info.get("executable") is not False:
            raise ValueError("executable PumpSwap buyback token account")
        data=info.get("data")
        if not isinstance(data,list) or len(data)!=2 or data[1]!="base64":
            raise ValueError("invalid PumpSwap buyback source encoding")
        token=decode_token_account(base64.b64decode(data[0],validate=True))
        if token["mint"]==quote_mint and token["authority"]==wallet:
            chosen=address
            break
    if chosen is None:
        raise ValueError("authenticated PumpSwap V2 buyback recipient ATA missing")
    return optional,chosen,{"context_slot":slot,"queried_accounts":len(addresses),
        "present_accounts":sum(a is not None for a in found.values()),
        "buyback_candidates_checked":len(candidates),**protocol_evidence,
        "final_contextual_snapshot_required":True,"same_slot_attested":False}


def authenticate_preliminary_header(rpc,venue,pool,mints):
    """Read one fresh native header and authenticate its companions.

    The bytes used to derive the directional accounts are exactly those
    given to the existing venue authenticator. The later combined source
    snapshot is still independently decoded; no cross-slot header reuse.
    """
    from arb.next_ten_fork_pool_probe import _snapshot_account,DECODERS,MINT_KEYS,SAFETY
    local_rpc_only(rpc)
    if (venue not in DECODERS or not isinstance(mints,(list,tuple))
            or len(mints)!=2 or len(set(mints))!=2):
        raise ValueError("invalid preliminary source direction")
    header=_fetch(rpc,[pool])[pool]
    proof=_snapshot_account(rpc,pool,venue,header)
    if (proof.get("authenticated") is not True or proof.get("pool")!=pool
            or proof.get("venue")!=venue or set(proof.get("mints",[]))!=set(mints)
            or any(proof.get(k) is not False for k in SAFETY)):
        raise ValueError("preliminary native header authentication differs")
    raw=base64.b64decode(header["data"][0],validate=True)
    state=DECODERS[venue](raw)
    if {state[k] for k in MINT_KEYS[venue]}!=set(mints):
        raise ValueError("preliminary decoded header mint identity differs")
    return proof,raw,state


def venue_accounts(rpc, venue, pool, mints, *, directional_only=False, bitmap_dlmm=False,
                   reuse_authenticated_header=False,canonical_orca_tick_arrays=False,dlmm_bitmap_array_budget=8):
    from arb.next_ten_fork_pool_probe import snapshot, MINT_KEYS
    from arb.orca_whirlpool import fetch_pool as fetch_orca
    from arb.whirlpool_swap import select_tick_arrays
    from arb.whirlpool_preflight import verify_oracle
    from arb.meteora_damm_v2 import decode as decode_damm
    from arb.raydium_cpmm import decode as decode_cpmm
    from arb.meteora_dlmm import decode as decode_dlmm
    from arb.meteora_dlmm_bin_preflight import (
        check_active_bin_array,inspect_directional_bin_arrays)
    from arb.pumpswap_pool import decode as decode_pump
    if (type(canonical_orca_tick_arrays) is not bool
            or canonical_orca_tick_arrays and (venue!="orca" or not directional_only)):
        raise ValueError("canonical Whirlpool arrays require an explicit source direction")
    from arb.meteora_dlmm_bitmap_path import EXTENDED_BITMAP_ARRAY_BUDGET
    if (type(dlmm_bitmap_array_budget) is not int or dlmm_bitmap_array_budget not in (8,EXTENDED_BITMAP_ARRAY_BUDGET)
            or (dlmm_bitmap_array_budget!=8 and not (venue=="meteora_dlmm" and directional_only and bitmap_dlmm))):
        raise ValueError("extended DLMM budget requires explicit directional bitmap source")
    if type(reuse_authenticated_header) is not bool:
        raise ValueError("invalid preliminary header reuse option")
    header_state=None
    if reuse_authenticated_header:
        if not directional_only:
            raise ValueError("header reuse requires explicit input direction")
        authenticated,raw,header_state=authenticate_preliminary_header(rpc,venue,pool,mints)
    else:
        authenticated=snapshot(rpc,pool,venue)
        if set(authenticated["mints"])!=set(mints):
            raise ValueError("pool mint identity changed after route selection")
        data=_fetch(rpc,[pool])[pool]["data"][0]
        raw=base64.b64decode(data,validate=True)
    extras=[pool,*mints]
    evidence={}
    if venue=="orca":
        state=header_state if header_state is not None else fetch_orca(rpc,pool)
        adaptive_fee=state["tick_spacing"]!=state["fee_tier_index_seed"]
        oracle_observation=None
        if canonical_orca_tick_arrays and reuse_authenticated_header:
            from arb.whirlpool_preflight import read_oracle_observation
            oracle_observation=read_oracle_observation(rpc,pool,adaptive_fee=adaptive_fee)
            oracle=oracle_observation["oracle"]
        else:
            oracle=verify_oracle(rpc,pool,adaptive_fee=adaptive_fee)
        if type(directional_only)is not bool:
            raise ValueError("invalid directional source fixture policy")
        if directional_only:
            # The source-bound multi-hop leg has an exact input mint.
            # Request only the three accounts its signed Whirlpool
            # instruction will actually use. An absent *required*
            # directional array remains a hard capture failure.
            a_to_b=mints[0]==state["token_mint_a"]
            if canonical_orca_tick_arrays:
                from arb.whirlpool_ticks import canonical_swap_array_addresses
                arrays=set(canonical_swap_array_addresses(pool,state["tick_current_index"],
                                                           state["tick_spacing"],a_to_b))
            else:
                arrays=set(select_tick_arrays(pool,state["tick_current_index"],
                                              state["tick_spacing"],a_to_b))
        else:
            # Paired historical fixtures can exercise both route directions.
            arrays=set()
            for forward in (True,False):
                arrays.update(select_tick_arrays(pool,state["tick_current_index"],
                                                  state["tick_spacing"],forward))
        extras += [state["token_vault_a"],state["token_vault_b"],*sorted(arrays)]
        # Non-adaptive Whirlpool oracles may not exist on chain.
        # getAccountInfo permits a null optional oracle; strict _fetch does not.
        if oracle_observation is None:
            present=call(rpc,"getAccountInfo",[oracle,{"encoding":"base64"}])["value"] is not None
        else:
            present=oracle_observation["present"]
        if present:
            extras.append(oracle)
        evidence={"oracle":oracle,"tick_arrays":sorted(arrays)}
        if oracle_observation is not None:
            evidence["single_read_oracle_preflight"]=oracle_observation
        if canonical_orca_tick_arrays:
            from arb.whirlpool_ticks import CANONICAL_SWAP_ARRAY_POLICY
            evidence["orca_tick_array_policy"]=CANONICAL_SWAP_ARRAY_POLICY
    elif venue=="meteora_damm_v2":
        state=header_state if header_state is not None else decode_damm(raw)
        extras += [state["token_a_vault"],state["token_b_vault"]]
    elif venue=="raydium_cpmm":
        state=header_state if header_state is not None else decode_cpmm(raw)
        extras += [state["token_0_vault"],state["token_1_vault"],
                   state["amm_config"],state["observation"]]
    elif venue=="meteora_dlmm":
        state=header_state if header_state is not None else decode_dlmm(raw)
        if directional_only:
            # Derive direction and active index from the SAME authenticated
            # pair bytes as the chosen route. Preflight's separate pair/PDA
            # reads can observe different pool clocks and falsely reject
            # the real active array. Here the contextual fixture rechecks
            # all array identities AND the pair's active index before use.
            from arb.meteora_dlmm_bin_preflight import (
                active_bin_array_index,verify_pool_oracle)
            active=active_bin_array_index(state["active_id"])
            try:
                if bitmap_dlmm:
                    from arb.meteora_dlmm_bin_preflight import inspect_initialized_bitmap_path
                    source_direction=inspect_initialized_bitmap_path(
                        rpc,pool,input_is_x=mints[0]==state["token_x_mint"],
                        **({"max_arrays":dlmm_bitmap_array_budget} if dlmm_bitmap_array_budget!=8 else {}),
                        **({"linked_oracle":state["oracle"]} if reuse_authenticated_header else {}))
                    if source_direction["active_bin_array_index"]!=active:
                        raise ValueError("DLMM active index shifted during bitmap preflight")
                else:
                    source_direction=inspect_directional_bin_arrays(
                        rpc,pool,active,input_is_x=mints[0]==state["token_x_mint"])
            except ValueError as exc:
                if bitmap_dlmm or str(exc)!="DLMM active directional bin array absent":
                    raise
                # The source fork may disagree between an eight-PDA batch
                # and an independently queried active PDA. Never substitute
                # an absent array: fall back ONLY to the old read-only,
                # owner/index/parent/oracle-authenticated three-array check.
                # A signed 3005 remains a failed route, not recovered proof.
                legacy=check_active_bin_array(rpc,pool)
                if (legacy.get("status")!="ACTIVE_BIN_ARRAY_AUTHENTICATED"
                        or legacy.get("active_bin_array_index")!=active):
                    raise ValueError(
                        "DLMM active array absent in directional and legacy "
                        "source reads") from exc
                source_direction=None
                bins=[v["pda"] for v in legacy["neighboring_bin_arrays"]
                      if v.get("authenticated")]
                preflight=dict(legacy,
                    directional_fallback_status="AUTHENTICATED_LEGACY_THREE_ARRAYS",
                    signed_simulation_verified=False)
            else:
                oracle_proof=source_direction.get("batched_oracle_observation")
                if oracle_proof is None:
                    oracle_proof=verify_pool_oracle(rpc,state["oracle"])
                bins=source_direction["bin_arrays"]
                preflight={"status":("DIRECTIONAL_SOURCE_BITMAP_PATH_AUTHENTICATED" if bitmap_dlmm
                                    else "DIRECTIONAL_SOURCE_ACTIVE_ARRAY_AUTHENTICATED"),
                           "active_bin_id":state["active_id"],
                           "active_bin_array_index":active,
                           "active_bin_array_pda":(bins[0] if not bitmap_dlmm or
                               source_direction["initialized_indexes"][0]==active else None),
                           "oracle_evidence":oracle_proof,
                           "source_context_slot":source_direction["source_context_slot"],
                           "swap_instruction_supported":False,
                           "atomic_simulation_verified":False}
        else:
            preflight=check_active_bin_array(rpc,pool)
            if preflight.get("status")!="ACTIVE_BIN_ARRAY_AUTHENTICATED":
                raise ValueError("DLMM bins not authenticated: "+str({
                    "pool":pool,
                    "status":preflight.get("status"),
                    "active_bin_array_index":preflight.get("active_bin_array_index"),
                    "active_bin_array_pda":preflight.get("active_bin_array_pda"),
                }))
            source_direction=None
            bins=[v["pda"] for v in preflight["neighboring_bin_arrays"]
                  if v.get("authenticated")]
        extras += [state["reserve_x"],state["reserve_y"],state["oracle"],*bins]
        evidence={"bin_preflight":preflight,"bin_arrays":bins,
                  "directional_bin_source":source_direction,
                  "active_bin_array_index":preflight["active_bin_array_index"]}
    elif venue=="raydium_clmm":
        from arb.raydium_clmm_ticks import inspect,inspect_extended
        state=header_state if header_state is not None else __import__("arb.raydium_clmm",fromlist=["decode"]).decode(raw)
        extras += [state["token_vault_0"],state["token_vault_1"],
                   state["amm_config"],state["observation_key"]]
        directions={}
        extended=None
        if mints[0] not in (state["token_mint_0"],state["token_mint_1"]):
            raise ValueError("CLMM source direction mint mismatch")
        selected_directions=(mints[0]==state["token_mint_0"],) if directional_only else (True,False)
        for zero_for_one in selected_directions:
            try:
                result=inspect(rpc,pool,zero_for_one=zero_for_one)
            except ValueError as exc:
                if not directional_only or str(exc) not in (
                        "CLMM tick bitmap extension required",
                        "no initialized CLMM tick array in default bitmap direction"):
                    raise
                # Only the actual input direction needs the extended fallback.
                if zero_for_one!=(mints[0]==state["token_mint_0"]):
                    continue
                extended=inspect_extended(rpc,pool,zero_for_one)
                direction="0_to_1" if zero_for_one else "1_to_0"
                directions[direction]=extended["ordered_arrays"]
                extras.extend([extended["address"],*extended["ordered_arrays"]])
                continue
            # Raydium accepts one to five authenticated tick arrays. Do not
            # require three when the source pool only has a shorter contiguous
            # initialized prefix. The signed fork still proves swap execution.
            contiguous=[]
            for item in result["tick_arrays"]:
                if not item["validated"]:
                    break
                contiguous.append(item["address"])
            if contiguous:
                direction="0_to_1" if zero_for_one else "1_to_0"
                directions[direction]=contiguous
                extras.extend(contiguous)
        if not directions:
            raise ValueError("no authenticated CLMM tick array direction")
        evidence={"tick_arrays_by_direction":directions}
        if directional_only:
            evidence["directional_source_policy"]="CLMM_EXACT_INPUT_DIRECTION_V1"
        if extended is not None:
            evidence["extended_tick_source"]=extended
    elif venue=="raydium_amm_v4":
        from arb.raydium_amm_v4_preflight import verify_pool_market
        from arb.raydium_amm_v4 import decode
        state=header_state if header_state is not None else decode(raw)
        preflight=verify_pool_market(rpc,pool,state)
        extras += [state["base_vault"],state["quote_vault"],
                   state["open_orders"],state["market_id"],
                   state["target_orders"]]
        from arb.raydium_amm_v4_preflight import authenticate_swap_market
        roles=authenticate_swap_market(rpc,pool,state)
        extras.extend(roles["market_role_addresses"])
        evidence={"market_preflight":preflight,**roles}
    elif venue=="pumpswap":
        from arb.pumpswap_global_config import ADDRESS as CONFIG
        from arb.pumpswap_fee_account import authenticated_address
        state=header_state if header_state is not None else decode_pump(raw)
        # Fetch authenticated pool + fee configuration and derive stable
        # protocol/creator destinations with the existing PumpSwap resolver.
        from arb.pumpswap_pool import verify as verify_pump
        from arb.pumpswap_account_resolver import resolve
        from solders.keypair import Keypair
        verified=verify_pump(rpc,pool,state)
        recipient=verified["global_config"]["protocol_fee_recipients"][0]
        # Ephemeral user keys are substituted at offline signing time.
        placeholder=str(Keypair().pubkey())
        derived=resolve(verified,placeholder,placeholder,placeholder,recipient)
        extras += [state["base_vault"],state["quote_vault"],CONFIG,
                   authenticated_address()[0]]
        # Many fee/creator/volume accounts are optional during execution.
        # Capture existent source accounts, never fabricate source data.
        from arb.pumpswap_global_config import authenticated_buyback_wallets
        config_raw=base64.b64decode(_fetch(rpc,[CONFIG])[CONFIG]["data"][0],validate=True)
        wallets=authenticated_buyback_wallets(config_raw)
        protocol_candidates=pumpswap_protocol_recipient_candidates(verified,placeholder)
        optional,buyback_ata,preflight=pumpswap_optional_source_accounts(
            rpc,derived,wallets,state["quote_mint"],protocol_candidates=protocol_candidates)
        if preflight["selected_protocol_recipient"] is not None:
            recipient=preflight["selected_protocol_recipient"]
        extras.extend(optional.values())
        extras.append(buyback_ata)
        evidence={"verified_pool":verified,
                  "buyback_fee_recipient":buyback_ata,
                  "protocol_fee_recipient":recipient,
                  "optional_source_preflight":preflight,
                  "derived_source_accounts":optional}
    else:
        raise ValueError("unsupported fixture venue")
    # The multihop caller can reuse this freshly authenticated preliminary
    # proof rather than repeat snapshot() and its companion RPCs. No pool
    # bytes or account inventory from the proof replace the final read.
    evidence["preliminary_pool_authentication"]=authenticated
    return list(dict.fromkeys(extras)),evidence

def export(rpc,readiness,route_index,output,*,batch=BATCH_10):
    local_rpc_only(rpc)
    if type(route_index) is not int or not 0<=route_index<len(batch):
        raise ValueError("route index outside first ten")
    if readiness.get("source")!="READ_ONLY_MAINNET_BACKED_SURFPOOL":
        raise ValueError("not an authenticated source-fork report")
    route=batch[route_index]
    rows=readiness.get("route_candidates")
    if not isinstance(rows,list) or len(rows)!=len(batch):
        raise ValueError("read-only source route candidates missing")
    target=rows[route_index]
    if (target.get("first_venue"),target.get("second_venue"))!=route:
        raise ValueError("candidate direction mismatch")
    choices=target.get("authenticated_pool_pair_candidates")
    if not isinstance(choices,list) or not choices:
        raise ValueError("no authenticated compatible source-fork pools for route")
    choice=choices[0]
    first,second=route
    addresses=[]
    leg_evidence={}
    mints=choice["mint_pair"]
    for venue,pool in ((first,choice["first_pool"]),(second,choice["second_pool"])):
        extras,proof=venue_accounts(rpc,venue,pool,mints)
        addresses.extend(extras)
        leg_evidence[venue]={"pool":pool,**proof}
    addresses=list(dict.fromkeys(addresses))
    if len(addresses)>64:
        raise ValueError("overlarge paired fixture account inventory")
    accounts=_fetch(rpc,addresses)
    if any(v is None for v in accounts.values()):
        raise ValueError("required authenticated account unavailable")
    # PumpSwap uses the separately deployed pump_fees program as an
    # executable account. Copy its authenticated ELF as well, not merely
    # the PumpSwap AMM executable.
    executable_programs={PROGRAMS[first],PROGRAMS[second]}
    if "pumpswap" in (first,second):
        from arb.pumpswap_fee_account import PROGRAM as FEE_PROGRAM
        executable_programs.add(FEE_PROGRAM)
    accounts.update(program_data_accounts(rpc,executable_programs))
    # One contextual RPC response covers the entire selected non-program
    # state inventory, not just the two pool accounts. Verify byte-for-byte
    # agreement with the independently preflighted accounts before retaining
    # any timestamp. Programs and upgradeable ELF were fetched separately.
    contextual=call(rpc,"getMultipleAccounts",[
        addresses,{"encoding":"base64","commitment":"confirmed"}])
    state_slot=contextual.get("context",{}).get("slot")
    state_values=contextual.get("value")
    if (type(state_slot)is not int or state_slot<0 or
        not isinstance(state_values,list) or len(state_values)!=len(addresses)):
        raise ValueError("missing contextual companion-account snapshot")
    for address,value in zip(addresses,state_values):
        if not isinstance(value,dict) or value!=accounts[address]:
            raise ValueError("contextual companion accounts differ from authenticated inventory")
    paired_slot=state_slot
    output_data={"source":"READ_ONLY_MAINNET_BACKED_SURFPOOL",
                 "first_venue":first,"second_venue":second,
                 "paired_pool_observed_slot":paired_slot,
                 "state_accounts_observed_slot":state_slot,
                 "state_account_count":len(addresses),
                 "state_account_addresses":addresses,
                 "state_account_manifest_sha256":digest(accounts,addresses,state_slot),
                 "full_source_snapshot_slot":None,
                 "route_mints":[mints[0],mints[1],mints[0]],
                 "first_pool":choice["first_pool"],"second_pool":choice["second_pool"],
                 "leg_evidence":leg_evidence,"accounts":accounts,
                 "signed_atomic_simulation_verified":False,
                 "actionable":False,"live_execution_approved":False,"broadcast":False}
    Path(output).write_text(json.dumps(output_data))
    return {"status":"AUTHENTICATED_DUAL_PROGRAM_SOURCE_FIXTURE",
            "first_venue":first,"second_venue":second,
            "account_count":len(accounts),"broadcast":False}


def export_three_venue(rpc,readiness,route_index,output):
    """Capture three genuine source pools and all dependent accounts in one context.

    This extends fixture capture only; transaction construction still belongs
    to the existing universal 2-6-leg coordinator, never a parallel engine.
    """
    local_rpc_only(rpc)
    from arb.next_ten_fork_pool_probe import authenticated_distinct_venue_triangles,select_distinct_triangle_coverage
    if readiness.get("source")!="READ_ONLY_MAINNET_BACKED_SURFPOOL":
        raise ValueError("unsupported source provenance")
    if type(route_index)is not int or route_index<0:
        raise ValueError("invalid authenticated triangle index")
    pools=readiness.get("authenticated_pools")
    candidates=select_distinct_triangle_coverage(authenticated_distinct_venue_triangles(pools,limit=100),maximum=30)
    if route_index>=len(candidates):
        raise ValueError("three-distinct-venue route candidate unavailable")
    candidate=candidates[route_index]
    venues=candidate["route_venues"]
    addresses_by_leg=candidate["route_pool_addresses"]
    mints=candidate["route_mints"]
    if (len(venues)!=len(addresses_by_leg)!=3 or len(set(venues))!=3
            or len(set(addresses_by_leg))!=3 or len(set(mints[:3]))!=3
            or mints[0]!=mints[-1]):
        raise ValueError("invalid three-venue closed candidate")
    accounts_to_fetch=[]
    evidence=[]
    for i,(venue,pool) in enumerate(zip(venues,addresses_by_leg)):
        # Re-authenticate each pool against upstream-backed local RPC.
        proof=snapshot(rpc,pool,venue)
        if (proof.get("authenticated") is not True or
                type(proof.get("slot")) is not int or proof["slot"]<0 or
                set(proof["mints"])!={mints[i],mints[i+1]}):
            raise ValueError("triangle source candidate changed before export")
        extras,leg_proof=venue_accounts(rpc,venue,pool,mints[i:i+2])
        accounts_to_fetch.extend(extras)
        evidence.append({"venue":venue,"pool":pool,**leg_proof})
    addresses=list(dict.fromkeys(accounts_to_fetch))
    if not addresses or len(addresses)>128:
        raise ValueError("three-pool state inventory outside bound")
    # One contextual getMultipleAccounts call attests all non-program data.
    contextual=call(rpc,"getMultipleAccounts",[
        addresses,{"encoding":"base64","commitment":"confirmed"}])
    slot=contextual.get("context",{}).get("slot")
    values=contextual.get("value")
    if (type(slot)is not int or slot<0 or not isinstance(values,list)
            or len(values)!=len(addresses)
            or any(not isinstance(value,dict) for value in values)):
        raise ValueError("contextual three-pool account inventory incomplete")
    accounts=dict(zip(addresses,values))
    from arb.next_ten_fork_pool_probe import DECODERS,MINT_KEYS
    for i,(venue,pool) in enumerate(zip(venues,addresses_by_leg)):
        entry=accounts[pool]
        if entry.get("owner")!=PROGRAMS[venue] or entry.get("executable") is not False:
            raise ValueError("contextual third-venue pool owner changed")
        encoded=entry.get("data")
        if not isinstance(encoded,list) or len(encoded)!=2 or encoded[1]!="base64":
            raise ValueError("contextual third-venue pool bytes missing")
        state=DECODERS[venue](base64.b64decode(encoded[0],validate=True))
        if set(state[k] for k in MINT_KEYS[venue])!={mints[i],mints[i+1]}:
            raise ValueError("contextual third-venue pool mint topology changed")
    programs={PROGRAMS[v] for v in venues}
    if "pumpswap" in venues:
        from arb.pumpswap_fee_account import PROGRAM as FEE_PROGRAM
        programs.add(FEE_PROGRAM)
    accounts.update(program_data_accounts(rpc,programs))
    if len(accounts)<=len(addresses):
        raise ValueError("authenticated executable program data missing")
    report={
        "source":"READ_ONLY_MAINNET_BACKED_SURFPOOL",
        "fixture_kind":"THREE_DISTINCT_VENUE_CLOSED_ROUTE",
        "route_venues":venues,"route_pool_addresses":addresses_by_leg,
        "route_mints":mints,"leg_evidence_by_index":evidence,
        "source_candidate_slots":candidate["source_slots"],
        "state_accounts_observed_slot":slot,
        "state_account_count":len(addresses),
        "state_account_addresses":addresses,
        "state_account_manifest_sha256":digest(accounts,addresses,slot),
        "full_source_snapshot_slot":None,
        "accounts":accounts,
        "signed_atomic_simulation_verified":False,
        "rollback_failure_case_verified":False,
        "actionable":False,"live_execution_approved":False,"broadcast":False}
    from arb.source_snapshot_manifest import verify
    verify(report)
    Path(output).write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
    return {"status":"AUTHENTICATED_THREE_VENUE_SOURCE_FIXTURE",
            "route_venues":venues,"state_account_count":len(addresses),
            "signed_atomic_simulation_verified":False,"broadcast":False}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--rpc",default="http://127.0.0.1:8899")
    p.add_argument("--triangle-index",type=int)
    p.add_argument("--triangle-output")
    p.add_argument("--readiness",required=True)
    p.add_argument("--output-dir")
    p.add_argument("--batch",choices=("first","next","remaining","non-v4"),default="first")
    p.add_argument("--only-venue",choices=("raydium_amm_v4",))
    args=p.parse_args()
    if args.triangle_index is not None:
        if not args.triangle_output:
            p.error("--triangle-output required with --triangle-index")
        ready=json.loads(Path(args.readiness).read_text())
        Path(args.triangle_output).parent.mkdir(parents=True,exist_ok=True)
        print(json.dumps(export_three_venue(args.rpc,ready,args.triangle_index,
                                           args.triangle_output)))
        return
    if not args.output_dir:
        p.error("--output-dir required without --triangle-index")
    root=Path(args.output_dir)
    root.mkdir(parents=True,exist_ok=True)
    ready=json.loads(Path(args.readiness).read_text())
    reports=[]
    selected=tuple(pair for pair in route_batch(args.batch) if not args.only_venue or args.only_venue in pair)
    for index,(first,second) in enumerate(selected):
        try:
            reports.append(export(args.rpc,ready,index,
                                  root/(first+"__"+second+".json"),batch=selected))
        except (ValueError,KeyError,TypeError) as exc:
            reports.append({"status":"SOURCE_FIXTURE_BLOCKED","first_venue":first,
                            "second_venue":second,"reason":str(exc)[:200],
                            "broadcast":False})
    summary={"status":"READ_ONLY_PAIRED_FIXTURE_EXPORT",
             "routes":reports,"exported":sum(x["status"]=="AUTHENTICATED_DUAL_PROGRAM_SOURCE_FIXTURE" for x in reports),
             "actionable":False,"live_execution_approved":False,"broadcast":False}
    (root/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
    print(json.dumps({"exported":summary["exported"],"target":len(selected),"broadcast":False}))
if __name__=="__main__":
    main()
