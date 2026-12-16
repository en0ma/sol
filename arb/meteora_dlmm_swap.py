"""Meteora DLMM legacy exact-input swap instruction, construction only.

IDL: MeteoraAg/dlmm-sdk idls/dlmm.json, instruction "swap".
Caller MUST independently authenticate pool, oracle, mint/vault accounts and
the ordered bin-array path. No quotes, RPC writes, live approval or broadcast.
"""
from solders.pubkey import Pubkey
from solders.instruction import Instruction, AccountMeta
from arb.meteora_dlmm import PROGRAM
from arb.token_vaults import TOKEN_PROGRAM
from arb.meteora_dlmm_bin_preflight import bin_array_pda,BITMAP_PATH_MODE

SWAP_DISCRIMINATOR=bytes([248,198,158,145,225,117,135,200])
EVENT_AUTHORITY_SEED=b"__event_authority"

def build_swap(pool,state,authority,user_input,user_output,oracle,
               bin_arrays,amount_in,min_amount_out,*,input_is_x,
               bitmap_extension=None):
    if type(input_is_x) is not bool:
        raise ValueError("DLMM direction must be explicit boolean")
    if any(type(v) is not int or not 0<v<1<<64 for v in (amount_in,min_amount_out)):
        raise ValueError("DLMM exact-input amount and nonzero threshold required")
    if state.get("status")!=0 or state.get("token_mint_x_program_flag")!=0 or state.get("token_mint_y_program_flag")!=0:
        raise ValueError("DLMM pool disabled or nonclassic token mint")
    if (state.get("input_mint") != (state["token_x_mint"] if input_is_x else state["token_y_mint"]) or
            state.get("output_mint") != (state["token_y_mint"] if input_is_x else state["token_x_mint"])):
        raise ValueError("DLMM input/output mint direction not verified")
    if len({state["token_x_mint"],state["token_y_mint"],state["reserve_x"],state["reserve_y"]})!=4:
        raise ValueError("DLMM pool mint or reserve duplicates")
    directional=state.get("directional_bin_source")
    from arb.meteora_dlmm_bitmap_path import EXTENDED_BITMAP_ARRAY_BUDGET,EXTENDED_BITMAP_POLICY
    extended=(isinstance(directional,dict) and directional.get("mode")==BITMAP_PATH_MODE
        and directional.get("extended_bitmap_policy")==EXTENDED_BITMAP_POLICY
        and directional.get("max_arrays_checked")==EXTENDED_BITMAP_ARRAY_BUDGET)
    max_count=EXTENDED_BITMAP_ARRAY_BUDGET if extended else 8 if directional is not None else 3
    if (not isinstance(bin_arrays,(tuple,list)) or
            not 1<=len(bin_arrays)<=max_count):
        raise ValueError("one to eight authenticated directional DLMM bin arrays required")
    if len(set(bin_arrays))!=len(bin_arrays):
        raise ValueError("DLMM bin array reuse")
    p=Pubkey.from_string(PROGRAM)
    keys=[pool, bitmap_extension or PROGRAM, state["reserve_x"],state["reserve_y"],
          user_input,user_output,state["token_x_mint"],state["token_y_mint"],
          oracle,PROGRAM,authority,TOKEN_PROGRAM,TOKEN_PROGRAM,
          str(Pubkey.find_program_address([EVENT_AUTHORITY_SEED],p)[0]),PROGRAM]
    if any(not isinstance(x,str) for x in keys):
        raise ValueError("missing DLMM account")
    # Optional accounts use the program ID as a readonly placeholder (Anchor).
    writable={0,2,3,4,5,8}
    if bitmap_extension is not None:
        writable.add(1)
    metas=[AccountMeta(Pubkey.from_string(key),i==10,i in writable)
           for i,key in enumerate(keys)]
    active_index=state.get("active_bin_array_index")
    if type(active_index) is not int:
        raise ValueError("authenticated DLMM active bin index required")
    active=bin_array_pda(pool,active_index)
    if directional is not None:
        if (not isinstance(directional,dict) or
                directional.get("source_authenticated") is not True or
                directional.get("pool")!=pool or
                directional.get("active_bin_array_index")!=active_index or
                directional.get("input_is_x") is not input_is_x or
                directional.get("bin_arrays")!=list(bin_arrays) or
                directional.get("max_arrays_checked")!=(EXTENDED_BITMAP_ARRAY_BUDGET if extended else 8)):
            raise ValueError("unbound directional DLMM source evidence")
        # The bitmap can legitimately skip absent neighboring bin-array PDAs.
        # Only already-captured, owner-authenticated accounts may be included;
        # they must be ordered by distance along this exact swap direction.
        step=-1 if input_is_x else 1
        if directional.get("mode")==BITMAP_PATH_MODE:
            indexes=directional.get("initialized_indexes")
            if (state.get("bitmap_path_reauthenticated") is not True
                    or not isinstance(indexes,list) or len(indexes)!=len(bin_arrays)
                    or any(type(i) is not int or not -6656<=i<6656
                           or (i-active_index)*step<0 for i in indexes)
                    or any((b-a)*step<=0 for a,b in zip(indexes,indexes[1:]))
                    or directional.get("bitmap_extension_address")!=bitmap_extension
                    or (bitmap_extension is None and any(not -512<=i<512 for i in indexes))):
                raise ValueError("unbound initialized DLMM bitmap path")
            ordered=[bin_array_pda(pool,i) for i in indexes]
            if ordered!=list(bin_arrays):
                raise ValueError("DLMM initialized bitmap path PDA mismatch")
        else:
            expected=[bin_array_pda(pool,active_index+step*i) for i in range(8)]
            ordered=[address for address in expected if address in bin_arrays]
            if not ordered or ordered[0]!=active or ordered!=list(bin_arrays):
                raise ValueError("DLMM directional source bin arrays out of order")
    else:
        allowed={bin_array_pda(pool,active_index+i) for i in (-1,0,1)}
        if active not in bin_arrays or any(x not in allowed for x in bin_arrays):
            raise ValueError("bin array path not within authenticated active neighborhood")
        # Legacy paired fixtures retain their original 3-array behavior.
        forward=bin_array_pda(pool,active_index-1 if input_is_x else active_index+1)
        reverse=bin_array_pda(pool,active_index+1 if input_is_x else active_index-1)
        ordered=[active]+[x for x in (forward,reverse) if x in bin_arrays]
        if len(ordered)!=len(bin_arrays):
            raise ValueError("DLMM source bin arrays cannot be ordered")
    metas.extend(AccountMeta(Pubkey.from_string(x),False,True) for x in ordered)
    data=SWAP_DISCRIMINATOR+amount_in.to_bytes(8,"little")+min_amount_out.to_bytes(8,"little")
    return Instruction(p,data,metas)
