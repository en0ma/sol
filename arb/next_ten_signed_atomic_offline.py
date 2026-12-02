"""Genuinely signed two-instruction isolated Surfpool attempts for ten routes.

Only source-fork authenticated accounts/programs are hydrated; only ephemeral
signer accounts are fabricated. This runner never broadcasts and treats all
failures as unverified. Neither fixtures nor simulation attempts earn credit.
"""
import argparse
import base64
import json
import os
from pathlib import Path
from solders.pubkey import Pubkey
from solders.keypair import Keypair
from solders.transaction import Transaction
from solders.hash import Hash
from arb.rpc import call
from arb.damm_cpmm_atomic_offline import (_pool,_fetch,_simulate,_post,
    _cpi_intermediate_flow,LOADER,SAFETY)
from arb.next_ten_fork_pool_probe import PROGRAMS,DECODERS,MINT_KEYS
from arb.next_ten_atomic_routes import BATCH_10,route_batch
from arb.orca_swap_v2_offline_provision import token_account_bytes
from arb.token_vaults import TOKEN_PROGRAM,decode_token_account
from arb.pumpswap_local_simulation import local_rpc_only
from arb.atomic_graph_coordinator import compile_route, compile_adaptive_route, signed_packet, simulation_decision

SYSTEM="11111111111111111111111111111111"

def top_level_events(logs, venues):
    import re
    stack=[]
    events=[]
    starts=re.compile(r"^Program (\S+) invoke \[(\d+)\]$")
    ends=re.compile(r"^Program (\S+) (success|failed:.*)$")
    for line in logs:
        if not isinstance(line,str):
            return []
        start=starts.fullmatch(line)
        if start:
            program,depth=start.group(1),int(start.group(2))
            if depth!=len(stack)+1:
                return []
            stack.append(program)
            if depth==1 and program in venues:
                events.append([program,"invoke"])
            continue
        end=ends.fullmatch(line)
        if end:
            if not stack or stack[-1]!=end.group(1):
                return []
            depth=len(stack)
            stack.pop()
            if depth==1 and end.group(1) in venues:
                events.append([end.group(1),"success" if end.group(2)=="success" else "failed"])
    return events if not stack else []

def hydrate(rpc, fixture, *, program_cache=None, batch=BATCH_10):
    local_rpc_only(rpc)
    if (os.environ.get("SURFPOOL_EXPLICITLY_OFFLINE")!="1"
            or os.environ.get("SOLANA_SOURCE_RPC_URL")):
        raise ValueError("isolated Surfpool explicit offline gate required")
    if fixture.get("source")!="READ_ONLY_MAINNET_BACKED_SURFPOOL":
        raise ValueError("untrusted source fixture")
    if fixture.get("fixture_kind")=="AUTHENTICATED_FEE_CONVERSION_SOURCE_PATH":
        raise ValueError("quote-only fee source must never be hydrated")
    triangle=fixture.get("fixture_kind") in (
        "THREE_DISTINCT_VENUE_CLOSED_ROUTE",
        "AUTHENTICATED_FOUR_TO_SIX_HOP_SOURCE_ROUTE")
    if triangle:
        route=fixture.get("route_venues")
        expected=3 if fixture["fixture_kind"]=="THREE_DISTINCT_VENUE_CLOSED_ROUTE" else None
        if (not isinstance(route,list) or
                (len(route)!=3 and expected==3) or
                (not 2<=len(route)<=6 and expected is None) or
                (len(set(route))!=3 and expected==3) or
                any(v not in PROGRAMS for v in route)):
            raise ValueError("invalid authenticated multihop source fixture")
    else:
        route=(fixture.get("first_venue"),fixture.get("second_venue"))
        if route not in batch:
            raise ValueError("non-batch ordered pair")
    # New contextual fixtures are checked before any hydration/write.
    # Older fixtures remain legacy atomic evidence only, not M5 provenance.
    if "state_account_manifest_sha256" in fixture:
        from arb.source_snapshot_manifest import verify
        verify(fixture)
    if "direct_upstream_capture" in fixture:
        from arb.shadow_upstream_market import verify_direct_capture
        if os.environ.get("SURFPOOL_DATASOURCE_RPC_URL") or verify_direct_capture(fixture) is None:
            raise ValueError("direct upstream fixture requires independently checked disconnected hydration")
    programs={PROGRAMS[v] for v in route}
    if "pumpswap" in route:
        from arb.pumpswap_fee_account import PROGRAM as FEE_PROGRAM
        programs.add(FEE_PROGRAM)
    accounts=fixture["accounts"]
    program_data={}
    # Validate every executable + ELF before making any local writes.
    for program in programs:
        info=accounts[program]
        raw=base64.b64decode(info["data"][0],validate=True)
        if info["owner"]!=LOADER or info.get("executable") is not True or raw[:4]!=bytes([2,0,0,0]):
            raise ValueError("invalid captured executable")
        address=str(Pubkey.from_bytes(raw[4:36]))
        pd=accounts[address]
        binary=base64.b64decode(pd["data"][0],validate=True)
        if pd["owner"]!=LOADER or binary[:4]!=bytes([3,0,0,0]) or binary[45:49]!=bytes([127,69,76,70]):
            raise ValueError("invalid authenticated program ELF")
        program_data[program]=(address,binary[45:])
    skip=programs|{v[0] for v in program_data.values()}
    for address,account in accounts.items():
        if address in skip:
            continue
        encoded=account["data"]
        if (not isinstance(encoded,list) or len(encoded)!=2 or encoded[1]!="base64"
                or not isinstance(account.get("lamports"),int)):
            raise ValueError("malformed authenticated fork account")
        call(rpc,"surfnet_setAccount",[address,{
            "lamports":account["lamports"],
            "data":base64.b64decode(encoded[0],validate=True).hex(),
            "owner":account["owner"],"executable":account["executable"]}])
    # Source program ELF binaries are immutable within this offline snapshot.
    # Avoid uploading the same multi-megabyte program for every directed pair.
    import hashlib
    for program,(_,elf) in program_data.items():
        digest=hashlib.sha256(elf).hexdigest()
        if program_cache is not None and program_cache.get(program)==digest:
            continue
        for offset in range(0,len(elf),16384):
            call(rpc,"surfnet_writeProgram",[program,elf[offset:offset+16384].hex(),offset])
        if program_cache is not None:
            program_cache[program]=digest


def clmm_direction_evidence(state,mint_in,directional,source_accounts):
    """Select only source-snapshotted tick arrays for the signed mint direction."""
    if mint_in==state["token_mint_0"]:
        key="0_to_1"
    elif mint_in==state["token_mint_1"]:
        key="1_to_0"
    else:
        raise ValueError("CLMM signed input mint mismatches pool")
    arrays=directional.get(key) if isinstance(directional,dict) else None
    if not isinstance(arrays,list) or not 1<=len(arrays)<=5 or len(set(arrays))!=len(arrays):
        raise ValueError("CLMM directional authenticated contiguous tick arrays missing")
    if not isinstance(source_accounts,dict) or any(x not in source_accounts for x in arrays):
        raise ValueError("CLMM directional arrays absent from authenticated source fixture")
    return {"tick_arrays":arrays,"tick_arrays_authenticated":True}

