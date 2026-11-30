"""Single Meteora DAMM v2 native pricing engine: official revision-pinned Rust SDK.

Python marshals authenticated source Pool bytes and fork Clock only. It does
NOT implement swap math, dynamic fees, curves or a second pricing engine.
"""
import base64,json,subprocess
from arb.meteora_damm_v2 import PROGRAM,decode
DEFAULT_BINARY="tools/meteora_damm_v2_reference/target/release/sol-meteora-damm-v2-official-reference"

def reconcile_native_fee_result(raw,reply,*,input_is_a):
    """Verify SDK exact-input accounting against packed Pool fees."""
    from arb.meteora_damm_v2 import SIZE,DISC
    if (type(raw) is not bytes or len(raw)!=SIZE or raw[:8]!=DISC
            or type(input_is_a) is not bool or not isinstance(reply,dict)):
        raise ValueError("DAMM fee reconciliation requires canonical source pool")
    mode=raw[484];version=raw[486];protocol_percent=raw[48]
    compounding_bps=int.from_bytes(raw[54:56],"little")
    if (mode not in (0,1,2) or version not in (0,1) or protocol_percent>100
            or compounding_bps>10000 or (mode!=2 and compounding_bps)):
        raise ValueError("unsupported DAMM source fee mode or split")
    fields=("amount_in","amount_out","included_fee_input_amount","excluded_fee_input_amount",
            "claiming_fee","compounding_fee","protocol_fee")
    if any(type(reply.get(k)) is not int or not 0<=reply[k]<2**64 for k in fields):
        raise ValueError("DAMM SDK fee components missing or invalid")
    amount=reply["amount_in"];out=reply["amount_out"]
    included=reply["included_fee_input_amount"];excluded=reply["excluded_fee_input_amount"]
    claiming=reply["claiming_fee"];compounding=reply["compounding_fee"];protocol=reply["protocol_fee"]
    total=claiming+compounding+protocol
    on_input=mode in (1,2) and not input_is_a
    if (not 0<amount<2**64 or not 0<out<2**64 or included!=amount
            or not 0<excluded<=included or total>=2**64):
        raise ValueError("DAMM SDK exact input fee quantities differ")
    if (protocol!=total*protocol_percent//100
            or compounding!=(total-protocol)*compounding_bps//10000
            or claiming!=total-protocol-compounding):
        raise ValueError("DAMM SDK source fee split differs")
    gross_out=out if on_input else out+total
    if (not 0<gross_out<2**64
            or (included-excluded!=total if on_input else included!=excluded)):
        raise ValueError("DAMM SDK fee denomination continuity differs")
    fee_base=amount if on_input else gross_out
    cap=50 if version==0 else 99
    if total>(fee_base*cap+99)//100:
        raise ValueError("DAMM SDK total fee exceeds source version ceiling")
    sqrt=reply.get("next_sqrt_price")
    if not isinstance(sqrt,str) or not sqrt.isascii() or not sqrt.isdecimal() or len(sqrt)>39:
        raise ValueError("DAMM SDK next price missing")
    next_price=int(sqrt)
    old_price=int.from_bytes(raw[456:472],"little")
    if not 0<next_price<2**128 or not old_price:
        raise ValueError("DAMM SDK next price invalid")
    if mode!=2:
        low=int.from_bytes(raw[424:440],"little")
        high=int.from_bytes(raw[440:456],"little")
        if not 0<low<=old_price<=high or not low<=next_price<=high:
            raise ValueError("DAMM SDK next price outside captured range")
    return {"collect_fee_mode":mode,"fee_version":version,"fee_on_input":on_input,
        "fee_token_side":"A" if mode==0 and not input_is_a else "B",
        "gross_input_base_units":amount,"curve_input_base_units":excluded,
        "gross_output_base_units":gross_out,"net_output_base_units":out,
        "total_fee_base_units":total,"claiming_fee":claiming,"compounding_fee":compounding,
        "protocol_fee":protocol,"protocol_fee_percent":protocol_percent,
        "compounding_fee_bps":compounding_bps,"next_sqrt_price":sqrt,
        "fee_split_reconciled":True,"paid_fee_verified":False,
        "protocol_exact_verified":False,"actionable":False,"broadcast":False,"live_execution_approved":False}


