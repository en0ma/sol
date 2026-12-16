"""Single Meteora DAMM v2 native pricing engine: official revision-pinned Rust SDK.

Python marshals authenticated source Pool bytes and fork Clock only. It does
NOT implement swap math, dynamic fees, curves or a second pricing engine.
"""
import base64,json,subprocess
from contextlib import contextmanager
from contextvars import ContextVar
from arb.meteora_damm_v2 import PROGRAM,decode
DEFAULT_BINARY="tools/meteora_damm_v2_reference/target/release/sol-meteora-damm-v2-official-reference"
DAMM_PARTIAL_TARGET_POLICY="DAMM_OFFICIAL_PARTIAL_FILL_EXACT_RECHECK_TARGET_V1"
_partial_capacity_targets=ContextVar("damm_partial_capacity_targets",default=False)


def active_damm_partial_target_policy():
    return DAMM_PARTIAL_TARGET_POLICY if _partial_capacity_targets.get() else None


@contextmanager
def damm_partial_target_scope(enabled=True):
    if type(enabled) is not bool:
        raise ValueError("explicit DAMM partial target policy required")
    token=_partial_capacity_targets.set(enabled)
    try:
        yield
    finally:
        _partial_capacity_targets.reset(token)

def quote_pool_account(account,*,mint_in,amount_in,fork_unix_timestamp,
                       fork_clock_slot,binary=DEFAULT_BINARY):
    return _quote_pool_account(account,mint_in=mint_in,amount_in=amount_in,
        fork_unix_timestamp=fork_unix_timestamp,fork_clock_slot=fork_clock_slot,binary=binary,
        partial_capacity_probe=False)


def _quote_pool_account(account,*,mint_in,amount_in,fork_unix_timestamp,
                       fork_clock_slot,binary=DEFAULT_BINARY,partial_capacity_probe=False):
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
    if partial_capacity_probe:
        request["partial_capacity_probe"]=True
    try:
        result=subprocess.run([binary],input=json.dumps(request),text=True,
                              capture_output=True,timeout=60,check=False)
    except (OSError,subprocess.TimeoutExpired) as exc:
        raise ValueError("official Meteora native quote unavailable") from exc
    if result.returncode:
        raise ValueError("official Meteora SDK rejected source pool: "+result.stderr[-250:])
    reply=json.loads(result.stdout)
    expected_status=("OFFICIAL_METEORA_DAMM_V2_PARTIAL_CAPACITY_PROBE" if partial_capacity_probe
                     else "OFFICIAL_METEORA_DAMM_V2_EXACT_INPUT")
    if (not isinstance(reply,dict) or reply.get("status")!=expected_status
            or reply.get("official_repository_revision")!="5398b5c7c534de014091132da37c6478cce671a8"
            or type(reply.get("amount_in")) is not int or reply["amount_in"]!=amount_in
            or type(reply.get("amount_left")) is not int or not 0<=reply["amount_left"]<=amount_in
            or (not partial_capacity_probe and reply["amount_left"]!=0)
            or any(reply.get(k) is not False for k in ("actionable","broadcast","live_execution_approved"))):
        raise ValueError("official Meteora SDK result incomplete or inconsistent")
    amount=reply.get("amount_out")
    if type(amount)is not int or not 0<amount<2**64:
        raise ValueError("official Meteora SDK returned invalid amount")
    if partial_capacity_probe:
        used=reply.get("included_fee_input_amount");net=reply.get("excluded_fee_input_amount")
        if (type(used) is not int or type(net) is not int or not 0<net<=used<=amount_in
                or (reply["amount_left"]==0 and used!=amount_in)
                or (reply["amount_left"]>0 and used>=amount_in)):
            raise ValueError("official partial-fill input accounting invalid")
        return {**reply,"partial_capacity_only":True,"eligible_for_route_quote":False,
            "net_profit_verified":False,"actionable":False,"broadcast":False,"live_execution_approved":False}
    return {**reply,"native_pricing_engine":"OFFICIAL_METEORA_RUST_SDK",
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


def partial_capacity_exact_targets(account,*,mint_in,amount_in,fork_unix_timestamp,fork_clock_slot,
                                   binary=DEFAULT_BINARY):
    """Use official partial input solely to locate candidate FULL-fill sizes.

    The SDK amount_left is fee-excluded for input-fee pools; never subtract
    it from gross requested input. Recheck each proposed consumed input with
    the exact-input entrypoint, never forward a partial output into a route.
    """
    options=dict(mint_in=mint_in,fork_unix_timestamp=fork_unix_timestamp,
        fork_clock_slot=fork_clock_slot,binary=binary)
    partial=_quote_pool_account(account,amount_in=amount_in,partial_capacity_probe=True,**options)
    used=partial["included_fee_input_amount"]
    candidates=[];measurements=[]
    for candidate in dict.fromkeys((used,used-1,used//2)):
        if not 0<candidate<=amount_in:
            continue
        try:
            exact=quote_pool_account(account,amount_in=candidate,**options)
        except ValueError:
            measurements.append({"input":candidate,"status":"EXACT_INPUT_BLOCKED","output":None})
        else:
            candidates.append(candidate)
            measurements.append({"input":candidate,"status":"EXACT_INPUT_MODEL_ONLY","output":exact["amount_out"]})
    return {"policy":DAMM_PARTIAL_TARGET_POLICY,"requested_input":amount_in,
        "partial_gross_consumed":used,"partial_fee_excluded_remaining":partial["amount_left"],
        "partial_output_not_route_quote":partial["amount_out"],"exact_rechecks":measurements,
        "candidate_amounts":candidates,"net_profit_verified":False,
        "actionable":False,"broadcast":False,"live_execution_approved":False}