def preflight_first_leg_output(rpc,ix1,signer,keys,mints,owner,before):
    """Plan the final atomic second input from a signed isolated first leg."""
    local_rpc_only(rpc)
    blockhash=Hash.from_string(call(rpc,"getLatestBlockhash")["value"]["blockhash"])
    tx=Transaction.new_signed_with_payer([ix1],signer.pubkey(),[signer],blockhash)
    tx.verify()
    simulation,_=_simulate(rpc,tx,keys)
    if simulation.get("err") is not None:
        raise ValueError("signed isolated first leg failed: "+str(simulation["err"])[:160])
    accounts=simulation.get("accounts")
    if not isinstance(accounts,list) or len(accounts)!=3:
        raise ValueError("standalone signed SPL post accounts missing")
    values=[]
    for i,entry in enumerate(accounts):
        # A standalone first-leg transaction need not load its future
        # terminal token account. Surfpool may return null for that unused
        # address; the separately checked persistent before-snapshot must
        # remain unchanged. Input and intermediate accounts are mandatory.
        if i==2 and entry is None:
            values.append(before[i])
            continue
        if not isinstance(entry,dict) or entry.get("owner")!=TOKEN_PROGRAM:
            raise ValueError("standalone signed SPL owner mismatch")
        raw=entry.get("data")
        if not isinstance(raw,list) or len(raw)!=2 or raw[1]!="base64":
            raise ValueError("standalone signed SPL encoding missing")
        token=decode_token_account(base64.b64decode(raw[0],validate=True))
        if token["mint"]!=mints[i] or token["authority"]!=owner:
            raise ValueError("standalone signed SPL identity mismatch")
        values.append(token["amount_base_units"])
    output=values[1]-before[1]
    if not (type(output)is int and 0<output<2**64 and values[0]<before[0]
            and values[2]==before[2]):
        raise ValueError("standalone signed first-leg SPL output invalid")
    if _post(rpc,keys,mints,owner)!=before:
        raise ValueError("standalone simulation mutated fork balances")
    return {"planned_second_input":output,
            "standalone_compute_units":simulation.get("unitsConsumed"),
            "standalone_signed":True,**SAFETY}

def authenticate_captured_pumpswap_fee_recipient(fixture,proof,addresses,quote_mint):
    """Recheck fresh optional recipient selection against final source bytes.

    Historical fixtures predate this metadata; their original runtime meta
    validation remains unchanged. New captures must bind the selected ATA
    to the resolver and its token authority before the signer is used.
    """
    preflight=proof.get("optional_source_preflight") or {}
    policy=preflight.get("protocol_recipient_selection")
    if policy is None:
        return
    from arb.next_ten_pair_fixture_export import authenticate_pumpswap_fee_token
    name="protocol_fee_recipient_token_account"
    recipient=addresses.get("protocol_fee_recipient")
    address=addresses.get(name)
    if (policy!="SOURCE_CONFIG_ORDER_AUTHENTICATED_ATA"
            or preflight.get("selected_protocol_recipient")!=recipient
            or preflight.get("selected_protocol_ata")!=address
            or (proof.get("derived_source_accounts") or {}).get(name)!=address
            or address not in fixture["state_account_addresses"]
            or not authenticate_pumpswap_fee_token(fixture["accounts"].get(address),
                mint=quote_mint,authority=recipient)):
        raise ValueError("PumpSwap source protocol fee recipient token account not authenticated")


def authenticate_pumpswap_runtime_metas(rpc, required, accounts, *, rpc_lookup=None):
    """Verify every existing source account and prove an ephemeral user PDA absent.

    Absent user_volume_accumulator is only a *fork state observation*. It is
    not an account initialization receipt. Runtime simulation and independent
    CPI/SPL/rollback verification must still succeed for acceptance.
    """
    if not isinstance(required,list) or not isinstance(accounts,dict):
        raise ValueError("PumpSwap source meta inventory invalid")
    if rpc_lookup is None:
        from arb.rpc import call as rpc_lookup
    ephemeral={"user","user_base_token_account","user_quote_token_account",
               "system_program","associated_token_program",
               "base_token_program","quote_token_program",
               "event_authority","program","fee_program",
               "coin_creator_vault_authority","protocol_fee_recipient"}
    missing_user_volume=[]
    for meta in required:
        if not isinstance(meta,dict) or not isinstance(meta.get("name"),str) or not isinstance(meta.get("address"),str):
            raise ValueError("malformed PumpSwap account meta")
        name,address=meta["name"],meta["address"]
        if name in ephemeral:
            continue
        if address in accounts:
            continue
        if name=="user_volume_accumulator":
            response=rpc_lookup(rpc,"getAccountInfo",[
                address,{"encoding":"base64","commitment":"confirmed"}])
            if not isinstance(response,dict) or "value" not in response or response["value"] is not None:
                raise ValueError("PumpSwap user volume PDA lacks fork absence proof")
            missing_user_volume.append(address)
            continue
        raise ValueError("PumpSwap source account not authenticated: "+name)
    return {"uninitialized_user_volume_pda_fork_absence_verified":missing_user_volume,
            "uninitialized_user_volume_pda_runtime_initialized_verified":False}


