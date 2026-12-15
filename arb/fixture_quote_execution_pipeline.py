"""Offline fixture -> venue decode -> indicative quote -> signed-receipt audit.

Raw pool accounts are decoded from manifest-verified source fixture. Venue-
specific dynamic fee, vault, bin/tick, and OpenBook effective-reserve inputs
require an independently supplied decoder deriving them from this very same
fixture; no forged fee/price fields are filled in. A synthetic decoder is NOT
source authentication. Incompatible receipts return UNVERIFIED.
"""
import base64
from arb.source_snapshot_manifest import verify,verified_manifest_scope
from arb.next_ten_fork_pool_probe import PROGRAMS,DECODERS,MINT_KEYS
from arb.authenticated_quote_provider import from_snapshot
from arb.fixture_quote_binding import bind
from arb.quote_simulation_reconciliation import reconcile
SAFE={"actionable":False,"live_execution_approved":False,"broadcast":False}

from contextvars import ContextVar
from contextlib import contextmanager
from copy import deepcopy

_decoded_scope=ContextVar("source_native_decoded_scope",default=None)


@contextmanager
def fixture_decode_scope(fixture):
    """Reuse decoded immutable source rows only inside a single pricing grid.

    A scope cannot authorize another fixture. Recheck the source manifest
    before each lookup; the manifest does not cover topology metadata, so
    include route identity as well. Return independent copies because
    downstream native adapters may modify their working dictionaries.
    No process-global or cross-audit quote cache.
    """
    token=_decoded_scope.set({"fixture":fixture,"binding":None,"rows":None})
    try:
        with verified_manifest_scope(fixture):
            yield
    finally:
        _decoded_scope.reset(token)


def extract_pool_states(fixture):
    verify(fixture)
    scope=_decoded_scope.get()
    if scope is None or scope["fixture"] is not fixture:
        return _decode_verified_pool_states(fixture)
    binding=deepcopy(tuple(fixture.get(k) for k in (
        "source","fixture_kind","state_accounts_observed_slot","state_account_manifest_sha256",
        "route_venues","route_pool_addresses","route_mints","first_venue","first_pool",
        "second_venue","second_pool","signed_atomic_simulation_verified",
        "rollback_failure_case_verified",*SAFE)))
    if scope["binding"] is not None and binding!=scope["binding"]:
        raise ValueError("pricing grid source topology changed")
    if scope["rows"] is None:
        scope["rows"]=_decode_verified_pool_states(fixture)
        scope["binding"]=binding
    return deepcopy(scope["rows"])


def _decode_verified_pool_states(fixture):
    if fixture.get("source")!="READ_ONLY_MAINNET_BACKED_SURFPOOL":
        raise ValueError("unsupported source")
    addresses=fixture["state_account_addresses"]
    accounts=fixture["accounts"]
    rows=[]
    if fixture.get("fixture_kind")=="AUTHENTICATED_FEE_CONVERSION_SOURCE_PATH":
        from arb.m5_fee_conversion_source import validate_path
        venues=fixture["route_venues"];pools=fixture["route_pool_addresses"]
        route_mints=fixture["route_mints"]
        if (any(fixture.get(k) is not False for k in SAFE)
                or fixture.get("signed_atomic_simulation_verified") is not False
                or fixture.get("rollback_failure_case_verified") is not False
                or not len(route_mints)==len(pools)+1==len(venues)+1):
            raise ValueError("unsafe fee-only source fixture")
        validate_path([dict(venue=v,pool=p,input=route_mints[i],output=route_mints[i+1])
            for i,(v,p) in enumerate(zip(venues,pools))],route_mints[-1])
        entries=list(zip(venues,pools))
    elif fixture.get("fixture_kind") in ("THREE_DISTINCT_VENUE_CLOSED_ROUTE",
                                     "AUTHENTICATED_FOUR_TO_SIX_HOP_SOURCE_ROUTE"):
        venues=fixture.get("route_venues")
        pools=fixture.get("route_pool_addresses")
        route_mints=fixture.get("route_mints")
        expected=3 if fixture["fixture_kind"]=="THREE_DISTINCT_VENUE_CLOSED_ROUTE" else None
        if (not isinstance(venues,list) or not isinstance(pools,list)
                or not isinstance(route_mints,list) or
                (len(venues)!=expected if expected is not None else not 2<=len(venues)<=6)
                or len(pools)!=len(venues) or len(route_mints)!=len(venues)+1
                or (len(set(venues))!=3 if expected is not None else False)
                or len(set(pools))!=len(pools)
                or route_mints[0]!=route_mints[-1]):
            raise ValueError("invalid authenticated three-venue fixture topology")
        entries=list(zip(venues,pools))
    else:
        entries=[(fixture[key+"_venue"],fixture[key+"_pool"]) for key in ("first","second")]
        route_mints=fixture["route_mints"]
    for index,(venue,pool) in enumerate(entries):
        if venue not in PROGRAMS or pool not in addresses:
            raise ValueError("route pool absent from authenticated source inventory")
        acct=accounts[pool]
        if acct.get("owner")!=PROGRAMS[venue] or acct.get("executable") is not False:
            raise ValueError("pool source owner invalid")
        encoded=acct.get("data")
        if not isinstance(encoded,list) or len(encoded)!=2 or encoded[1]!="base64":
            raise ValueError("source pool is not base64 encoded")
        state=DECODERS[venue](base64.b64decode(encoded[0],validate=True))
        mints=[state[x] for x in MINT_KEYS[venue]]
        if len(set(mints))!=2 or set(mints)!={route_mints[index],route_mints[index+1]}:
            raise ValueError("decoded pool mints mismatch route")
        rows.append({"venue":venue,"address":pool,"mints":mints,
                     "decoded_pool_state":state,
                     "snapshot_slot":fixture["state_accounts_observed_slot"]})
    return rows