def quote_pool_account(account,*,mint_in,amount_in,fork_unix_timestamp,
                       fork_clock_slot,binary=DEFAULT_BINARY):
    if (not isinstance(account,dict) or account.get("owner")!=PROGRAM or
            account.get("executable") is not False):
        raise ValueError("authenticated Meteora pool owner required")
    data=account.get("data")
    if not isinstance(data,list) or len(data)!=2 or data[1]!="base64":
        raise ValueError("source pool bytes missing")
    raw=base64.b64decode(data[0],validate=True)
    state=decode(raw)
    if (mint_in not in (state["token_a_mint"],state["token_b_mint"]) or
            type(amount_in)is not int or not 0<amount_in<2**64 or
            type(fork_unix_timestamp)is not int or fork_unix_timestamp<=0 or
            type(fork_clock_slot)is not int or fork_clock_slot<=0):
        raise ValueError("Meteora exact input, pool mint, or signed Clock invalid")
    request={"pool_data_base64":data[0],"amount_in":amount_in,
             "input_is_a":mint_in==state["token_a_mint"],
             "fork_unix_timestamp":fork_unix_timestamp,
             "fork_clock_slot":fork_clock_slot}
    try:
        result=subprocess.run([binary],input=json.dumps(request),text=True,
                              capture_output=True,timeout=60,check=False)
    except (OSError,subprocess.TimeoutExpired) as exc:
        raise ValueError("official Meteora native quote unavailable") from exc
    if result.returncode:
        raise ValueError("official Meteora SDK rejected source pool: "+result.stderr[-250:])
    reply=json.loads(result.stdout)
    if (not isinstance(reply,dict) or reply.get("status")!="OFFICIAL_METEORA_DAMM_V2_EXACT_INPUT"
            or reply.get("official_repository_revision")!="5398b5c7c534de014091132da37c6478cce671a8"
            or type(reply.get("amount_in")) is not int or reply["amount_in"]!=amount_in
            or type(reply.get("amount_left")) is not int or reply["amount_left"]!=0
            or any(reply.get(k) is not False for k in ("actionable","broadcast","live_execution_approved"))):
        raise ValueError("official Meteora SDK result incomplete or inconsistent")
    amount=reply.get("amount_out")
    if type(amount)is not int or not 0<amount<2**64:
        raise ValueError("official Meteora SDK returned invalid amount")
    fee_accounting=reconcile_native_fee_result(raw,reply,input_is_a=request["input_is_a"])
    return {**reply,"native_fee_accounting":fee_accounting,"native_pricing_engine":"OFFICIAL_METEORA_RUST_SDK",
            "native_pricing_single_implementation":True,
            "actionable":False,"broadcast":False,"live_execution_approved":False}