def run(rpc,fixture,*,amount_in=100000000,amount_intermediate=1000,program_cache=None,batch=BATCH_10,
        adaptive_cpmm_v4=False, adaptive_all_venues=False, adaptive_three_hop=False, adaptive_hops=None,
        retain_legacy_audit_evidence=False):
    local_rpc_only(rpc)
    if any(type(n)is not int or not 0<n<2**64 for n in (amount_in,amount_intermediate)):
        raise ValueError("invalid atomic amounts")
    if adaptive_hops is not None:
        if type(adaptive_hops)is not int or not 3<=adaptive_hops<=6:
            raise ValueError("adaptive hops must be 3-6")
        if adaptive_three_hop or adaptive_cpmm_v4 or adaptive_all_venues:
            raise ValueError("select exactly one adaptive execution mode")
    trial_hops=adaptive_hops if adaptive_hops is not None else (3 if adaptive_three_hop else None)
    if trial_hops is not None and {fixture.get("first_venue"),fixture.get("second_venue")}!={"raydium_cpmm","raydium_amm_v4"}:
        raise ValueError("three-hop signed trial needs CPMM/v4 authenticated source")
    if adaptive_three_hop and (adaptive_cpmm_v4 or adaptive_all_venues):
        raise ValueError("three-hop trial independent from two-hop mode")
    if adaptive_cpmm_v4 and adaptive_all_venues:
        raise ValueError("choose one adaptive research mode")
    adaptive_enabled=adaptive_cpmm_v4 or adaptive_all_venues
    if adaptive_cpmm_v4 and {fixture.get("first_venue"),fixture.get("second_venue")}!={"raydium_cpmm","raydium_amm_v4"}:
        raise ValueError("adaptive amount research only supports CPMM and AMM v4")
    hydrate(rpc,fixture,program_cache=program_cache,batch=batch)
    hydration_readback=None
    if "state_account_manifest_sha256" in fixture:
        from arb.hydrated_fork_state_audit import verify_hydrated_state
        hydration_readback=verify_hydrated_state(rpc,fixture)
    first,second=fixture["first_venue"],fixture["second_venue"]
    mints=list(fixture["route_mints"])
    if (len(mints)!=3 or mints[0]!=mints[2] or mints[0]==mints[1]):
        raise ValueError("invalid closed token route")
    if trial_hops is not None:
        mints=[mints[0] if i%2==0 else mints[1] for i in range(trial_hops+1)]
    legs=[(first,fixture["first_pool"]),(second,fixture["second_pool"])]
    states=[]
    for venue,pool in legs:
        state=_pool(rpc,pool,PROGRAMS[venue],DECODERS[venue])
        if set(state[k] for k in MINT_KEYS[venue])!=set(mints[:2]):
            raise ValueError("hydrated pool mints changed")
        states.append(state)
    signer=Keypair()
    owner=str(signer.pubkey())
    keys=[str(Keypair().pubkey()) for _ in range(len(mints))]
    call(rpc,"surfnet_setAccount",[owner,{"lamports":1000000000,
        "data":"","owner":SYSTEM,"executable":False}])
    for i,(key,mint) in enumerate(zip(keys,mints)):
        call(rpc,"surfnet_setAccount",[key,{
            "lamports":2039280,
            "data":token_account_bytes(mint,owner,amount_in if i==0 else 0).hex(),
            "owner":TOKEN_PROGRAM,"executable":False}])
    before=_post(rpc,keys,mints,owner)
    if before!=[amount_in]+[0]*(len(mints)-1):
        raise ValueError("ephemeral funding mismatch")
    evidence=fixture["leg_evidence"]
    if "pumpswap" in (first,second):
        from arb.pumpswap_account_resolver import resolve as resolve_pump
        from arb.pumpswap_pool import verify as verify_pump
        pump_idx=0 if first=="pumpswap" else 1
        pump_state=states[pump_idx]
        pump_pool=legs[pump_idx][1]
        proof=evidence["pumpswap"]
        actual=verify_pump(rpc,pump_pool,pump_state)
        source_verified=proof.get("verified_pool")
        if (not isinstance(source_verified,dict) or
                source_verified.get("address")!=pump_pool or
                source_verified.get("base_mint")!=actual.get("base_mint") or
                source_verified.get("quote_mint")!=actual.get("quote_mint") or
                source_verified.get("global_config")!=actual.get("global_config") or
                source_verified.get("fee_config")!=actual.get("fee_config")):
            raise ValueError("hydrated PumpSwap authentication diverged from source")
        recipient=proof["protocol_fee_recipient"]
        base=pump_state["base_mint"]
        user_base=keys[0 if mints[0]==base else 1]
        user_quote=keys[0 if mints[0]==pump_state["quote_mint"] else 1]
        # Pool may appear on the second leg, whose terminal account is a
        # different SPL address carrying the same starting mint.
        if pump_idx==1:
            user_base=keys[1 if mints[1]==base else 2]
            user_quote=keys[1 if mints[1]==pump_state["quote_mint"] else 2]
        addresses=resolve_pump(actual,owner,user_base,user_quote,recipient)
        authenticate_captured_pumpswap_fee_recipient(fixture,proof,addresses,pump_state["quote_mint"])
        from arb.pumpswap_account_metas import account_metas
        direction=("sell" if mints[pump_idx]==base else "buy_exact_quote_in")
        required=account_metas(direction,addresses)["metas"]
        derived_metas=authenticate_pumpswap_runtime_metas(
            rpc,required,fixture["accounts"])
        proof["account_addresses"]=addresses
        proof["account_addresses_authenticated"]=True
        proof.update(derived_metas)
        buyback=proof.get("buyback_fee_recipient")
        if not isinstance(buyback,str) or buyback not in fixture["accounts"]:
            raise ValueError("PumpSwap V2 authenticated buyback ATA missing")
        addresses["buyback_fee_recipient"]=buyback
        addresses["buyback_fee_recipient_authenticated"]=True
    # Bind source-authenticated CLMM arrays to the actual mint direction.
    # A pool-level union of arrays is not sufficient: the signed builder
    # must receive arrays from the intended exact-input direction only.
    for leg_index,(venue,pool) in enumerate(legs):
        if venue=="raydium_clmm":
            directional=evidence[venue].get("tick_arrays_by_direction")
            evidence[venue].update(clmm_direction_evidence(
                states[leg_index],mints[leg_index],
                directional,fixture["accounts"]))
    graph=[{"venue":first,"pool":legs[0][1],
            "input_mint":mints[0],"output_mint":mints[1]},
           {"venue":second,"pool":legs[1][1],
            "input_mint":mints[1],"output_mint":mints[2]}]
    state_map={(first,legs[0][1]):states[0],(second,legs[1][1]):states[1]}
    proof_map={(first,legs[0][1]):evidence[first],
               (second,legs[1][1]):evidence[second]}
    # Aligned SPL accounts retain distinct input and terminal token accounts
    # even though their mint identities are the same.
    if trial_hops is not None:
        from arb.atomic_graph_coordinator import simulate_adaptive_n_leg_offline
        from arb.venue_swap_adapter import build_leg
        route=[dict(graph[i%2],input_mint=mints[i],output_mint=mints[i+1]) for i in range(trial_hops)]
        def negative(instructions,amounts):
            index=trial_hops-1
            venue,pool=legs[index%2]
            last=build_leg(venue,pool,states[index%2],evidence[venue],owner,
                keys[index],keys[index+1],mints[index],mints[index+1],
                amounts[index],2**64-1)
            return list(instructions[:-1])+[last]
        output=simulate_adaptive_n_leg_offline(
            rpc,route,mints,state_map,proof_map,owner,keys,amount_in,None,
            signer,negative_instructions=negative,require_closed=False)
        output.update(first_venue=first,second_venue=second,
                      route_venues=[legs[i%2][0] for i in range(trial_hops)],
                      route_pool_addresses=[legs[i%2][1] for i in range(trial_hops)],
                      route_mints=mints,source_snapshot_slot=None,
                      execution_environment="ISOLATED_SURFPOOL_OFFLINE",
                      quote_accuracy_verified=False,**SAFETY)
        return output
    adaptive_plan=None
    if adaptive_enabled:
        def observed_first_leg(i,leg,n):
            # Signed standalone observation. The coordinator uses this for
            # the next input; the final leg requires no fabricated observation.
            standalone_first=compile_route(graph,mints,state_map,proof_map,
                owner,keys,[amount_in,amount_intermediate],[1,1])[0]
            measured=preflight_first_leg_output(
                rpc,standalone_first,signer,keys,mints,owner,before)
            return {"signed_offline_observed":measured["standalone_signed"],
                    "output_base_units":measured["planned_second_input"],
                    "compute_units":measured["standalone_compute_units"]}
        assembled=compile_adaptive_route(
            graph,mints,state_map,proof_map,owner,keys,amount_in,observed_first_leg)
        ix1,ix2=assembled["instructions"]
        amount_intermediate=assembled["amounts"][1]
        observation=assembled["observations"][0]
        adaptive_plan={"planned_second_input":amount_intermediate,
                       "standalone_signed":True,
                       "standalone_compute_units":observation.get("compute_units"),
                       "planner_status":assembled["status"]}
    else:
        ix1,ix2=compile_route(graph,mints,state_map,proof_map,owner,keys,
                              [amount_in,amount_intermediate],[amount_intermediate,1])
    from arb.atomic_graph_coordinator import sign_atomic_offline
    tx,lookup,check=sign_atomic_offline(
        rpc,[ix1,ix2],signer,programs=[PROGRAMS[first],PROGRAMS[second]],
        intermediate=keys[1])
    if retain_legacy_audit_evidence:
        from arb.next_ten_fork_pool_probe import source_clock
        execution_clock_before=source_clock(rpc)
    positive,packet=_simulate(rpc,tx,keys)
    if retain_legacy_audit_evidence:
        execution_clock_after=source_clock(rpc)
    result={"status":"POSITIVE_SIGNED_ATOMIC_FAILED" if positive.get("err") else "POSITIVE_PENDING_CPI_CHECK",
            "first_venue":first,"second_venue":second,
            "execution_environment":"ISOLATED_SURFPOOL_OFFLINE",
            "signed_transaction_verified":True,
            "transaction_signature":str(tx.signatures[0]),
            "signed_packet_bytes":packet,
            "declared_first_leg_input_base_units":amount_in,
            "declared_second_leg_input_base_units":amount_intermediate,
            "declared_first_leg_minimum_output_base_units":amount_intermediate,
            "declared_second_leg_minimum_output_base_units":1,
            "adaptive_cpmm_v4_amount_planning":adaptive_plan,
            "adaptive_second_input_verified_against_atomic_output":False,
            "route_mints":mints,
            "route_pool_addresses":[legs[0][1],legs[1][1]],
            "source_snapshot_slot":None,  # Fork readback != source mainnet attestation.
            "hydrated_fork_state_readback":hydration_readback,
            "paired_pool_observed_slot":fixture.get("paired_pool_observed_slot"),
            "state_accounts_observed_slot":fixture.get("state_accounts_observed_slot"),
            "state_account_count":fixture.get("state_account_count"),
            "state_account_manifest_sha256":fixture.get("state_account_manifest_sha256"),
            "quote_accuracy_verified":False,
            "positive_logs":positive.get("logs") or [],
            "positive_error":str(positive.get("err")),
            "positive_units_consumed":positive.get("unitsConsumed"),
            "positive_failure_diagnostic":positive.get("err") if positive.get("err") is not None else None,
            "instruction_order_verified":check["instruction_order_verified"],
            "signed_atomic_simulation_verified":False,
            "intermediate_intra_transaction_consumption_verified":False,
            "rollback_failure_case_verified":False,
            "failed_at_second_instruction_after_successful_first":False,
            **SAFETY}
    if positive.get("err") is not None:
        return result
    expected=[[PROGRAMS[first],"invoke"],[PROGRAMS[first],"success"],
              [PROGRAMS[second],"invoke"],[PROGRAMS[second],"success"]]
    events=top_level_events(positive.get("logs") or [],{PROGRAMS[first],PROGRAMS[second]})
    result["positive_top_level_venues"]=[first,second] if events==expected else []
    if events!=expected:
        result["status"]="POSITIVE_PROGRAM_ORDER_NOT_VERIFIED"
        return result
    flow=_cpi_intermediate_flow(tx,positive,keys[1],amount_intermediate,lookup=lookup)
    if flow is None:
        result["status"]="INTERMEDIATE_SPL_CPI_NOT_VERIFIED"
        return result
    posted=positive.get("accounts")
    if not isinstance(posted,list) or len(posted)!=3:
        result["status"]="POSITIVE_SPL_ACCOUNTS_MISSING"
        return result
    amounts=[]
    for i,entry in enumerate(posted):
        if not isinstance(entry,dict) or entry.get("owner")!=TOKEN_PROGRAM:
            raise ValueError("untrusted simulated SPL account")
        token=decode_token_account(base64.b64decode(entry["data"][0],validate=True))
        if token["mint"]!=mints[i] or token["authority"]!=owner:
            raise ValueError("simulated SPL token identity mismatch")
        amounts.append(token["amount_base_units"])
    if not (amounts[0]<before[0] and amounts[2]>0 and
            amounts[1]==flow["first_leg_intermediate_received_base_units"]-amount_intermediate):
        result["status"]="POST_SWAP_BALANCE_RECONCILIATION_FAILED"
        return result
    result["adaptive_second_input_verified_against_atomic_output"]=(
        adaptive_plan is not None and
        flow["first_leg_intermediate_received_base_units"]==amount_intermediate)
    result.update(flow,positive_post_balances_base_units=amounts,
                  initial_balances_base_units=before,
                  signed_intermediate_surplus_base_units=amounts[1],
                  signed_second_leg_consumes_full_first_output=(amounts[1]==0))
    if _post(rpc,keys,mints,owner)!=before:
        raise ValueError("simulation mutated persistent source balances")
    from arb.venue_swap_adapter import build_leg
    ix2_bad=build_leg(second,legs[1][1],states[1],evidence[second],owner,
                      keys[1],keys[2],mints[1],mints[2],amount_intermediate,2**64-1)
    bad,bad_lookup,bad_check=sign_atomic_offline(
        rpc,[ix1,ix2_bad],signer,programs=[PROGRAMS[first],PROGRAMS[second]],
        intermediate=keys[1],lookup=lookup,recent_blockhash=tx.message.recent_blockhash)
    if bad_lookup is not lookup or bad_check["instruction_order_verified"] is not True:
        raise ValueError("negative control changed authenticated transaction account mapping")
    failed,_=_simulate(rpc,bad,keys)
    error=failed.get("err")
    bad_events=top_level_events(failed.get("logs") or [],{PROGRAMS[first],PROGRAMS[second]})
    required=[[PROGRAMS[first],"invoke"],[PROGRAMS[first],"success"],
              [PROGRAMS[second],"invoke"],[PROGRAMS[second],"failed"]]
    failed_index=(error.get("InstructionError",[None])[0]
                  if isinstance(error,dict) else None)
    persistent=_post(rpc,keys,mints,owner)
    rollback=(failed_index==1 and bad_events==required and persistent==before)
    if retain_legacy_audit_evidence and lookup is None:
        # Only ephemeral isolated simulation packets, no private key or broadcast.
        result["legacy_pair_audit_evidence"] = {
            "positive_packet_base64": base64.b64encode(bytes(tx)).decode(),
            "negative_packet_base64": base64.b64encode(bytes(bad)).decode(),
            "ephemeral_token_accounts": keys, "ephemeral_authority": owner,
            "positive_response": positive, "negative_response": failed,
            "persistent_before": before, "persistent_after_negative": persistent,
            "positive_clock_before": execution_clock_before,
            "positive_clock_after": execution_clock_after,
        }
    result.update(negative_logs=failed.get("logs") or [],
                  negative_error=str(error),
                  negative_persistent_balances_base_units=persistent,
                  negative_top_level_venues=[first,second] if bad_events==required else [],
                  second_leg_failure_instruction_index=failed_index,
                  failed_at_second_instruction_after_successful_first=rollback,
                  intermediate_intra_transaction_consumption_verified=True,
                  rollback_failure_case_verified=rollback,
                  signed_atomic_simulation_verified=rollback,
                  status="SIGNED_ATOMIC_AND_ROLLBACK_VERIFIED" if rollback
                         else "SECOND_LEG_ATOMIC_ABORT_NOT_VERIFIED")
    return result


