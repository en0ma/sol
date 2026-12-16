"""Venue-specific swap adapter: delegate instruction encoding to existing builders.

The atomic graph coordinator NEVER branches on DEX-specific layouts. Adapter
preflights pool/mint direction and delegates to the already-implemented
standalone swap builders, including PumpSwap's exact-input instructions.
No broadcasting or authorizing live execution.
"""
def build_leg(venue,pool,state,evidence,owner,src,dst,
              mint_in,mint_out,amount,floor):
    if not (type(amount) is int and type(floor) is int and 0<amount<2**64 and 0<floor<2**64):
        raise ValueError("invalid nonzero swap amount")
    if venue=="meteora_damm_v2":
        from arb.meteora_damm_v2_swap import build_swap2
        if (mint_in,mint_out) not in (
            (state["token_a_mint"],state["token_b_mint"]),
            (state["token_b_mint"],state["token_a_mint"])):
            raise ValueError("DAMM pair mismatch")
        return build_swap2(pool,state,owner,src,dst,amount,floor,
                           input_is_a=mint_in==state["token_a_mint"])
    if venue=="raydium_cpmm":
        from arb.raydium_swap import instruction
        if (mint_in,mint_out) not in (
            (state["token_0_mint"],state["token_1_mint"]),
            (state["token_1_mint"],state["token_0_mint"])):
            raise ValueError("CPMM pair mismatch")
        return instruction(pool,state,owner,src,dst,amount,floor,
                           input_is_token_0=mint_in==state["token_0_mint"],
                           expected_mints=None)
    if venue=="orca":
        from arb.whirlpool_swap import build_swap
        from arb.whirlpool_swap import select_tick_arrays
        from arb.whirlpool_preflight import verify_oracle
        a,b=state["token_mint_a"],state["token_mint_b"]
        if (mint_in,mint_out) not in ((a,b),(b,a)):
            raise ValueError("Orca pair mismatch")
        oracle=evidence["oracle"]
        policy=evidence.get("orca_tick_array_policy")
        if policy is not None:
            from arb.whirlpool_ticks import (CANONICAL_SWAP_ARRAY_POLICY,
                canonical_swap_array_addresses)
            if policy!=CANONICAL_SWAP_ARRAY_POLICY:
                raise ValueError("unknown Whirlpool tick array policy")
            arrays=canonical_swap_array_addresses(pool,state["tick_current_index"],
                                                   state["tick_spacing"],mint_in==a)
            proof=evidence.get("sparse_tick_source")
            if (not isinstance(proof,dict) or proof.get("ordered_arrays")!=arrays
                    or proof.get("input_mint")!=mint_in or proof.get("array_policy")!=policy
                    or set(arrays)!=set(evidence["tick_arrays"])):
                raise ValueError("canonical Whirlpool contextual account proof differs")
        else:
            arrays=select_tick_arrays(pool,state["tick_current_index"],
                                      state["tick_spacing"],mint_in==a)
        if not set(arrays).issubset(set(evidence["tick_arrays"])):
            raise ValueError("unauthenticated Orca tick array")
        # Orca accounts are always A/B order, regardless of input direction.
        user_a,user_b=(src,dst) if mint_in==a else (dst,src)
        return build_swap(pool,state,owner,user_a,user_b,oracle,amount,floor,
                          a_to_b=mint_in==a,amount_specified_is_input=True,
                          oracle_writable=state["tick_spacing"]!=state["fee_tier_index_seed"],
                          **({"canonical_tick_arrays":True} if policy is not None else {}))
    if venue=="meteora_dlmm":
        from arb.meteora_dlmm_swap import build_swap
        x,y=state["token_x_mint"],state["token_y_mint"]
        if (mint_in,mint_out) not in ((x,y),(y,x)):
            raise ValueError("DLMM pair mismatch")
        bins=evidence.get("bin_arrays")
        if not bins or not isinstance(bins,list):
            raise ValueError("authenticated DLMM bins unavailable")
        index=evidence.get("active_bin_array_index")
        if type(index) is not int:
            raise ValueError("authenticated DLMM active bin index required")
        from arb.meteora_dlmm_bin_preflight import bin_array_pda,BITMAP_PATH_MODE
        directional=evidence.get("directional_bin_source")
        bitmap_path=isinstance(directional,dict) and directional.get("mode")==BITMAP_PATH_MODE
        if bitmap_path:
            if evidence.get("bitmap_path_reauthenticated") is not True:
                raise ValueError("DLMM bitmap path must be reauthenticated from source bytes")
        elif bin_array_pda(pool,index) not in bins:
            raise ValueError("authenticated active DLMM bin array missing")
        if directional is not None and (
                not isinstance(directional,dict) or
                directional.get("source_authenticated") is not True or
                directional.get("pool")!=pool or
                directional.get("active_bin_array_index")!=index or
                directional.get("input_is_x")!=(mint_in==x) or
                directional.get("bin_arrays")!=bins):
            raise ValueError("DLMM directional bin evidence does not match source route")
        enriched=dict(state,input_mint=mint_in,output_mint=mint_out,
                      active_bin_array_index=index,
                      directional_bin_source=directional,
                      bitmap_path_reauthenticated=bitmap_path)
        extension=evidence.get("authenticated_bitmap_extension")
        if extension is not None:
            from arb.meteora_dlmm_bin_preflight import bitmap_extension_pda
            claim=evidence.get("bitmap_extension_source")
            if (not isinstance(claim,dict) or claim.get("pool")!=pool
                    or claim.get("status")!="SOURCE_BITMAP_EXTENSION_AUTHENTICATED"
                    or claim.get("address")!=extension or extension!=bitmap_extension_pda(pool)):
                raise ValueError("unbound DLMM bitmap extension account")
        return build_swap(pool,enriched,owner,src,dst,state["oracle"],bins,
                          amount,floor,input_is_x=mint_in==x,
                          bitmap_extension=extension)
    if venue=="raydium_clmm":
        from arb.raydium_clmm_swap import build
        a,b=state["token_mint_0"],state["token_mint_1"]
        if (mint_in,mint_out) not in ((a,b),(b,a)):
            raise ValueError("CLMM mint direction mismatch")
        arrays=evidence.get("tick_arrays")
        if evidence.get("tick_arrays_authenticated") is not True or not isinstance(arrays,list) or not arrays:
            raise ValueError("authenticated CLMM tick arrays unavailable")
        extension=evidence.get("authenticated_clmm_bitmap_extension")
        if extension is not None:
            from arb.raydium_clmm_bitmap_extension_source import bitmap_pda
            claim=evidence.get("extended_tick_source")
            if (not isinstance(claim,dict) or claim.get("address")!=extension
                    or extension!=bitmap_pda(pool) or claim.get("ordered_arrays")!=arrays):
                raise ValueError("unbound CLMM bitmap extension")
        return build(pool,state,owner,src,dst,amount,floor,arrays,
                     input_is_token_0=mint_in==a,is_base_input=True,bitmap_extension=extension)
    if venue=="raydium_amm_v4":
        from arb.raydium_amm_v4_swap import build_swap
        a,b=state["base_mint"],state["quote_mint"]
        if (mint_in,mint_out) not in ((a,b),(b,a)):
            raise ValueError("AMM v4 mint direction mismatch")
        expected=("amm_authority","market_bids","market_asks",
                  "market_event_queue","market_base_vault",
                  "market_quote_vault","market_vault_signer")
        if evidence.get("market_accounts_authenticated") is not True or any(
                not isinstance(evidence.get(k),str) or not evidence[k] for k in expected):
            raise ValueError("authenticated AMM v4 OpenBook accounts unavailable")
        return build_swap(pool,state,*(evidence[k] for k in expected),
                          src,dst,owner,amount,floor,input_is_base=mint_in==a)
    if venue=="pumpswap":
        # Reuse the existing PumpSwap *exact-input* buy_exact_quote_in /
        # sell transaction builder. Its internally different wire formats
        # are not an atomic coordinator responsibility.
        from arb.pumpswap_instruction import build_instruction
        base,quote=state["base_mint"],state["quote_mint"]
        if (mint_in,mint_out)==(base,quote):
            direction="sell"
        elif (mint_in,mint_out)==(quote,base):
            direction="buy_exact_quote_in"
        else:
            raise ValueError("PumpSwap pool mints disagree")
        if evidence.get("account_addresses_authenticated") is not True:
            raise ValueError("PumpSwap fee/account address authentication missing")
        addresses=dict(evidence.get("account_addresses") or {})
        if addresses.get("pool")!=pool or addresses.get("user")!=owner:
            raise ValueError("PumpSwap pool or signer address mismatch")
        if (addresses.get("user_base_token_account")!=(src if mint_in==base else dst)
                or addresses.get("user_quote_token_account")!=(src if mint_in==quote else dst)):
            raise ValueError("PumpSwap user token direction mismatch")
        if (addresses.get("base_mint"),addresses.get("quote_mint"))!=(base,quote):
            raise ValueError("PumpSwap authenticated mint mismatch")
        from arb.pumpswap_trade_v2 import build_v2
        return build_v2(direction,addresses,amount,floor)
    raise ValueError("unsupported execution venue")



