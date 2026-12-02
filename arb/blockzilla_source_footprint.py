"""Unsigned, source-bound account-footprint research preflight.

Use the same existing venue instruction builders as isolated signing,
with deterministic placeholder user addresses and unit amounts. No keypair,
RPC, account mutation, transaction signature or live submission. A count
is not proof of runtime limits or acceptance. PumpSwap runtime-dependent
accounts remain unavailable in this preflight; do not guess their count.
"""
import hashlib
from arb.fixture_quote_execution_pipeline import extract_pool_states
from arb.atomic_graph_coordinator import compile_route
from arb.source_snapshot_manifest import verify
from solders.pubkey import Pubkey

SAFE={"actionable":False,"broadcast":False,"live_execution_approved":False}
# Research policy for the observed isolated fork, not a claim of a universal
# Solana maximum. Actual signed runtime results remain authoritative.
PREFERRED_KEYS=64

def instruction_footprint(instructions,payer,*,include_writable=False):
    from solders.message import Message
    from solders.hash import Hash
    if (not 2<=len(instructions)<=6 or not isinstance(payer,Pubkey)
            or type(include_writable) is not bool):
        raise ValueError("invalid unsigned footprint instruction inventory")
    keys={payer}
    for ix in instructions:
        keys.add(ix.program_id)
        keys.update(meta.pubkey for meta in ix.accounts)
    message=Message.new_with_blockhash(instructions,payer,Hash.default())
    if set(message.account_keys)!=keys or len(message.account_keys)!=len(keys):
        raise ValueError("unsigned compiler and instruction key union disagree")
    if not include_writable:
        return len(keys)
    header=message.header
    required=header.num_required_signatures
    signed_writable=required-header.num_readonly_signed_accounts
    unsigned_writable=len(message.account_keys)-header.num_readonly_unsigned_accounts
    if (not 0<=signed_writable<=required<=unsigned_writable<=len(keys)
            or required!=1 or message.account_keys[0]!=payer):
        raise ValueError("unsigned market footprint signer/header differs")
    writable={str(k) for i,k in enumerate(message.account_keys)
        if i<signed_writable or required<=i<unsigned_writable}
    declared={str(meta.pubkey) for ix in instructions for meta in ix.accounts if meta.is_writable}
    declared.add(str(payer))
    if writable!=declared:
        raise ValueError("unsigned market footprint writable metadata differs")
    return len(keys),writable

