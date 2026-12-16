"""Official revision-pinned DAMM v2 sizing targets, never partial economic fills.

Use the SDK's partial-input and exact-output functions only to discover
candidate integers. The existing exact-input reference remains the sole
pricing authority. Keep the experimental reference executable separate from
the historical artifact used for baseline and complete-route pricing.
"""
import base64
import json
import subprocess
from contextlib import contextmanager
from contextvars import ContextVar
from collections import Counter
from arb.meteora_damm_v2 import PROGRAM,decode
from arb.meteora_damm_v2_native_quote import quote_pool_account,DEFAULT_BINARY
from arb.source_snapshot_manifest import verify

POLICY="DAMM_V2_OFFICIAL_SDK_PARTIAL_AND_EXACT_OUTPUT_TARGETS_V1"
BOUNDARY_BINARY=DEFAULT_BINARY+"-boundaries"
REVISION="5398b5c7c534de014091132da37c6478cce671a8"
SAFE={"actionable":False,"broadcast":False,"live_execution_approved":False}
MAX_U64=(1<<64)-1
_scope=ContextVar("damm_native_boundary_scope",default=False)


@contextmanager
def boundary_scope(enabled=True):
    if type(enabled) is not bool:
        raise ValueError("explicit DAMM sizing policy required")
    token=_scope.set(enabled)
    try:
        yield
    finally:
        _scope.reset(token)


def active_boundary_policy():
    return POLICY if _scope.get() else None


def integer(value,*,positive=False):
    return type(value) is int and int(positive)<=value<=MAX_U64


def source_request(account,mint,amount,clock,mode):
    if (not isinstance(account,dict) or account.get("owner")!=PROGRAM
            or account.get("executable") is not False or mode not in ("partial_input","exact_output")
            or not integer(amount,positive=True)):
        raise ValueError("invalid DAMM source boundary request")
    data=account.get("data")
    if not isinstance(data,list) or len(data)!=2 or data[1]!="base64":
        raise ValueError("DAMM boundary source bytes missing")
    state=decode(base64.b64decode(data[0],validate=True))
    if (mint not in (state["token_a_mint"],state["token_b_mint"])
            or state["token_a_flag"] or state["token_b_flag"]
            or state["pool_status"]!=0):
        raise ValueError("unsupported DAMM boundary direction or pool")
    unix=clock["clock"]["unix_timestamp"];slot=clock["clock"]["slot"]
    if not integer(unix,positive=True) or not integer(slot,positive=True):
        raise ValueError("DAMM source Clock differs")
    return {"pool_data_base64":data[0],"quote_mode":mode,
        "amount_out" if mode=="exact_output" else "amount_in":amount,
        "input_is_a":mint==state["token_a_mint"],
        "fork_unix_timestamp":unix,"fork_clock_slot":slot}


def reconcile_reply(reply,request):
    mode=request["quote_mode"]
    asked=request["amount_out" if mode=="exact_output" else "amount_in"]
    if (not isinstance(reply,dict) or reply.get("status")!="OFFICIAL_METEORA_DAMM_V2_BOUNDARY_RESEARCH"
            or reply.get("official_repository_revision")!=REVISION
            or reply.get("quote_mode")!=mode or not integer(reply.get("requested_amount"),positive=True)
            or reply["requested_amount"]!=asked
            or reply.get("input_is_a") is not request["input_is_a"]
            or any(reply.get(k)!=request[k] for k in ("fork_unix_timestamp","fork_clock_slot"))
            or any(reply.get(k) is not False for k in SAFE)):
        raise ValueError("DAMM SDK boundary reply identity differs")
    fields=("amount_out","amount_left","included_fee_input_amount","excluded_fee_input_amount",
        "claiming_fee","compounding_fee","protocol_fee","referral_fee")
    if any(not integer(reply.get(k)) for k in fields):
        raise ValueError("DAMM SDK boundary amount differs")
    if reply["excluded_fee_input_amount"]>reply["included_fee_input_amount"] or reply["referral_fee"]:
        raise ValueError("DAMM SDK boundary fee accounting differs")
    if mode=="exact_output" and (reply["amount_out"]!=asked or reply["amount_left"]!=0):
        raise ValueError("DAMM SDK exact output target differs")
    if mode=="partial_input" and (reply["included_fee_input_amount"]>asked
            or reply["amount_left"]>asked
            or (reply["amount_left"]==0 and reply["included_fee_input_amount"]!=asked)):
        raise ValueError("DAMM SDK partial input accounting differs")
    # amount_left is expressed in curve input (after input-denominated
    # fees). Never compute gross consumption as requested - amount_left.
    return {k:reply[k] for k in fields}