def evaluate(fixture,receipt,*,initial_input,as_of_unix,derive_pricing_state,
             tolerance_bps=100):
    if type(initial_input)is not int or not 0<initial_input<2**64 or type(as_of_unix)is not int:
        raise ValueError("valid amount and observation timestamp required")
    if not callable(derive_pricing_state):
        raise ValueError("independent source-backed venue fee/reserve decoder required")
    decoded=extract_pool_states(fixture)
    snapshots=[]
    for item in decoded:
        # The decoder gets the immutable captured account inventory. It must
        # supply actual account-derived fee/reserve/tick/bin evidence. The
        # caller is responsible for validating each returned field.
        state=derive_pricing_state(item,fixture)
        if not isinstance(state,dict):
            raise ValueError("missing venue-specific account-derived pricing state")
        forbidden={"venue","address","mints","slot","observed_unix",
                   "source_authenticated","verified","account_owner_verified",
                   "snapshot_origin"}
        if set(state)&forbidden:
            raise ValueError("pricing decoder cannot override source identity")
        snapshots.append({**state,"venue":item["venue"],"address":item["address"],
                          "mints":item["mints"],"slot":item["snapshot_slot"],
                          "observed_unix":as_of_unix,"verified":True,
                          "source_authenticated":True,"account_owner_verified":True,
                          "snapshot_origin":"READ_ONLY_MAINNET_BACKED_SURFPOOL"})
    quote,registry=from_snapshot(snapshots,now=as_of_unix,max_age=60)
    if registry["pool_count"]!=2:
        raise ValueError("source pool snapshot rejected by registry")
    m=fixture["route_mints"]
    legs=[{"venue":fixture["first_venue"],"pool":fixture["first_pool"],
           "input_mint":m[0],"output_mint":m[1]},
          {"venue":fixture["second_venue"],"pool":fixture["second_pool"],
           "input_mint":m[1],"output_mint":m[2]}]
    route={"start_mint":m[0],"legs":legs}
    quoted=[]
    for leg in legs:
        quoted.append(quote(leg,initial_input if not quoted else quoted[-1]["amount_out"]))
    identity=bind(fixture,route,quoted)
    # IMPORTANT: old signed receipts have source_snapshot_slot=None;
    # simply copying it from the fixture is forbidden. No quote proof
    # unless a separately authenticated signed receipt has that field.
    result=reconcile(route,quoted,receipt,tolerance_bps=tolerance_bps)
    # An injected callback can manufacture fees, bin bounds or effective
    # reserves. Until a trusted source-account decoder is independently
    # verified, even coincidentally matching signed output is NOT accuracy proof.
    return {"status":"UNVERIFIED_PRICING_SOURCE","decoded_venues":[x["venue"] for x in decoded],
            "quotes":quoted,"source_binding":identity,"reconciliation":result,
            "observed_comparison_diagnostic_only":True,
            "underlying_signed_receipt_validated":result["signed_atomic_evidence_status"]=="VERIFIED",
            "actual_pricing_state_decoder_validated":False,
            "complete_seven_venue_accuracy_verified":False,**SAFE}