def audit_exact_input_payload(venue,state,mint_in,mint_out,positive,negative,amount,*,final_leg):
    """Independently decode supported exact-in ABI and rollback threshold.

    The source state binds the two direction-sensitive instruction encodings.
    The current N-leg simulator uses threshold 1 on positive instructions
    and u64::MAX on the final rollback leg. No other payload change is allowed.
    """
    import hashlib
    if (type(amount) is not int or not 0<amount<2**64 or type(final_leg) is not bool
            or type(positive) is not bytes or type(negative) is not bytes
            or mint_in==mint_out):
        raise ValueError("invalid exact-input packet audit inputs")
    def anchor(name):
        return hashlib.sha256(("global:"+name).encode()).digest()[:8]
    suffix=b""
    if venue=="orca":
        from arb.whirlpool_swap import MIN_SQRT,MAX_SQRT
        a,b=state["token_mint_a"],state["token_mint_b"]
        if (mint_in,mint_out) not in ((a,b),(b,a)):
            raise ValueError("Orca signed payload mint mismatch")
        down=mint_in==a
        prefix=anchor("swap")
        suffix=(MIN_SQRT if down else MAX_SQRT).to_bytes(16,"little")+bytes([1,down])
    elif venue=="pumpswap":
        a,b=state["base_mint"],state["quote_mint"]
        if (mint_in,mint_out) not in ((a,b),(b,a)):
            raise ValueError("PumpSwap signed payload mint mismatch")
        prefix=anchor("sell_v2" if mint_in==a else "buy_exact_quote_in_v2")
    elif venue=="raydium_cpmm":
        prefix=anchor("swap_base_input")
    elif venue=="raydium_clmm":
        prefix=anchor("swap_v2")
        suffix=bytes(16)+b"\x01"
    elif venue=="meteora_damm_v2":
        prefix=anchor("swap2")
        suffix=b"\x00"
    elif venue=="meteora_dlmm":
        prefix=anchor("swap")
    elif venue=="raydium_amm_v4":
        prefix=b"\x09"
    else:
        raise ValueError("unsupported exact-input packet audit venue")
    offset=len(prefix)
    if (len(positive)!=offset+16+len(suffix) or positive[:offset]!=prefix
            or positive[offset+16:]!=suffix):
        raise ValueError("signed exact-input instruction ABI or direction mismatch")
    actual=int.from_bytes(positive[offset:offset+8],"little")
    minimum=int.from_bytes(positive[offset+8:offset+16],"little")
    if actual!=amount or minimum!=1:
        raise ValueError("signed exact-input amount or positive minimum mismatch")
    expected_negative=(positive[:offset+8]+b"\xff"*8+positive[offset+16:]
                       if final_leg else positive)
    if negative!=expected_negative:
        raise ValueError("rollback instruction changed more than final output threshold")
    return {"venue":venue,"input_base_units":actual,"positive_minimum_output":minimum,
        "negative_minimum_output":2**64-1 if final_leg else minimum,
        "exact_input_abi_verified":True,"rollback_payload_verified":True,
        "actionable":False,"broadcast":False,"live_execution_approved":False}
