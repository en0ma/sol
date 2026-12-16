"""Decode genuine Meteora DLMM BinArray liquidity, fail closed on layout.

Layout: discriminator(8), index(i64), version(u8), padding(7),
LB pair(32), 70 fixed Borsh Bin entries (144 bytes each).
Source: Meteora DLMM Codama BinArray/Bin definitions, account LEN 10136.
This is account-backed bin inventory only; no effective fee/executable quote.
"""
import base64
from arb.meteora_dlmm_bin_preflight import (
    BIN_ARRAY_DISC,BIN_ARRAY_SIZE,bin_array_pda
)
from arb.meteora_dlmm import PROGRAM
from arb.orca_whirlpool import b58

BIN_START=56
BIN_SIZE=144
EXPECTED_SIZE=BIN_START+BIN_ARRAY_SIZE*BIN_SIZE
SAFE={"actionable":False,"live_execution_approved":False,"broadcast":False}

def decode_bin_array(raw, *, pool, index):
    if type(raw) is not bytes or len(raw)!=EXPECTED_SIZE:
        raise ValueError("DLMM BinArray source bytes not the canonical 10136-byte layout")
    if raw[:8]!=BIN_ARRAY_DISC:
        raise ValueError("DLMM BinArray discriminator mismatch")
    actual=int.from_bytes(raw[8:16],"little",signed=True)
    if type(index)is not int or actual!=index:
        raise ValueError("DLMM BinArray index mismatch")
    if raw[16] not in (0,1,2):
        raise ValueError("unsupported DLMM BinArray version")
    if b58(raw[24:56])!=pool:
        raise ValueError("DLMM BinArray parent pool mismatch")
    bins=[]
    for i in range(BIN_ARRAY_SIZE):
        offset=BIN_START+i*BIN_SIZE
        def number(start,n):
            return int.from_bytes(raw[offset+start:offset+start+n],"little")
        amount_x=number(0,8)
        amount_y=number(8,8)
        price=number(16,16)
        # The remaining 112 bytes encode liquidity supply, rewards,
        # fee-per-token checkpoints, and volume counters. Their values
        # do not modify current spendable bin token amounts.
        liquidity_supply=number(32,16)
        if (amount_x or amount_y) and (price==0 or liquidity_supply==0):
            raise ValueError("DLMM funded bin has zero price or liquidity supply")
        bins.append({"bin_id":index*BIN_ARRAY_SIZE+i,
                     "amount_x":amount_x,"amount_y":amount_y,
                     "price_q64":price,
                     "liquidity_supply":liquidity_supply,
                     "open_order_amount":number(112,8),
                     "processed_order_remaining_amount":number(128,8),
                     "limit_order_ask_side":number(140,1)})
    return {"pool":pool,"array_index":index,"array_version":raw[16],
            "bin_count":BIN_ARRAY_SIZE,"bins":bins,
            "active_bin_fee_verified":False,"protocol_exact_verified":False,**SAFE}

def decode_from_fixture(fixture, *, pool, array_index):
    from arb.source_snapshot_manifest import verify
    verify(fixture)
    if any(fixture.get(k) is not False for k in SAFE):
        raise ValueError("unsafe DLMM source fixture")
    pda=bin_array_pda(pool,array_index)
    if pda not in fixture["state_account_addresses"]:
        raise ValueError("canonical DLMM BinArray missing from single-slot state inventory")
    account=fixture["accounts"][pda]
    if account.get("owner")!=PROGRAM or account.get("executable") is not False:
        raise ValueError("DLMM BinArray owner mismatch")
    encoded=account.get("data")
    if not isinstance(encoded,list) or len(encoded)!=2 or encoded[1]!="base64":
        raise ValueError("DLMM BinArray base64 source unavailable")
    raw=base64.b64decode(encoded[0],validate=True)
    result=decode_bin_array(raw,pool=pool,index=array_index)
    return {**result,"source_slot":fixture["state_accounts_observed_slot"],
            "bin_array_pda":pda,"source_account_verified":True,**SAFE}

def directional_bins(decoded_arrays, *, active_id, x_to_y, maximum_bins=70):
    if (type(active_id)is not int or type(x_to_y)is not bool
            or type(maximum_bins)is not int or not 1<=maximum_bins<=210):
        raise ValueError("invalid DLMM active bin direction")
    all_bins={}
    for decoded in decoded_arrays:
        if not isinstance(decoded,dict) or decoded.get("source_account_verified") is not True:
            raise ValueError("source-authenticated DLMM arrays required")
        for b in decoded["bins"]:
            if b["bin_id"] in all_bins:
                raise ValueError("overlapping DLMM bin arrays")
            all_bins[b["bin_id"]]=b
    direction=-1 if x_to_y else 1
    selected=[]
    current=active_id
    while current in all_bins and len(selected)<maximum_bins:
        b=all_bins[current]
        selected.append({**{k:b[k] for k in ("bin_id","amount_x","amount_y","price_q64")},
            **{k:b[k] for k in ("open_order_amount","processed_order_remaining_amount","limit_order_ask_side") if k in b}})
        current+=direction
    return {"bins":selected,"dynamic_fee_verified":False,
            "protocol_exact_verified":False,**SAFE}


# Official SDK LbPair::bitmap_range, BinArrayBitmapExtension::bit and
# shift_active_bin_if_empty_gap. Internal bitmap begins after the oracle key.
def bitmap_initialized(raw,index,*,extension_raw=None):
    from arb.meteora_dlmm import DISC,SIZE
    if type(raw) is not bytes or len(raw)!=SIZE or raw[:8]!=DISC or type(index) is not int:
        raise ValueError("invalid DLMM pool bitmap input")
    if -512<=index<512:
        return bool((int.from_bytes(raw[584:712],"little")>>(index+512))&1)
    if not -6656<=index<6656 or extension_raw is None:
        return None
    from arb.meteora_dlmm_bin_preflight import BITMAP_EXTENSION_DISC,BITMAP_EXTENSION_SIZE
    if (type(extension_raw) is not bytes or len(extension_raw)!=BITMAP_EXTENSION_SIZE
            or extension_raw[:8]!=BITMAP_EXTENSION_DISC):
        raise ValueError("invalid DLMM extension bitmap bytes")
    bit=index-512 if index>=512 else -index-513
    offset=40 if index>=512 else 808
    return bool((int.from_bytes(extension_raw[offset:offset+768],"little")>>bit)&1)