def boundary_quote(account,*,mint,amount,clock,mode,binary=BOUNDARY_BINARY):
    request=source_request(account,mint,amount,clock,mode)
    try:
        result=subprocess.run([binary],input=json.dumps(request),text=True,
            capture_output=True,timeout=60,check=False)
    except (OSError,subprocess.TimeoutExpired) as exc:
        raise RuntimeError("official DAMM boundary SDK unavailable") from exc
    if result.returncode:
        return {"status":"SDK_BOUNDARY_REJECTED","mode":mode,"requested":amount,
            "reason":result.stderr[-250:],**SAFE}
    reply=reconcile_reply(json.loads(result.stdout),request)
    return {"status":"SDK_BOUNDARY_MEASURED","mode":mode,"requested":amount,**reply,**SAFE}


def candidate_measurements(*,observed,upper,output_targets,measure,requote):
    """Bound deterministic native probes; no assumed monotonicity."""
    if (not isinstance(observed,list) or not 1<=len(observed)<=40
            or any(not integer(n,positive=True) for n in observed)
            or not integer(upper,positive=True)
            or not isinstance(output_targets,list) or len(output_targets)>12
            or any(not integer(n,positive=True) for n in output_targets)):
        raise ValueError("invalid DAMM boundary target inventory")
    values=sorted(set(observed))
    anchors=list(dict.fromkeys((values[0],values[len(values)//2],values[-1])))
    requests=[("partial_input",n) for n in anchors]
    requests.extend(("exact_output",n) for n in dict.fromkeys((1,16,128,*output_targets)))
    measurements=[];proposals=[]
    for mode,n in requests:
        r=measure(mode,n)
        if (r.get("mode")!=mode or r.get("requested")!=n
                or any(r.get(k) is not False for k in SAFE)):
            raise ValueError("DAMM boundary measurement identity differs")
        measurements.append(r)
        if r["status"]=="SDK_BOUNDARY_REJECTED":
            continue
        if r["status"]!="SDK_BOUNDARY_MEASURED":
            raise ValueError("unknown DAMM boundary measurement")
        consumed=r["included_fee_input_amount"]
        if consumed and r["amount_out"]:
            proposals.extend((consumed,consumed-1,consumed+1))
    targets=[];attempted=[]
    for n in dict.fromkeys(proposals):
        if not 0<n<=upper:
            continue
        q=requote(n)
        attempted.append({"input":n,"output":q,**SAFE})
        if q is not None:
            if not integer(q,positive=True):
                raise ValueError("DAMM exact-input target output differs")
            targets.append({"input":n,"output":q,**SAFE})
        if len(targets)>=6 or len(attempted)>=24:
            break
    return {"policy":POLICY,"measurements":measurements,"exact_input_requotes":attempted,
        "targets":targets,"candidate_amounts":[r["input"] for r in targets],
        "partial_fill_accepted":False,"protocol_exact_verified":False,**SAFE}


def source_targets(fixture,leg_index,*,observed,upper,output_targets):
    from arb.fixture_quote_execution_pipeline import extract_pool_states
    from arb.next_ten_fork_pool_probe import contextual_pricing_clock
    verify(fixture)
    if (any(fixture.get(k) is not False for k in SAFE)
            or type(leg_index) is not int or not 0<=leg_index<len(fixture["route_venues"])
            or fixture["route_venues"][leg_index]!="meteora_damm_v2"):
        raise ValueError("DAMM boundary fixture identity differs")
    row=extract_pool_states(fixture)[leg_index]
    pool=fixture["route_pool_addresses"][leg_index];mint=fixture["route_mints"][leg_index]
    slot=fixture["state_accounts_observed_slot"];clock=contextual_pricing_clock(fixture)
    if (row["address"]!=pool or row["venue"]!="meteora_damm_v2" or row["snapshot_slot"]!=slot
            or mint not in row["mints"] or pool not in fixture["state_account_addresses"] or clock is None):
        raise ValueError("DAMM boundary source identity differs")
    account=fixture["accounts"][pool]
    def measure(mode,n):
        return boundary_quote(account,mint=mint,amount=n,clock=clock,mode=mode)
    def requote(n):
        try:
            q=quote_pool_account(account,mint_in=mint,amount_in=n,
                fork_unix_timestamp=clock["clock"]["unix_timestamp"],fork_clock_slot=clock["clock"]["slot"])
        except ValueError:
            return None
        if q["amount_in"]!=n or q["amount_left"]!=0 or any(q.get(k) is not False for k in SAFE):
            raise ValueError("DAMM complete target source quote differs")
        return q["amount_out"]
    return {**candidate_measurements(observed=observed,upper=upper,output_targets=output_targets,
        measure=measure,requote=requote),"pool":pool,"leg_index":leg_index,
        "source_slot":slot,"manifest_sha256":fixture["state_account_manifest_sha256"],
        "input_mint":mint,"output_mint":fixture["route_mints"][leg_index+1],"pricing_clock":clock}


def summarize(rows):
    modes=Counter();targets=0;legs=0
    for row in rows:
        for leg in row.get("damm_boundary_legs",[]):
            legs+=1;targets+=len(leg["targets"])
            for q in leg["measurements"]:
                modes[(q["mode"],q["status"])]+=1
    return {"legs":legs,"exact_input_targets":targets,
        "measurements":[{"mode":a,"status":b,"count":n} for (a,b),n in sorted(modes.items())]}
