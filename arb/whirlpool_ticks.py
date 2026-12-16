"""Read nearby Orca fixed tick-array PDAs from forked Surfpool JSON-RPC.

Missing arrays are reported, not fabricated. Dynamic tick arrays are not
decoded yet. This is prerequisite account inspection, NOT swap execution.
"""
import base64
import hashlib
import json
import os
from arb.rpc import call
from arb.orca_whirlpool import PROGRAM, fetch_pool, b58

ARRAY_TICKS = 88
FIXED_LEN = 9988
DISC = hashlib.sha256(b"account:TickArray").digest()[:8]


TICK_SIZE = 113  # initialized(1), net liquidity(16), gross(16), fee/reward growth(80)
TICK_HEADER = 12
MAX_TICK = 443636

def decode_fixed_ticks(raw, pool_address, expected_start, spacing):
    """Validate the full fixed-array layout and identify initialized ticks.

    This is structural evidence, not a quote or swap-readiness assertion.
    """
    if type(spacing) is not int or spacing<=0 or type(expected_start) is not int:
        raise ValueError("invalid tick-array parameters")
    if len(raw)!=FIXED_LEN or raw[:8]!=DISC:
        raise ValueError("unsupported tick array layout")
    start=int.from_bytes(raw[8:12],"little",signed=True)
    if start!=expected_start or b58(raw[-32:])!=pool_address:
        raise ValueError("tick array pool or start mismatch")
    ticks=[]
    for i in range(ARRAY_TICKS):
        offset=TICK_HEADER+i*TICK_SIZE
        initialized=raw[offset]
        if initialized not in (0,1):
            raise ValueError("invalid tick initialization flag")
        if not initialized:
            continue
        net=int.from_bytes(raw[offset+1:offset+17],"little",signed=True)
        gross=int.from_bytes(raw[offset+17:offset+33],"little")
        index=start+i*spacing
        if abs(index)>MAX_TICK or gross<=0 or abs(net)>gross:
            raise ValueError("invalid initialized tick liquidity or index")
        ticks.append({"tick_index":index,"liquidity_net":str(net),
                      "liquidity_gross":str(gross)})
    return ticks


DYNAMIC_DISC=hashlib.sha256(b"account:DynamicTickArray").digest()[:8]
DYNAMIC_MIN_LEN=148
DYNAMIC_MAX_LEN=10004

def decode_dynamic_ticks(raw,pool_address,expected_start,spacing):
    """Decode Orca's Borsh DynamicTickArray and cross-check all bitmap flags.

    Layout: discriminator(8), start(i32), whirlpool(32), bitmap(u128),
    then 88 Borsh enum tags (0 or 1); tag 1 carries 112-byte TickData.
    """
    if (type(spacing) is not int or spacing<=0 or
            type(expected_start) is not int or not isinstance(raw,bytes) or
            not DYNAMIC_MIN_LEN<=len(raw)<=DYNAMIC_MAX_LEN or
            raw[:8]!=DYNAMIC_DISC):
        raise ValueError("unsupported dynamic Orca tick array")
    start=int.from_bytes(raw[8:12],"little",signed=True)
    if start!=expected_start or b58(raw[12:44])!=pool_address:
        raise ValueError("dynamic array identity mismatch")
    bitmap=int.from_bytes(raw[44:60],"little")
    if bitmap>>ARRAY_TICKS:
        raise ValueError("dynamic bitmap exceeds 88 ticks")
    result=[]
    cursor=60
    for i in range(ARRAY_TICKS):
        if cursor>=len(raw):
            raise ValueError("truncated dynamic tick tags")
        tag=raw[cursor]
        cursor+=1
        if tag not in (0,1) or tag!=((bitmap>>i)&1):
            raise ValueError("dynamic bitmap and tick tags disagree")
        if tag:
            if cursor+112>len(raw):
                raise ValueError("truncated dynamic initialized tick")
            net=int.from_bytes(raw[cursor:cursor+16],"little",signed=True)
            gross=int.from_bytes(raw[cursor+16:cursor+32],"little")
            ix=start+i*spacing
            if abs(ix)>MAX_TICK or gross<=0 or abs(net)>gross:
                raise ValueError("invalid dynamic tick liquidity")
            result.append({"tick_index":ix,"liquidity_net":str(net),
                           "liquidity_gross":str(gross)})
            cursor+=112
    if cursor!=len(raw):
        raise ValueError("unexpected dynamic tick array trailing bytes")
    return result