def bitmap_directional_bins(fixture,*,pool,active_id,x_to_y,proof,maximum_arrays=None):
    """Walk only source-captured initialized arrays with proven empty gaps.

    At most eight source window positions, never synthesize bins or skip a
    missing set bit. An unavailable external bitmap ends the coverage.
    Existing contiguous fixtures remain supported by directional_bins.
    """
    from arb.source_snapshot_manifest import verify
    from arb.meteora_dlmm_bin_preflight import (active_bin_array_index,
        verify_directional_bin_snapshot,verified_bitmap_extension_address)
    from arb.meteora_dlmm_bitmap_path import valid_bitmap_budget,EXTENDED_BITMAP_ARRAY_BUDGET,EXTENDED_BITMAP_POLICY
    verify(fixture)
    if maximum_arrays is None:
        claim=proof.get("directional_bin_source",{}) if isinstance(proof,dict) else {}
        maximum_arrays=EXTENDED_BITMAP_ARRAY_BUDGET if claim.get("extended_bitmap_policy")==EXTENDED_BITMAP_POLICY else 8
    if (any(fixture.get(k) is not False for k in SAFE)
            or pool not in fixture["state_account_addresses"]
            or type(x_to_y) is not bool or not valid_bitmap_budget(maximum_arrays) or not isinstance(proof,dict)
            or proof.get("bitmap_extension_source") is None):
        raise ValueError("bound DLMM bitmap directional fixture required")
    source=proof.get("directional_bin_source")
    center=active_bin_array_index(active_id)
    if (not isinstance(source,dict) or source.get("active_bin_array_index")!=center
            or source.get("input_is_x") is not x_to_y):
        raise ValueError("DLMM bitmap source direction mismatch")
    if maximum_arrays>8 and (source.get("extended_bitmap_policy")!=EXTENDED_BITMAP_POLICY
            or source.get("max_arrays_checked")!=EXTENDED_BITMAP_ARRAY_BUDGET):
        raise ValueError("extended DLMM pricing requires authenticated extended capture")
    from arb.meteora_dlmm_bitmap_path import research_array_limit
    maximum_arrays=research_array_limit(maximum_arrays)
    accounts=fixture["accounts"]
    verify_directional_bin_snapshot(pool,source,accounts)
    extension=verified_bitmap_extension_address(pool,proof,fixture)
    account=accounts[pool]
    if account.get("owner")!=PROGRAM or account.get("executable") is not False:
        raise ValueError("DLMM source bitmap pool owner mismatch")
    raw=base64.b64decode(account["data"][0],validate=True)
    from arb.meteora_dlmm import decode
    if decode(raw)["active_id"]!=active_id:
        raise ValueError("DLMM source bitmap active bin mismatch")
    ext_raw=base64.b64decode(accounts[extension]["data"][0],validate=True) if extension else None
    step=-1 if x_to_y else 1
    bins=[];arrays=[];skipped=[];missing=[]
    stop="CAPTURED_DIRECTIONAL_WINDOW_LIMIT"
    from arb.meteora_dlmm_bin_preflight import BITMAP_PATH_MODE
    bitmap_path=source.get("mode")==BITMAP_PATH_MODE
    if bitmap_path and source["initialized_indexes"][0]!=center:
        first=source["initialized_indexes"][0]
        if (first-center)*step<=0:
            raise ValueError("DLMM initial bitmap shift direction differs")
        for gap in range(center,first,step):
            if bitmap_initialized(raw,gap,extension_raw=ext_raw) is not False:
                raise ValueError("DLMM initial shift skipped unknown or initialized array")
            skipped.append(gap)
    previous=None
    for observation in source["observations"][:maximum_arrays]:
        index=observation["index"]
        address=observation["address"]
        if bitmap_path and previous is not None:
            for gap in range(previous+step,index,step):
                if bitmap_initialized(raw,gap,extension_raw=ext_raw) is not False:
                    raise ValueError("DLMM bitmap path skipped unknown or initialized array")
                skipped.append(gap)
        previous=index
        initialized=bitmap_initialized(raw,index,extension_raw=ext_raw)
        if initialized is None:
            stop="UNAVAILABLE_BITMAP_COVERAGE"
            missing.append({"array_index":index,"reason":stop})
            break
        if not initialized:
            if address in accounts:
                decoded=decode_from_fixture(fixture,pool=pool,array_index=index)
                if any(b["amount_x"] or b["amount_y"] or b["open_order_amount"]
                       or b["processed_order_remaining_amount"] for b in decoded["bins"]):
                    raise ValueError("DLMM clear bitmap conflicts with captured funded bin array")
            if index==center:
                # The existing fee schedule starts at the authenticated
                # active bin. Do not extrapolate initial empty-array shifts.
                stop="ACTIVE_ARRAY_BITMAP_CLEAR"
                missing.append({"array_index":index,"reason":stop})
                break
            skipped.append(index)
            continue
        if address not in fixture["state_account_addresses"]:
            stop="INITIALIZED_ARRAY_NOT_CAPTURED"
            missing.append({"array_index":index,"reason":stop})
            break
        decoded=decode_from_fixture(fixture,pool=pool,array_index=index)
        arrays.append(decoded)
        ordered=decoded["bins"][::-1] if x_to_y else decoded["bins"]
        for b in ordered:
            if (b["bin_id"]-active_id)*step<0:
                continue
            bins.append({k:b[k] for k in ("bin_id","amount_x","amount_y","price_q64",
                "open_order_amount","processed_order_remaining_amount","limit_order_ask_side")})
    if stop=="CAPTURED_DIRECTIONAL_WINDOW_LIMIT" and len(source["observations"])>maximum_arrays:
        stop="RESEARCH_DIRECTIONAL_ARRAY_LIMIT"
    return {"bins":bins,"arrays":arrays,"missing_arrays":missing,
            "verified_empty_arrays":skipped,"coverage_status":stop,
            "source_slot":fixture["state_accounts_observed_slot"],"source_bitmap_verified":True,
            "protocol_exact_verified":False,**SAFE}


def bitmap_gap_fee_options(fixture,pool,bins,active_id,skipped):
    """Supply original extension bytes only for the extended bitmap walk.

    Ordinary legacy fee schedules retain their representation. Long/initial
    gaps require a second bitmap authentication inside the fee decoder, not
    just a caller-provided list of purported clear arrays.
    """
    if not bins or (bins[0]["bin_id"]==active_id and len(skipped)<=7 and len(bins)<=560):
        return {}
    from arb.meteora_dlmm_bin_preflight import BITMAP_PATH_MODE,verified_bitmap_extension_address
    matches=[p for p in fixture["leg_evidence_by_index"] if p.get("pool")==pool
             and p.get("venue")=="meteora_dlmm"]
    if len(matches)!=1:
        raise ValueError("DLMM extended fee walk source identity differs")
    proof=matches[0]["auxiliary"]
    if proof.get("directional_bin_source",{}).get("mode")!=BITMAP_PATH_MODE:
        raise ValueError("DLMM extended fee walk requires initialized bitmap path")
    extension=verified_bitmap_extension_address(pool,proof,fixture)
    raw=base64.b64decode(fixture["accounts"][extension]["data"][0],validate=True) if extension else None
    return {"authenticate_bitmap_gaps":True,"extension_raw":raw}