def bounded_dust_input_candidates(*,sqrt_price,input_is_a,amount_in,input_vault_balance):
    """Choose integer research sizes, not a second DAMM quote engine."""
    if (type(input_is_a) is not bool or any(type(x) is not int for x in
            (sqrt_price,amount_in,input_vault_balance)) or not 0<sqrt_price<2**128
            or not 0<amount_in<2**64 or not 0<input_vault_balance<2**64):
        raise ValueError("invalid DAMM dust-sizing inputs")
    square=sqrt_price*sqrt_price;scale=1<<128
    numerator,denominator=(square,scale) if input_is_a else (scale,square)
    # Limit the intervention to low output denomination, not slippage
    # failures caused by an unverified liquidity or fee regime.
    if amount_in*numerator>=denominator:
        return []
    maximum=min(2**64-1,amount_in*1000,input_vault_balance//10000)
    sizes=[]
    for target in (16,32):
        candidate=(target*denominator+numerator-1)//numerator
        if amount_in<candidate<=maximum and candidate not in sizes:
            sizes.append(candidate)
    return sizes


def source_dust_size_plan(fixture,*,amount_in):
    """Authenticate first-leg original price and SPL input reserve."""
    from arb.fixture_quote_execution_pipeline import extract_pool_states
    from arb.token_vaults import TOKEN_PROGRAM,decode_token_account
    from arb.meteora_damm_v2_swap import POOL_AUTHORITY
    safe={"actionable":False,"broadcast":False,"live_execution_approved":False}
    rows=extract_pool_states(fixture)
    if not rows or rows[0]["venue"]!="meteora_damm_v2" or any(fixture.get(k) is not False for k in safe):
        raise ValueError("first-leg authenticated DAMM source required")
    row=rows[0];state=row["decoded_pool_state"];mint=fixture["route_mints"][0]
    direction=mint==state["token_a_mint"]
    if mint not in (state["token_a_mint"],state["token_b_mint"]):
        raise ValueError("DAMM dust-sizing mint mismatch")
    vault=state["token_a_vault" if direction else "token_b_vault"]
    if vault not in fixture["state_account_addresses"]:
        raise ValueError("DAMM dust-sizing source vault absent")
    account=fixture["accounts"][vault]
    if account.get("owner")!=TOKEN_PROGRAM or account.get("executable") is not False:
        raise ValueError("DAMM dust-sizing vault owner mismatch")
    data=account.get("data")
    if not isinstance(data,list) or len(data)!=2 or data[1]!="base64":
        raise ValueError("DAMM dust-sizing vault encoding mismatch")
    reserve=decode_token_account(base64.b64decode(data[0],validate=True))
    if reserve["mint"]!=mint or reserve["authority"]!=POOL_AUTHORITY:
        raise ValueError("DAMM dust-sizing vault mint or authority mismatch")
    candidates=bounded_dust_input_candidates(sqrt_price=state["sqrt_price"],input_is_a=direction,
        amount_in=amount_in,input_vault_balance=reserve["amount_base_units"])
    return {"status":"SOURCE_DAMM_DUST_SIZE_HINT_ONLY","pool":row["address"],
        "source_slot":row["snapshot_slot"],"manifest_sha256":fixture["state_account_manifest_sha256"],
        "input_mint":mint,"input_base_units":amount_in,"input_vault":vault,
        "input_vault_base_units":reserve["amount_base_units"],"sqrt_price":str(state["sqrt_price"]),
        "candidate_amounts":candidates,"protocol_exact_verified":False,**safe}


def source_range_size_plan(fixture,*,amount_in):
    """Probe smaller inputs through the pinned native SDK, not a new curve.

    Intended for an observed first-leg PriceRangeViolation (6015).
    No assumed liquidity beyond the captured pool, no binary search across
    a potentially nonmonotonic dust/fee boundary, and no larger trial.
    """
    from arb.fixture_quote_execution_pipeline import extract_pool_states
    from arb.next_ten_fork_pool_probe import contextual_pricing_clock
    safe={"actionable":False,"broadcast":False,"live_execution_approved":False}
    if (type(amount_in) is not int or not 0<amount_in<2**64
            or any(fixture.get(k) is not False for k in safe)):
        raise ValueError("invalid DAMM price-range research input")
    rows=extract_pool_states(fixture)
    if not rows or rows[0]["venue"]!="meteora_damm_v2":
        raise ValueError("first-leg authenticated DAMM source required")
    row=rows[0];pool=row["address"];mint=fixture["route_mints"][0]
    if mint not in row["mints"]:
        raise ValueError("DAMM range-sizing mint mismatch")
    clock=contextual_pricing_clock(fixture)
    if clock is None:
        raise ValueError("DAMM range sizing requires contextual source Clock")
    timestamp=clock["clock"]["unix_timestamp"];slot=clock["clock"]["slot"]
    samples=[];candidates=[]
    for amount in dict.fromkeys(amount_in//f for f in (10,100,1000,10000)):
        if not 0<amount<amount_in:
            continue
        try:
            quote=quote_pool_account(fixture["accounts"][pool],mint_in=mint,
                amount_in=amount,fork_unix_timestamp=timestamp,fork_clock_slot=slot)
        except ValueError as exc:
            # A native rejection is not evidence of a usable amount.
            reason="PRICE_RANGE_VIOLATION" if "PriceRangeViolation" in str(exc) and "6015" in str(exc) else "NATIVE_QUOTE_UNAVAILABLE_OR_BLOCKED"
            samples.append({"amount":amount,"status":reason,"output":None})
            continue
        output=quote["amount_out"]
        if type(output) is not int or not 0<output<2**64 or quote["amount_in"]!=amount:
            raise ValueError("DAMM range quote amount mismatch")
        samples.append({"amount":amount,"status":"OFFICIAL_NATIVE_MODEL_ONLY","output":output})
        candidates.append(amount)
    return {"status":"SOURCE_DAMM_RANGE_SIZE_HINT_ONLY","pool":pool,
        "source_slot":row["snapshot_slot"],"manifest_sha256":fixture["state_account_manifest_sha256"],
        "input_mint":mint,"input_base_units":amount_in,"pricing_clock":clock,
        "samples":samples,"candidate_amounts":candidates[:3],
        "protocol_exact_verified":False,**safe}