def nearest_observed_ticks(decoded_arrays, current_tick, spacing):
    """Find observed initialized boundaries; missing arrays remain explicit gaps.

    Inputs are decoded fixed-array results from verified pool accounts. These
    tick indexes are *not* executable price quotes or proof of coverage beyond
    the fetched arrays.
    """
    if type(current_tick) is not int or type(spacing) is not int or spacing<=0:
        raise ValueError("invalid tick metadata")
    if not isinstance(decoded_arrays,list) or len(decoded_arrays)>9:
        raise ValueError("invalid tick array budget")
    seen=set()
    ticks=[]
    for entry in decoded_arrays:
        if not isinstance(entry,dict) or type(entry.get("start_tick")) is not int:
            raise ValueError("invalid decoded array")
        start=entry["start_tick"]
        if start in seen or start%(spacing*ARRAY_TICKS):
            raise ValueError("duplicate or unaligned array")
        seen.add(start)
        if entry.get("status")!="FIXED_VALID":
            continue
        for tick in entry.get("ticks",[]):
            ix=tick.get("tick_index") if isinstance(tick,dict) else None
            if type(ix) is not int or ix<start or ix>=start+spacing*ARRAY_TICKS or (ix-start)%spacing:
                raise ValueError("invalid initialized tick index")
            ticks.append(ix)
    below=[n for n in ticks if n<=current_tick]
    above=[n for n in ticks if n>current_tick]
    return {"nearest_initialized_below":max(below,default=None),
            "nearest_initialized_above":min(above,default=None),
            "arrays_examined":len(decoded_arrays),
            "arrays_valid":sum(a.get("status")=="FIXED_VALID" for a in decoded_arrays),
            "initialized_ticks_observed":len(ticks),
            "complete_liquidity_path":False,"executable_quote":False}


def directional_tick_observation(decoded_arrays, current_tick, spacing, direction):
    """Report the first observed initialized tick only across contiguous valid arrays.

    An initialized tick is a liquidity event, not necessarily the current tick
    boundary. Never infer an executable quote from this observation.
    """
    if direction not in ("a_to_b","b_to_a"):
        raise ValueError("invalid swap direction")
    if type(current_tick) is not int or type(spacing) is not int or spacing<=0:
        raise ValueError("invalid tick state")
    if not isinstance(decoded_arrays,list) or len(decoded_arrays)>9:
        raise ValueError("invalid tick array budget")
    span=ARRAY_TICKS*spacing
    by_start={}
    for entry in decoded_arrays:
        if not isinstance(entry,dict) or type(entry.get("start_tick")) is not int:
            raise ValueError("invalid array entry")
        start=entry["start_tick"]
        if start%span or start in by_start:
            raise ValueError("unaligned or duplicate array")
        by_start[start]=entry
    step=-span if direction=="a_to_b" else span
    start=start_tick(current_tick,spacing)
    examined=0
    while examined<len(by_start):
        entry=by_start.get(start)
        if entry is None or entry.get("status")!="FIXED_VALID":
            return {"status":"UNKNOWN_ARRAY_GAP","first_tick":None,
                    "arrays_traversed":examined,"actionable":False}
        ticks=entry.get("ticks")
        if not isinstance(ticks,list):
            raise ValueError("missing decoded initialized ticks")
        observed=[]
        for tick in ticks:
            ix=tick.get("tick_index") if isinstance(tick,dict) else None
            if type(ix) is not int or not start<=ix<start+span or (ix-start)%spacing:
                raise ValueError("invalid decoded tick index")
            if (ix<=current_tick if step<0 else ix>current_tick):
                observed.append(ix)
        examined+=1
        if observed:
            return {"status":"OBSERVED_INITIALIZED_TICK",
                    "first_tick":max(observed) if step<0 else min(observed),
                    "arrays_traversed":examined,"actionable":False}
        start+=step
    return {"status":"INCOMPLETE_ARRAY_COVERAGE","first_tick":None,
            "arrays_traversed":examined,"actionable":False}