def run_three_venue(rpc,fixture,*,amount_in=100_000_000,program_cache=None):
    """Three distinct real source pools through the existing signed N-leg engine."""
    from arb.atomic_graph_coordinator import simulate_adaptive_n_leg_offline
    from arb.venue_swap_adapter import build_leg
    from arb.source_snapshot_manifest import verify
    local_rpc_only(rpc)
    if (fixture.get("fixture_kind")!="THREE_DISTINCT_VENUE_CLOSED_ROUTE" or
            fixture.get("source")!="READ_ONLY_MAINNET_BACKED_SURFPOOL"):
        raise ValueError("authenticated three-venue fixture required")
    verify(fixture)
    venues=fixture.get("route_venues")
    pools=fixture.get("route_pool_addresses")
    mints=fixture.get("route_mints")
    proofs=fixture.get("leg_evidence_by_index")
    if (not all(isinstance(x,list) for x in (venues,pools,mints,proofs))
            or len(venues)!=len(pools)!=len(proofs)!=3 or len(mints)!=4
            or len(set(venues))!=3 or len(set(pools))!=3
            or len(set(mints[:3]))!=3 or mints[-1]!=mints[0]
            or any(v not in PROGRAMS for v in venues)
            or type(amount_in)is not int or not 0<amount_in<2**64):
        raise ValueError("invalid three-venue route topology or amount")
    if any(not isinstance(proof,dict) or proof.get("venue")!=venues[i]
           or proof.get("pool")!=pools[i] for i,proof in enumerate(proofs)):
        raise ValueError("three-venue source leg evidence identity mismatch")
    hydrate(rpc,fixture,program_cache=program_cache)
    from arb.hydrated_fork_state_audit import verify_hydrated_state
    readback=verify_hydrated_state(rpc,fixture)
    states={}
    evidence={}
    route=[]
    for i,(venue,pool) in enumerate(zip(venues,pools)):
        state=_pool(rpc,pool,PROGRAMS[venue],DECODERS[venue])
        if set(state[k] for k in MINT_KEYS[venue])!={mints[i],mints[i+1]}:
            raise ValueError("hydrated third-venue pool mint identity changed")
        proof=dict(proofs[i])
        if venue=="raydium_clmm":
            proof.update(clmm_direction_evidence(
                state,mints[i],proof.get("tick_arrays_by_direction"),fixture["accounts"]))
        if venue=="pumpswap":
            raise ValueError("three-venue PumpSwap requires source account resolver integration")
        states[(venue,pool)]=state
        evidence[(venue,pool)]=proof
        route.append({"venue":venue,"pool":pool,
                      "input_mint":mints[i],"output_mint":mints[i+1]})
    signer=Keypair()
    owner=str(signer.pubkey())
    keys=[str(Keypair().pubkey()) for _ in mints]
    call(rpc,"surfnet_setAccount",[owner,{"lamports":1_000_000_000,
        "data":"","owner":SYSTEM,"executable":False}])
    for i,(key,mint) in enumerate(zip(keys,mints)):
        call(rpc,"surfnet_setAccount",[key,{"lamports":2_039_280,
            "data":token_account_bytes(mint,owner,amount_in if i==0 else 0).hex(),
            "owner":TOKEN_PROGRAM,"executable":False}])
    if _post(rpc,keys,mints,owner)!=[amount_in,0,0,0]:
        raise ValueError("three-venue ephemeral SPL initial snapshot mismatch")
    def negative(instructions,amounts):
        ix=build_leg(venues[-1],pools[-1],states[(venues[-1],pools[-1])],
                     evidence[(venues[-1],pools[-1])],owner,
                     keys[-2],keys[-1],mints[-2],mints[-1],
                     amounts[-1],2**64-1)
        return list(instructions[:-1])+[ix]
    # Consume the actual admitted registry, not a fixture-synthesized pool
    # collection. Builder states and signed prefix observers remain unchanged.
    from arb.atomic_graph_coordinator import coordinate_registered_cycle_offline
    registered=json.loads(Path("arb/pool_registry.json").read_text())
    if "raydium_amm_v4" in venues:
        # AMM v4 is experimental and deliberately outside the six admitted
        # venues; preserve its historical isolated signed research runner.
        receipt=simulate_adaptive_n_leg_offline(
            rpc,route,mints,states,evidence,owner,keys,amount_in,None,signer,
            negative_instructions=negative,require_closed=True)
    else:
        wrapped=coordinate_registered_cycle_offline(
            rpc,registered,{"start_mint":mints[0],"legs":route},
            states,evidence,owner,keys,amount_in,signer,
            negative_instructions=negative)
        receipt=wrapped["signed_receipt"]
        receipt["registered_coordinator_signed_economics"]=wrapped.get("observed_signed_economics")
    receipt.update(route_venues=venues,route_pool_addresses=pools,route_mints=mints,
        fixture_kind=fixture["fixture_kind"],
        source_snapshot_slot=None,
        state_accounts_observed_slot=fixture["state_accounts_observed_slot"],
        state_account_manifest_sha256=fixture["state_account_manifest_sha256"],
        hydrated_fork_state_readback=readback,
        execution_environment="ISOLATED_SURFPOOL_OFFLINE",
        independently_validated_quote_samples=0,**SAFETY)
    return receipt