def _contextual_pump_addresses(fixture,proof,state,pool,owner,source,destination,input_mint):
    """Derive unsigned V2 account identities from retained bytes only.

    User accounts and volume PDA are placeholders, not hydrated accounts.
    The signer must still independently authenticate and read back runtime
    state; this function does not certify account existence or execution.
    """
    import base64
    from arb.pumpswap_pool import PROGRAM
    from arb.pumpswap_global_config import ADDRESS,decode,authenticated_buyback_wallets
    from arb.pumpswap_fee_account import authenticated_address,decode_authenticated
    from arb.pumpswap_canonical import classify_pool
    from arb.pumpswap_account_resolver import resolve,ATA
    from arb.pumpswap_account_metas import account_metas
    from arb.next_ten_pair_fixture_export import authenticate_pumpswap_fee_token
    from arb.next_ten_signed_atomic_offline import authenticate_captured_pumpswap_fee_recipient
    from arb.token_vaults import TOKEN_PROGRAM
    accounts=fixture["accounts"]; inventory=set(fixture["state_account_addresses"])
    config=accounts[ADDRESS]
    if (ADDRESS not in inventory or config.get("owner")!=PROGRAM
            or config.get("executable") is not False or config["data"][1]!="base64"):
        raise ValueError("unsigned PumpSwap GlobalConfig identity differs")
    raw=base64.b64decode(config["data"][0],validate=True)
    fees=decode(raw)
    fee_address,_=authenticated_address()
    if fee_address not in inventory:
        raise ValueError("unsigned PumpSwap fee config missing")
    fee_config=decode_authenticated(accounts[fee_address],address=fee_address)
    prior=proof.get("verified_pool")
    fields=("base_mint","quote_mint","base_vault","quote_vault","coin_creator")
    canonical=classify_pool(state)
    if (not isinstance(prior,dict) or prior.get("verified") is not True
            or prior.get("address")!=pool or any(prior.get(k)!=state[k] for k in fields)
            or prior.get("canonical") is not canonical["canonical"]
            or prior.get("canonical_pool_verified") is not True
            or prior.get("global_config")!=fees or prior.get("fee_config")!=fee_config):
        raise ValueError("unsigned PumpSwap retained pool/config evidence differs")
    for mint_key,vault_key in (("base_mint","base_vault"),("quote_mint","quote_vault")):
        mint,vault=state[mint_key],state[vault_key]
        if vault not in inventory or not authenticate_pumpswap_fee_token(
                accounts.get(vault),mint=mint,authority=pool):
            raise ValueError("unsigned PumpSwap vault identity differs")
    base,quote=state["base_mint"],state["quote_mint"]
    if input_mint not in (base,quote):
        raise ValueError("unsigned PumpSwap input direction differs")
    sell=input_mint==base
    addresses=resolve(prior,owner,source if sell else destination,
        destination if sell else source,proof.get("protocol_fee_recipient"))
    authenticate_captured_pumpswap_fee_recipient(fixture,proof,addresses,quote)
    protocol_ata=addresses["protocol_fee_recipient_token_account"]
    if protocol_ata not in inventory or not authenticate_pumpswap_fee_token(
            accounts.get(protocol_ata),mint=quote,authority=addresses["protocol_fee_recipient"]):
        raise ValueError("unsigned PumpSwap protocol destination missing")
    buyback=proof.get("buyback_fee_recipient")
    if buyback not in inventory:
        raise ValueError("unsigned PumpSwap buyback destination missing")
    def ata(wallet):
        return str(Pubkey.find_program_address([bytes(Pubkey.from_string(wallet)),
            bytes(Pubkey.from_string(TOKEN_PROGRAM)),bytes(Pubkey.from_string(quote))],
            Pubkey.from_string(ATA))[0])
    if not any(ata(wallet)==buyback and authenticate_pumpswap_fee_token(
            accounts.get(buyback),mint=quote,authority=wallet)
            for wallet in authenticated_buyback_wallets(raw)):
        raise ValueError("unsigned PumpSwap buyback identity differs")
    # Match the existing signer's stable source-meta gate. Do not assert
    # absence of the real user's PDA; this is a distinct placeholder only.
    required=account_metas("sell" if sell else "buy_exact_quote_in",addresses)["metas"]
    ephemeral={"user","user_base_token_account","user_quote_token_account",
        "system_program","associated_token_program","base_token_program","quote_token_program",
        "event_authority","program","fee_program","coin_creator_vault_authority",
        "protocol_fee_recipient","user_volume_accumulator"}
    if any(m["address"] not in inventory for m in required if m["name"] not in ephemeral):
        raise ValueError("unsigned PumpSwap stable source meta missing")
    if addresses["user_volume_accumulator"] in accounts:
        raise ValueError("unsigned PumpSwap placeholder volume PDA collision")
    return {**addresses,"buyback_fee_recipient":buyback,"buyback_fee_recipient_authenticated":True}