def bounded_active_bin_input_candidates(bin_record,*,amount_in,x_to_y,fee_on_input,limit_order_support):
    """Pick smaller controls strictly inside one genuine funded MM bin.

    Zero-fee sizing limits output capacity; the existing native bin engine
    checks complete fills at both zero and maximum fee. This is not an
    assertion of effective fee or executable liquidity.
    """
    from arb.meteora_dlmm_bin_quote import quote_bins
    from arb.meteora_dlmm_source_fee_decoder import MAX_FEE_NUMERATOR
    if (type(amount_in) is not int or not 0<amount_in<2**64 or type(x_to_y) is not bool
            or type(fee_on_input) is not bool or type(limit_order_support) is not bool):
        raise ValueError("invalid active-bin research size input")
    capacity=bin_record["amount_y" if x_to_y else "amount_x"]
    price=bin_record["price_q64"]
    if type(capacity) is not int or not 0<=capacity<2**64 or type(price) is not int or not 0<price<2**128:
        raise ValueError("invalid source active-bin capacity")
    if capacity<2:
        return []
    # Do not silently ignore matching order liquidity even on a partial
    # MM fill: the hint is explicitly scoped to market-maker-only bins.
    if limit_order_support and bool(bin_record["limit_order_ask_side"])!=x_to_y and (
            bin_record["open_order_amount"] or bin_record["processed_order_remaining_amount"]):
        return []
    q=1<<64
    numerator,denominator=(price,q) if x_to_y else (q,price)
    if amount_in*numerator//denominator<=capacity:
        return []
    result=[]
    for target in sorted({max(1,capacity//2),max(1,capacity*3//4)}):
        candidate=(target*denominator+numerator-1)//numerator
        if not 0<candidate<amount_in or candidate in result:
            continue
        try:
            outcomes=[quote_bins(amount_in=candidate,swap_x_for_y=x_to_y,bins=[bin_record],
                        total_fee_rate=rate,max_bins=1,fee_on_input=fee_on_input,
                        limit_order_support=limit_order_support)
                      for rate in (0,MAX_FEE_NUMERATOR)]
        except ValueError:
            continue
        if all(0<o["amount_out"]<capacity and o["exact_input_filled"] for o in outcomes):
            result.append(candidate)
    return result


def source_active_bin_size_plan(fixture,*,amount_in):
    from arb.fixture_quote_execution_pipeline import extract_pool_states
    from arb.meteora_dlmm_bin_preflight import (active_bin_array_index,
        verified_bitmap_extension_address,verify_directional_bin_snapshot)
    from arb.meteora_dlmm_source_fee_decoder import static_parameters,limit_order_supported
    rows=extract_pool_states(fixture)
    if not rows or rows[0]["venue"]!="meteora_dlmm" or any(fixture.get(k) is not False for k in SAFE):
        raise ValueError("first-leg authenticated DLMM source required")
    row=rows[0];pool=row["address"];state=row["decoded_pool_state"]
    mint=fixture["route_mints"][0]
    direction=mint==state["token_x_mint"]
    if mint not in (state["token_x_mint"],state["token_y_mint"]):
        raise ValueError("DLMM active-bin size mint mismatch")
    proof=fixture["leg_evidence_by_index"][0]["auxiliary"]
    if (proof.get("bitmap_extension_source",{}).get("status")!="SOURCE_BITMAP_EXTENSION_ABSENT"
            or verified_bitmap_extension_address(pool,proof,fixture) is not None):
        raise ValueError("DLMM active-bin sizing requires observed extension absence")
    source=proof["directional_bin_source"]
    active=state["active_id"];index=active_bin_array_index(active)
    if source["input_is_x"] is not direction or source["active_bin_array_index"]!=index:
        raise ValueError("DLMM active-bin sizing source direction mismatch")
    verify_directional_bin_snapshot(pool,source,fixture["accounts"])
    decoded=decode_from_fixture(fixture,pool=pool,array_index=index)
    bin_record=decoded["bins"][active%70]
    raw=base64.b64decode(fixture["accounts"][pool]["data"][0],validate=True)
    mode=static_parameters(raw)["collect_fee_mode"]
    if mode not in (0,1):
        raise ValueError("unsupported DLMM fee collection mode")
    candidates=bounded_active_bin_input_candidates(bin_record,amount_in=amount_in,
        x_to_y=direction,fee_on_input=(mode==0 or not direction),
        limit_order_support=limit_order_supported(raw))
    return {"status":"SOURCE_DLMM_ACTIVE_BIN_SIZE_HINT_ONLY","pool":pool,
        "source_slot":row["snapshot_slot"],"manifest_sha256":fixture["state_account_manifest_sha256"],
        "input_mint":mint,"input_base_units":amount_in,"active_bin_id":active,
        "active_bin_array":decoded["bin_array_pda"],"price_q64":str(bin_record["price_q64"]),
        "output_capacity":bin_record["amount_y" if direction else "amount_x"],
        "candidate_amounts":candidates,"protocol_exact_verified":False,**SAFE}


def directional_mm_capacity(bins, *, x_to_y, limit_order_support):
    """Compute zero-fee exact-input capacity of the retained MM-only prefix.

    This is a bounded source inventory calculation, NOT executable liquidity.
    Stop before matching limit orders, even when the bin also holds MM funds.
    No price or liquidity is inferred for missing arrays.
    """
    from arb.meteora_dlmm_bitmap_path import MAX_BITMAP_BINS
    if (type(x_to_y) is not bool or type(limit_order_support) is not bool
            or not isinstance(bins,list) or len(bins)>MAX_BITMAP_BINS):
        raise ValueError("invalid DLMM directional capacity inventory")
    q=1<<64
    prefix=[]; capacity=0; output=0; funded=0; prior=None
    stopped=False
    for b in bins:
        if (not isinstance(b,dict) or any(type(b.get(k)) is not int for k in
                ("bin_id","price_q64","amount_x","amount_y"))
                or not 0<=b["amount_x"]<2**64 or not 0<=b["amount_y"]<2**64
                or not 0<=b["price_q64"]<2**128):
            raise ValueError("invalid directional DLMM bin")
        idx=b["bin_id"]
        if prior is not None and (idx>=prior if x_to_y else idx<=prior):
            raise ValueError("invalid directional DLMM bin order")
        prior=idx
        if limit_order_support:
            opened=b.get("open_order_amount"); processing=b.get("processed_order_remaining_amount")
            side=b.get("limit_order_ask_side")
            if (type(opened) is not int or not 0<=opened<2**64
                    or type(processing) is not int or not 0<=processing<2**64
                    or type(side) is not int or side not in (0,1)):
                raise ValueError("invalid directional DLMM order inventory")
            if bool(side)!=x_to_y and (opened or processing):
                stopped=True
                break
        out=b["amount_y" if x_to_y else "amount_x"]
        price=b["price_q64"]
        if out:
            if not price:
                raise ValueError("funded DLMM bin has no price")
            numerator,denominator=(price,q) if x_to_y else (q,price)
            capacity+=(out*denominator+numerator-1)//numerator
            output+=out
            funded+=1
        prefix.append(b)
    return {"bins":prefix,"zero_fee_input_capacity":capacity,
            "gross_output_capacity":output,"funded_bins":funded,
            "matching_orders_blocked":stopped}


def directional_mm_input_candidates(bins, *, amount_in, x_to_y, fee_on_input,
                                    limit_order_support):
    """Select smaller sizes that fully fill at both explicit fee endpoints.

    Test zero fee and protocol maximum, not guessed effective fees. Use
    the existing integer native quote engine, with a strict positive output
    and no exhaustion of the retained aggregate output inventory.
    """
    from arb.meteora_dlmm_bin_quote import quote_bins
    from arb.meteora_dlmm_source_fee_decoder import MAX_FEE_NUMERATOR
    if type(amount_in) is not int or not 0<amount_in<2**64 or type(fee_on_input) is not bool:
        raise ValueError("invalid DLMM directional sizing amount")
    coverage=directional_mm_capacity(bins,x_to_y=x_to_y,
                                     limit_order_support=limit_order_support)
    prefix=coverage["bins"]
    cap=coverage["zero_fee_input_capacity"]
    if not prefix or not cap or coverage["gross_output_capacity"]<2:
        return []
    def endpoints(size):
        try:
            quotes=[quote_bins(amount_in=size,swap_x_for_y=x_to_y,bins=prefix,
                    total_fee_rate=rate,max_bins=len(prefix),fee_on_input=fee_on_input,
                    limit_order_support=limit_order_support)
                    for rate in (0,MAX_FEE_NUMERATOR)]
        except ValueError:
            return None
        if all(q["exact_input_filled"] and 0<q["amount_out"]<coverage["gross_output_capacity"]
               for q in quotes):
            return quotes
        return None
    if endpoints(amount_in) is not None:
        # A runtime rejection with adequate modeled depth is not evidence
        # that changing the amount can repair an account or activation fault.
        return []
    upper=min(amount_in-1,cap-1,2**64-1)
    if upper<1:
        return []
    # Distinct bounded probes cover a large-depth bin and tiny capacities.
    sizes=sorted({upper,upper*3//4,upper//2,upper//4,upper//10,
                  amount_in//10,amount_in//100,amount_in//1000},reverse=True)
    results=[]
    for size in sizes:
        if not 0<size<=upper:
            continue
        quotes=endpoints(size)
        if quotes is not None:
            results.append({"amount":size,"zero_fee_output":quotes[0]["amount_out"],
                "maximum_fee_output":quotes[1]["amount_out"],
                "zero_fee_bins":[b["bin_id"] for b in quotes[0]["bins_traversed"]],
                "maximum_fee_bins":[b["bin_id"] for b in quotes[1]["bins_traversed"]]})
            if len(results)==3:
                break
    return results


def source_directional_mm_coverage(fixture, leg_index):
    """Bind capacity calculations to the actual direction and captured bitmap."""
    from arb.fixture_quote_execution_pipeline import extract_pool_states
    from arb.meteora_dlmm_source_fee_decoder import static_parameters,limit_order_supported
    from arb.meteora_dlmm_bin_preflight import BITMAP_PATH_MODE
    rows=extract_pool_states(fixture)
    if (type(leg_index) is not int or not 0<=leg_index<len(rows)
            or rows[leg_index]["venue"]!="meteora_dlmm"
            or any(fixture.get(k) is not False for k in SAFE)):
        raise ValueError("authenticated DLMM directional source leg required")
    row=rows[leg_index];pool=row["address"];state=row["decoded_pool_state"]
    mint=fixture["route_mints"][leg_index]
    if mint not in (state["token_x_mint"],state["token_y_mint"]):
        raise ValueError("DLMM source sizing direction mismatch")
    direction=mint==state["token_x_mint"]
    proof=fixture["leg_evidence_by_index"][leg_index]["auxiliary"]
    source=proof.get("directional_bin_source")
    if not isinstance(source,dict) or source.get("mode")!=BITMAP_PATH_MODE:
        raise ValueError("DLMM directional sizing requires initialized bitmap source")
    walk=bitmap_directional_bins(fixture,pool=pool,active_id=state["active_id"],
        x_to_y=direction,proof=proof)
    raw=base64.b64decode(fixture["accounts"][pool]["data"][0],validate=True)
    mode=static_parameters(raw)["collect_fee_mode"]
    if mode not in (0,1):
        raise ValueError("unsupported DLMM fee collection mode")
    orders=limit_order_supported(raw)
    cap=directional_mm_capacity(walk["bins"],x_to_y=direction,limit_order_support=orders)
    evidence={"status":"SOURCE_DLMM_DIRECTIONAL_MM_CAPACITY_ONLY","pool":pool,
        "source_slot":row["snapshot_slot"],"manifest_sha256":fixture["state_account_manifest_sha256"],
        "input_mint":mint,"leg_index":leg_index,"input_is_x":direction,
        "active_bin_id":state["active_id"],"array_indexes":[a["array_index"] for a in walk["arrays"]],
        "coverage_status":walk["coverage_status"],"bitmap_path_stop_reason":("ARRAY_ACCOUNT_BUDGET" if walk["coverage_status"]=="RESEARCH_DIRECTIONAL_ARRAY_LIMIT" else source.get("stop_reason")),
        "walked_bins":len(walk["bins"]),"funded_bins":cap["funded_bins"],
        "verified_empty_arrays":walk["verified_empty_arrays"],
        "zero_fee_input_capacity":str(cap["zero_fee_input_capacity"]),
        "gross_output_capacity":str(cap["gross_output_capacity"]),
        "matching_orders_blocked":cap["matching_orders_blocked"],
        "fee_on_input":mode==0 or not direction,"limit_order_support":orders,
        "protocol_exact_verified":False,**SAFE}
    return evidence,walk["bins"]


def single_output_boundary_input(bins,rates,*,amount_in,x_to_y,fee_on_input,limit_order_support):
    """Model exact draining of a singleton MM bin at an integer boundary.

    A one-unit output or one-unit net-input capacity can have no interior
    positive-output size. Use only the source-clock dynamic fee model and
    the ordinary bin engine, without overshoot.
    This is a fragile modeled boundary, not protocol parity or executable
    capacity; do not infer any remaining liquidity beyond the observed bin.
    """
    from arb.meteora_dlmm_bin_quote import quote_bins,DEN,Q
    from arb.meteora_dlmm_source_fee_decoder import MAX_FEE_NUMERATOR
    if (type(amount_in) is not int or not 0<amount_in<2**64
            or type(fee_on_input) is not bool):
        raise ValueError("invalid DLMM singleton boundary input")
    coverage=directional_mm_capacity(bins,x_to_y=x_to_y,limit_order_support=limit_order_support)
    if (coverage["matching_orders_blocked"]
            or coverage["funded_bins"]!=1
            or min(coverage["gross_output_capacity"],coverage["zero_fee_input_capacity"])!=1):
        return None
    if (not isinstance(rates,list) or len(rates)!=len(bins)
            or any(not isinstance(r,dict) or r.get("bin_id")!=b["bin_id"]
                or type(r.get("effective_fee_rate")) is not int
                or not 0<=r["effective_fee_rate"]<=MAX_FEE_NUMERATOR
                for b,r in zip(bins,rates))):
        raise ValueError("DLMM singleton dynamic fee trajectory mismatch")
    output_key="amount_y" if x_to_y else "amount_x"
    index=next(i for i,b in enumerate(bins) if b[output_key])
    b=bins[index];rate=rates[index]["effective_fee_rate"];price=b["price_q64"]
    capacity=b[output_key]
    net=(capacity*Q+price-1)//price if x_to_y else (capacity*price+Q-1)//Q
    if net!=coverage["zero_fee_input_capacity"]:
        raise ValueError("DLMM boundary capacity differs from directional inventory")
    fee=(net*rate+DEN-rate-1)//(DEN-rate) if fee_on_input else 0
    output_fee=0 if fee_on_input else (capacity*rate+DEN-1)//DEN
    expected_output=capacity-output_fee
    if expected_output<=0:
        return None
    exact=net+fee
    if not 0<exact<amount_in:
        return None
    enriched=[{**b,"effective_fee_rate":r["effective_fee_rate"]} for b,r in zip(bins,rates)]
    try:
        quote=quote_bins(amount_in=exact,swap_x_for_y=x_to_y,bins=enriched,
            total_fee_rate=0,max_bins=len(enriched),fee_on_input=fee_on_input,
            limit_order_support=limit_order_support)
    except ValueError:
        return None
    consumed=quote["bins_traversed"]
    if (quote["exact_input_filled"] is not True or quote["amount_out"]!=expected_output
            or quote["fee_on_input"] is not fee_on_input
            or quote["fee_output_base_units"]!=output_fee
            or quote["fee_input_base_units"]!=fee or len(consumed)!=1
            or consumed[0]["bin_id"]!=b["bin_id"]
            or consumed[0]["gross_input_base_units"]!=exact
            or consumed[0]["gross_output_base_units"]!=capacity):
        raise ValueError("DLMM singleton boundary model reconciliation failed")
    return {"amount":exact,"net_input":net,"fee_input":fee,"output":expected_output,
            "gross_output":capacity,"fee_output":output_fee,"fee_on_input":fee_on_input,
            "bin_id":b["bin_id"],"effective_fee_rate":rate,
            "entire_retained_output_consumed":True,"protocol_exact_verified":False,**SAFE}


def source_single_output_boundary(fixture,evidence,bins,*,amount_in):
    from arb.next_ten_fork_pool_probe import contextual_pricing_clock
    from arb.meteora_dlmm import decode
    from arb.meteora_dlmm_source_fee_decoder import dynamic_fee_rate_by_bin
    if (min(int(evidence["gross_output_capacity"]),int(evidence["zero_fee_input_capacity"]))!=1
            or evidence["matching_orders_blocked"]):
        return None
    clock=contextual_pricing_clock(fixture)
    if clock is None:
        return None
    raw=base64.b64decode(fixture["accounts"][evidence["pool"]]["data"][0],validate=True)
    state=decode(raw)
    direction=evidence["input_is_x"]
    schedule=dynamic_fee_rate_by_bin(raw,bin_step=state["bin_step"],
        observed_unix=clock["clock"]["unix_timestamp"],active_bin_id=state["active_id"],
        visited_bin_ids=[b["bin_id"] for b in bins],swap_x_for_y=direction,
        allow_output_fee=True,verified_empty_arrays=evidence["verified_empty_arrays"],
        **bitmap_gap_fee_options(fixture,evidence["pool"],bins,state["active_id"],
                                 evidence["verified_empty_arrays"]))
    if schedule["fee_on_input"] is not evidence["fee_on_input"]:
        raise ValueError("DLMM singleton source fee denomination differs")
    model=single_output_boundary_input(bins,schedule["rates"],amount_in=amount_in,
        x_to_y=direction,fee_on_input=schedule["fee_on_input"],limit_order_support=evidence["limit_order_support"])
    return None if model is None else {**model,"pricing_clock":clock}


def contextual_mm_prefix_candidates(bins,rates,*,amount_in,x_to_y,fee_on_input,limit_order_support):
    """Probe exact cumulative input boundaries of the retained MM walk.

    Unlike a zero/max-fee intersection, this uses only one explicit source
    fee trajectory. Every proposed amount is repriced by quote_bins; no
    capacity from matching limit orders or unknown arrays is included.
    """
    from arb.meteora_dlmm_bin_quote import quote_bins,DEN,Q
    from arb.meteora_dlmm_source_fee_decoder import MAX_FEE_NUMERATOR
    if (type(amount_in) is not int or not 0<amount_in<2**64
            or type(fee_on_input) is not bool or not isinstance(rates,list)
            or len(rates)!=len(bins)
            or any(not isinstance(r,dict) or r.get("bin_id")!=b["bin_id"]
                or type(r.get("effective_fee_rate")) is not int
                or not 0<=r["effective_fee_rate"]<=MAX_FEE_NUMERATOR
                for b,r in zip(bins,rates))):
        raise ValueError("invalid contextual MM prefix sizing parameters")
    coverage=directional_mm_capacity(bins,x_to_y=x_to_y,limit_order_support=limit_order_support)
    prefix=coverage["bins"]
    if not prefix or not coverage["funded_bins"] or coverage["matching_orders_blocked"]:
        return []
    enriched=[{**b,"effective_fee_rate":r["effective_fee_rate"]}
              for b,r in zip(prefix,rates)]
    output_key="amount_y" if x_to_y else "amount_x"
    cumulative=0;boundaries=[]
    for b in enriched:
        capacity=b[output_key]
        if not capacity:
            continue
        price=b["price_q64"];rate=b["effective_fee_rate"]
        net=(capacity*Q+price-1)//price if x_to_y else (capacity*price+Q-1)//Q
        gross=net+(net*rate+DEN-rate-1)//(DEN-rate) if fee_on_input else net
        cumulative+=gross
        if cumulative>=amount_in or cumulative>=2**64:
            break
        boundaries.append((cumulative,b["bin_id"]))
    # Select at most three distinct complete, largest-first prefix drains.
    # A rejected zero-output bin cannot be skipped by this model.
    results=[]
    for size,bin_id in reversed(boundaries[-8:]):
        try:
            q=quote_bins(amount_in=size,swap_x_for_y=x_to_y,bins=enriched,
                total_fee_rate=0,max_bins=len(enriched),fee_on_input=fee_on_input,
                limit_order_support=limit_order_support)
        except ValueError:
            continue
        trace=q["bins_traversed"]
        if (q["exact_input_filled"] is not True or q["fee_on_input"] is not fee_on_input
                or sum(b["gross_input_base_units"] for b in trace)!=size
                or trace[-1]["bin_id"]!=bin_id
                or not 0<q["amount_out"]<2**64
                or sum(b["output_base_units"] for b in trace)!=q["amount_out"]
                or sum(b["fee_input_base_units"] for b in trace)!=q["fee_input_base_units"]
                or sum(b["fee_output_base_units"] for b in trace)!=q["fee_output_base_units"]):
            raise ValueError("contextual MM prefix amount reconciliation failed")
        results.append({"amount":size,"output":q["amount_out"],
            "fee_input":q["fee_input_base_units"],"fee_output":q["fee_output_base_units"],
            "last_bin_id":bin_id,"consumed_bin_ids":[b["bin_id"] for b in trace],
            "fee_on_input":fee_on_input,"protocol_exact_verified":False,**SAFE})
        if len(results)==3:
            break
    return results


def source_contextual_mm_prefix_candidates(fixture,evidence,bins,*,amount_in):
    from arb.next_ten_fork_pool_probe import contextual_pricing_clock
    from arb.meteora_dlmm import decode
    from arb.meteora_dlmm_source_fee_decoder import dynamic_fee_rate_by_bin
    if not bins or not evidence["funded_bins"] or evidence["matching_orders_blocked"]:
        return None
    clock=contextual_pricing_clock(fixture)
    if clock is None:
        return None
    raw=base64.b64decode(fixture["accounts"][evidence["pool"]]["data"][0],validate=True)
    state=decode(raw)
    schedule=dynamic_fee_rate_by_bin(raw,bin_step=state["bin_step"],
        observed_unix=clock["clock"]["unix_timestamp"],active_bin_id=state["active_id"],
        visited_bin_ids=[b["bin_id"] for b in bins],swap_x_for_y=evidence["input_is_x"],
        allow_output_fee=True,verified_empty_arrays=evidence["verified_empty_arrays"],
        **bitmap_gap_fee_options(fixture,evidence["pool"],bins,state["active_id"],
                                 evidence["verified_empty_arrays"]))
    if schedule["fee_on_input"] is not evidence["fee_on_input"]:
        raise ValueError("contextual MM prefix source fee denomination differs")
    candidates=contextual_mm_prefix_candidates(bins,schedule["rates"],amount_in=amount_in,
        x_to_y=evidence["input_is_x"],fee_on_input=evidence["fee_on_input"],
        limit_order_support=evidence["limit_order_support"])
    return {"pricing_clock":clock,"candidates":candidates,
        "protocol_exact_verified":False,**SAFE}


def order_aware_capacity_boundaries(bins,rates,*,x_to_y,fee_on_input,bin_step,bin_range):
    """Calculate integer layer input boundaries from an authenticated bin walk.

    MM, processed and open layers round independently. Fee is charged
    once per bin; no unknown array or nonmatching order is included.
    """
    from arb.meteora_dlmm_bin_quote import Q,DEN,matching_order_layers,source_bin_price_from_id
    from arb.meteora_dlmm_source_fee_decoder import MAX_FEE_NUMERATOR
    from arb.meteora_dlmm_bitmap_path import MAX_BITMAP_BINS
    if (not isinstance(bins,list) or not 1<=len(bins)<=MAX_BITMAP_BINS
            or not isinstance(rates,list) or len(rates)!=len(bins)
            or type(x_to_y) is not bool or type(fee_on_input) is not bool
            or type(bin_step) is not int or not 0<bin_step<10000
            or not isinstance(bin_range,(tuple,list)) or len(bin_range)!=2
            or any(type(v) is not int for v in bin_range)
            or not -443636<=bin_range[0]<=bin_range[1]<=443636):
        raise ValueError("invalid native DLMM order capacity inventory")
    cumulative=0;output=0;prior=None;rows=[];funded=0;order_bins=0
    for b,r in zip(bins,rates):
        if (not isinstance(b,dict) or not isinstance(r,dict)
                or any(type(b.get(k)) is not int for k in ("bin_id","price_q64","amount_x","amount_y"))
                or not 0<=b["amount_x"]<2**64 or not 0<=b["amount_y"]<2**64
                or not 0<=b["price_q64"]<2**128 or r.get("bin_id")!=b["bin_id"]
                or type(r.get("effective_fee_rate")) is not int
                or not 0<=r["effective_fee_rate"]<=MAX_FEE_NUMERATOR):
            raise ValueError("invalid DLMM order capacity bin/rate binding")
        idx=b["bin_id"]
        if prior is not None and (idx>=prior if x_to_y else idx<=prior):
            raise ValueError("DLMM order capacity walk not directional")
        prior=idx
        mm=b["amount_y"] if x_to_y else b["amount_x"]
        processed,opened=matching_order_layers(b,x_to_y)
        if mm+processed+opened>=2**64:
            raise ValueError("DLMM order capacity combined output overflows u64")
        if not mm+processed+opened:
            continue
        price=b["price_q64"]
        if not price:
            if b["amount_x"] or b["amount_y"] or not bin_range[0]<=idx<=bin_range[1]:
                raise ValueError("invalid zero-stored-price source order capacity")
            price=source_bin_price_from_id(idx,bin_step)
        rate=r["effective_fee_rate"]
        net=0;bin_output=0
        funded+=1;order_bins+=int(bool(processed or opened))
        for layer,available in (("MARKET_MAKER",mm),("PROCESSED_LIMIT_ORDER",processed),
                                ("OPEN_LIMIT_ORDER",opened)):
            if not available:
                continue
            required=((available*Q+price-1)//price if x_to_y else (available*price+Q-1)//Q)
            net+=required;bin_output+=available
            gross=net+(net*rate+DEN-rate-1)//(DEN-rate) if fee_on_input else net
            rows.append({"bin_id":idx,"layer":layer,"layer_output_capacity":available,
                "effective_fee_rate":rate,"price_q64":str(price),
                "cumulative_input_capacity":str(cumulative+gross),
                "cumulative_gross_output_capacity":str(output+bin_output)})
        cumulative+=gross;output+=bin_output
    return {"boundaries":rows,"funded_bins":funded,"matching_order_bins":order_bins,
            "gross_input_capacity":str(cumulative),"gross_output_capacity":str(output),
            "protocol_exact_verified":False,**SAFE}


def order_aware_size_candidates(bins,rates,*,amount_in,x_to_y,fee_on_input,bin_step,bin_range,protocol_share):
    """Reprice bounded capacity probes through the existing native quote."""
    from arb.meteora_dlmm_bin_quote import quote_bins
    if type(amount_in) is not int or not 0<amount_in<2**64:
        raise ValueError("invalid DLMM order-aware requested input")
    coverage=order_aware_capacity_boundaries(bins,rates,x_to_y=x_to_y,fee_on_input=fee_on_input,
        bin_step=bin_step,bin_range=bin_range)
    if not coverage["matching_order_bins"]:
        return {**coverage,"requested_input":amount_in,"candidate_amounts":[],"candidates":[]}
    enriched=[{**b,"effective_fee_rate":r["effective_fee_rate"]} for b,r in zip(bins,rates)]
    def price(size):
        try:
            q=quote_bins(amount_in=size,swap_x_for_y=x_to_y,bins=enriched,total_fee_rate=0,
                max_bins=len(enriched),fee_on_input=fee_on_input,limit_order_support=True,
                model_limit_orders=True,protocol_share=protocol_share,
                source_bin_step=bin_step,source_bin_range=bin_range)
        except ValueError:
            return None
        steps=q["bins_traversed"]
        if (not steps or q["exact_input_filled"] is not True
                or any(q.get(k) is not False for k in SAFE)
                or sum(s["gross_input_base_units"] for s in steps)!=size
                or sum(s["output_base_units"] for s in steps)!=q["amount_out"]
                or sum(s["fee_input_base_units"] for s in steps)!=q["fee_input_base_units"]
                or sum(s["fee_output_base_units"] for s in steps)!=q["fee_output_base_units"]):
            raise ValueError("DLMM order-aware size candidate continuity differs")
        return {"amount":size,"output":q["amount_out"],"fee_input":q["fee_input_base_units"],
                "fee_output":q["fee_output_base_units"],"last_bin_id":steps[-1]["bin_id"],
                "consumed_bin_ids":[s["bin_id"] for s in steps],
                "matching_orders_consumed":q.get("limit_order_liquidity_modeled") is True,
                "protocol_exact_verified":False,**SAFE}
    requested=price(amount_in)
    candidates=[];probes=[]
    if requested is None and amount_in>1:
        upper=min(amount_in-1,int(coverage["gross_input_capacity"]),2**64-1)
        boundaries=sorted({int(b["cumulative_input_capacity"]) for b in coverage["boundaries"]
                           if 0<int(b["cumulative_input_capacity"])<=upper},reverse=True)
        sizes={upper,upper*3//4,upper//2,upper//4,upper//10,
               amount_in//10,amount_in//100,amount_in//1000}
        for boundary in boundaries[:8]:
            sizes.update((boundary,boundary-1))
        for size in sorted({n for n in sizes if 0<n<=upper},reverse=True):
            q=price(size)
            probes.append({"amount":size,"complete_native_model":q is not None})
            if q is not None:
                candidates.append(q)
            if len(candidates)==3:
                break
    return {**coverage,"requested_input":amount_in,"requested_native_model":requested,
            "probes":probes,"candidate_amounts":[q["amount"] for q in candidates],
            "candidates":candidates}


def observed_capacity_probe_seeds(boundaries,observed_inputs,*,total):
    """Choose bounded integer probes near actual failed inputs and retained edges."""
    from bisect import bisect_left
    if (not isinstance(observed_inputs,list) or not 1<=len(observed_inputs)<=40
            or any(type(n) is not int or not 0<n<2**64 for n in observed_inputs)
            or type(total) is not int or not 0<total<2**64 or not boundaries):
        raise ValueError("invalid observed DLMM target request")
    edges=[int(r["cumulative_input_capacity"]) for r in boundaries]
    if edges!=sorted(edges) or edges[0]<=0:
        raise ValueError("invalid retained DLMM capacity edges")
    observed=sorted(set(observed_inputs))
    seeds=[]
    for amount in sorted({observed[0],observed[len(observed)//2],observed[-1]}):
        n=min(amount,total)
        seeds.extend((n,n-1,n//2,n//4))
        index=bisect_left(edges,n)
        for k in (index-1,index,index+1):
            if 0<=k<len(edges):
                edge=min(total,edges[k])
                seeds.extend((edge,edge-1,edge+1))
    return list(dict.fromkeys(n for n in seeds if 0<n<=total))[:32]


def contextual_capacity_probe_targets(bins,rates,*,x_to_y,fee_on_input,
                                      limit_order_support,bin_step,bin_range,protocol_share,observed_inputs=None):
    """Produce measured small and large native exact-input targets from a retained walk.

    Use cumulative layer boundaries, not a guessed slippage fraction of a
    vault. In particular, a fee-on-output bin may require more than one
    gross output unit. All retained candidates must fill in quote_bins
    with the actual per-bin fee trajectory, not merely fit a zero-fee cap.
    """
    from arb.meteora_dlmm_bin_quote import Q,DEN,quote_bins
    if type(limit_order_support) is not bool:
        raise ValueError("explicit DLMM order mode required")
    # When the source pair does not support limit orders, do not interpret
    # overlapping legacy bin fields as order liquidity.
    native_bins=bins if limit_order_support else [
        {**b,"open_order_amount":0,"processed_order_remaining_amount":0,
         "limit_order_ask_side":int(x_to_y)} for b in bins]
    coverage=order_aware_capacity_boundaries(native_bins,rates,x_to_y=x_to_y,
        fee_on_input=fee_on_input,bin_step=bin_step,bin_range=bin_range)
    if not coverage["boundaries"]:
        return {**coverage,"targets":[],"retained_window_only":True}
    rows=coverage["boundaries"]
    first=rows[0];rate=first["effective_fee_rate"];price=int(first["price_q64"])
    # floor(gross_output*(DEN-rate)/DEN)>0, with ceil fee deduction.
    required_output=1 if fee_on_input else (DEN+DEN-rate-1)//(DEN-rate)
    required_output=min(required_output,first["layer_output_capacity"])
    net=(required_output*Q+price-1)//price if x_to_y else (required_output*price+Q-1)//Q
    minimum=net+(net*rate+DEN-rate-1)//(DEN-rate) if fee_on_input else net
    total=min(int(coverage["gross_input_capacity"]),2**64-1)
    first_end=min(int(first["cumulative_input_capacity"]),total)
    # Favor the first funded layer and last retained capacity, with
    # interior probes in case the exact boundary is unreachable upstream.
    seeds=[minimum,minimum+1,minimum*2,first_end,first_end-1,
           first_end//2,total,total-1,total//2,total//4]
    for row in (rows[len(rows)//2],rows[-1]):
        edge=min(int(row["cumulative_input_capacity"]),total)
        seeds.extend((edge,edge-1))
    if observed_inputs is not None:
        seeds=observed_capacity_probe_seeds(rows,observed_inputs,total=total)+seeds
    enriched=[{**b,"effective_fee_rate":r["effective_fee_rate"]} for b,r in zip(bins,rates)]
    options={"model_limit_orders":True,"protocol_share":protocol_share,
             "source_bin_step":bin_step,"source_bin_range":bin_range} if limit_order_support else {}
    targets=[]
    for size in dict.fromkeys(seeds):
        if not 0<size<=total:
            continue
        try:
            q=quote_bins(amount_in=size,swap_x_for_y=x_to_y,bins=enriched,
                total_fee_rate=0,max_bins=len(enriched),fee_on_input=fee_on_input,
                limit_order_support=limit_order_support,**options)
        except ValueError:
            continue
        trace=q["bins_traversed"]
        if (not trace or q["exact_input_filled"] is not True
                or any(q.get(k) is not False for k in SAFE)
                or sum(b["gross_input_base_units"] for b in trace)!=size
                or sum(b["output_base_units"] for b in trace)!=q["amount_out"]
                or sum(b["fee_input_base_units"] for b in trace)!=q["fee_input_base_units"]
                or sum(b["fee_output_base_units"] for b in trace)!=q["fee_output_base_units"]):
            raise ValueError("DLMM native boundary target amount accounting differs")
        targets.append({"input":size,"output":q["amount_out"],
            "last_bin_id":trace[-1]["bin_id"],"input_fee":q["fee_input_base_units"],
            "output_fee":q["fee_output_base_units"],"matching_orders_consumed":
                q.get("limit_order_liquidity_modeled") is True,**SAFE})
    targets.sort(key=lambda t:t["input"])
    # Keep endpoints plus one interior target; every target is a direct
    # quote, not a claim that all integers between them are feasible.
    if observed_inputs is None:
        if len(targets)>3:
            targets=[targets[0],targets[len(targets)//2],targets[-1]]
    elif len(targets)>6:
        chosen=[]
        for n in sorted({min(observed_inputs),max(observed_inputs),
                         sorted(observed_inputs)[len(observed_inputs)//2]}):
            below=[r for r in targets if r["input"]<=n]
            closest=min(below or targets,key=lambda r:(abs(r["input"]-n),r["input"]))
            if closest not in chosen:chosen.append(closest)
        for r in (targets[0],targets[-1],targets[len(targets)//2],*targets):
            if len(chosen)>=6:break
            if r not in chosen:chosen.append(r)
        targets=chosen
    return {**coverage,"targets":targets,"retained_window_only":True}


def source_contextual_capacity_probe_targets(fixture,leg_index,*,observed_inputs=None):
    """Bind native target inputs to original account bytes and contextual Clock."""
    from arb.next_ten_fork_pool_probe import contextual_pricing_clock
    from arb.meteora_dlmm import decode
    from arb.meteora_dlmm_source_fee_decoder import static_parameters,dynamic_fee_rate_by_bin
    evidence,bins=source_directional_mm_coverage(fixture,leg_index)
    clock=contextual_pricing_clock(fixture)
    if clock is None or not bins:
        return {**evidence,"pricing_clock":clock,"targets":[],"retained_window_only":True}
    raw=base64.b64decode(fixture["accounts"][evidence["pool"]]["data"][0],validate=True)
    state=decode(raw);static=static_parameters(raw)
    schedule=dynamic_fee_rate_by_bin(raw,bin_step=state["bin_step"],
        observed_unix=clock["clock"]["unix_timestamp"],active_bin_id=state["active_id"],
        visited_bin_ids=[b["bin_id"] for b in bins],swap_x_for_y=evidence["input_is_x"],
        allow_output_fee=True,verified_empty_arrays=evidence["verified_empty_arrays"],
        **bitmap_gap_fee_options(fixture,evidence["pool"],bins,state["active_id"],
                                 evidence["verified_empty_arrays"]))
    if schedule["fee_on_input"] is not evidence["fee_on_input"]:
        raise ValueError("DLMM capacity probe source fee denomination differs")
    targets=contextual_capacity_probe_targets(bins,schedule["rates"],x_to_y=evidence["input_is_x"],
        fee_on_input=evidence["fee_on_input"],limit_order_support=evidence["limit_order_support"],
        bin_step=state["bin_step"],bin_range=(max(-443636,static["min_bin_id"]),
            min(443636,static["max_bin_id"])),protocol_share=static["protocol_share"],
        observed_inputs=observed_inputs)
    from arb.meteora_dlmm_consumed_input_targets import active_consumed_input_policy,native_target_candidates,combine_targets
    trace=None
    if active_consumed_input_policy() and observed_inputs:
        trace=native_target_candidates(bins=bins,rates=schedule["rates"],
            x_to_y=evidence["input_is_x"],fee_on_input=evidence["fee_on_input"],
            limit_order_support=evidence["limit_order_support"],bin_step=state["bin_step"],
            bin_range=(max(-443636,static["min_bin_id"]),min(443636,static["max_bin_id"])),
            protocol_share=static["protocol_share"],observed_inputs=observed_inputs)
        targets["targets"]=combine_targets(targets["targets"],trace["targets"])
    return {**evidence,"pricing_clock":clock,"targets":targets["targets"],
        **({"consumed_input_trace":trace} if trace is not None else {}),
        **({"observed_blocked_leg_inputs":sorted(set(observed_inputs)),
            "target_selection_policy":"OBSERVED_RETAINED_LAYER_BOUNDARIES_V2"} if observed_inputs is not None else {}),
        "modeled_gross_input_capacity":targets["gross_input_capacity"],
        "modeled_gross_output_capacity":targets["gross_output_capacity"],
        "modeled_order_bins":targets["matching_order_bins"],
        "retained_window_only":True}


def source_directional_order_capacity(fixture,leg_index,*,amount_in):
    """Rebind order-aware capacity to the retained bitmap and source Clock."""
    from arb.next_ten_fork_pool_probe import contextual_pricing_clock
    from arb.meteora_dlmm import decode
    from arb.meteora_dlmm_source_fee_decoder import static_parameters,dynamic_fee_rate_by_bin
    evidence,bins=source_directional_mm_coverage(fixture,leg_index)
    if evidence["matching_orders_blocked"] is not True or not bins:
        return None
    clock=contextual_pricing_clock(fixture)
    if clock is None:
        return None
    raw=base64.b64decode(fixture["accounts"][evidence["pool"]]["data"][0],validate=True)
    state=decode(raw);static=static_parameters(raw)
    schedule=dynamic_fee_rate_by_bin(raw,bin_step=state["bin_step"],
        observed_unix=clock["clock"]["unix_timestamp"],active_bin_id=state["active_id"],
        visited_bin_ids=[b["bin_id"] for b in bins],swap_x_for_y=evidence["input_is_x"],
        allow_output_fee=True,verified_empty_arrays=evidence["verified_empty_arrays"],
        **bitmap_gap_fee_options(fixture,evidence["pool"],bins,state["active_id"],
                                 evidence["verified_empty_arrays"]))
    if schedule["fee_on_input"] is not evidence["fee_on_input"]:
        raise ValueError("DLMM source order capacity fee denomination differs")
    capacity=order_aware_size_candidates(bins,schedule["rates"],amount_in=amount_in,
        x_to_y=evidence["input_is_x"],fee_on_input=evidence["fee_on_input"],bin_step=state["bin_step"],
        bin_range=(max(-443636,static["min_bin_id"]),min(443636,static["max_bin_id"])),
        protocol_share=static["protocol_share"])
    return {"status":"SOURCE_DLMM_ORDER_AWARE_CAPACITY_RESEARCH_ONLY",
            "pool":evidence["pool"],"leg_index":leg_index,"source_slot":evidence["source_slot"],
            "manifest_sha256":evidence["manifest_sha256"],"input_mint":evidence["input_mint"],
            "pricing_clock":clock,"fee_on_input":evidence["fee_on_input"],
            "array_indexes":evidence["array_indexes"],"coverage_status":evidence["coverage_status"],
            "capacity":capacity,"candidate_amounts":capacity["candidate_amounts"],
            "protocol_exact_verified":False,"net_profit_verified":False,**SAFE}


def source_directional_bin_size_plan(fixture, *, amount_in):
    """First-leg fallback when the old active-bin-only plan has no trial."""
    evidence,bins=source_directional_mm_coverage(fixture,0)
    candidates=directional_mm_input_candidates(bins,amount_in=amount_in,
        x_to_y=evidence["input_is_x"],fee_on_input=evidence["fee_on_input"],
        limit_order_support=evidence["limit_order_support"])
    singleton=source_single_output_boundary(fixture,evidence,bins,amount_in=amount_in) if not candidates else None
    prefix=(source_contextual_mm_prefix_candidates(fixture,evidence,bins,amount_in=amount_in)
            if not candidates and singleton is None else None)
    order_plan=None
    if not candidates and singleton is None and not (prefix and prefix["candidates"]) and evidence["matching_orders_blocked"]:
        order_plan=source_directional_order_capacity(fixture,0,amount_in=amount_in)
    return {**evidence,"status":"SOURCE_DLMM_DIRECTIONAL_SIZE_HINT_ONLY",
        "input_base_units":amount_in,"candidate_amounts":[c["amount"] for c in candidates]+
            ([singleton["amount"]] if singleton is not None else [])+
            ([c["amount"] for c in prefix["candidates"]] if prefix is not None else [])+
            (order_plan["candidate_amounts"] if order_plan is not None else []),
        "candidate_fee_endpoint_models":candidates,"single_output_boundary_model":singleton,
        "contextual_prefix_model":prefix,
        **({"contextual_order_capacity_model":order_plan} if order_plan is not None else {})}


def retained_mm_output_ceiling(bins,rates,*,x_to_y,fee_on_input,limit_order_support):
    """Upper bound after the modeled per-bin output fee, not a full fill."""
    from arb.meteora_dlmm_bin_quote import output_fee_amount,DEN
    if type(fee_on_input) is not bool:
        raise ValueError("explicit DLMM output-fee denomination required")
    cap=directional_mm_capacity(bins,x_to_y=x_to_y,limit_order_support=limit_order_support)
    if cap["matching_orders_blocked"]:
        return None
    if (not isinstance(rates,list) or len(rates)!=len(bins)
            or any(not isinstance(r,dict) or r.get("bin_id")!=b["bin_id"]
                or type(r.get("effective_fee_rate")) is not int
                or not 0<=r["effective_fee_rate"]<DEN for b,r in zip(bins,rates))):
        raise ValueError("DLMM output ceiling fee trajectory differs from bin walk")
    key="amount_y" if x_to_y else "amount_x"
    funded=[]
    for b,r in zip(bins,rates):
        gross=b[key]
        if not gross:
            continue
        rate=r["effective_fee_rate"]
        fee=0 if fee_on_input else output_fee_amount(gross,rate)
        funded.append({"bin_id":b["bin_id"],"gross_output":gross,
            "effective_fee_rate":rate,"output_fee":fee,"net_output_ceiling":gross-fee})
    gross=sum(r["gross_output"] for r in funded)
    net=sum(r["net_output_ceiling"] for r in funded)
    if gross!=cap["gross_output_capacity"]:
        raise ValueError("DLMM output ceiling gross capacity differs")
    return {"gross_output_capacity":str(gross),"net_output_ceiling":str(net),
        "output_fee_at_gross_capacity":str(gross-net),"funded_bin_ceilings":funded,
        "fee_on_input":fee_on_input,"exact_input_fill_verified":False,
        "protocol_exact_verified":False,**SAFE}


def source_contextual_mm_output_ceiling(fixture,leg_index):
    """Reopen original bitmap, bin bytes and Clock for an output-fee ceiling.

    Only a completed captured bitmap path with no matching order inventory
    qualifies. Unknown array coverage and Clock are not zero capacity.
    """
    from arb.next_ten_fork_pool_probe import contextual_pricing_clock
    from arb.meteora_dlmm import decode
    from arb.meteora_dlmm_source_fee_decoder import dynamic_fee_rate_by_bin
    evidence,bins=source_directional_mm_coverage(fixture,leg_index)
    if (not bins or evidence["matching_orders_blocked"]
            or evidence["bitmap_path_stop_reason"]!="BITMAP_COVERAGE_END"
            or evidence["coverage_status"]!="CAPTURED_DIRECTIONAL_WINDOW_LIMIT"):
        return None
    clock=contextual_pricing_clock(fixture)
    if clock is None:
        return None
    pool=evidence["pool"]
    raw=base64.b64decode(fixture["accounts"][pool]["data"][0],validate=True)
    state=decode(raw)
    schedule=dynamic_fee_rate_by_bin(raw,bin_step=state["bin_step"],
        observed_unix=clock["clock"]["unix_timestamp"],active_bin_id=state["active_id"],
        visited_bin_ids=[b["bin_id"] for b in bins],swap_x_for_y=evidence["input_is_x"],
        allow_output_fee=True,verified_empty_arrays=evidence["verified_empty_arrays"],
        **bitmap_gap_fee_options(fixture,pool,bins,state["active_id"],
                                 evidence["verified_empty_arrays"]))
    if schedule["fee_on_input"] is not evidence["fee_on_input"]:
        raise ValueError("DLMM output ceiling source fee denomination differs")
    ceiling=retained_mm_output_ceiling(bins,schedule["rates"],
        x_to_y=evidence["input_is_x"],fee_on_input=evidence["fee_on_input"],
        limit_order_support=evidence["limit_order_support"])
    if ceiling is None:
        return None
    if ceiling["gross_output_capacity"]!=evidence["gross_output_capacity"]:
        raise ValueError("DLMM contextual ceiling source capacity differs")
    return {**evidence,**ceiling,"status":"SOURCE_DLMM_CONTEXTUAL_MM_OUTPUT_CEILING_ONLY",
        "pricing_clock":clock,"total_protocol_liquidity_absent_proven":False,**SAFE}