def run_four_to_six_venue(rpc,fixture,*,amount_in=100_000,program_cache=None,
                          ephemeral_source_registry=False,retain_audit_evidence=False,
                          contextual_clock_replay=False,contextual_clock_selector=None):
    """Actually hydrate, construct, sign and simulate an authenticated 2–6-hop route.

    Reuse the existing 2–6-hop adaptive signer and independent CPI/rollback
    verifier. The result is experimental and never authorizes broadcasting.
    An unsupported venue builder returns a concrete failure receipt.
    """
    from arb.atomic_graph_coordinator import simulate_adaptive_n_leg_offline,SignedPrefixFailure
    if type(contextual_clock_replay) is not bool or (contextual_clock_replay and not retain_audit_evidence):
        raise ValueError("contextual Clock replay requires retained signed audit evidence")
    if contextual_clock_selector is not None and (not callable(contextual_clock_selector)
            or contextual_clock_replay or not retain_audit_evidence):
        raise ValueError("contextual Clock selector requires exclusive retained signing evidence")
    if contextual_clock_replay:
        from arb.dlmm_offline_clock import contextual_replay_target
        contextual_replay_target(fixture)
    from arb.venue_swap_adapter import build_leg
    from arb.source_snapshot_manifest import verify
    local_rpc_only(rpc)
    if (fixture.get("fixture_kind")!="AUTHENTICATED_FOUR_TO_SIX_HOP_SOURCE_ROUTE"
            or fixture.get("source")!="READ_ONLY_MAINNET_BACKED_SURFPOOL"
            or any(fixture.get(k) is not False for k in SAFETY)):
        raise ValueError("safe authenticated four-to-six-hop source fixture required")
    verify(fixture)
    venues=fixture.get("route_venues")
    pools=fixture.get("route_pool_addresses")
    mints=fixture.get("route_mints")
    proofs=fixture.get("leg_evidence_by_index")
    if (not isinstance(venues,list) or not isinstance(pools,list)
            or not isinstance(mints,list) or not isinstance(proofs,list)
            or not 2<=len(venues)<=6 or len(pools)!=len(venues)
            or len(proofs)!=len(venues) or len(mints)!=len(venues)+1
            or len(set(pools))!=len(pools) or mints[0]!=mints[-1]
            or any(v not in PROGRAMS for v in venues)
            or type(amount_in)is not int or not 0<amount_in<2**64):
        raise ValueError("invalid four-to-six-hop source route topology")
    if any(not isinstance(proof,dict) or proof.get("venue")!=venues[i]
           or proof.get("pool")!=pools[i] for i,proof in enumerate(proofs)):
        raise ValueError("four-to-six-hop source evidence identity mismatch")
    # Hydration reuses the same full verified source inventory as the accepted
    # three-leg runner. Only temporary user accounts and signer are synthetic.
    hydrate(rpc,fixture,program_cache=program_cache)
    from arb.hydrated_fork_state_audit import verify_hydrated_state
    readback=verify_hydrated_state(rpc,fixture)
    from arb.whirlpool_ticks import verify_sparse_tick_offline
    sparse_readback=verify_sparse_tick_offline(rpc,fixture)
    states={}
    evidence={}
    route=[]
    for i,(venue,pool) in enumerate(zip(venues,pools)):
        state=_pool(rpc,pool,PROGRAMS[venue],DECODERS[venue])
        if set(state[k] for k in MINT_KEYS[venue])!={mints[i],mints[i+1]}:
            raise ValueError("hydrated four-to-six-hop pool mint changed")
        proof=dict(proofs[i])
        # Four-hop source capture wraps venue_accounts evidence inside
        # "auxiliary"; flatten only the authenticated source-derived fields.
        aux=proof.pop("auxiliary",None)
        if not isinstance(aux,dict):
            raise ValueError("four-to-six-hop source venue builder evidence missing")
        proof.update(aux)
        if venue=="meteora_dlmm":
            from arb.meteora_dlmm_bin_preflight import (
                verified_bitmap_extension_address,verify_initialized_bitmap_snapshot,
                BITMAP_PATH_MODE)
            # These flags are derived here, never trusted from source metadata.
            proof.pop("authenticated_bitmap_extension",None)
            proof.pop("bitmap_path_reauthenticated",None)
            extension=verified_bitmap_extension_address(pool,proof,fixture)
            if extension is not None:
                proof["authenticated_bitmap_extension"]=extension
            directional=proof.get("directional_bin_source")
            if isinstance(directional,dict) and directional.get("mode")==BITMAP_PATH_MODE:
                if (proof.get("bitmap_extension_source") is None
                        or directional.get("bitmap_extension_address")!=extension
                        or pool not in fixture["state_account_addresses"]
                        or directional.get("input_is_x") is not (mints[i]==state["token_x_mint"])
                        or any(a not in fixture["state_account_addresses"]
                               for a in directional.get("bin_arrays",[]))):
                    raise ValueError("DLMM bitmap source direction or manifest mismatch")
                verify_initialized_bitmap_snapshot(pool,directional,fixture["accounts"])
                proof["bitmap_path_reauthenticated"]=True
        if venue=="raydium_clmm":
            proof.update(clmm_direction_evidence(
                state,mints[i],proof.get("tick_arrays_by_direction"),fixture["accounts"]))
            from arb.raydium_clmm_ticks import verify_captured_direction
            extension,_=verify_captured_direction(pool,mints[i],proof,fixture)
            if extension is not None:
                proof["authenticated_clmm_bitmap_extension"]=extension
        states[(venue,pool)]=state
        evidence[(venue,pool)]=proof
        route.append({"venue":venue,"pool":pool,
                      "input_mint":mints[i],"output_mint":mints[i+1]})
    signer=Keypair()
    owner=str(signer.pubkey())
    keys=[str(Keypair().pubkey()) for _ in mints]
    call(rpc,"surfnet_setAccount",[owner,{"lamports":1_000_000_000,
        "data":"","owner":SYSTEM,"executable":False}])
    for i,(key,mint) in enumerate(zip(keys,mints)):
        call(rpc,"surfnet_setAccount",[key,{"lamports":2_039_280,
            "data":token_account_bytes(mint,owner,amount_in if i==0 else 0).hex(),
            "owner":TOKEN_PROGRAM,"executable":False}])
    before=_post(rpc,keys,mints,owner)
    if before!=[amount_in]+[0]*len(venues):
        raise ValueError("four-to-six-hop source user token initialization inconsistent")
    # Reuse the authenticated two-leg PumpSwap runtime-account preparation.
    # Pool source evidence is stable; signer/temporary SPL account PDAs are not.
    for i,(venue,pool) in enumerate(zip(venues,pools)):
        if venue!="pumpswap":
            continue
        from arb.pumpswap_account_resolver import resolve as resolve_pump
        from arb.pumpswap_pool import verify as verify_pump
        from arb.pumpswap_account_metas import account_metas
        proof=evidence[(venue,pool)]
        actual=verify_pump(rpc,pool,states[(venue,pool)])
        source_verified=proof.get("verified_pool")
        if (not isinstance(source_verified,dict)
                or source_verified.get("address")!=pool
                or source_verified.get("base_mint")!=actual.get("base_mint")
                or source_verified.get("quote_mint")!=actual.get("quote_mint")
                or source_verified.get("global_config")!=actual.get("global_config")
                or source_verified.get("fee_config")!=actual.get("fee_config")):
            raise ValueError("hydrated PumpSwap authentication diverged from source")
        base=states[(venue,pool)]["base_mint"]
        quote=states[(venue,pool)]["quote_mint"]
        user_base=keys[i] if mints[i]==base else keys[i+1]
        user_quote=keys[i] if mints[i]==quote else keys[i+1]
        recipient=proof.get("protocol_fee_recipient")
        addresses=resolve_pump(actual,owner,user_base,user_quote,recipient)
        authenticate_captured_pumpswap_fee_recipient(fixture,proof,addresses,quote)
        direction="sell" if mints[i]==base else "buy_exact_quote_in"
        required=account_metas(direction,addresses)["metas"]
        proof.update(authenticate_pumpswap_runtime_metas(
            rpc,required,fixture["accounts"]))
        buyback=proof.get("buyback_fee_recipient")
        if not isinstance(buyback,str) or buyback not in fixture["accounts"]:
            raise ValueError("PumpSwap V2 authenticated buyback ATA missing")
        addresses["buyback_fee_recipient"]=buyback
        addresses["buyback_fee_recipient_authenticated"]=True
        proof["account_addresses"]=addresses
        proof["account_addresses_authenticated"]=True
    def negative(instructions,amounts):
        last=len(venues)-1
        bad=build_leg(venues[last],pools[last],states[(venues[last],pools[last])],
            evidence[(venues[last],pools[last])],owner,
            keys[-2],keys[-1],mints[-2],mints[-1],amounts[-1],2**64-1)
        return list(instructions[:-1])+[bad]
    # Orca's fee manager uses Clock::get(). Freeze real Surfpool Clock while
    # the isolated signed positive and rollback negative packets are executed.
    # This is Surfpool's documented surfnet_pauseClock cheatcode, NOT a stubbed
    # account or a fabricated timestamp.
    freeze_clock="orca" in venues or contextual_clock_replay or contextual_clock_selector is not None
    clock_replay=None
    if freeze_clock:
        call(rpc,"surfnet_pauseClock",[])
    try:
        if contextual_clock_selector is not None:
            contextual_clock_replay=contextual_clock_selector()
            if type(contextual_clock_replay) is not bool:
                raise ValueError("contextual signing selector must return a boolean")
        if contextual_clock_replay:
            from arb.dlmm_offline_clock import align_contextual_replay_clock
            clock_replay=align_contextual_replay_clock(rpc,fixture)
        # Capture the actual fork Clock across the genuine signed CPI/SPL
        # operation. Wall-clock time is not the source of truth for adaptive fees.
        orca_clock_before=orca_clock_after=None
        if "orca" in venues:
            from arb.orca_fork_clock import fork_clock,stable_orca_fork_clock
            try:
                orca_clock_before=fork_clock(rpc)
            except (ValueError,TypeError,KeyError) as exc:
                orca_clock_before={"status":"ORCA_FORK_CLOCK_UNAVAILABLE",
                                   "reason":str(exc)[:200],**SAFETY}
        # The same admitted registry is now the routing authority for genuine
        # 4-6 hop signed/rollback validation, using the existing hydrator.
        from arb.atomic_graph_coordinator import coordinate_registered_cycle_offline
        if "raydium_amm_v4" in venues:
            # The registered six-venue coordinator intentionally excludes AMM
            # v4. Reuse the already implemented SEVEN-venue signed N-leg
            # simulator, as the three-venue source runner already does.
            # It is a source-coverage experiment, not registry promotion.
            receipt=simulate_adaptive_n_leg_offline(
                rpc,route,mints,states,evidence,owner,keys,amount_in,None,
                signer,negative_instructions=negative,require_closed=True,
                retain_audit_evidence=retain_audit_evidence)
            receipt["coordinator_registry_mode"]="AMM_V4_ISOLATED_SOURCE_RUNNER"
        else:
            registered=json.loads(Path("arb/pool_registry.json").read_text())
            if ephemeral_source_registry is True:
                # This route was independently captured from original pool
                # bytes and read back after hydrating an isolated fork. Its
                # transient registry is scoped to this one offline signing
                # attempt; NEVER write or promote a pool_registry.json entry.
                if (not isinstance(readback,dict)
                    or readback.get("status")!="HYDRATED_FORK_ACCOUNT_BYTES_MATCH"
                    or readback.get("captured_source_slot")!=fixture["state_accounts_observed_slot"]
                    or type(readback.get("accounts_checked")) is not int
                    or readback["accounts_checked"]<len(venues)):
                    raise ValueError("ephemeral registry requires exact original source readback")
                registered={"pools":[{"venue":venue,"address":pool,
                                      "mints":[mints[i],mints[i+1]]}
                                     for i,(venue,pool) in enumerate(zip(venues,pools))]}
            wrapped=coordinate_registered_cycle_offline(
                rpc,registered,{"start_mint":mints[0],"legs":route},
                states,evidence,owner,keys,amount_in,signer,
                negative_instructions=negative,retain_audit_evidence=retain_audit_evidence)
            receipt=wrapped["signed_receipt"]
            receipt["coordinator_registry_mode"]=(
                "EPHEMERAL_SOURCE_ONLY_NOT_PERSISTENTLY_PROMOTED"
                if ephemeral_source_registry is True else "PERSISTENT_REGISTERED_POOLS")
            receipt["registered_coordinator_signed_economics"]=wrapped.get("observed_signed_economics")
        if "orca" in venues:
            try:
                orca_clock_after=fork_clock(rpc)
                if orca_clock_before.get("clock_source")=="ISOLATED_SURFPOOL_CLOCK_SYSVAR":
                    receipt["orca_fork_clock_evidence"]=stable_orca_fork_clock(
                        orca_clock_before,orca_clock_after)
                else:
                    receipt["orca_fork_clock_evidence"]=orca_clock_before
            except (ValueError,TypeError,KeyError) as exc:
                receipt["orca_fork_clock_evidence"]={
                    "status":"ORCA_FORK_CLOCK_UNAVAILABLE",
                    "reason":str(exc)[:200],**SAFETY}
    except SignedPrefixFailure as exc:
        exc.packet.update(route_venues=venues,route_pool_addresses=pools,route_mints=mints,
            state_accounts_observed_slot=fixture["state_accounts_observed_slot"],
            state_account_manifest_sha256=fixture["state_account_manifest_sha256"],
            execution_environment="ISOLATED_SURFPOOL_OFFLINE")
        raise
    finally:
        if freeze_clock:
            call(rpc,"surfnet_resumeClock",[])
    if clock_replay is not None:
        receipt["contextual_clock_replay"]=clock_replay
        if receipt.get("signed_atomic_simulation_verified") is True:
            from arb.dlmm_offline_clock import audit_contextual_replay_clock
            audit_contextual_replay_clock(fixture,receipt)
    receipt.update(route_venues=venues,route_pool_addresses=pools,route_mints=mints,
        fixture_kind=fixture["fixture_kind"],
        source_snapshot_slot=None,
        state_accounts_observed_slot=fixture["state_accounts_observed_slot"],
        state_account_manifest_sha256=fixture["state_account_manifest_sha256"],
        hydrated_fork_state_readback=readback,
        execution_environment="ISOLATED_SURFPOOL_OFFLINE",
        sparse_whirlpool_offline_readback=sparse_readback,
        independently_validated_quote_samples=0,**SAFETY)
    if receipt.get("positive_post_balances_base_units") is not None:
        from arb.m5_signed_start_mint_economics import signed_net_economics
        receipt["signed_start_mint_economics"]=signed_net_economics(
            receipt,start_mint=mints[0],
            source_slot=fixture["state_accounts_observed_slot"])
    return receipt

