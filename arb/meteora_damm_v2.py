"""Meteora DAMM v2 Pool account decoder, with strict classic SPL reserve checks.

Offsets/1112 bytes from official damm-v2-sdk/src/idl/cp_amm.json
bytemuck Pool; no swap execution or price quote is implied.
"""
import base64
from arb.rpc import call
from arb.orca_whirlpool import b58
from arb.token_vaults import decode_token_account,TOKEN_PROGRAM
PROGRAM="cpamdpZCGKUy5JxQXB4dcpGPiikHawvSWAd6mEn1sGG"
SIZE=1112
DISC=bytes([241,154,109,4,17,177,109,188])
def decode(raw):
    if len(raw)!=SIZE or raw[:8]!=DISC:raise ValueError("invalid DAMM v2 Pool layout")
    key=lambda n:b58(raw[n:n+32])
    data={"token_a_mint":key(168),"token_b_mint":key(200),
          "token_a_vault":key(232),"token_b_vault":key(264),
          "liquidity":int.from_bytes(raw[360:376],"little"),
          "sqrt_price":int.from_bytes(raw[456:472],"little"),
          "activation_point":int.from_bytes(raw[472:480],"little"),
          "activation_type":raw[480],"pool_status":raw[481],
          "token_a_flag":raw[482],"token_b_flag":raw[483],
          "layout_version":raw[696]}
    if not data["sqrt_price"] or len({data["token_a_mint"],data["token_b_mint"],
          data["token_a_vault"],data["token_b_vault"]})!=4:
        raise ValueError("invalid DAMM v2 pool price or mints")
    return data

def verify(rpc,address,state):
    if state["pool_status"]!=0:raise ValueError("DAMM v2 pool disabled")
    if state["token_a_flag"] or state["token_b_flag"]:
        raise ValueError("DAMM v2 non-classic token flags unsupported")
    addresses=[address,state["token_a_vault"],state["token_b_vault"]]
    reply=call(rpc,"getMultipleAccounts",[addresses,{"encoding":"base64","commitment":"confirmed"}])
    values=reply.get("value")
    slot=reply.get("context",{}).get("slot")
    if type(slot)is not int or slot<0 or not isinstance(values,list) or len(values)!=3:
        raise ValueError("incomplete DAMM v2 synchronized account snapshot")
    pool=values[0]
    if not pool or pool.get("owner")!=PROGRAM or pool.get("executable") or decode(base64.b64decode(
        pool["data"][0],validate=True))!=state:raise ValueError("DAMM v2 pool changed")
    balances=[];auth=[]
    for key,entry in zip(("token_a_mint","token_b_mint"),values[1:]):
        if not entry or entry.get("owner")!=TOKEN_PROGRAM or entry.get("executable"):raise ValueError("unsupported SPL vault")
        token=decode_token_account(base64.b64decode(entry["data"][0],validate=True))
        if token["mint"]!=state[key]:raise ValueError("DAMM v2 vault mint mismatch")
        balances.append(token["amount_base_units"]);auth.append(token["authority"])
    if min(balances)<=0 or auth[0]!=auth[1] or state["liquidity"]<=0:
        raise ValueError("DAMM v2 reserves, authority or liquidity invalid")
    return {"venue":"meteora_damm_v2","address":address,
            "mints":[state["token_a_mint"],state["token_b_mint"]],
            "vault_base_units":balances,
            "slot":slot,"swap_simulated":False}