def source_footprint(fixture,*,contextual_v2=False,include_market_locks=False):
    if (type(include_market_locks) is not bool
            or (include_market_locks and contextual_v2 is not True)):
        raise ValueError("explicit contextual market footprint required")
    verify(fixture)
    if any(fixture.get(k) is not False for k in SAFE):
        raise ValueError("unsafe source footprint fixture")
    rows=extract_pool_states(fixture)
    mints=fixture["route_mints"]
    proofs=fixture["leg_evidence_by_index"]
    base={"source_slot":fixture["state_accounts_observed_slot"],
          "manifest_sha256":fixture["state_account_manifest_sha256"],
          "preferred_key_budget":PREFERRED_KEYS,"resolved_account_key_estimate":None,
          "signed_packet_verified":False,"runtime_acceptance_verified":False,**SAFE}
    if len(rows)!=len(proofs) or not (2 if include_market_locks else 3)<=len(rows)<=6:
        raise ValueError("source footprint route identity mismatch")
    if not contextual_v2 and any(r["venue"]=="pumpswap" for r in rows):
        return {**base,"status":"SOURCE_FOOTPRINT_RUNTIME_ACCOUNTS_UNAVAILABLE"}
    # Placeholder addresses have no private key material. Explicitly check
    # collisions with captured accounts and with every instruction key.
    existing=set(fixture["accounts"])
    domain=fixture["state_account_manifest_sha256"].encode("ascii")
    def placeholder(role):
        return str(Pubkey.from_bytes(hashlib.sha256(
            b"source-footprint-only-v1:"+domain+b":"+role.encode("ascii")).digest()))
    owner=placeholder("payer")
    users=[placeholder("token-"+str(i)) for i in range(len(mints))]
    synthetic={owner,*users}
    if len(synthetic)!=len(users)+1 or synthetic&existing:
        raise ValueError("source footprint placeholder collision")
    states={};evidence={};legs=[];volume_placeholders=set()
    from arb.next_ten_signed_atomic_offline import clmm_direction_evidence
    for i,(row,proof) in enumerate(zip(rows,proofs)):
        venue,pool=row["venue"],row["address"]
        if (proof.get("venue")!=venue or proof.get("pool")!=pool
                or not isinstance(proof.get("auxiliary"),dict)):
            raise ValueError("unsigned footprint source leg identity mismatch")
        key=(venue,pool)
        state=row["decoded_pool_state"]
        aux=dict(proof["auxiliary"])
        if venue=="meteora_dlmm":
            from arb.meteora_dlmm_bin_preflight import verified_bitmap_extension_address
            extension=verified_bitmap_extension_address(pool,aux,fixture)
            if extension is not None:
                aux["authenticated_bitmap_extension"]=extension
            if contextual_v2:
                from arb.meteora_dlmm_bin_preflight import BITMAP_PATH_MODE,verify_initialized_bitmap_snapshot
                directional=aux.get("directional_bin_source")
                if isinstance(directional,dict) and directional.get("mode")==BITMAP_PATH_MODE:
                    if (directional.get("bitmap_extension_address")!=extension
                            or directional.get("input_is_x") is not (mints[i]==state["token_x_mint"])
                            or any(a not in fixture["state_account_addresses"]
                                   for a in directional.get("bin_arrays",[]))):
                        raise ValueError("unsigned DLMM bitmap direction differs")
                    verify_initialized_bitmap_snapshot(pool,directional,fixture["accounts"])
                    aux["bitmap_path_reauthenticated"]=True
        if venue=="raydium_clmm":
            aux.update(clmm_direction_evidence(state,mints[i],
                aux.get("tick_arrays_by_direction"),fixture["accounts"]))
            from arb.raydium_clmm_ticks import verify_extended_direction,verify_captured_direction
            if contextual_v2:
                extension,_=verify_captured_direction(pool,mints[i],aux,fixture)
            else:
                extension=verify_extended_direction(pool,mints[i],aux,fixture)
            if extension is not None:
                aux["authenticated_clmm_bitmap_extension"]=extension
        if contextual_v2 and venue=="pumpswap":
            try:
                addresses=_contextual_pump_addresses(fixture,aux,state,pool,owner,
                    users[i],users[i+1],mints[i])
            except (ValueError,KeyError,TypeError,RuntimeError,OverflowError) as exc:
                return {**base,"status":"SOURCE_FOOTPRINT_RUNTIME_ACCOUNTS_UNAVAILABLE",
                        "error_class":type(exc).__name__,"reason":str(exc)[:180]}
            volume=addresses["user_volume_accumulator"]
            if volume in synthetic or volume in existing:
                raise ValueError("unsigned PumpSwap volume placeholder collision")
            volume_placeholders.add(volume)
            aux.update(account_addresses=addresses,account_addresses_authenticated=True)
        states[key]=state;evidence[key]=aux
        legs.append({"venue":venue,"pool":pool,"input_mint":mints[i],"output_mint":mints[i+1]})
    try:
        ixs=compile_route(legs,mints,states,evidence,owner,users,[1]*len(rows),[1]*len(rows))
        for i,ix in enumerate(ixs):
            ix_keys={str(meta.pubkey) for meta in ix.accounts}
            allowed={owner,users[i],users[i+1]}
            if (not allowed<=ix_keys or (ix_keys&synthetic)!=allowed
                    or str(ix.program_id) in synthetic
                    or (contextual_v2 and (ix_keys&volume_placeholders)
                        !=({evidence[(legs[i]["venue"],legs[i]["pool"])]["account_addresses"]["user_volume_accumulator"]}
                           if legs[i]["venue"]=="pumpswap" else set()))):
                raise ValueError("unsigned footprint unexpected user account linkage")
        footprint=(instruction_footprint(ixs,Pubkey.from_string(owner),include_writable=True)
                   if include_market_locks else instruction_footprint(ixs,Pubkey.from_string(owner)))
        market={}
        if include_market_locks:
            count,writable=footprint
            source_writable=sorted(writable-synthetic-volume_placeholders)
            if not source_writable or len(source_writable)>128:
                raise ValueError("invalid public writable fee-lock subset")
            market={"market_lock_policy":"COMPILED_PUBLIC_WRITABLE_SUBSET_V1",
                "source_writable_accounts":source_writable,
                "uncaptured_source_writable_accounts":sorted(set(source_writable)-set(fixture["state_account_addresses"])),
                "excluded_placeholder_writable_count":len(writable & (synthetic|volume_placeholders)),
                "full_transaction_lock_set_verified":False}
        else:
            count=footprint
    except (ValueError,KeyError,TypeError,RuntimeError,OverflowError) as exc:
        return {**base,"status":"SOURCE_FOOTPRINT_BUILDER_UNAVAILABLE",
                "error_class":type(exc).__name__,"reason":str(exc)[:180]}
    return {**base,"status":"SOURCE_UNSIGNED_INSTRUCTION_KEY_UNION",
            "resolved_account_key_estimate":count,
            "within_preferred_key_budget":count<=PREFERRED_KEYS,**market}

def select_six_hop_sources(rows,*,cap=2):
    """Prefer compiled footprints within the research budget, then unknown,
    then larger footprints. Preserve fallback candidates rather than treating
    a count as a verified runtime failure. Selection is before all signing.
    """
    if type(cap) is not int or not 1<=cap<=4:
        raise ValueError("invalid source footprint selection cap")
    if len(rows)>8 or len({r["id"] for r in rows})!=len(rows):
        raise ValueError("invalid six-hop source inventory")
    def rank(item):
        index,row=item
        evidence=row["source_account_footprint"]
        if any(evidence.get(k) is not False for k in SAFE):
            raise ValueError("unsafe source footprint selection")
        count=evidence.get("resolved_account_key_estimate")
        if count is None:
            return (1,0,index)
        if type(count) is not int or count<=0 or evidence.get("status")!="SOURCE_UNSIGNED_INSTRUCTION_KEY_UNION":
            raise ValueError("invalid unsigned key estimate")
        return (0,0,index) if count<=PREFERRED_KEYS else (2,count,index)
    return [r["id"] for _,r in sorted(enumerate(rows),key=rank)[:cap]]