def run_four_to_six_size_sweep(rpc,fixture,*,amounts,program_cache=None):
    """Try several genuine signed atomics against one authenticated fork fixture.

    Re-hydrate source state on every amount attempt; a failed simulation
    cannot poison later trials. Program ELF cache is safe across attempts
    because the on-chain ELF digest is tied to the captured source account.
    """
    if (not isinstance(amounts,(list,tuple)) or not 1<=len(amounts)<=8 or
            len(set(amounts))!=len(amounts) or
            any(type(a)is not int or not 0<a<2**64 for a in amounts)):
        raise ValueError("1 to 8 distinct positive isolated input amounts required")
    attempts=[]
    cache={} if program_cache is None else program_cache
    for amount in amounts:
        result={"status":"SIGNED_SIZE_TRIAL_BLOCKED",
                "signed_atomic_simulation_verified":False,**SAFETY}
        try:
            result=run_four_to_six_venue(rpc,fixture,amount_in=amount,
                program_cache=cache)
        except (ValueError,TypeError,KeyError,RuntimeError,OSError) as exc:
            result.update(error_class=type(exc).__name__,
                diagnostic=str(exc)[:500])
        if any(result.get(k) is not False for k in SAFETY):
            raise ValueError("unsafe local source signed size result")
        attempts.append({"input_base_units":amount,"receipt":result})
    verified=[a for a in attempts if (
        a["receipt"].get("signed_atomic_simulation_verified") is True and
        a["receipt"].get("rollback_failure_case_verified") is True and
        a["receipt"].get("signed_cpi_per_leg_verified") is True and
        a["receipt"].get("status")=="SIGNED_N_LEG_ATOMIC_AND_ROLLBACK_VERIFIED")]
    return {"status":"SIGNED_MULTISIZE_SOURCE_OFFLINE_TRIALS",
        "attempts":attempts,"attempt_count":len(attempts),
        "atomic_and_rollback_receipt_count":len(verified),
        "selected_receipt":verified[0]["receipt"] if verified else None,
        "independently_audited_receipt_count":0,**SAFETY}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--fixture-dir")
    p.add_argument("--three-venue-fixture")
    p.add_argument("--four-to-six-venue-fixture")
    p.add_argument("--four-to-six-amounts",default="10000,100000,1000000")
    p.add_argument("--output-dir",required=True)
    p.add_argument("--batch",choices=("first","next","remaining","non-v4"),default="first")
    p.add_argument("--shard-index",type=int,default=0)
    p.add_argument("--shard-count",type=int,default=1)
    p.add_argument("--only-venue",choices=("raydium_amm_v4",))
    p.add_argument("--adaptive-cpmm-v4",action="store_true")
    p.add_argument("--adaptive-all-venues",action="store_true")
    p.add_argument("--adaptive-three-hop",action="store_true")
    p.add_argument("--adaptive-hops",type=int,choices=(3,4,5,6))
    p.add_argument("--only-cpmm-v4",action="store_true")
    args=p.parse_args()
    local_rpc_only("http://127.0.0.1:8899")
    root=Path(args.output_dir)
    root.mkdir(parents=True,exist_ok=True)
    if args.four_to_six_venue_fixture:
        path=Path(args.four_to_six_venue_fixture)
        out={"status":"FOUR_TO_SIX_SIGNED_EXECUTION_BLOCKED",
             "signed_atomic_simulation_verified":False,**SAFETY}
        (root/"four-to-six-venue.json").write_text(json.dumps(out,indent=2)+"\n")
        try:
            amounts=tuple(int(a) for a in args.four_to_six_amounts.split(","))
            report=run_four_to_six_size_sweep(
                "http://127.0.0.1:8899",json.loads(path.read_text()),
                amounts=amounts,program_cache={})
            for attempt in report["attempts"]:
                (root/("signed-size-"+str(attempt["input_base_units"])+".json")).write_text(
                    json.dumps(attempt["receipt"],indent=2)+"\n")
            (root/"four-to-six-signed-size-sweep.json").write_text(
                json.dumps({k:v for k,v in report.items() if k!="attempts"},
                           indent=2)+"\n")
            out=report["selected_receipt"] or report["attempts"][0]["receipt"]
        except Exception as exc:
            out.update(error_class=type(exc).__name__,diagnostic=str(exc)[:500])
        (root/"four-to-six-venue.json").write_text(json.dumps(out,indent=2)+"\n")
        print(json.dumps({"route":"four-to-six-venues","status":out["status"],
                          "broadcast":False}),flush=True)
        return
    if args.three_venue_fixture:
        path=Path(args.three_venue_fixture)
        result={"status":"THREE_VENUE_SIGNED_EXECUTION_BLOCKED",**SAFETY}
        (root/"three-venue.json").write_text(json.dumps(result,indent=2)+"\n")
        try:
            result=run_three_venue("http://127.0.0.1:8899",
                                   json.loads(path.read_text()),program_cache={})
        except Exception as exc:
            result.update(error_class=type(exc).__name__,diagnostic=str(exc)[:500])
        (root/"three-venue.json").write_text(json.dumps(result,indent=2)+"\n")
        print(json.dumps({"route":"three-distinct-venues","status":result["status"],
                          "broadcast":False}),flush=True)
        return
    if not args.fixture_dir:
        p.error("--fixture-dir required for pair trials")
    if not 1<=args.shard_count<=42 or not 0<=args.shard_index<args.shard_count:
        raise ValueError("invalid deterministic offline work shard")
    program_cache={}
    for index,(first,second) in enumerate(route_batch(args.batch)):
        if args.only_venue and args.only_venue not in (first,second):
            continue
        if args.only_cpmm_v4 and {first,second}!={"raydium_cpmm","raydium_amm_v4"}:
            continue
        if index%args.shard_count!=args.shard_index:
            continue
        name=first+"__"+second+".json"
        out={"status":"MISSING_AUTHENTICATED_SOURCE_FIXTURE",
             "first_venue":first,"second_venue":second,
             "signed_atomic_simulation_verified":False,**SAFETY}
        path=Path(args.fixture_dir)/name
        # Write a durable per-route receipt BEFORE any heavy local ELF
        # hydration; interrupted CI must not lose all diagnostic evidence.
        (root/name).write_text(json.dumps(out,indent=2)+"\n")
        print(json.dumps({"route":name,"status":"ATTEMPT_STARTED","broadcast":False}),flush=True)
        if path.is_file():
            try:
                out=run("http://127.0.0.1:8899",json.loads(path.read_text()),
                        program_cache=program_cache,batch=route_batch(args.batch),
                        adaptive_cpmm_v4=args.adaptive_cpmm_v4,
                        adaptive_all_venues=args.adaptive_all_venues,
                        adaptive_three_hop=args.adaptive_three_hop,
                        adaptive_hops=args.adaptive_hops)
            except Exception as exc:
                out.update(status="ISOLATED_SIGNED_ATOMIC_BLOCKED",
                           error_class=type(exc).__name__,diagnostic=str(exc)[:500])
        (root/name).write_text(json.dumps(out,indent=2)+"\n")
        print(json.dumps({"route":name,"status":out["status"],"broadcast":False}),flush=True)

if __name__=="__main__":
    main()