def concentrated_range_capacity(raw, *, input_mint):
    """Integer curve boundary from the pinned cp-amm concentrated handler.

    This is a directional gross output ceiling at the captured price, not
    an executable quote. Fees, activation, reserves and runtime state
    still need the existing official Rust SDK and signed checks.
    """
    if type(raw) is not bytes:
        raise ValueError("DAMM capacity requires original pool bytes")
    state=decode(raw)
    if (state["pool_status"]!=0 or state["token_a_flag"]!=0
            or state["token_b_flag"]!=0 or state["liquidity"]<=0
            or input_mint not in (state["token_a_mint"],state["token_b_mint"])):
        raise ValueError("DAMM capacity requires enabled classic pool and exact direction")
    mode=raw[484]
    if mode==2:
        # Compounding uses constant product, not the price-range handler.
        return None
    if mode not in (0,1):
        raise ValueError("unsupported DAMM collection mode")
    lower=int.from_bytes(raw[424:440],"little")
    upper=int.from_bytes(raw[440:456],"little")
    current=state["sqrt_price"]
    liquidity=state["liquidity"]
    if not 0<lower<=current<=upper or lower==upper:
        raise ValueError("invalid DAMM concentrated price range")
    input_is_a=input_mint==state["token_a_mint"]
    if input_is_a:
        # get_delta_amount_b_unsigned: L * (current - min) >> 128.
        gross=liquidity*(current-lower)//(1<<128)
        numerator=liquidity*(current-lower)
        denominator=lower*current
    else:
        # get_delta_amount_a_unsigned: L * (max - current)/(max*current).
        gross=liquidity*(upper-current)//(upper*current)
        numerator=liquidity*(upper-current)
        denominator=1<<128
    boundary_input=(numerator+denominator-1)//denominator
    return {"input_is_a":input_is_a,"input_mint":input_mint,
        "output_mint":state["token_b_mint"] if input_is_a else state["token_a_mint"],
        "collection_mode":mode,"sqrt_min_price":str(lower),
        "sqrt_max_price":str(upper),"sqrt_price":str(current),
        "liquidity":str(liquidity),"gross_output_capacity":str(gross),
        "fee_excluded_boundary_input_rounded_up":str(boundary_input),
        "protocol_exact_verified":False,"actionable":False,"broadcast":False,
        "live_execution_approved":False}


def source_directional_range_capacity(fixture, leg_index):
    """Bind the curve-boundary ceiling to original source bytes and direction."""
    from arb.source_snapshot_manifest import verify as verify_manifest
    safe={"actionable":False,"broadcast":False,"live_execution_approved":False}
    verify_manifest(fixture)
    venues=fixture.get("route_venues")
    pools=fixture.get("route_pool_addresses")
    mints=fixture.get("route_mints")
    if (fixture.get("source")!="READ_ONLY_MAINNET_BACKED_SURFPOOL"
            or any(fixture.get(k) is not False for k in safe)
            or not isinstance(venues,list) or not isinstance(pools,list)
            or not isinstance(mints,list) or not 2<=len(venues)<=6
            or len(pools)!=len(venues) or len(mints)!=len(pools)+1
            or len(set(pools))!=len(pools)
            or type(leg_index) is not int or not 0<=leg_index<len(venues)
            or venues[leg_index]!="meteora_damm_v2"):
        raise ValueError("invalid source DAMM directional capacity identity")
    pool=pools[leg_index]
    if pool not in fixture["state_account_addresses"]:
        raise ValueError("DAMM range source pool absent from manifest")
    account=fixture["accounts"][pool]
    if account.get("owner")!=PROGRAM or account.get("executable") is not False:
        raise ValueError("DAMM range source owner mismatch")
    data=account.get("data")
    if not isinstance(data,list) or len(data)!=2 or data[1]!="base64":
        raise ValueError("DAMM range source bytes absent")
    result=concentrated_range_capacity(base64.b64decode(data[0],validate=True),
        input_mint=mints[leg_index])
    if result is None:
        return None
    if result["output_mint"]!=mints[leg_index+1]:
        raise ValueError("DAMM range source route direction mismatch")
    return {**result,"status":"SOURCE_DAMM_CONCENTRATED_RANGE_CAPACITY_ONLY",
        "venue":"meteora_damm_v2","pool":pool,"leg_index":leg_index,
        "source_slot":fixture["state_accounts_observed_slot"],
        "manifest_sha256":fixture["state_account_manifest_sha256"],
        "total_protocol_liquidity_absent_proven":False,**safe}