def start_tick(index, spacing):
    if spacing <= 0: raise ValueError("invalid spacing")
    span = ARRAY_TICKS * spacing
    return (index // span) * span

CANONICAL_SWAP_ARRAY_POLICY="ORCA_PROGRAM_DIRECTIONAL_TICK_ARRAYS_V1"


def canonical_swap_array_starts(current_tick, spacing, a_to_b):
    """Derive the program's directional sequence without invented edge PDAs.

    Orca sparse_swap::get_start_tick_indexes shifts rightward searches when
    the next initializable tick is in the next array, then removes starts
    outside Tick::check_is_valid_start_tick. The left edge may straddle MIN.
    Keep the legacy selector separate for replaying old source inventories.
    """
    if (type(current_tick) is not int or not -MAX_TICK<=current_tick<=MAX_TICK
            or type(spacing) is not int or not 1<=spacing<=65535
            or type(a_to_b) is not bool):
        raise ValueError("invalid canonical Whirlpool direction or tick metadata")
    span=ARRAY_TICKS*spacing
    first=start_tick(current_tick if a_to_b else current_tick+spacing,spacing)
    step=-span if a_to_b else span
    minimum=start_tick(-MAX_TICK,spacing)
    starts=[first+i*step for i in range(3)]
    starts=[s for s in starts if minimum<=s<=MAX_TICK]
    if not starts:
        raise ValueError("canonical Whirlpool has no directional tick array")
    return starts


def canonical_swap_array_addresses(pool,current_tick,spacing,a_to_b):
    return addresses(pool,canonical_swap_array_starts(current_tick,spacing,a_to_b))


def canonical_instruction_tick_arrays(pool,current_tick,spacing,a_to_b):
    """Legacy swap has three account positions even at a valid short edge.

    Repeating the last valid PDA supplies no additional array or liquidity.
    Program sparse sequence selection deduplicates account keys.
    """
    keys=canonical_swap_array_addresses(pool,current_tick,spacing,a_to_b)
    return keys+[keys[-1]]*(3-len(keys))


def candidate_starts(index, spacing):
    center = start_tick(index, spacing)
    span = spacing * ARRAY_TICKS
    return [center + i * span for i in (0, 1, 2, 3, 4, -1, -2, -3, -4)
            if -443636-span <= center+i*span <= 443636]

def addresses(pool_address, starts):
    from solders.pubkey import Pubkey
    pool = Pubkey.from_string(pool_address)
    program = Pubkey.from_string(PROGRAM)
    return [str(Pubkey.find_program_address(
        [b"tick_array", bytes(pool), str(i).encode()],program)[0]) for i in starts]

def inspect(rpc, pool_address):
    state = fetch_pool(rpc,pool_address)
    spacing=state["tick_spacing"]
    indexes=candidate_starts(state["tick_current_index"],spacing)
    keys=addresses(pool_address,indexes)
    resp=call(rpc,"getMultipleAccounts",[keys,{"encoding":"base64","commitment":"confirmed"}])
    values=resp.get("value")
    if not isinstance(values,list) or len(values)!=len(keys): raise ValueError("invalid RPC response")
    out=[]
    for idx,key,account in zip(indexes,keys,values):
        entry={"start_tick":idx,"address":key,"status":"MISSING"}
        if account:
            if account.get("owner")!=PROGRAM or account.get("executable"):
                raise ValueError("wrong tick-array owner")
            data=account.get("data")
            if not isinstance(data,list) or len(data)!=2 or data[1]!="base64":
                raise ValueError("invalid tick array encoding")
            raw=base64.b64decode(data[0],validate=True)
            if len(raw)==FIXED_LEN and raw[:8]==DISC:
                ticks=decode_fixed_ticks(raw,pool_address,idx,spacing)
                entry["status"]="FIXED_VALID"
                entry["initialized_ticks"]=len(ticks)
                entry["ticks"]=ticks
                entry["nearest_initialized_below"]=max(
                    (t["tick_index"] for t in ticks if t["tick_index"]<=state["tick_current_index"]),default=None)
                entry["nearest_initialized_above"]=min(
                    (t["tick_index"] for t in ticks if t["tick_index"]>state["tick_current_index"]),default=None)
            elif raw[:8]==DYNAMIC_DISC:
                ticks=decode_dynamic_ticks(raw,pool_address,idx,spacing)
                entry["status"]="FIXED_VALID"
                entry["layout"]="DYNAMIC_VERIFIED"
                entry["initialized_ticks"]=len(ticks)
                entry["ticks"]=ticks
            else:
                entry["status"]="UNSUPPORTED_LAYOUT"
                entry["data_length"]=len(raw)
                entry["discriminator_hex"]=raw[:8].hex()
                entry["matches_fixed_discriminator"]=raw[:8]==DISC
        out.append(entry)
    observed=nearest_observed_ticks(out,state["tick_current_index"],spacing)
    directions={d:directional_tick_observation(out,state["tick_current_index"],spacing,d)
                for d in ("a_to_b","b_to_a")}
    return {"pool":pool_address,"pool_state":state,"pool_tick":state["tick_current_index"],
            "observed_tick_coverage":observed,"directional_observations":directions,
            "slot":resp.get("context",{}).get("slot"),"arrays":out,
            "swap_ready":False}


def authenticated_downward_liquidity_cliff(fixture, leg_index):
    """Inspect signed-route source bytes for a depleted A-to-B tick path.

    This is a diagnostic, not a swap quote or permission to skip a signature.
    Each tick array must be source-captured, program-owned, identity-checked
    and equal to the builder's expected ordered directional array set.
    """
    from arb.orca_whirlpool import decode as decode_pool
    from arb.source_snapshot_manifest import verify as verify_source_manifest
    from arb.whirlpool_swap import select_tick_arrays
    if (not isinstance(fixture,dict) or
            type(leg_index) is not int or
            not 0<=leg_index<len(fixture.get("route_venues",[])) or
            fixture["route_venues"][leg_index]!="orca"):
        raise ValueError("source-bound Orca leg required")
    verify_source_manifest(fixture)
    pool=fixture["route_pool_addresses"][leg_index]
    mint_in=fixture["route_mints"][leg_index]
    evidence=fixture["leg_evidence_by_index"][leg_index]
    if evidence.get("pool")!=pool or evidence.get("venue")!="orca":
        raise ValueError("source leg evidence identity mismatch")
    accounts=fixture["accounts"]
    def source_bytes(address):
        account=accounts[address]
        if (account.get("owner")!=PROGRAM or
                account.get("executable") is not False or
                not isinstance(account.get("data"),list) or
                len(account["data"])!=2 or account["data"][1]!="base64"):
            raise ValueError("unauthenticated Orca source bytes")
        return base64.b64decode(account["data"][0],validate=True)
    state=decode_pool(source_bytes(pool))
    if mint_in!=state["token_mint_a"]:
        return None
    tick=state["tick_current_index"]
    spacing=state["tick_spacing"]
    expected=select_tick_arrays(pool,tick,spacing,True)
    supplied=evidence.get("auxiliary",{}).get("tick_arrays")
    if (not isinstance(supplied,list) or len(supplied)!=3 or
            len(set(supplied))!=3 or set(supplied)!=set(expected)):
        raise ValueError("directional source tick evidence does not match instruction")
    starts=[start_tick(tick,spacing)-i*ARRAY_TICKS*spacing
            for i in range(3)]
    initialized=[]
    for address,start in zip(expected,starts):
        raw=source_bytes(address)
        if len(raw)==FIXED_LEN and raw[:8]==DISC:
            ticks=decode_fixed_ticks(raw,pool,start,spacing)
        elif raw[:8]==DYNAMIC_DISC:
            ticks=decode_dynamic_ticks(raw,pool,start,spacing)
        else:
            raise ValueError("unsupported source-authenticated tick layout")
        initialized.extend(t for t in ticks if t["tick_index"]<=tick)
    if not initialized:
        return None
    first=max(initialized,key=lambda item:item["tick_index"])
    lower=[t for t in initialized if t["tick_index"]<first["tick_index"]]
    liquidity=int(state["liquidity"])
    net=int(first["liquidity_net"])
    after=liquidity-net
    if after!=0 or lower:
        return None
    return {
        "status":"SOURCE_AUTHENTICATED_FIRST_DOWNWARD_TICK_DEPLETES_LIQUIDITY",
        "venue":"orca",
        "pool":pool,
        "direction":"a_to_b",
        "current_tick":tick,
        "first_downward_initialized_tick":first["tick_index"],
        "current_liquidity":str(liquidity),
        "first_tick_liquidity_net":str(net),
        "liquidity_after_first_crossing":"0",
        "additional_initialized_ticks_below_in_three_arrays":0,
        "causes_6038_proven":False,
        "executable_quote_verified":False,
        "actionable":False,
        "live_execution_approved":False,
        "broadcast":False,
    }


def main():
    import sys
    manifest=os.environ.get("WHIRLPOOL_MANIFEST","arb/whirlpool_pools.json")
    with open(manifest) as f: pools=json.load(f)["pools"]
    results=[inspect(os.environ.get("SOLANA_RPC_URL","http://127.0.0.1:8899"),p["address"]) for p in pools]
    print(json.dumps(results,indent=2))
    if not pools: return 2
    return 0

if __name__=="__main__":
    raise SystemExit(main())


def contextual_sparse_tick_proof(pool,state,mint_in,aux,accounts,slot):
    """Observe canonical missing PDAs; never fabricate tick account bytes."""
    from arb.whirlpool_swap import select_tick_arrays
    if type(slot) is not int or slot<0 or mint_in not in (state["token_mint_a"],state["token_mint_b"]):
        raise ValueError("invalid sparse Whirlpool context")
    direction=mint_in==state["token_mint_a"]
    tick=state["tick_current_index"];spacing=state["tick_spacing"]
    start=start_tick(tick,spacing)
    policy=aux.get("orca_tick_array_policy")
    if policy is None:
        if not direction and tick+spacing>=start+88*spacing:
            raise ValueError("sparse Whirlpool shifted sequence unsupported")
        expected=select_tick_arrays(pool,tick,spacing,direction)
        starts=[start+i*88*spacing*(-1 if direction else 1) for i in range(3)]
        if any(s>MAX_TICK or s+88*spacing<=-MAX_TICK for s in starts):
            raise ValueError("sparse Whirlpool boundary sequence unsupported")
    elif policy==CANONICAL_SWAP_ARRAY_POLICY:
        starts=canonical_swap_array_starts(tick,spacing,direction)
        expected=addresses(pool,starts)
    else:
        raise ValueError("unknown Whirlpool tick array policy")
    supplied=aux.get("tick_arrays")
    if (not isinstance(supplied,list) or len(supplied)!=len(expected)
            or set(supplied)!=set(expected)):
        raise ValueError("sparse Whirlpool canonical array sequence changed")
    present=[];absent=[]
    for address,index in zip(expected,starts):
        if address not in accounts:
            absent.append(address)
            continue
        acct=accounts[address]
        if not isinstance(acct,dict) or acct.get("owner")!=PROGRAM or acct.get("executable") is not False:
            raise ValueError("sparse Whirlpool present array owner mismatch")
        data=acct.get("data")
        if not isinstance(data,list) or len(data)!=2 or data[1]!="base64":
            raise ValueError("sparse Whirlpool array encoding mismatch")
        raw=base64.b64decode(data[0],validate=True)
        if raw[:8]==DISC:
            decode_fixed_ticks(raw,pool,index,spacing)
        elif raw[:8]==DYNAMIC_DISC:
            decode_dynamic_ticks(raw,pool,index,spacing)
        else:
            raise ValueError("unsupported sparse Whirlpool array layout")
        present.append(address)
    return {"status":"SOURCE_OBSERVED_SPARSE_WHIRLPOOL_TICK_ARRAYS",
        "pool":pool,"source_slot":slot,"input_mint":mint_in,"a_to_b":direction,
        "ordered_arrays":expected,"present_arrays":present,"absent_arrays":absent,
        **({"array_policy":policy,"ordered_array_starts":starts} if policy is not None else {}),
        "absence_is_rpc_observation":True,"protocol_exact_verified":False,
        "actionable":False,"broadcast":False,"live_execution_approved":False}


def verify_sparse_tick_fixture(fixture):
    from arb.source_snapshot_manifest import verify
    from arb.fixture_quote_execution_pipeline import extract_pool_states
    if not any(p.get("auxiliary",{}).get("sparse_tick_source") is not None
               or p.get("auxiliary",{}).get("orca_tick_array_policy") is not None
               for p in fixture.get("leg_evidence_by_index",[])):
        return []
    verify(fixture)
    rows=extract_pool_states(fixture)
    if len(rows)!=len(fixture["leg_evidence_by_index"]):
        raise ValueError("Whirlpool contextual leg inventory differs")
    missing=set()
    for i,(row,proof) in enumerate(zip(rows,fixture["leg_evidence_by_index"])):
        aux=proof["auxiliary"];claim=aux.get("sparse_tick_source")
        policy=aux.get("orca_tick_array_policy")
        if claim is None:
            if policy is not None:
                raise ValueError("canonical Whirlpool contextual array proof missing")
            continue
        if row["venue"]!="orca" or row["address"]!=proof["pool"]:
            raise ValueError("sparse Whirlpool route identity mismatch")
        actual=contextual_sparse_tick_proof(row["address"],row["decoded_pool_state"],
            fixture["route_mints"][i],aux,fixture["accounts"],fixture["state_accounts_observed_slot"])
        if (actual!=claim or (policy is None and not actual["absent_arrays"])
                or not set(actual["present_arrays"])<=set(fixture["state_account_addresses"])
                or set(actual["absent_arrays"])&set(fixture["state_account_addresses"])):
            raise ValueError("sparse Whirlpool proof differs from contextual inventory")
        missing.update(actual["absent_arrays"])
    return sorted(missing)


def audit_canonical_whirlpool_instruction(fixture,leg_index,ordered_metas,*,
                                          authority,user_input,user_output):
    """Re-derive source account sequence and bind every tick slot in the wire.

    Legacy fixture evidence retains its original audit rules. New canonical
    evidence cannot claim the correct accounts merely by set membership.
    """
    proof=fixture["leg_evidence_by_index"][leg_index]
    aux=proof.get("auxiliary",{})
    if aux.get("orca_tick_array_policy") is None:
        return None
    if aux.get("orca_tick_array_policy")!=CANONICAL_SWAP_ARRAY_POLICY:
        raise ValueError("unknown signed Whirlpool tick array policy")
    verify_sparse_tick_fixture(fixture)
    claim=aux["sparse_tick_source"]
    from arb.fixture_quote_execution_pipeline import extract_pool_states
    from arb.token_vaults import TOKEN_PROGRAM
    from arb.whirlpool_preflight import oracle_address
    row=extract_pool_states(fixture)[leg_index]
    state=row["decoded_pool_state"]
    mints=fixture["route_mints"]
    pool=proof["pool"]
    a,b=state["token_mint_a"],state["token_mint_b"]
    direction=(mints[leg_index],mints[leg_index+1])
    if (row["venue"]!="orca" or row["address"]!=pool
            or direction not in ((a,b),(b,a))
            or claim["input_mint"]!=direction[0]
            or claim["a_to_b"] is not (direction==(a,b))
            or aux["oracle"]!=oracle_address(pool)):
        raise ValueError("signed canonical Whirlpool pool, oracle or direction differs")
    keys=claim["ordered_arrays"]
    expected=keys+[keys[-1]]*(3-len(keys))
    vault_a,vault_b=state["token_vault_a"],state["token_vault_b"]
    required={pool,a,b,vault_a,vault_b}
    if state["tick_spacing"]!=state["fee_tier_index_seed"]:
        required.add(aux["oracle"])
    if not required<=set(fixture["state_account_addresses"]):
        raise ValueError("signed canonical Whirlpool source account roles absent")
    if (any(not isinstance(k,str) or not k for k in (authority,user_input,user_output))
            or len({authority,user_input,user_output})!=3
            or {authority,user_input,user_output}&(required|set(keys)|{aux["oracle"],TOKEN_PROGRAM})):
        raise ValueError("signed canonical Whirlpool user account roles alias source")
    user_a,user_b=(user_input,user_output) if direction==(a,b) else (user_output,user_input)
    expected_metas=[TOKEN_PROGRAM,authority,pool,user_a,vault_a,user_b,vault_b,
                    *expected,aux["oracle"]]
    if ordered_metas!=expected_metas:
        raise ValueError("signed canonical Whirlpool tick array order differs or account roles differ")
    return {"leg_index":leg_index,"ordered_tick_arrays":expected,
        "ordered_account_roles_verified":True,"input_mint":direction[0],
        "output_mint":direction[1],"vault_a":vault_a,"vault_b":vault_b,
        "source_slot":fixture["state_accounts_observed_slot"],
        "source_manifest_sha256":fixture["state_account_manifest_sha256"],
        "actionable":False,"broadcast":False,"live_execution_approved":False}


def verify_sparse_tick_offline(rpc,fixture):
    from arb.pumpswap_local_simulation import local_rpc_only
    local_rpc_only(rpc)
    missing=verify_sparse_tick_fixture(fixture)
    if not missing:
        return None
    result=call(rpc,"getMultipleAccounts",[missing,{"encoding":"base64","commitment":"confirmed"}])
    values=result.get("value");slot=result.get("context",{}).get("slot")
    if type(slot) is not int or values!=[None]*len(missing):
        raise ValueError("sparse Whirlpool offline absent PDA readback mismatch")
    return {"status":"OFFLINE_SPARSE_WHIRLPOOL_PDAS_ABSENT",
        "source_slot":fixture["state_accounts_observed_slot"],"offline_slot":slot,
        "absent_arrays":missing,"actionable":False,"broadcast":False,"live_execution_approved":False}


# Scoped research policy; a zeroed range is not a fabricated account.
from contextlib import contextmanager
from contextvars import ContextVar
SPARSE_ZERO_RANGE_POLICY="WHIRLPOOL_AUTHENTICATED_ABSENT_PDA_ZERO_RANGE_V1"
_sparse_zero_ranges=ContextVar("whirlpool_sparse_zero_ranges",default=False)
OBSERVED_EMPTY_RANGE="OBSERVED_ABSENT_CANONICAL_PDA"


def active_sparse_zero_range_policy():
    return SPARSE_ZERO_RANGE_POLICY if _sparse_zero_ranges.get() else None


@contextmanager
def sparse_zero_range_scope(enabled=True):
    if type(enabled) is not bool:
        raise ValueError("explicit sparse zero-range policy required")
    token=_sparse_zero_ranges.set(enabled)
    try:
        yield
    finally:
        _sparse_zero_ranges.reset(token)


def authenticated_sparse_model_arrays(fixture,*,pool,state,mint_in,decoded_arrays,claim):
    """Reconstruct the SDK's sparse sequence from independently verified PDAs.

    A null PDA contributes no initialized ticks, NOT a new account or new
    liquidity. Never substitute a missing, malformed or unobserved present
    array. Return only model records, leave the source manifest unchanged.
    """
    if active_sparse_zero_range_policy() is None:
        raise ValueError("sparse zero-range research policy not enabled")
    if (not isinstance(claim,dict) or claim.get("array_policy")!=CANONICAL_SWAP_ARRAY_POLICY
            or claim.get("pool")!=pool or claim.get("input_mint")!=mint_in
            or claim.get("source_slot")!=fixture.get("state_accounts_observed_slot")
            or not claim.get("absent_arrays")):
        raise ValueError("canonical observed absent PDA proof required")
    missing=set(verify_sparse_tick_fixture(fixture))
    starts=canonical_swap_array_starts(state["tick_current_index"],state["tick_spacing"],
        mint_in==state["token_mint_a"])
    ordered=addresses(pool,starts)
    if claim["ordered_array_starts"]!=starts or claim["ordered_arrays"]!=ordered:
        raise ValueError("sparse model canonical array sequence differs")
    if claim not in [p.get("auxiliary",{}).get("sparse_tick_source")
                     for p in fixture["leg_evidence_by_index"]]:
        raise ValueError("sparse proof not bound to original fixture")
    present=set(claim["present_arrays"]);absent=set(claim["absent_arrays"])
    if present&absent or present|absent!=set(ordered) or not absent<=missing:
        raise ValueError("sparse model PDA partition differs")
    indexed={a["start_tick"]:a for a in decoded_arrays}
    if len(indexed)!=len(decoded_arrays):
        raise ValueError("duplicate sparse model decoded array")
    result=[]
    for start,address in zip(starts,ordered):
        if address in absent:
            if start in indexed or address in fixture["accounts"]:
                raise ValueError("absent sparse model PDA has present bytes")
            result.append({"start_tick":start,"ticks":[],"status":OBSERVED_EMPTY_RANGE})
        else:
            record=indexed.get(start)
            if (record is None or record.get("status") not in ("FIXED_VALID","DYNAMIC_VALID")
                    or address not in fixture["accounts"]):
                raise ValueError("present sparse model PDA is not decoded")
            result.append(record)
    return result


def valid_quote_array_status(record):
    if record.get("status") in ("FIXED_VALID","DYNAMIC_VALID"):
        return True
    return (active_sparse_zero_range_policy() is not None
            and record.get("status")==OBSERVED_EMPTY_RANGE and record.get("ticks")==[])
