"""Separate time-budgeted, source-modeled economic research and signed acceptance.

Primary coverage controls are immutable. Capture alternate 2–6-hop routes
on the source fork, then price and sign only positive modeled net candidates
on a disconnected fork. Costs are research estimates, never paid fees.
"""
import hashlib
import json
import time
from collections import defaultdict, deque
from pathlib import Path

SAFE = {"actionable": False, "broadcast": False, "live_execution_approved": False}
WSOL = "So11111111111111111111111111111111111111112"
GRID = (10000, 30000, 100000, 300000, 1000000, 3000000, 10000000, 30000000)
BASE = 100000
SIZE_GRID_POLICY = "SOURCE_MINT_DECIMALS_AND_INPUT_VAULT_V1"
HISTORICAL_ECONOMIC_RUN = 46240661507
HISTORICAL_ECONOMIC_SOURCE_SHA256 = "0cdb01b422ad2a1c0a6e1a793fb80f4eacd8d974e606ba0afda60caf1299203c"
HISTORICAL_PRIMARY_ROWS_SHA256 = "cbb1e48a64ca8b06bca49d440df6d33f301f303c4f933719dbe1fe39d422a0dd"


def historical_source_identity(raw,primary_rows,historical_baseline):
    """Allow the old fee topology schema ONLY for one pinned actual source.

    A historical experiment cannot accept a caller-selected legacy fixture
    or masquerade as current source capture. The canonical source inventory
    binds every captured fixture hash and the full ordered candidate manifest.
    """
    if type(historical_baseline) is not bool:
        raise ValueError("explicit historical economic baseline option required")
    if not historical_baseline:
        return None
    if (not isinstance(raw,bytes) or not isinstance(primary_rows,list)
            or hashlib.sha256(raw).hexdigest()!=HISTORICAL_ECONOMIC_SOURCE_SHA256
            or hashlib.sha256(json.dumps(primary_rows,sort_keys=True,separators=(",",":")).encode()).hexdigest()
                !=HISTORICAL_PRIMARY_ROWS_SHA256):
        raise ValueError("historical economic source or primary exclusion identity differs")
    return {"run":HISTORICAL_ECONOMIC_RUN,"source_inventory_sha256":HISTORICAL_ECONOMIC_SOURCE_SHA256,
        "primary_rows_sha256":HISTORICAL_PRIMARY_ROWS_SHA256,
        "fresh_source_capture":False,"original_fee_topology_sample_available":False,**SAFE}


def audit_historical_fee_partition(fixture):
    """Check actual historical partition, not an invented candidate list."""
    from arb.m5_fee_conversion_source import verify_fee_capture
    from arb.m5_fee_conversion_audit import BLOCKED,CAPTURED
    envelope=fixture.get("fee_conversion_source")
    if envelope is None:
        return {"status":"HISTORICAL_FEE_NOT_CAPTURED"}
    if (not isinstance(envelope,dict) or any(envelope.get(k) is not False for k in SAFE)
            or envelope.get("conversion_quoted") is not False):
        raise ValueError("unsafe historical fee source")
    if envelope.get("status") in BLOCKED:
        if "fixture" in envelope:
            raise ValueError("blocked historical fee source contains fixture")
        return {"status":"HISTORICAL_"+envelope["status"]}
    if envelope.get("status")!=CAPTURED:
        raise ValueError("unknown historical fee source status")
    fee=verify_fee_capture(fixture,envelope)
    return {"status":"HISTORICAL_FEE_PARTITION_RECHECKED",
        "fee_manifest_sha256":fee["state_account_manifest_sha256"],
        "original_topology_selection_verified":False}


def denominated_amounts(decimals, input_vault_base_units):
    """Extend historical raw controls by source-denominated integer probes.

    The additional sizes are nominal token quantities, NOT comparable USD
    notionals. The one-percent input vault research bound is a sampling
    heuristic, not executable capacity or an inventory/pool-count limit.
    Keep the existing eight controls unchanged for historical comparison.
    """
    if (type(decimals) is not int or not 0<=decimals<=255
            or type(input_vault_base_units) is not int
            or not 0<input_vault_base_units<2**64):
        raise ValueError("invalid source-denominated size inputs")
    scale=10**decimals
    upper=min(input_vault_base_units//100,2**64-1)
    extras={scale//1000,scale//100,scale//10,scale,3*scale,
            10*scale,30*scale,100*scale}
    return sorted(set(GRID)|{v for v in extras if 0<v<=upper})


def source_size_grid(fixture):
    """Read classic SPL mint decimals and a bound from original vault bytes."""
    import base64
    from arb.source_snapshot_manifest import verify
    from arb.fixture_quote_execution_pipeline import extract_pool_states
    from arb.fixture_pool_fundamentals import VAULTS
    from arb.token_vaults import TOKEN_PROGRAM,decode_token_account
    verify(fixture)
    if any(fixture.get(k) is not False for k in SAFE):
        raise ValueError("unsafe source economic sizing fixture")
    rows=extract_pool_states(fixture)
    mint=fixture["route_mints"][0]; first=rows[0]
    if mint not in first["mints"]:
        raise ValueError("source size mint differs from first pool")
    accounts=fixture["accounts"]; inventory=set(fixture["state_account_addresses"])
    def token_bytes(address):
        account=accounts.get(address)
        if (address not in inventory or not isinstance(account,dict)
                or account.get("owner")!=TOKEN_PROGRAM or account.get("executable") is not False):
            raise ValueError("source size token account absent or owner mismatch")
        data=account.get("data")
        if not isinstance(data,list) or len(data)!=2 or data[1]!="base64":
            raise ValueError("source size token encoding mismatch")
        return base64.b64decode(data[0],validate=True)
    raw=token_bytes(mint)
    # Classic SPL Mint layout: COption<Pubkey>, supply u64, decimals u8,
    # initialized bool, COption<Pubkey>. Token-2022 is deliberately excluded.
    if (len(raw)!=82 or raw[45]!=1
            or int.from_bytes(raw[:4],"little") not in (0,1)
            or int.from_bytes(raw[46:50],"little") not in (0,1)):
        raise ValueError("source sizing requires initialized classic SPL mint")
    decimals=raw[44]
    if mint==WSOL and decimals!=9:
        raise ValueError("wrapped SOL mint decimals mismatch")
    state=first["decoded_pool_state"]
    vault=state[VAULTS[first["venue"]][first["mints"].index(mint)]]
    reserve=decode_token_account(token_bytes(vault))
    if reserve["mint"]!=mint:
        raise ValueError("source sizing vault mint mismatch")
    balance=reserve["amount_base_units"]
    amounts=denominated_amounts(decimals,balance)
    return {"policy":SIZE_GRID_POLICY,"start_mint":mint,
            "source_slot":fixture["state_accounts_observed_slot"],
            "manifest_sha256":fixture["state_account_manifest_sha256"],
            "first_venue":first["venue"],"first_pool":first["address"],
            "input_vault":vault,"input_vault_base_units":balance,"mint_decimals":decimals,
            "additional_size_bound_base_units":min(balance//100,2**64-1),
            "amounts":amounts,"liquidity_bound_verified":False,**SAFE}


def expected_size_grid(row):
    """Validate the plan metadata; the independent audit rederives from bytes."""
    grid=row.get("size_grid")
    if grid is None:
        return list(GRID)
    if (not isinstance(grid,dict) or grid.get("policy")!=SIZE_GRID_POLICY
            or any(grid.get(k) is not False for k in (*SAFE,"liquidity_bound_verified"))
            or any(grid.get(k)!=row.get(k) for k in ("start_mint","source_slot","manifest_sha256"))
            or not isinstance(row.get("legs"),list) or not row["legs"]
            or grid.get("first_pool")!=row["legs"][0]["pool"]
            or grid.get("first_venue")!=row["legs"][0]["venue"]
            or not isinstance(grid.get("input_vault"),str) or not grid["input_vault"]):
        raise ValueError("economic source size grid identity mismatch")
    expected=denominated_amounts(grid.get("mint_decimals"),grid.get("input_vault_base_units"))
    if (grid.get("amounts")!=expected
            or grid.get("additional_size_bound_base_units")!=min(grid["input_vault_base_units"]//100,2**64-1)):
        raise ValueError("economic source size grid arithmetic mismatch")
    return expected


REFINEMENT_POLICY="POSITIVE_GROSS_AND_NATIVE_COMPLETION_BOUNDARY_V2"


def refinement_amounts(base_samples,*,upper):
    """Bounded extra samples, not a monotonicity or profitability assumption.

    Use observed positive gross sizes and adjacent intervals only. Rank
    seeds within one starting mint. Never compare gross across currencies
    or treat an unknown fee as zero. Preserve every original grid size.
    """
    if (type(upper) is not int or not 0<=upper<2**64
            or not isinstance(base_samples,list) or not 1<=len(base_samples)<=16
            or any(not isinstance(s,dict) or type(s.get("amount")) is not int
                   or not 0<s["amount"]<2**64 for s in base_samples)):
        raise ValueError("invalid economic refinement input")
    amounts=[s["amount"] for s in base_samples]
    if amounts!=sorted(set(amounts)):
        raise ValueError("invalid economic refinement grid order")
    seeds=[]
    for i,s in enumerate(base_samples):
        gross=s.get("gross")
        if (s.get("status")=="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
                and type(gross) is int and gross>0 and s["amount"]<=upper):
            seeds.append((i,gross))
    seeds.sort(key=lambda item:(-item[1],amounts[item[0]]))
    chosen=[]
    original=set(amounts)
    for i,_ in seeds:
        size=amounts[i]
        lo=amounts[i-1] if i else max(1,size//4)
        hi=min(upper,amounts[i+1] if i+1<len(amounts) else size*4)
        # Integer midpoints and quarter points on either side of each
        # observed gross-positive size; do not extrapolate beyond upper.
        for a,b in ((lo,size),(size,hi)):
            if a>=b:
                continue
            for numerator in (2,1,3):
                n=a+(b-a)*numerator//4
                if 0<n<=upper and n not in original and n not in chosen:
                    chosen.append(n)
                    if len(chosen)==8:
                        return sorted(chosen)
    # Search the discrete gaps between complete and blocked native
    # observations even when every known gross is negative. These are
    # real source-native probes, not inferred capacity or price.
    intervals=[]
    for left,right in zip(base_samples,base_samples[1:]):
        a,b=left["amount"],right["amount"]
        complete=lambda s:s.get("status")=="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
        if complete(left)==complete(right):
            continue
        if not complete(left) and left.get("reason")=="CONTEXTUAL_CLOCK_MODEL_UNAVAILABLE":
            continue
        if not complete(right) and right.get("reason")=="CONTEXTUAL_CLOCK_MODEL_UNAVAILABLE":
            continue
        if a>=upper or b-a<=1:
            continue
        # Rank by relative interval width without floating point or
        # comparison between denominations. Prioritize large unexplored
        # multiplicative gaps over near-identical input sizes.
        intervals.append((a,min(b,upper)))
    from fractions import Fraction
    intervals.sort(key=lambda p:(-Fraction(p[1]-p[0],p[0]),p[0]))
    from math import isqrt
    for a,b in intervals:
        if b-a<=1:
            continue
        for n in (isqrt(a*b),a+(b-a)//2,a+(b-a)//4,a+3*(b-a)//4):
            if a<n<b and n not in original and n not in chosen:
                chosen.append(n)
                if len(chosen)==8:
                    return sorted(chosen)
    # Probe boundaries where two incomplete samples reach different legs.
    # Only native re-pricing, not interpolation, may establish a full quote.
    partial=[]
    for left,right in zip(base_samples,base_samples[1:]):
        a,b=left["amount"],right["amount"]
        lp=left.get("blocked_native_prefix");rp=right.get("blocked_native_prefix")
        if (left.get("status")!="PRIMARY_SOURCE_ECONOMICS_UNAVAILABLE"
                or right.get("status")!="PRIMARY_SOURCE_ECONOMICS_UNAVAILABLE"
                or not isinstance(lp,dict) or not isinstance(rp,dict)):
            continue
        for prefix in (lp,rp):
            if (type(prefix.get("completed_legs")) is not int
                    or not 0<=prefix["completed_legs"]<=5
                    or type(prefix.get("blocked_leg_input")) is not int
                    or not 0<prefix["blocked_leg_input"]<2**64
                    or any(prefix.get(k) is not False for k in (*SAFE,"full_route_quoted"))):
                raise ValueError("invalid economic blocked native prefix")
        progress=abs(lp["completed_legs"]-rp["completed_legs"])
        if not progress or a>=upper or b-a<=1:
            continue
        partial.append((progress,a,min(b,upper)))
    partial.sort(key=lambda p:(-p[0],-Fraction(p[2]-p[1],p[1]),p[1]))
    for _,a,b in partial:
        for n in (isqrt(a*b),a+(b-a)//2,a+(b-a)//4,a+3*(b-a)//4):
            if a<n<b and n not in original and n not in chosen:
                chosen.append(n)
                if len(chosen)==8:
                    return sorted(chosen)
    return sorted(chosen)


def refinement_metadata(base_samples,upper):
    return {"policy":REFINEMENT_POLICY,"base_grid":[s["amount"] for s in base_samples],
        "additional_amounts":refinement_amounts(base_samples,upper=upper),
        "upper_input_base_units":upper,"interpolated_prices_used":False,
        "liquidity_bound_verified":False,**SAFE}


PEAK_REFINEMENT_POLICY="TWO_ROUND_NATIVE_POSITIVE_NET_NEIGHBORHOOD_V1"
PEAK_REFINEMENT_ROUNDS=2


def best_positive_sample(samples):
    positive=[s for s in samples if s["status"]=="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
              and type(s["estimated_net"]) is int and s["estimated_net"]>0]
    return max(positive,key=lambda s:(s["estimated_net"],s["amount"]==BASE,-s["amount"])) if positive else None


def positive_peak_proposal(samples,upper):
    """Probe neighbors of the best already priced positive integer input.

    No unimodality assumption, price interpolation or cross-mint ranking.
    """
    amounts=[s["amount"] for s in samples]
    if (type(upper) is not int or not 0<=upper<2**64 or not amounts
            or len(amounts)>52 or amounts!=sorted(set(amounts))
            or any(type(a) is not int or not 0<a<2**64 for a in amounts)):
        raise ValueError("invalid positive economic neighborhood")
    best=best_positive_sample(samples)
    if best is None or best["amount"]>upper:
        return None
    amount=best["amount"]
    i=amounts.index(amount)
    lo=amounts[i-1] if i else max(1,amount//2)
    hi=min(upper,amounts[i+1] if i+1<len(amounts) else amount*2)
    proposals=set()
    for a,b in ((lo,amount),(amount,hi)):
        if a>=b:
            continue
        for numerator in (1,2,3):
            n=a+(b-a)*numerator//4
            if a<n<b and n not in amounts:
                proposals.add(n)
    if not proposals:
        return None
    return {"policy":PEAK_REFINEMENT_POLICY,"best_observed_amount":amount,
        "best_observed_net":best["estimated_net"],"lower_neighbor":lo,"upper_neighbor":hi,
        "additional_amounts":sorted(proposals),"interpolated_prices_used":False,**SAFE}


def merge_economic_sample_plans(base,refined):
    if any(refined.get(k)!=base.get(k) for k in ("source_slot","manifest_sha256","start_mint",
            "pricing_clock","requested_input","status","native_pricing_policy",*SAFE)):
        raise ValueError("refined economic plan source identity differs")
    old={s["amount"]:s for s in base["samples"]}
    new={s["amount"]:s for s in refined["samples"]}
    if len(new)!=len(refined["samples"]) or BASE not in new or BASE not in old:
        raise ValueError("refined economic control coverage differs")
    if any(new[a]!=old[a] for a in old.keys()&new.keys()):
        raise ValueError("refined economic control differs on repricing")
    samples=[s for _,s in sorted({**old,**new}.items())]
    positive=[s for s in samples if type(s["estimated_net"]) is int and s["estimated_net"]>0]
    best=best_positive_sample(samples)
    return {**base,"grid":[s["amount"] for s in samples],"samples":samples,
        "positive_estimated_net_samples":len(positive),
        "initial_signed_input":best["amount"] if best else BASE,
        "selection_reason":"POSITIVE_MODELED_MESSAGE_FEE_NET" if best else "REQUESTED_CONTROL"}


def downstream_boundary_policy():
    from arb.m5_source_indicative_route_chain import DOWNSTREAM_BOUNDARY_REFINEMENT_POLICY
    return DOWNSTREAM_BOUNDARY_REFINEMENT_POLICY


from arb.m5_unpriced_route_recovery import POLICY as UNPRICED_RECOVERY_POLICY


def economic_refinement_phases(policy):
    """Resolve the immutable policy before entering any native pricing phase.

    Keep historical behavior: True means the original DLMM-only policy,
    False means no native capacity refinement. Strings select explicit
    versioned extensions; integers, unknown policies and null are rejected.
    """
    from arb.m5_source_indicative_route_chain import (
        DUST_CAPACITY_REFINEMENT_POLICY,RANGE_CAPACITY_REFINEMENT_POLICY,
        EXACT_BOUNDARY_REFINEMENT_POLICY,OBSERVED_BOUNDARY_REFINEMENT_POLICY,DOWNSTREAM_BOUNDARY_REFINEMENT_POLICY)
    if policy == UNPRICED_RECOVERY_POLICY:
        return economic_refinement_phases(downstream_boundary_policy())
    if type(policy) is bool:
        return {"dlmm":policy,"dust":False,"range":False,
                "exact_boundaries":False,"observed_dlmm":False}
    if type(policy) is not str or policy not in (DUST_CAPACITY_REFINEMENT_POLICY,
            RANGE_CAPACITY_REFINEMENT_POLICY,EXACT_BOUNDARY_REFINEMENT_POLICY,
            OBSERVED_BOUNDARY_REFINEMENT_POLICY,DOWNSTREAM_BOUNDARY_REFINEMENT_POLICY):
        raise ValueError("explicit economic refinement policies required")
    return {"dlmm":True,"dust":True,
            "range":policy!=DUST_CAPACITY_REFINEMENT_POLICY,
            "exact_boundaries":policy in (EXACT_BOUNDARY_REFINEMENT_POLICY,OBSERVED_BOUNDARY_REFINEMENT_POLICY,DOWNSTREAM_BOUNDARY_REFINEMENT_POLICY),
            "observed_dlmm":policy in (OBSERVED_BOUNDARY_REFINEMENT_POLICY,DOWNSTREAM_BOUNDARY_REFINEMENT_POLICY)}


def economic_size_plan(fixture,grid,*,optimize_positive=False,native_pricing_policy=None,
                       capacity_refinement=False,memoize_native_quotes=True,native_quote_metrics=None):
    """Reuse immutable native results inside one grid, never across source fixtures."""
    if type(optimize_positive) is not bool:
        raise ValueError("explicit economic refinement policies required")
    economic_refinement_phases(capacity_refinement)
    from arb.fixture_quote_execution_pipeline import fixture_decode_scope
    with fixture_decode_scope(fixture,memoize_native_quotes=memoize_native_quotes,
                              native_quote_metrics=native_quote_metrics):
        return _economic_size_plan(fixture,grid,optimize_positive=optimize_positive,
            native_pricing_policy=native_pricing_policy,capacity_refinement=capacity_refinement)


def _economic_size_plan(fixture,grid,*,optimize_positive=False,native_pricing_policy=None,
                        capacity_refinement=False):
    from arb.m5_source_indicative_route_chain import primary_economic_size_plan,FRESH_PUMP_FLAT_NATIVE_POLICY
    phases=economic_refinement_phases(capacity_refinement)
    if native_pricing_policy not in (None,FRESH_PUMP_FLAT_NATIVE_POLICY):
        raise ValueError("unknown economic native pricing policy")
    options={"native_pricing_policy":native_pricing_policy} if native_pricing_policy is not None else {}
    base=primary_economic_size_plan(fixture,amount_in=BASE,amounts=grid["amounts"],
        retain_blocked_prefix=True,**options)
    meta=refinement_metadata(base["samples"],grid["additional_size_bound_base_units"])
    extras=meta["additional_amounts"]
    plan=base
    if extras:
        refined=primary_economic_size_plan(fixture,amount_in=BASE,amounts=sorted({BASE,*extras}),
            retain_blocked_prefix=True,**options)
        plan=merge_economic_sample_plans(plan,refined)
    if phases["dlmm"]:
        from arb.m5_source_indicative_route_chain import source_dlmm_capacity_refinement
        capacity=source_dlmm_capacity_refinement(fixture,plan["samples"],
            upper=grid["additional_size_bound_base_units"],native_pricing_policy=native_pricing_policy,
            **({"observed_targets":True} if phases["observed_dlmm"] else {}))
        amounts=capacity["additional_amounts"]
        if capacity["eligible_blocked_legs"]:
            meta["dlmm_capacity_refinement"]=capacity
        if amounts:
            refined=primary_economic_size_plan(fixture,amount_in=BASE,amounts=sorted({BASE,*amounts}),
                retain_blocked_prefix=True,**options)
            plan=merge_economic_sample_plans(plan,refined)
    if phases["dust"]:
        from arb.m5_source_indicative_route_chain import source_native_dust_refinement
        dust=source_native_dust_refinement(fixture,plan["samples"],
            upper=grid["additional_size_bound_base_units"],native_pricing_policy=native_pricing_policy,
            **({"exact_boundaries":True} if phases["exact_boundaries"] else {}),
            **({"downstream_targets":True} if capacity_refinement in (downstream_boundary_policy(),UNPRICED_RECOVERY_POLICY) else {}))
        if dust["eligible_blocked_legs"]:
            meta["native_dust_refinement"]=dust
        if dust["additional_amounts"]:
            refined=primary_economic_size_plan(fixture,amount_in=BASE,
                amounts=sorted({BASE,*dust["additional_amounts"]}),retain_blocked_prefix=True,**options)
            plan=merge_economic_sample_plans(plan,refined)
    if phases["range"]:
        from arb.m5_source_indicative_route_chain import source_native_dust_refinement
        ranges=source_native_dust_refinement(fixture,plan["samples"],
            upper=grid["additional_size_bound_base_units"],native_pricing_policy=native_pricing_policy,
            range_only=True,**({"exact_boundaries":True} if phases["exact_boundaries"] else {}),
            **({"downstream_targets":True} if capacity_refinement in (downstream_boundary_policy(),UNPRICED_RECOVERY_POLICY) else {}))
        if ranges["eligible_blocked_legs"]:
            meta["native_range_refinement"]=ranges
        if ranges["additional_amounts"]:
            refined=primary_economic_size_plan(fixture,amount_in=BASE,
                amounts=sorted({BASE,*ranges["additional_amounts"]}),retain_blocked_prefix=True,**options)
            plan=merge_economic_sample_plans(plan,refined)
    if capacity_refinement==UNPRICED_RECOVERY_POLICY:
        from arb.m5_unpriced_route_recovery import source_recovery
        recovery=source_recovery(fixture,plan,upper=grid["additional_size_bound_base_units"],
            native_pricing_policy=native_pricing_policy)
        if recovery["stop_reason"]!="ALREADY_COMPLETE":
            meta["unpriced_route_recovery"]=recovery
        if recovery["additional_amounts"]:
            refined=primary_economic_size_plan(fixture,amount_in=BASE,
                amounts=sorted({BASE,*recovery["additional_amounts"]}),retain_blocked_prefix=True,**options)
            plan=merge_economic_sample_plans(plan,refined)
    rounds=[]
    if optimize_positive:
        for _ in range(PEAK_REFINEMENT_ROUNDS):
            proposal=positive_peak_proposal(plan["samples"],grid["additional_size_bound_base_units"])
            if proposal is None:
                break
            refined=primary_economic_size_plan(fixture,amount_in=BASE,
                amounts=sorted({BASE,*proposal["additional_amounts"]}),retain_blocked_prefix=True,**options)
            plan=merge_economic_sample_plans(plan,refined)
            rounds.append(proposal)
    if rounds:
        meta["positive_peak_rounds"]=rounds
    return plan,meta if extras or rounds or "dlmm_capacity_refinement" in meta or "native_dust_refinement" in meta or "native_range_refinement" in meta or "unpriced_route_recovery" in meta else None


def economic_fee_acquisition_research(fixture,plan):
    """Separate unknown-fee positive-gross research from the signing rank.

    Price acquisition of two assumed messages (route plus a separate fee
    acquisition transaction), using the original first directed leg only.
    This is not a proof of the cost of either transaction or of executing
    both against unchanged reserves. Do not substitute it into size_plan.
    """
    from arb.blockzilla_size_plan import MESSAGE_FEE_SCENARIO
    from arb.m5_signed_start_mint_economics import source_fee_acquisition_scenario,source_fee_acquisition_prefix
    mints=fixture["route_mints"]
    if mints[0]==WSOL or WSOL not in mints[1:-1]:
        return None
    eligible=[s for s in plan["samples"] if s["status"]=="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
              and type(s["gross"]) is int and s["gross"]>0
              and s["estimated_message_fee"] is None and s["estimated_net"] is None]
    if not eligible or plan.get("pricing_clock") is None:
        return None
    if (plan.get("start_mint")!=mints[0] or plan.get("source_slot")!=fixture["state_accounts_observed_slot"]
            or plan.get("manifest_sha256")!=fixture["state_account_manifest_sha256"]):
        raise ValueError("fee acquisition research source binding differs")
    target=2*MESSAGE_FEE_SCENARIO
    clock=plan["pricing_clock"]
    acquire=source_fee_acquisition_scenario if mints[1]==WSOL else source_fee_acquisition_prefix
    evidence=acquire(fixture,start_mint=mints[0],
        source_slot=plan["source_slot"],fee_lamports=target,observed_unix=clock["clock"]["unix_timestamp"])
    if evidence is None:
        return {"status":"FEE_ACQUISITION_NATIVE_MODEL_UNAVAILABLE",
            "assumed_total_fee_lamports":target,"eligible_amounts":[s["amount"] for s in eligible],
            "eligible_for_signing":False,"net_profit_verified":False,**SAFE}
    cost=evidence["modeled_start_mint_fee_units"]
    if (type(cost) is not int or not 0<cost<2**64
            or evidence.get("source_fee_lamports")!=target
            or type(evidence.get("modeled_acquired_lamports")) is not int
            or evidence["modeled_acquired_lamports"]<target
            or evidence.get("pricing_clock")!=clock
            or evidence.get("source_slot")!=plan["source_slot"]
            or evidence.get("manifest_sha256")!=plan["manifest_sha256"]
            or evidence.get("start_mint")!=mints[0]
            or any(evidence.get(k) is not False for k in (*SAFE,"paid_fee_verified","protocol_exact_verified"))):
        raise ValueError("fee acquisition research native evidence differs")
    if mints[1]!=WSOL:
        stop=mints.index(WSOL)
        trace=evidence.get("conversion_legs")
        if not isinstance(trace,list) or len(trace)!=stop or evidence.get("leg_count")!=stop:
            raise ValueError("fee acquisition prefix trace length differs")
        current=cost
        for i,leg in enumerate(trace):
            if (leg.get("leg_index")!=i or leg.get("pool")!=fixture["route_pool_addresses"][i]
                    or leg.get("venue")!=fixture["route_venues"][i]
                    or leg.get("source_slot")!=plan["source_slot"]
                    or leg.get("input_mint")!=mints[i] or leg.get("output_mint")!=mints[i+1]
                    or leg.get("input_base_units")!=current
                    or type(leg.get("output_base_units")) is not int or not 0<leg["output_base_units"]<2**64):
                raise ValueError("fee acquisition prefix trace continuity differs")
            current=leg["output_base_units"]
        if current!=evidence["modeled_acquired_lamports"]:
            raise ValueError("fee acquisition prefix terminal differs")
    samples=[{"amount":s["amount"],"gross":s["gross"],"scenario_cost":cost,
        "scenario_net":s["gross"]-cost,"ordinary_estimated_net":None,
        "eligible_for_signing":False,"net_profit_verified":False,**SAFE} for s in eligible]
    return {"status":"SEPARATE_FEE_ACQUISITION_RESEARCH_ONLY",
        "assumed_total_fee_lamports":target,"assumed_message_count":2,
        "acquisition":evidence,"samples":samples,
        "positive_scenario_samples":sum(s["scenario_net"]>0 for s in samples),
        "sequential_pool_state_effects_modeled":False,
        "eligible_for_signing":False,"net_profit_verified":False,**SAFE}


def validate_refined_grid(row,base_grid):
    plan=row["size_plan"]
    meta=row.get("size_refinement")
    if meta is None:
        return base_grid
    if row.get("size_grid") is None:
        raise ValueError("refined plan lacks original source sizing bound")
    samples=plan.get("samples")
    if not isinstance(samples,list):
        raise ValueError("invalid refined sample inventory")
    original=[s for s in samples if s.get("amount") in base_grid]
    if [s["amount"] for s in original]!=base_grid:
        raise ValueError("refined plan lacks original grid coverage")
    expected=refinement_metadata(original,row["size_grid"]["additional_size_bound_base_units"])
    rounds=meta.get("positive_peak_rounds",[])
    if not isinstance(rounds,list) or len(rounds)>PEAK_REFINEMENT_ROUNDS:
        raise ValueError("invalid positive economic refinement rounds")
    known=set(base_grid)|set(expected["additional_amounts"])
    capacity=meta.get("dlmm_capacity_refinement")
    if capacity is not None:
        from arb.m5_source_indicative_route_chain import DLMM_CAPACITY_REFINEMENT_POLICY,DLMM_OBSERVED_CAPACITY_POLICY
        amounts=capacity.get("additional_amounts");legs=capacity.get("legs")
        if (capacity.get("policy") not in (DLMM_CAPACITY_REFINEMENT_POLICY,DLMM_OBSERVED_CAPACITY_POLICY)
                or capacity.get("source_slot")!=row["source_slot"]
                or capacity.get("manifest_sha256")!=row["manifest_sha256"]
                or capacity.get("pricing_clock")!=plan["pricing_clock"]
                or capacity.get("upper_start_input")!=row["size_grid"]["additional_size_bound_base_units"]
                or any(capacity.get(k) is not False for k in (*SAFE,"interpolated_prices_used","net_profit_verified"))
                or not isinstance(amounts,list) or len(amounts)>6 or amounts!=sorted(set(amounts))
                or any(type(n) is not int or not 0<n<=capacity["upper_start_input"] or n in known for n in amounts)
                or not isinstance(legs,list) or len(legs)>2):
            raise ValueError("DLMM capacity refinement metadata differs")
        measured=[m["amount"] for leg in legs for m in leg.get("selected_amounts",[])]
        if sorted(measured)!=amounts:
            raise ValueError("DLMM measured refinement sample coverage differs")
        known.update(amounts)
        expected["dlmm_capacity_refinement"]=capacity
    dust=meta.get("native_dust_refinement")
    if dust is not None:
        from arb.m5_source_indicative_route_chain import DUST_CAPACITY_REFINEMENT_POLICY,RANGE_CAPACITY_REFINEMENT_POLICY,EXACT_BOUNDARY_REFINEMENT_POLICY,OBSERVED_BOUNDARY_REFINEMENT_POLICY,DOWNSTREAM_BOUNDARY_REFINEMENT_POLICY
        amounts=dust.get("additional_amounts");legs=dust.get("legs")
        if (dust.get("policy") not in (DUST_CAPACITY_REFINEMENT_POLICY,EXACT_BOUNDARY_REFINEMENT_POLICY,DOWNSTREAM_BOUNDARY_REFINEMENT_POLICY)
                or dust.get("source_slot")!=row["source_slot"]
                or dust.get("manifest_sha256")!=row["manifest_sha256"]
                or dust.get("pricing_clock")!=plan["pricing_clock"]
                or dust.get("upper_start_input")!=row["size_grid"]["additional_size_bound_base_units"]
                or any(dust.get(k) is not False for k in (*SAFE,"interpolated_prices_used","net_profit_verified"))
                or not isinstance(amounts,list) or len(amounts)>6 or amounts!=sorted(set(amounts))
                or any(type(n) is not int or not 0<n<=dust["upper_start_input"] or n in known for n in amounts)
                or not isinstance(legs,list) or len(legs)>2):
            raise ValueError("native dust refinement metadata differs")
        if sorted(m["amount"] for leg in legs for m in leg.get("selected_amounts",[]))!=amounts:
            raise ValueError("native dust measured grid coverage differs")
        known.update(amounts)
        expected["native_dust_refinement"]=dust
    ranges=meta.get("native_range_refinement")
    if ranges is not None:
        from arb.m5_source_indicative_route_chain import RANGE_CAPACITY_REFINEMENT_POLICY,EXACT_BOUNDARY_REFINEMENT_POLICY,OBSERVED_BOUNDARY_REFINEMENT_POLICY,DOWNSTREAM_BOUNDARY_REFINEMENT_POLICY
        amounts=ranges.get("additional_amounts");legs=ranges.get("legs")
        if (ranges.get("policy") not in (RANGE_CAPACITY_REFINEMENT_POLICY,EXACT_BOUNDARY_REFINEMENT_POLICY,OBSERVED_BOUNDARY_REFINEMENT_POLICY,DOWNSTREAM_BOUNDARY_REFINEMENT_POLICY)
                or ranges.get("source_slot")!=row["source_slot"]
                or ranges.get("manifest_sha256")!=row["manifest_sha256"]
                or ranges.get("pricing_clock")!=plan["pricing_clock"]
                or ranges.get("upper_start_input")!=row["size_grid"]["additional_size_bound_base_units"]
                or any(ranges.get(k) is not False for k in (*SAFE,"interpolated_prices_used","net_profit_verified"))
                or not isinstance(amounts,list) or len(amounts)>6 or amounts!=sorted(set(amounts))
                or any(type(n) is not int or not 0<n<=ranges["upper_start_input"] or n in known for n in amounts)
                or not isinstance(legs,list) or len(legs)>2):
            raise ValueError("native range refinement metadata differs")
        if sorted(m["amount"] for leg in legs for m in leg.get("selected_amounts",[]))!=amounts:
            raise ValueError("native range measured grid coverage differs")
        known.update(amounts)
        expected["native_range_refinement"]=ranges
    recovery=meta.get("unpriced_route_recovery")
    if recovery is not None:
        from arb.m5_unpriced_route_recovery import validate_metadata
        known.update(validate_metadata(recovery,samples,known,
            upper=row["size_grid"]["additional_size_bound_base_units"],hops=row["hops"],
            slot=row["source_slot"],manifest=row["manifest_sha256"],clock=plan["pricing_clock"]))
        expected["unpriced_route_recovery"]=recovery
    for proposal in rounds:
        prior=[s for s in samples if s["amount"] in known]
        if (not isinstance(proposal,dict) or len(prior)!=len(known)
                or proposal!=positive_peak_proposal(prior,row["size_grid"]["additional_size_bound_base_units"])):
            raise ValueError("economic positive peak refinement differs")
        known.update(proposal["additional_amounts"])
    if rounds:
        expected["positive_peak_rounds"]=rounds
    if meta!=expected or (not expected["additional_amounts"] and not rounds and capacity is None and dust is None and ranges is None and recovery is None):
        raise ValueError("economic refinement selection differs")
    return sorted(known)


def identity(legs):
    return tuple((l["venue"], l["pool"], l["input"], l["output"]) for l in legs)


def primary_identity(row):
    return tuple((v, p, row["mints"][i], row["mints"][i+1])
                 for i, (v, p) in enumerate(zip(row["venues"], row["pools"])))


DIVERSE_CAPTURE_ORDER="WSOL_THEN_START_ROUNDS_BALANCED_FIRST_VENUE_AND_DIRECTION_V1"


DIVERSE_CAPTURE_DIRECTION_ORDER="WSOL_THEN_START_ROUNDS_SOURCE_DIRECTION_AVOIDANCE_V2"


def primary_zero_range_directions(primary_rows):
    """Use retained source hints as scheduling preferences, never exclusions.

    Only the exact venue/pool/input direction of a bound primary observation
    contributes; the opposite direction and all candidates remain eligible.
    These earlier captures are not assumed to describe current live state.
    """
    directions=set()
    for row in primary_rows:
        for hint in row.get("source_cliff_hints",[]):
            if hint.get("status")!="SOURCE_CAPTURED_DAMM_DIRECTION_HAS_ZERO_RANGE_OUTPUT":
                continue
            index=hint.get("leg_index")
            venues=row.get("venues",[])
            pools=row.get("pools",[])
            mints=row.get("mints",[])
            if (type(index) is not int or not 0<=index<len(venues)
                    or len(venues)!=len(pools) or len(mints)!=len(pools)+1
                    or venues[index]!="meteora_damm_v2"
                    or hint.get("venue")!=venues[index] or hint.get("pool")!=pools[index]
                    or hint.get("input_mint")!=mints[index] or hint.get("output_mint")!=mints[index+1]
                    or hint.get("gross_output_capacity")!="0"
                    or type(hint.get("source_slot")) is not int or hint["source_slot"]<0
                    or not isinstance(hint.get("manifest_sha256"),str)
                    or len(hint["manifest_sha256"])!=64
                    or any(hint.get(k) is not False for k in SAFE)):
                raise ValueError("unbound primary DAMM direction scheduling hint")
            directions.add((venues[index],pools[index],mints[index]))
    return frozenset(directions)


DIVERSE_CAPTURE_CAPACITY_ORDER="WSOL_THEN_START_ROUNDS_RETAINED_CAPACITY_AVOIDANCE_V3"


def primary_fragile_capacity_directions(primary_rows):
    """Use authenticated DLMM capacity observations only as preferences."""
    from arb.m5_three_hop_atomic_inventory import (
        DLMM_CAPACITY_HINT_POLICY,DLMM_EMPTY_HINT,DLMM_FEE_ZERO_HINT)
    directions=set(primary_zero_range_directions(primary_rows))
    for row in primary_rows:
        if row.get("source_dlmm_capacity_policy")!=DLMM_CAPACITY_HINT_POLICY:
            continue
        venues=row["venues"];pools=row["pools"];mints=row["mints"]
        for hint in row.get("source_cliff_hints",[]):
            status=hint.get("status")
            if status not in (DLMM_EMPTY_HINT,DLMM_FEE_ZERO_HINT):
                continue
            index=hint.get("leg_index")
            if (type(index) is not int or not 0<=index<len(venues)
                    or len(venues)!=len(pools) or len(mints)!=len(pools)+1
                    or venues[index]!="meteora_dlmm" or hint.get("pool")!=pools[index]
                    or hint.get("input_mint")!=mints[index]
                    or hint.get("matching_orders_blocked") is not False
                    or hint.get("bitmap_path_stop_reason")!="BITMAP_COVERAGE_END"
                    or hint.get("coverage_status")!="CAPTURED_DIRECTIONAL_WINDOW_LIMIT"
                    or hint.get("total_protocol_liquidity_absent_proven") is not False
                    or type(hint.get("source_slot")) is not int or hint["source_slot"]<0
                    or not isinstance(hint.get("manifest_sha256"),str)
                    or len(hint["manifest_sha256"])!=64
                    or any(hint.get(k) is not False for k in SAFE)
                    or (status==DLMM_EMPTY_HINT and hint.get("gross_output_capacity")!="0")
                    or (status==DLMM_FEE_ZERO_HINT and (hint.get("net_output_ceiling")!="0"
                        or hint.get("fee_on_input") is not False))):
                raise ValueError("unbound primary DLMM capacity scheduling hint")
            directions.add((venues[index],pools[index],mints[index]))
    return frozenset(directions)


def diverse_capture_order(routes,primary_rows,*,prefer_source_directions=False,
                          prefer_capacity_directions=False):
    """Schedule the sampled topology, not price or profitability predictions.

    Keep all candidates. Preserve direct-WSOL priority and interleave hop
    lengths, but within each length visit each start before its next route.
    Balance first-leg venue representation and reduce repeated directed
    pool coverage before repeating already observed route combinations.
    The independent auditor can reconstruct this order without RPC.
    """
    from collections import Counter
    from heapq import heapify,heappop,heappush
    known={r["mints"][0] for r in primary_rows}
    if prefer_capacity_directions:
        fragile=primary_fragile_capacity_directions(primary_rows)
    else:
        fragile=primary_zero_range_directions(primary_rows) if prefer_source_directions else frozenset()
    groups={h:defaultdict(list) for h in range(2,7)}
    metadata={}
    for route in routes:
        key=identity(route["legs"])
        if key in metadata:
            raise ValueError("duplicate economic diversity schedule route")
        mint=route["start_mint"]
        metadata[key]=(route,mint,mint in known,
            sum((leg[0],leg[1],leg[2]) in fragile for leg in key),
            key[0][0],frozenset(key),min(key[i:]+key[:i] for i in range(len(key))))
        groups[route["hops"]][mint].append(key)
    first_venues=Counter()
    used_directions=Counter()
    used_cycles=Counter()
    selected=[]
    def score(key):
        _,_,known_start,fragile_count,venue,directions,cycle=metadata[key]
        return (known_start,fragile_count,first_venues[venue],used_cycles[cycle],
                sum(used_directions[d]>0 for d in directions),
                sum(used_directions[d] for d in directions),key)
    def take(key):
        route,_,_,_,venue,directions,cycle=metadata[key]
        first_venues[venue]+=1
        used_cycles[cycle]+=1
        used_directions.update(directions)
        selected.append(route)
    for direct in (True,False):
        phase={h:{mint:list(keys) for mint,keys in by_start.items()
                    if (mint==WSOL)==direct}
               for h,by_start in groups.items()}
        while any(phase.values()):
            pending={h:set(by_start) for h,by_start in phase.items()}
            heaps={h:[(score(k),k) for keys in by_start.values() for k in keys]
                   for h,by_start in phase.items()}
            for heap in heaps.values():
                heapify(heap)
            while any(pending.values()):
                for h in range(2,7):
                    if not pending[h]:
                        continue
                    # Counts only increase, so a stale score is a lower bound
                    # on its current score. Refresh stale minima until the
                    # head is exact. No approximation or candidate deletion.
                    heap=heaps[h]
                    while heap:
                        cached,key=heappop(heap)
                        mint=metadata[key][1]
                        if mint not in pending[h]:
                            continue
                        current=score(key)
                        if current!=cached:
                            if current<cached:
                                raise ValueError("economic diversity score decreased")
                            heappush(heap,(current,key))
                            continue
                        break
                    else:
                        raise ValueError("economic diversity heap lost pending anchor")
                    pending[h].remove(mint)
                    phase[h][mint].remove(key)
                    if not phase[h][mint]:
                        del phase[h][mint]
                    take(key)
    if len(selected)!=len(routes):
        raise ValueError("economic diversity schedule lost candidate routes")
    return selected


def candidate_routes(pools, primary_rows, *, search, anchors, deadline, now=time.monotonic,
                     diversify_capture=False):
    """Share all eligible pools; independent bounded searches per anchor/length."""
    if type(diversify_capture) is not bool:
        raise ValueError("explicit economic capture ordering policy required")
    if not isinstance(pools, list) or not isinstance(primary_rows, list):
        raise ValueError("invalid economic candidate inventory")
    excluded = {primary_identity(r) for r in primary_rows}
    seen = set(excluded)
    known_starts = {r["mints"][0] for r in primary_rows}
    by_length = {h: [] for h in range(2, 7)}
    stats = {str(h): {"anchors_searched": 0, "truncated_anchors": 0,
                     "routes": 0} for h in by_length}
    if (not isinstance(anchors,(list,tuple)) or len(set(anchors))!=len(anchors)
            or any(not isinstance(m,str) or not m for m in anchors)):
        raise ValueError("invalid economic search anchors")
    # Search, not merely later capture, prioritizes directly denominated
    # WSOL and starts absent from the primary controls when time is short.
    ordered_anchors=sorted(anchors,key=lambda m:(m!=WSOL,m in known_starts,m))
    streams = {h: iter(search(pools, anchors=anchors, anchor_order=ordered_anchors, min_hops=h, max_hops=h,
        max_cycles=4, max_edge_visits=10000, truncate=True,
        maximum_pools=None, per_anchor=True)) for h in by_length} if anchors else {}
    while streams and now() < deadline:
        for h in list(streams):
            if now() >= deadline:
                break
            try:
                anchor, routes, search_stats = next(streams[h])
            except StopIteration:
                del streams[h]
                continue
            stat = stats[str(h)]
            stat["anchors_searched"] += 1
            stat["truncated_anchors"] += int(search_stats.get("stop_reason") is not None)
            for route in routes:
                legs = route["legs"]
                key = identity(legs)
                if (route["hops"] != h or route["start_mint"] != anchor
                        or len(legs) != h or legs[0]["input"] != anchor
                        or legs[-1]["output"] != anchor or len({l["pool"] for l in legs}) != h
                        or any(a["output"] != b["input"] for a,b in zip(legs,legs[1:]))):
                    raise ValueError("economic search returned invalid route")
                if key in seen:
                    continue
                seen.add(key)
                by_length[h].append({**route, **SAFE})
                stat["routes"] += 1
    queues = {}
    wsol_queues={}
    for h, routes in by_length.items():
        # First pass visits one route per start within each length. Wrapped
        # SOL has directly comparable lamport costs; other mints remain eligible.
        groups = defaultdict(deque)
        for r in routes:
            groups[r["start_mint"]].append(r)
        order = sorted(groups, key=lambda m: (m != WSOL, m in known_starts, m))
        q = deque()
        # The four-cycle per-anchor sample is already bounded. Preserve
        # that budget but evaluate every directly denominated WSOL control
        # before the much larger non-WSOL start population. Interleaving
        # lengths below remains unchanged.
        wsol_queues[h]=groups.pop(WSOL,deque())
        if WSOL in order:
            order.remove(WSOL)
        while order:
            following = []
            for mint in order:
                q.append(groups[mint].popleft())
                if groups[mint]:
                    following.append(mint)
            order = following
        queues[h] = q
    selected = []
    # Global phases matter when lengths have unequal WSOL sample counts.
    # Drain every directly denominated queue before starting other mints;
    # preserve round-robin length order within each phase.
    for phase in (wsol_queues,queues):
        while any(phase.values()):
            for q in phase.values():
                if q:
                    selected.append(q.popleft())
    source_direction_preference=bool(diversify_capture and primary_zero_range_directions(primary_rows))
    capacity_preference=bool(diversify_capture and any(
        r.get("source_dlmm_capacity_policy") is not None for r in primary_rows)
        and primary_fragile_capacity_directions(primary_rows))
    if diversify_capture:
        selected=diverse_capture_order(selected,primary_rows,
            prefer_source_directions=source_direction_preference,
            prefer_capacity_directions=capacity_preference)
    return selected, {"per_length": stats, "search_time_exhausted": bool(streams),
        "search_anchor_order":"WSOL_THEN_NONPRIMARY_THEN_CANONICAL_MINT",
        "capture_order":(DIVERSE_CAPTURE_CAPACITY_ORDER if capacity_preference else
            DIVERSE_CAPTURE_DIRECTION_ORDER if source_direction_preference else DIVERSE_CAPTURE_ORDER)
            if diversify_capture else "ALL_SAMPLED_WSOL_THEN_ROUND_ROBIN_OTHER_STARTS_INTERLEAVE_LENGTHS",
        "primary_routes_excluded": len(excluded), "candidate_pool_count_limit": None,
        "per_anchor_cycle_sample": 4, "per_anchor_edge_visit_budget": 10000, **SAFE}


def rank_positive(rows):
    """Rank within each mint only; round-robin incomparable mint groups."""
    from arb.m5_source_indicative_route_chain import FRESH_PUMP_FLAT_NATIVE_POLICY
    groups = defaultdict(list)
    seen = set()
    for r in rows:
        if (r["id"] in seen or any(r.get(k) is not False for k in SAFE)
                or r.get("net_profit_verified") is not False):
            raise ValueError("invalid economic candidate identity")
        seen.add(r["id"])
        plan = r.get("size_plan")
        if plan is None:
            continue
        expected_grid=validate_refined_grid(r,expected_size_grid(r))
        policy=plan.get("native_pricing_policy")
        if policy not in (None,FRESH_PUMP_FLAT_NATIVE_POLICY):
            raise ValueError("invalid persisted economic pricing policy")
        if (plan.get("status") != "PRIMARY_CONTEXTUAL_SIZE_RESEARCH_ONLY"
                or any(plan.get(k) is not False for k in SAFE)
                or any(plan.get(k) is not False for k in ("signed_results_used",
                    "priority_cost_included", "account_funding_included", "net_profit_verified"))
                or plan.get("start_mint") != r["start_mint"]
                or plan.get("source_slot") != r["source_slot"]
                or plan.get("manifest_sha256") != r["manifest_sha256"]
                or plan.get("requested_input") != BASE or plan.get("grid") != expected_grid
                or [s.get("amount") for s in plan["samples"]] != expected_grid):
            raise ValueError("economic candidate size plan identity mismatch")
        positives = []
        for sample in plan["samples"]:
            if any(sample.get(k) is not False for k in SAFE) or sample.get("net_profit_verified") is not False:
                raise ValueError("unsafe economic size sample")
            sample_policy=sample.get("campaign_native_pricing_policy")
            if sample_policy is not None and (sample_policy!=policy or
                    sample["status"]!="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"):
                raise ValueError("economic sample native policy differs")
            amount, output, gross, cost, net = (sample[k] for k in
                ("amount", "output", "gross", "estimated_message_fee", "estimated_net"))
            if sample["status"] == "PRIMARY_SOURCE_ECONOMICS_UNAVAILABLE":
                if any(v is not None for v in (output, gross, cost, net)):
                    raise ValueError("blocked sample contains economics")
                continue
            if (sample["status"] != "PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
                    or type(output) is not int or not 0 < output < 2**64
                    or type(gross) is not int or gross != output-amount
                    or (cost is None and net is not None)
                    or (cost is not None and (type(cost) is not int or cost < 0
                        or type(net) is not int or net != gross-cost))):
                raise ValueError("economic sample arithmetic mismatch")
            if type(net) is int and net > 0:
                positives.append(sample)
        best = max(positives, key=lambda s:(s["estimated_net"],s["amount"]==BASE,-s["amount"])) if positives else None
        if (plan.get("initial_signed_input") != (best["amount"] if best else BASE)
                or plan.get("positive_estimated_net_samples") != len(positives)):
            raise ValueError("economic plan selection mismatch")
        if best:
            if not isinstance(plan.get("pricing_clock"),dict):
                raise ValueError("positive economic plan lacks source clock")
            groups[r["start_mint"]].append({"id":r["id"], "start_mint":r["start_mint"],
                "amount":best["amount"], "modeled_net":best["estimated_net"],
                **({"campaign_native_pricing_policy":best["campaign_native_pricing_policy"]}
                   if best.get("campaign_native_pricing_policy") is not None else {}),**SAFE})
    for g in groups.values():
        g.sort(key=lambda x:(-x["modeled_net"],x["id"]))
    ordered = []
    for i in range(max((len(g) for g in groups.values()), default=0)):
        for mint in sorted(groups):
            if i < len(groups[mint]):
                ordered.append(groups[mint][i])
    return ordered


COVERAGE_CONTROL_POLICY="NONPOSITIVE_COSTED_4_TO_6_HOP_VENUE_COVERAGE_V1"


def select_nonpositive_coverage_controls(rows,*,six_hop_footprints=None):
    """Select one control per 4–6 hop count without comparing mint-valued net.

    All original pricing rows must first satisfy the ordinary independent
    grid arithmetic/ranking boundary. Positive routes are excluded entirely.
    Each eligible route contributes a single existing costed sample nearest
    its own historical BASE input (not a cross-token notion of capital).
    Try all six hop orders to diversify coverage greedily, with stable ties.
    """
    from itertools import permutations
    positives={r["id"] for r in rank_positive(rows)}
    by_hops={h:[] for h in (4,5,6)}
    for row in rows:
        hops=row.get("hops")
        if hops not in by_hops or row["id"] in positives or row.get("size_plan") is None:
            continue
        legs=row.get("legs")
        if (not isinstance(legs,list) or len(legs)!=hops
                or len({l["pool"] for l in legs})!=hops
                or legs[0]["input"]!=row["start_mint"]
                or legs[-1]["output"]!=row["start_mint"]
                or any(a["output"]!=b["input"] for a,b in zip(legs,legs[1:]))
                or any(l["venue"] not in ("orca","raydium_cpmm","raydium_clmm","raydium_amm_v4",
                       "meteora_dlmm","meteora_damm_v2","pumpswap") for l in legs)):
            raise ValueError("nonpositive coverage route topology differs")
        samples=[s for s in row["size_plan"]["samples"]
                 if s["status"]=="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
                 and type(s["estimated_net"]) is int and s["estimated_net"]<=0]
        if not samples:
            continue
        sample=min(samples,key=lambda s:(abs(s["amount"]-BASE),s["amount"]))
        by_hops[hops].append({"id":row["id"],"hops":hops,"source_slot":row["source_slot"],
            "fixture_sha256":row["fixture_sha256"],"manifest_sha256":row["manifest_sha256"],
            "start_mint":row["start_mint"],"amount":sample["amount"],
            "original_output":sample["output"],"original_modeled_net":sample["estimated_net"],
            **({"campaign_native_pricing_policy":sample["campaign_native_pricing_policy"]}
               if sample.get("campaign_native_pricing_policy") is not None else {}),
            "venues":sorted({l["venue"] for l in legs}),"pools":sorted(l["pool"] for l in legs),
            "positive_economic_candidate":False,"net_profit_verified":False,**SAFE})
    six_hop_preferred_ids={r["id"] for r in by_hops[6]}
    if six_hop_footprints is not None:
        from arb.blockzilla_source_footprint import PREFERRED_KEYS
        if set(six_hop_footprints)!=six_hop_preferred_ids:
            raise ValueError("six-hop footprint inventory differs from eligible controls")
        def footprint_class(item):
            evidence=six_hop_footprints[item["id"]]
            if (any(evidence.get(k) is not False for k in SAFE)
                    or evidence.get("source_slot")!=item["source_slot"]
                    or evidence.get("manifest_sha256")!=item["manifest_sha256"]
                    or evidence.get("preferred_key_budget")!=PREFERRED_KEYS):
                raise ValueError("six-hop footprint source binding differs")
            count=evidence.get("resolved_account_key_estimate")
            if count is not None and (type(count) is not int or count<=0
                    or evidence.get("status")!="SOURCE_UNSIGNED_INSTRUCTION_KEY_UNION"
                    or evidence.get("within_preferred_key_budget") is not (count<=PREFERRED_KEYS)):
                raise ValueError("invalid six-hop unsigned key estimate")
            return 1 if count is None else (0 if count<=PREFERRED_KEYS else 2)
        classes={r["id"]:footprint_class(r) for r in by_hops[6]}
        if classes:
            best=min(classes.values())
            six_hop_preferred_ids={rid for rid,category in classes.items() if category==best}
    orders=[]
    def coverage(items):
        return (set(v for item in items for v in item["venues"]),
                set(p for item in items for p in item["pools"]),
                {item["start_mint"] for item in items})
    present=tuple(h for h in (4,5,6) if by_hops[h])
    for order in permutations(present):
        chosen=[]
        for h in order:
            venues,pools,mints=coverage(chosen)
            def score(c):
                return (-len(set(c["venues"])-venues),-int(c["start_mint"] not in mints),
                        -len(set(c["pools"])-pools),-len(c["venues"]),c["id"])
            candidates=(r for r in by_hops[h] if h!=6 or r["id"] in six_hop_preferred_ids)
            chosen.append(min(candidates,key=score))
        selected=sorted(chosen,key=lambda c:c["hops"])
        venues,pools,mints=coverage(selected)
        orders.append(((-len(venues),-len(mints),-len(pools),
                        tuple(c["id"] for c in selected)),selected))
    selected=min(orders,key=lambda x:x[0])[1] if orders else []
    venues,pools,mints=coverage(selected)
    return {"status":"SEPARATE_NONPOSITIVE_SIGNED_COVERAGE_SELECTION",
        "policy":COVERAGE_CONTROL_POLICY,
        "eligible_counts_by_hops":{str(h):len(by_hops[h]) for h in by_hops},
        **({"six_hop_footprint_policy":"PREFER_KNOWN_FIT_THEN_UNKNOWN_THEN_OVERSIZED_V1",
            "six_hop_footprints":six_hop_footprints,
            "six_hop_preferred_ids":sorted(six_hop_preferred_ids)}
           if six_hop_footprints is not None else {}),
        "selected":selected,"covered_venues":sorted(venues),"distinct_pools":len(pools),
        "distinct_start_mints":len(mints),"missing_hop_counts":[h for h in by_hops if not by_hops[h]],
        "cross_mint_net_ranked":False,"excluded_from_positive_economic_inventory":True,
        "net_profit_verified":False,**SAFE}


def _write(path, value):
    import os,tempfile
    path=Path(path)
    # Publish complete bytes only; a failed write must not truncate a
    # previously retained checkpoint or signed receipt.
    fd,name=tempfile.mkstemp(prefix="."+path.name+".",dir=path.parent)
    try:
        with os.fdopen(fd,"w") as stream:
            json.dump(value,stream,indent=2,sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name,path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def ordered_capture_batches(count,*,workers,deadline,work,now=time.monotonic):
    """Maintain a bounded rolling window; drain only in original order.

    RPC pacing and retry policy remain in arb.rpc. Each worker has its own
    directional preflight cache. Contextual state and program reads still
    occur independently per fixture. No signing or hydration here.
    """
    from concurrent.futures import ThreadPoolExecutor
    from threading import local
    if (type(count) is not int or count<0 or type(workers) is not int
            or not 1<=workers<=4 or not callable(work)):
        raise ValueError("invalid bounded source capture schedule")
    worker=local()
    def run(i):
        if not hasattr(worker,"cache"):
            worker.cache={}
        return work(i,worker.cache)
    if workers==1:
        cache={}
        for i in range(count):
            if now()>=deadline:
                break
            yield [work(i,cache)]
        return
    # A fixed batch barrier stranded the fast worker while its peer performed
    # RPC retries. Keep at most workers calls active and at most two worker
    # widths of unconsumed indices. Publish only contiguous, canonical rows.
    from concurrent.futures import wait,FIRST_COMPLETED
    pending={};ready={};batch=[]
    submitted=emitted=0
    window=2*workers
    with ThreadPoolExecutor(max_workers=workers,thread_name_prefix="source-read") as executor:
        while True:
            while (submitted<count and len(pending)<workers
                    and submitted-emitted<window and now()<deadline):
                future=executor.submit(run,submitted)
                pending[future]=submitted
                submitted+=1
            if not pending:
                break
            done,_=wait(pending,return_when=FIRST_COMPLETED)
            for future in done:
                index=pending.pop(future)
                ready[index]=future.result()
            while emitted in ready:
                batch.append(ready.pop(emitted))
                emitted+=1
                if len(batch)==workers:
                    yield batch
                    batch=[]
        if emitted!=submitted or ready:
            raise RuntimeError("economic capture scheduler lost ordered results")
        if batch:
            yield batch


def capture_inventory_checkpoint(root,report,*,completed,elapsed):
    if type(completed) is not bool or elapsed<0:
        raise ValueError("invalid capture checkpoint state")
    attempted=len(report["routes"])
    captured=sum(r["status"]=="SOURCE_CAPTURED" for r in report["routes"])
    workload=report.get("capture_workload_limit")
    stop=("CANDIDATES_EXHAUSTED" if attempted==report["candidate_count"] else
          "ROUTE_WORKLOAD_REACHED" if workload is not None and attempted==workload else "TIME_BUDGET_REACHED")
    report.update(source_captured=captured,unattempted_candidates=report["candidate_count"]-attempted,
        stop_reason=stop if completed else "SOURCE_CAPTURE_IN_PROGRESS",
        capture_elapsed_seconds=round(elapsed,3))
    _write(root/"economic-source-inventory.json",report)


def candidate_manifest(rows):
    """Canonical hash of the full sampled candidate population, not a bank root."""
    from arb.m5_fee_conversion_paths import VENUES
    if not isinstance(rows,list):
        raise ValueError("invalid economic candidate manifest")
    result=[];seen=set()
    for i,row in enumerate(rows):
        if not isinstance(row,dict) or any(row.get(k) is not False for k in SAFE):
            raise ValueError("unsafe economic candidate manifest row")
        legs=row.get("legs");hops=row.get("hops");mint=row.get("start_mint")
        if (type(hops) is not int or not 2<=hops<=6 or not isinstance(legs,list)
                or len(legs)!=hops or not isinstance(mint,str) or not mint
                or any(not isinstance(l,dict) or l.get("venue") not in VENUES
                    or any(not isinstance(l.get(k),str) or not l[k]
                           for k in ("pool","input","output")) or l["input"]==l["output"]
                    for l in legs)
                or legs[0]["input"]!=mint or legs[-1]["output"]!=mint
                or len({l["pool"] for l in legs})!=hops
                or any(a["output"]!=b["input"] for a,b in zip(legs,legs[1:]))):
            raise ValueError("invalid economic candidate manifest topology")
        key=identity(legs)
        if key in seen:
            raise ValueError("duplicate economic candidate route")
        seen.add(key)
        result.append({"id":"EC-%05d"%i,"fixture":"economic-source-%05d.json"%i,
                       "hops":hops,"start_mint":mint,
                       "legs":[dict(zip(("venue","pool","input","output"),leg)) for leg in key],**SAFE})
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
    return result,hashlib.sha256(raw).hexdigest()


SHADOW_ROTATION_POLICY="CANONICAL_DIVERSE_CAPTURE_CIRCULAR_WINDOW_V1"
REFRESH_TARGET_POLICY="PINNED_REFRESH_ROUTE_SELECTION_V1"


def refresh_target_manifest(routes):
    """Retain caller-selected route identities for repeated fresh reauthentication."""
    canonical,checksum=candidate_manifest(routes)
    if not 1<=len(canonical)<=200:
        raise ValueError("refresh target workload must contain 1..200 routes")
    source_ids=[r.get("id") for r in routes]
    if (any(not isinstance(rid,str) or not rid.startswith("EC-")
            or not rid[3:].isdigit() for rid in source_ids)
            or len(set(source_ids))!=len(source_ids)):
        raise ValueError("unique original candidate IDs required for refresh targets")
    return {"policy":REFRESH_TARGET_POLICY,"source_candidate_ids":source_ids,
            "candidate_routes":canonical,"candidate_inventory_sha256":checksum,**SAFE}


def validate_refresh_targets(plan):
    if (not isinstance(plan,dict) or plan.get("policy")!=REFRESH_TARGET_POLICY
            or any(plan.get(k) is not False for k in SAFE)):
        raise ValueError("invalid refresh target manifest")
    rows,checksum=candidate_manifest(plan.get("candidate_routes"))
    original_ids=plan.get("source_candidate_ids")
    if (not 1<=len(rows)<=200 or rows!=plan["candidate_routes"]
            or checksum!=plan.get("candidate_inventory_sha256")
            or not isinstance(original_ids,list) or len(original_ids)!=len(rows)
            or any(not isinstance(rid,str) or not rid.startswith("EC-")
                or not rid[3:].isdigit() for rid in original_ids)
            or len(set(original_ids))!=len(original_ids)):
        raise ValueError("refresh target manifest identity differs")
    return rows


def rotate_shadow_candidates(routes,offset):
    """Rotate the full canonical route sequence, never truncate pool inventory."""
    if type(offset) is not int or offset<0 or not isinstance(routes,list):
        raise ValueError("invalid shadow capture rotation")
    canonical,digest=candidate_manifest(routes)
    index=offset%len(routes) if routes else 0
    return routes[index:]+routes[:index],{"policy":SHADOW_ROTATION_POLICY,
        "requested_offset":offset,"normalized_offset":index,
        "canonical_candidate_inventory_sha256":digest,"candidate_count":len(canonical),**SAFE}


def validate_candidate_manifest(source, primary_rows=None):
    rows=source.get("candidate_routes")
    canonical,checksum=candidate_manifest(rows)
    if (rows!=canonical or source.get("candidate_inventory_sha256")!=checksum
            or source.get("candidate_count")!=len(canonical)):
        raise ValueError("economic candidate inventory digest or identity mismatch")
    search=source.get("search",{})
    if "refresh_targets" in source or search.get("capture_order")==REFRESH_TARGET_POLICY:
        selected=validate_refresh_targets(source.get("refresh_targets"))
        rotation=search.get("shadow_capture_rotation",{})
        expected,proof=rotate_shadow_candidates(selected,rotation.get("requested_offset"))
        expected,_=candidate_manifest(expected)
        if (canonical!=expected or rotation!=proof
                or search.get("capture_order")!=REFRESH_TARGET_POLICY
                or "continuation_window" in source):
            raise ValueError("refresh target rotation differs from selected routes")
    if "continuation_window" in source:
        from arb.m5_economic_continuation import validate_window_manifest,CONTINUATION_ORDER
        validate_window_manifest(source["continuation_window"],canonical)
        if search.get("capture_order")!=CONTINUATION_ORDER:
            raise ValueError("economic continuation capture order differs")
    lengths=search.get("per_length",{})
    if set(lengths)!={str(h) for h in range(2,7)} or any(
            type(lengths[str(h)].get("routes")) is not int or
            lengths[str(h)]["routes"]!=sum(r["hops"]==h for r in canonical)
            for h in range(2,7)):
        raise ValueError("economic candidate length coverage mismatch")
    if primary_rows is not None:
        if not isinstance(primary_rows,list):
            raise ValueError("invalid original primary inventory")
        excluded={primary_identity(r) for r in primary_rows}
        if len(excluded)!=len(primary_rows) or search.get("primary_routes_excluded")!=len(excluded):
            raise ValueError("economic primary exclusion coverage mismatch")
        if any(identity(r["legs"]) in excluded for r in canonical):
            raise ValueError("economic candidate duplicates original primary control")
        if search.get("capture_order") in (DIVERSE_CAPTURE_ORDER,DIVERSE_CAPTURE_DIRECTION_ORDER,
                                            DIVERSE_CAPTURE_CAPACITY_ORDER):
            prefer_capacity_directions=search["capture_order"]==DIVERSE_CAPTURE_CAPACITY_ORDER
            prefer_source_directions=search["capture_order"]==DIVERSE_CAPTURE_DIRECTION_ORDER
            if prefer_capacity_directions and not primary_fragile_capacity_directions(primary_rows):
                raise ValueError("economic capacity preference has no source hints")
            if prefer_source_directions and not primary_zero_range_directions(primary_rows):
                raise ValueError("economic direction preference has no source hints")
            reordered=diverse_capture_order(canonical,primary_rows,
                prefer_source_directions=prefer_source_directions,
                prefer_capacity_directions=prefer_capacity_directions)
            rotation=search.get("shadow_capture_rotation")
            if rotation is not None:
                if primary_rows or source.get("capture_workload_limit") is None:
                    raise ValueError("shadow rotation is restricted to bounded independent research")
                reordered,expected_rotation=rotate_shadow_candidates(reordered,rotation["requested_offset"])
                if rotation!=expected_rotation:
                    raise ValueError("economic shadow capture rotation differs")
                reordered,_=candidate_manifest(reordered)
            if reordered!=canonical:
                raise ValueError("economic diverse capture order differs from source manifest")
    for actual,expected in zip(source["routes"],canonical):
        if any(actual.get(k)!=v for k,v in expected.items()):
            raise ValueError("economic attempted route differs from original candidate")
    return canonical


def pricing_coverage(captured,rows):
    """Count actual complete and costed models, not just attempted calls."""
    if len(rows)>len(captured) or [r["id"] for r in rows]!=[r["id"] for r in captured[:len(rows)]]:
        raise ValueError("economic pricing attempt coverage mismatch")
    counts={str(h):{"captured":0,"attempted":0,"complete":0,"costed":0,
                    "positive":0,"samples":0,"complete_samples":0,"costed_samples":0}
            for h in range(2,7)}
    for r in captured:
        counts[str(r["hops"])]["captured"]+=1
    for r in rows:
        count=counts[str(r["hops"])]
        count["attempted"]+=1
        plan=r.get("size_plan")
        if plan is None:
            continue
        samples=plan["samples"]
        full=[s for s in samples if s["status"]=="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"]
        costed=[s for s in full if type(s["estimated_net"]) is int]
        count["samples"]+=len(samples)
        count["complete_samples"]+=len(full)
        count["costed_samples"]+=len(costed)
        count["complete"]+=int(bool(full))
        count["costed"]+=int(bool(costed))
        count["positive"]+=int(any(s["estimated_net"]>0 for s in costed))
    total=lambda k:sum(c[k] for c in counts.values())
    return {"pricing_attempted_candidates":len(rows),"priced_candidates":total("complete"),
            "costed_candidates":total("costed"),"unpriced_candidates":len(captured)-total("complete"),
            "unattempted_pricing_candidates":len(captured)-len(rows),
            "attempted_without_complete_model":len(rows)-total("complete"),
            "pricing_grid_samples":total("samples"),"complete_model_samples":total("complete_samples"),
            "costed_model_samples":total("costed_samples"),"pricing_coverage_by_hops":counts}



def prepare(rpc, directory, readiness, primary_rows, *, seconds=720,workers=1,
            capture_limit=None,on_captured=None,shadow_rotation_offset=None,continuation_window=None,
            shared_direction_preflight=False,extended_dlmm_capture=False,fee_path_portfolio=False,
            fee_terminal_diversity=False,fee_portfolio_batch_offset=None,refresh_targets=None,
            fee_terminal_page=None,fee_entry_rotation=None):
    from arb.m5_connectivity_discovery import topology
    from arb.m5_fee_conversion_paths import FeeConversionIndex
    from arb.m5_four_to_six_source_capture import capture, capture_with_context_refresh
    from arb.m5_seven_venue_route_scan import ORDER
    from arb.opportunity_graph import cycles
    from arb.pumpswap_local_simulation import local_rpc_only
    local_rpc_only(rpc)
    if type(shared_direction_preflight) is not bool or (shared_direction_preflight and workers<2):
        raise ValueError("shared preflight requires explicit parallel capture")
    if type(extended_dlmm_capture) is not bool or (extended_dlmm_capture and
            (continuation_window is None or shared_direction_preflight)):
        raise ValueError("extended DLMM capture requires explicit retry window and worker-local cache")
    if type(fee_path_portfolio) is not bool:
        raise ValueError("fee portfolio requires an explicit boolean")
    if type(fee_terminal_diversity) is not bool or (fee_terminal_diversity and not fee_path_portfolio):
        raise ValueError("terminal fee diversity requires explicit contextual fee portfolio")
    if fee_portfolio_batch_offset is not None and (not fee_terminal_diversity
            or type(fee_portfolio_batch_offset) is not int or fee_portfolio_batch_offset < 0):
        raise ValueError("fee batch rotation requires terminal-diverse portfolio capture")
    if fee_terminal_page is not None and (not fee_terminal_diversity
            or type(fee_terminal_page) is not int or fee_terminal_page<0):
        raise ValueError("fee terminal paging requires explicit diversified portfolio capture")
    if fee_entry_rotation is not None and (fee_terminal_page is None
            or type(fee_entry_rotation) is not int or fee_entry_rotation<0):
        raise ValueError("fee entry rotation requires explicit terminal paging")
    maximum_seconds=7200 if continuation_window is not None else 1800
    if type(seconds) is not int or not 60 <= seconds <= maximum_seconds:
        raise ValueError("invalid economic capture runtime budget")
    if continuation_window is not None and (capture_limit is not None or on_captured is not None or shadow_rotation_offset is not None):
        raise ValueError("continuation window has its own explicit route partition")
    if type(workers) is not int or not 1<=workers<=4:
        raise ValueError("invalid economic source worker count")
    if capture_limit is not None and (type(capture_limit) is not int or capture_limit<1):
        raise ValueError("invalid economic route capture workload")
    if on_captured is not None and (not callable(on_captured) or workers!=1):
        raise ValueError("inline research pricing requires sequential source capture")
    if shadow_rotation_offset is not None and (type(shadow_rotation_offset) is not int
            or shadow_rotation_offset<0 or primary_rows or capture_limit is None or on_captured is None):
        raise ValueError("invalid independent shadow rotation request")
    if refresh_targets is not None and (continuation_window is not None
            or shadow_rotation_offset is None or workers!=1):
        raise ValueError("refresh targets require explicit sequential shadow capture")
    if workers>1:
        import os,math
        # Do not permit concurrent reads to bypass the shared RPC limiter.
        try:
            interval=float(os.environ.get("SOLANA_RPC_MIN_INTERVAL_SECONDS","0"))
        except ValueError as exc:
            raise ValueError("parallel source capture requires RPC pacing") from exc
        if not math.isfinite(interval) or not 0<interval<=10:
            raise ValueError("parallel source capture requires RPC pacing")
    if (readiness.get("source") != "READ_ONLY_MAINNET_BACKED_SURFPOOL"
            or readiness.get("source_pool_count_limit") is not None
            or any(readiness.get(k) is not False for k in SAFE)
            or set(readiness["authenticated_pools"]) != set(ORDER)):
        raise ValueError("unrestricted authenticated economic inventory required")
    pools = []
    for v, records in readiness["authenticated_pools"].items():
        for p in records:
            if (p.get("venue") != v or p.get("authenticated") is not True
                    or type(p.get("slot")) is not int or p["slot"] < 0
                    or any(p.get(k) is not False for k in SAFE)):
                raise ValueError("unverified economic source pool")
            pools.append(dict(venue=v,address=p["pool"],mints=p["mints"],verified=True))
    _,_,lengths = topology(pools)
    root = Path(directory); root.mkdir(parents=True,exist_ok=True)
    start = time.monotonic(); deadline = start+seconds
    if refresh_targets is not None:
        from arb.m5_economic_continuation import validate_route_pool_topology
        selected=validate_refresh_targets(refresh_targets)
        routes=validate_route_pool_topology(selected,pools,primary_rows)
        search_report={"capture_order":REFRESH_TARGET_POLICY,"candidate_pool_count_limit":None,
            "primary_routes_excluded":len(primary_rows),"search_time_exhausted":False,
            "per_length":{str(h):{"routes":sum(r["hops"]==h for r in routes)} for h in range(2,7)},**SAFE}
    elif continuation_window is None:
        routes, search_report = candidate_routes(pools,primary_rows,search=cycles,
            anchors=sorted(lengths),deadline=start+seconds/4,diversify_capture=True)
    else:
        from arb.m5_economic_continuation import validate_window_pool_topology,window_search_metadata
        routes=validate_window_pool_topology(continuation_window,pools,primary_rows)
        search_report=window_search_metadata(continuation_window,primary_rows)
    if shadow_rotation_offset is not None:
        routes,rotation=rotate_shadow_candidates(routes,shadow_rotation_offset)
        search_report["shadow_capture_rotation"]=rotation
    index = FeeConversionIndex(pools)
    graph = {"status":"SOURCE_AUTHENTICATED_ROUTE_DISCOVERY_ONLY", "routes":routes,
        "full_pool_discovery":{"pool_count_limit":None},
        "reuse_authenticated_preliminary_headers":True,
        "canonical_orca_tick_arrays":True, **SAFE}
    candidate_rows,candidate_checksum=candidate_manifest(routes)
    report = {"status":"ECONOMIC_SOURCE_RESEARCH_ONLY", "source_pool_count":len(pools),
        "source_runtime_budget_seconds":seconds,"search":search_report,"candidate_count":len(routes),
        "candidate_routes":candidate_rows,"candidate_inventory_sha256":candidate_checksum,
        "excluded_from_primary_inventory":True,"routes":[], **SAFE}
    report["capture_workers"]=workers
    if refresh_targets is not None:
        from copy import deepcopy
        report["refresh_targets"]=deepcopy(refresh_targets)
    if fee_path_portfolio:
        from arb.m5_fee_path_portfolio import POLICY
        graph["fee_path_portfolio"]=True
        report["fee_path_portfolio_policy"]=POLICY
    if fee_terminal_diversity:
        from arb.m5_fee_conversion_paths import TERMINAL_DIVERSITY_POLICY,TERMINAL_PAGE_POLICY,ENTRY_ROTATION_POLICY
        report["fee_topology_sample_policy"]=(ENTRY_ROTATION_POLICY if fee_entry_rotation is not None else
                                               TERMINAL_PAGE_POLICY if fee_terminal_page is not None
                                               else TERMINAL_DIVERSITY_POLICY)
    if fee_terminal_page is not None:
        report["fee_terminal_page"]=fee_terminal_page
    if fee_entry_rotation is not None:
        report["fee_entry_rotation"]=fee_entry_rotation
    if fee_portfolio_batch_offset is not None:
        graph["fee_portfolio_batch_offset"] = fee_portfolio_batch_offset
        report["fee_portfolio_batch_offset"] = fee_portfolio_batch_offset
    if extended_dlmm_capture:
        from arb.meteora_dlmm_bitmap_path import EXTENDED_BITMAP_POLICY
        report["dlmm_extended_capture_policy"]=EXTENDED_BITMAP_POLICY
    shared_cache=None
    if shared_direction_preflight:
        from arb.m5_shared_direction_preflight import SharedDirectionalPreflight,POLICY
        shared_cache=SharedDirectionalPreflight()
        report["shared_direction_preflight_policy"]=POLICY
    if continuation_window is not None:
        report["continuation_window"]=continuation_window
    if capture_limit is not None:
        report["capture_workload_limit"]=capture_limit
    report["capture_schedule"]="BOUNDED_ROLLING_WINDOW_WORKER_LOCAL_PREFLIGHT_V2"
    report["programdata_read_policy"]="FRESH_ELF_SIZE_HINT_BATCH_V1"
    report["source_capture_checkpoint_interval"]=16
    capture_inventory_checkpoint(root,report,completed=False,elapsed=time.monotonic()-start)
    def capture_one(i,cache,program_sizes):
        if shared_cache is not None:
            cache=shared_cache.session()
        route=routes[i]
        row={**candidate_rows[i],"status":"SOURCE_CAPTURE_BLOCKED"}
        name=row["fixture"]
        # Each thread owns its route entry and fixture file. Fee candidates
        # are computed by the coordinator before submission, not by shared
        # mutable graph indexes inside workers.
        row["fee_conversion_path_candidates"]=route["fee_conversion_path_candidates"]
        if fee_portfolio_batch_offset is not None:
            row["fee_portfolio_batch_offset"] = fee_portfolio_batch_offset
        partial=root/("."+name+".partial")
        try:
            refresh={}
            # Only one DLMM leg and at most four hops: the existing hard
            # 100-account contextual guard still decides actual admission.
            route_graph=graph
            if extended_dlmm_capture and len(route["legs"])<=4 and sum(l["venue"]=="meteora_dlmm" for l in route["legs"])==1:
                route_graph={**graph,"dlmm_bitmap_array_budget":12}
            captured=capture_with_context_refresh(capture,rpc,route_graph,i,partial,
                venue_cache=cache,refresh_evidence=refresh,capture_context_clock=True,allow_sparse_orca=True,
                program_size_hints=program_sizes)
            raw=partial.read_bytes()
            fixture=json.loads(raw)
            row.update(status="SOURCE_CAPTURED",source_slot=captured["source_slot"],
                fixture_sha256=hashlib.sha256(raw).hexdigest(),
                manifest_sha256=fixture["state_account_manifest_sha256"],source_context_refresh=refresh,
                programdata_fresh_read_evidence=fixture["programdata_fresh_read_evidence"])
            partial.replace(root/name)
        except (ValueError,RuntimeError,KeyError,TypeError,OSError) as exc:
            row.update(status="SOURCE_CAPTURE_BLOCKED",error_class=type(exc).__name__,diagnostic=str(exc)[:400])
            for k in ("source_slot","fixture_sha256","manifest_sha256","source_context_refresh","programdata_fresh_read_evidence"):
                row.pop(k,None)
        finally:
            partial.unlink(missing_ok=True)
            if shared_cache is not None:
                if row["status"]!="SOURCE_CAPTURED":cache.discard_used()
                row["shared_direction_preflight_evidence"]=cache.evidence()
        return row
    from threading import Lock,local
    index_lock=Lock()
    worker_program_sizes=local()
    def work(i,cache):
        if not hasattr(worker_program_sizes,"sizes"):
            worker_program_sizes.sizes={}
        route=routes[i]
        with index_lock:
            route["fee_conversion_path_candidates"]=index.candidates(route["start_mint"],route["legs"],diverse=True,
                **({"limit":16,"terminal_diverse":True} if fee_terminal_diversity else {}),
                **({"entry_rotation":fee_entry_rotation} if fee_entry_rotation is not None else {}),
                **({"terminal_page":fee_terminal_page} if fee_terminal_page is not None else {}))
        return capture_one(i,cache,worker_program_sizes.sizes)
    checkpoint=0
    journal=root/"economic-source-attempts.jsonl"
    with journal.open("w") as stream:
        count=len(routes) if capture_limit is None else min(len(routes),capture_limit)
        for batch in ordered_capture_batches(count,workers=workers,deadline=deadline,work=work):
            for row in batch:
                if row["id"]!=candidate_rows[len(report["routes"])]["id"]:
                    raise ValueError("economic capture completion order differs")
                report["routes"].append(row)
                stream.write(json.dumps(row,sort_keys=True,separators=(",",":"))+"\n")
            stream.flush()
            if on_captured is not None:
                for row in batch:
                    if row["status"]=="SOURCE_CAPTURED":
                        on_captured(row)
            if len(report["routes"])-checkpoint>=report["source_capture_checkpoint_interval"]:
                capture_inventory_checkpoint(root,report,completed=False,elapsed=time.monotonic()-start)
                checkpoint=len(report["routes"])
    report["capture_journal_sha256"]=hashlib.sha256(journal.read_bytes()).hexdigest()
    if shared_cache is not None:
        from arb.m5_shared_direction_preflight import audit_shared_preflight_rows
        report["shared_direction_preflight_summary"]=audit_shared_preflight_rows(report["routes"])
    validate_candidate_manifest(report,primary_rows)
    verify_capture_journal(root,report)
    capture_inventory_checkpoint(root,report,completed=True,elapsed=time.monotonic()-start)
    return report


def audit_economic_fee_topology(row,fixture):
    """Rebind a supplemental contextual read to its original candidate plan.

    Pricing may use the forward signed-route suffix instead, but an externally
    captured fee-only fixture must never be substituted for the selected
    path. Reopen its authenticated bytes and actually price the selected
    supplemental path at the retained pricing Clock. This is an independent
    research estimate, not a paid fee or permission to sign.
    """
    from arb.m5_fee_conversion_audit import audit_fee_source
    from arb.blockzilla_size_plan import MESSAGE_FEE_SCENARIO
    from arb.next_ten_fork_pool_probe import contextual_pricing_clock
    from arb.m5_signed_start_mint_economics import source_native_fee_conversion
    plan=row.get("fee_conversion_path_candidates")
    if not isinstance(plan,dict):
        raise ValueError("economic original fee topology missing")
    from arb.m5_fee_conversion_paths import (LEGACY_DIVERSITY_POLICY,TERMINAL_DIVERSITY_POLICY,
        TERMINAL_PAGE_POLICY,ENTRY_ROTATION_POLICY,terminal_page_size,validate_entry_rotation)
    if plan.get("sample_policy") not in (LEGACY_DIVERSITY_POLICY,TERMINAL_DIVERSITY_POLICY,
                                         TERMINAL_PAGE_POLICY,ENTRY_ROTATION_POLICY):
        raise ValueError("economic original fee topology policy differs")
    if plan["sample_policy"]==ENTRY_ROTATION_POLICY:
        validate_entry_rotation(plan)
    elif "entry_rotation_requested" in plan or "entry_rotation_hubs" in plan:
        raise ValueError("economic fee entry rotation policy is missing")
    if plan["sample_policy"] in (TERMINAL_PAGE_POLICY,ENTRY_ROTATION_POLICY):
        expected_size=terminal_page_size(plan)
    elif type(plan.get("candidate_sample_limit")) is int and type(plan.get("candidate_count")) is int:
        expected_size=min(plan["candidate_sample_limit"],plan["candidate_count"])
    else:
        expected_size=-1
    paths=plan.get("paths")
    if (not isinstance(paths,list) or any(not isinstance(p,dict) for p in paths)
            or type(plan.get("direct_candidate_count")) is not int
            or type(plan.get("two_leg_candidate_count")) is not int
            or min(plan["direct_candidate_count"],plan["two_leg_candidate_count"])<0
            or plan.get("candidate_count")!=plan["direct_candidate_count"]+plan["two_leg_candidate_count"]
            or type(plan.get("candidate_sample_limit")) is not int
            or not 1<=plan["candidate_sample_limit"]<=16
            or len(paths)!=expected_size
            or plan.get("candidate_sample_truncated") is not (plan["candidate_count"]>len(paths))):
        raise ValueError("economic original fee topology sample coverage differs")
    if plan["sample_policy"] in (TERMINAL_DIVERSITY_POLICY,TERMINAL_PAGE_POLICY,ENTRY_ROTATION_POLICY):
        keys=[identity(p["legs"]) for p in paths]
        if (len(keys)!=len(set(keys)) or any(not k for k in keys) or
                plan.get("sample_terminal_direction_count")!=len({k[-1] for k in keys}) or
                plan.get("sample_entry_direction_count")!=len({k[0] for k in keys}) or
                any(type(plan.get(k)) is not int for k in ("candidate_terminal_direction_count","candidate_entry_direction_count")) or
                not plan["sample_terminal_direction_count"]<=plan["candidate_terminal_direction_count"]<=plan["candidate_count"] or
                not plan["sample_entry_direction_count"]<=plan["candidate_entry_direction_count"]<=plan["candidate_count"]):
            raise ValueError("economic terminal-diverse fee topology metadata differs")
    # The old topology-only audit passed None unconditionally, incorrectly
    # labeling every captured path as Clock unavailable. Recompute from the
    # retained sysvar, including the existing explicit one-slot-ahead model.
    # A two-slot divergence still fails closed; no new Clock read is allowed.
    clock=contextual_pricing_clock(fixture)
    result=audit_fee_source(row,fixture,fixture_sha256=row["fixture_sha256"],
        fee_lamports=MESSAGE_FEE_SCENARIO,pricing_clock=clock,
        quote_conversion=source_native_fee_conversion)
    if result["start_mint"]!=row["start_mint"] or result["source_slot"]!=row["source_slot"]:
        raise ValueError("economic fee topology source identity differs")
    return result


def _fixture(root, row, *, historical=False):
    from arb.blockzilla_multihop import fixture_identity
    rid = row["id"]
    if not rid.startswith("EC-") or not rid[3:].isdigit() or rid != "EC-%05d" % int(rid[3:]):
        raise ValueError("invalid economic candidate ID")
    name = "economic-source-%05d.json" % int(rid[3:])
    if row["fixture"] != name:
        raise ValueError("invalid economic candidate fixture name")
    raw = (root/name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != row["fixture_sha256"]:
        raise ValueError("economic source fixture digest mismatch")
    f = json.loads(raw)
    fixture_identity(f,row)
    if f["state_accounts_observed_slot"] != row["source_slot"] or f["state_account_manifest_sha256"] != row["manifest_sha256"]:
        raise ValueError("economic source contextual identity mismatch")
    if row.get("programdata_fresh_read_evidence")!=f.get("programdata_fresh_read_evidence"):
        raise ValueError("economic source fixture ProgramData read plan differs")
    if f.get("programdata_fresh_read_evidence") is not None:
        from arb.next_ten_pair_fixture_export import audit_programdata_fresh_reads
        audit_programdata_fresh_reads(f)
    if row.get("shared_direction_preflight_evidence") is not None:
        from arb.m5_shared_direction_preflight import audit_fixture_preflight_binding
        audit_fixture_preflight_binding(row,f)
    if historical:
        audit_historical_fee_partition(f)
    else:
        audit_economic_fee_topology(row,f)
    if row.get("fee_portfolio_batch_offset") is not None:
        portfolio=f.get("fee_conversion_portfolio")
        if portfolio is not None and portfolio.get("batch_offset")!=row["fee_portfolio_batch_offset"]:
            raise ValueError("captured fee portfolio rotation differs from source row")
    return f


def verify_capture_journal(root,source):
    """Bind the new capture journal to the independently reopened inventory.

    Original historical artifacts predate journals; their legacy manifest
    and fixture digest checks remain mandatory. A new inventory declaring
    the bounded schedule must not omit, truncate, reorder or append rows.
    """
    root=Path(root)
    path=root/"economic-source-attempts.jsonl"
    policy=source.get("capture_schedule")
    claimed=source.get("capture_journal_sha256")
    if policy is None and claimed is None and not path.exists():
        return None
    if (policy not in ("BOUNDED_ORDERED_BATCHES_WORKER_LOCAL_PREFLIGHT",
                       "BOUNDED_ROLLING_WINDOW_WORKER_LOCAL_PREFLIGHT_V2")
            or type(source.get("capture_workers")) is not int
            or not 1<=source["capture_workers"]<=4
            or source.get("source_capture_checkpoint_interval")!=16
            or not isinstance(claimed,str) or len(claimed)!=64):
        raise ValueError("economic capture journal policy differs")
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=claimed:
        raise ValueError("economic capture journal digest mismatch")
    lines=raw.splitlines()
    if len(lines)!=len(source["routes"]) or (raw and not raw.endswith(b"\n")):
        raise ValueError("economic capture journal coverage differs")
    for line,row in zip(lines,source["routes"]):
        canonical=json.dumps(row,sort_keys=True,separators=(",",":")).encode()
        if line!=canonical:
            raise ValueError("economic capture journal row differs")
    expected={r["fixture"] for r in source["routes"] if r["status"]=="SOURCE_CAPTURED"}
    actual={p.name for p in root.glob("economic-source-*.json") if p.name!="economic-source-inventory.json"}
    if actual!=expected or any(root.glob(".economic-source-*.partial")):
        raise ValueError("economic capture fixture inventory differs")
    result={"status":"ECONOMIC_CAPTURE_JOURNAL_RECHECKED",
        "journal_sha256":claimed,"attempts":len(lines),"captured":len(expected),
        "workers":source["capture_workers"],"independent_svm_replay":False,**SAFE}
    if source.get("shared_direction_preflight_policy") is not None:
        from arb.m5_shared_direction_preflight import POLICY,audit_shared_preflight_rows
        if source["shared_direction_preflight_policy"]!=POLICY or source["capture_workers"]<2:
            raise ValueError("shared direction preflight policy differs")
        summary=audit_shared_preflight_rows(source["routes"])
        if summary!=source.get("shared_direction_preflight_summary"):
            raise ValueError("shared direction preflight summary differs")
        result["shared_direction_preflight_summary"]=summary
    elif ("shared_direction_preflight_summary" in source or any(
            "shared_direction_preflight_evidence" in r for r in source["routes"])):
        raise ValueError("shared direction evidence lacks campaign policy")
    return result


def validate_source_inventory(source):
    """Require completed capture coverage before supplemental pricing."""
    if (not isinstance(source,dict) or source.get("status") != "ECONOMIC_SOURCE_RESEARCH_ONLY"
            or source.get("excluded_from_primary_inventory") is not True
            or any(source.get(k) is not False for k in SAFE)
            or not isinstance(source.get("routes"),list)
            or type(source.get("candidate_count")) is not int
            or source["candidate_count"] < len(source["routes"])
            or source.get("unattempted_candidates") != source["candidate_count"]-len(source["routes"])
            ):
        raise ValueError("incomplete economic source inventory")
    workload=source.get("capture_workload_limit")
    attempted=len(source["routes"])
    if workload is not None and (type(workload) is not int or workload<1 or attempted>workload):
        raise ValueError("economic source capture workload differs")
    expected_stop=("CANDIDATES_EXHAUSTED" if not source["unattempted_candidates"] else
        "ROUTE_WORKLOAD_REACHED" if workload is not None and attempted==workload else "TIME_BUDGET_REACHED")
    if source.get("stop_reason")!=expected_stop:
        raise ValueError("incomplete economic source inventory")
    program_policy=source.get("programdata_read_policy")
    if program_policy not in (None,"FRESH_ELF_SIZE_HINT_BATCH_V1"):
        raise ValueError("unknown economic ProgramData source read policy")
    from arb.m5_fee_conversion_paths import TERMINAL_DIVERSITY_POLICY,TERMINAL_PAGE_POLICY,ENTRY_ROTATION_POLICY
    from arb.m5_fee_path_portfolio import POLICY as PORTFOLIO_POLICY
    offset=source.get("fee_portfolio_batch_offset")
    if offset is not None and (type(offset) is not int or offset < 0
            or source.get("fee_topology_sample_policy") not in (TERMINAL_DIVERSITY_POLICY,TERMINAL_PAGE_POLICY,ENTRY_ROTATION_POLICY)
            or source.get("fee_path_portfolio_policy")!=PORTFOLIO_POLICY):
        raise ValueError("economic fee batch rotation policy differs")
    captured = []
    page=source.get("fee_terminal_page")
    policy=source.get("fee_topology_sample_policy")
    if page is None and policy in (TERMINAL_PAGE_POLICY,ENTRY_ROTATION_POLICY):
        raise ValueError("economic fee terminal page is missing")
    if page is not None and (type(page) is not int or page<0
            or policy not in (TERMINAL_PAGE_POLICY,ENTRY_ROTATION_POLICY)):
        raise ValueError("economic fee terminal page policy differs")
    entry=source.get("fee_entry_rotation")
    if policy==ENTRY_ROTATION_POLICY and entry is None:
        raise ValueError("economic fee entry rotation is missing")
    if entry is not None and (type(entry) is not int or entry<0 or page is None or policy!=ENTRY_ROTATION_POLICY):
        raise ValueError("economic fee entry rotation policy differs")
    for i,r in enumerate(source["routes"]):
        if r.get("fee_conversion_path_candidates",{}).get("entry_rotation_requested")!=entry:
            raise ValueError("economic fee entry rotation row differs")
        if r.get("fee_conversion_path_candidates",{}).get("terminal_page_requested")!=page:
            raise ValueError("economic fee terminal page row differs")
        if r.get("fee_portfolio_batch_offset")!=offset:
            raise ValueError("economic fee batch rotation row differs")
        if (r.get("id") != "EC-%05d" % i or r.get("fixture") != "economic-source-%05d.json" % i
                or any(r.get(k) is not False for k in SAFE)
                or r.get("status") not in ("SOURCE_CAPTURED","SOURCE_CAPTURE_BLOCKED")):
            raise ValueError("invalid economic source candidate inventory")
        if r["status"] == "SOURCE_CAPTURED":
            if (type(r.get("source_slot")) is not int or r["source_slot"] < 0
                    or any(not isinstance(r.get(k),str) or len(r[k]) != 64
                           for k in ("fixture_sha256","manifest_sha256"))):
                raise ValueError("invalid captured economic source identity")
            proof=r.get("programdata_fresh_read_evidence")
            if program_policy is not None and (not isinstance(proof,dict) or proof.get("policy")!=program_policy):
                raise ValueError("missing fresh economic ProgramData read evidence")
            if program_policy is None and proof is not None:
                raise ValueError("fresh ProgramData read evidence lacks campaign policy")
            captured.append(r)
        elif "programdata_fresh_read_evidence" in r:
            raise ValueError("blocked economic route contains fresh ProgramData acceptance evidence")
    if source.get("source_captured") != len(captured):
        raise ValueError("economic source captured count mismatch")
    return captured


def audit_economic_rejected_packet(receipt,fixture,original,amount):
    """Reuse the existing native ABI/ALT/signature and failure-trace audit.

    Return no custom-failure evidence for ordinary preparation/rollback-only
    rejections. A retained custom failure is not independent SVM replay or
    proof of execution profitability.
    """
    from arb.m5_three_hop_atomic_inventory import recorded_positive_failure,failed_instruction_context
    if (not isinstance(receipt,dict) or any(receipt.get(k) is not False for k in SAFE)
            or type(amount) is not int or not 0<amount<2**64
            or receipt.get("state_accounts_observed_slot")!=original["source_slot"]
            or receipt.get("state_account_manifest_sha256")!=original["manifest_sha256"]):
        raise ValueError("economic rejected packet source identity differs")
    if receipt.get("signed_atomic_simulation_verified") is True and receipt.get("rollback_failure_case_verified") is True:
        raise ValueError("accepted packet cannot enter economic rejection audit")
    lock_rejected=(receipt.get("status")=="SIGNED_ACCOUNT_LOCK_LIMIT_REJECTED"
                   or receipt.get("runtime_account_lock_rejected") is True
                   or receipt.get("positive_error")=="TooManyAccountLocks"
                   or (receipt.get("recorded_rejected_positive_response") or {}).get("err")=="TooManyAccountLocks")
    error=None if lock_rejected else recorded_positive_failure(receipt,fixture,amount)
    if not lock_rejected and error is None:
        return None
    legs=original["legs"]
    if (fixture.get("route_venues")!=[l["venue"] for l in legs]
            or fixture.get("route_pool_addresses")!=[l["pool"] for l in legs]
            or fixture.get("route_mints")!=[original["start_mint"]]+[l["output"] for l in legs]):
        raise ValueError("economic rejected packet original route differs")
    if lock_rejected:
        from arb.blockzilla_multihop import audit_account_lock_rejection
        from arb.m5_independent_signed_wire_verifier import _packet
        if (receipt.get("execution_environment")!="ISOLATED_SURFPOOL_OFFLINE"
                or receipt.get("signed_packet_crypto_bound") is not True
                or receipt.get("initial_balances_base_units")!=[amount]+[0]*len(legs)
                or type(receipt.get("legs")) is not int or receipt["legs"]!=len(legs)
                or not isinstance(receipt.get("planned_inputs"),list)
                or len(receipt["planned_inputs"])!=len(legs)
                or any(type(a) is not int or not 0<a<2**64 for a in receipt["planned_inputs"])):
            raise ValueError("economic account lock rejection metadata differs")
        packet=_packet(receipt,"positive")
        audit=audit_account_lock_rejection(receipt,fixture,original,amount)
        return {**audit,"status":"ECONOMIC_ACCOUNT_LOCK_FAILURE_PACKET_RECHECKED",
            "signature":packet["signature"],"packet_sha256":packet["packet_sha256"],
            "packet_bytes":packet["packet_length"],"source_slot":original["source_slot"],
            "manifest_sha256":original["manifest_sha256"],"amount":amount,
            "independent_svm_replay":False,"net_profit_verified":False,**SAFE}
    context=failed_instruction_context({"venues":[l["venue"] for l in legs],
        "pools":[l["pool"] for l in legs]},str(error))
    if (type(context.get("failed_instruction_index")) is not int
            or not 0<=context["failed_instruction_index"]<len(legs)
            or type(context.get("program_error_code")) is not int):
        raise ValueError("economic rejected custom failure trace differs")
    signature=receipt.get("signed_transaction_signature")
    if not isinstance(signature,str) or not signature:
        raise ValueError("economic rejected packet signature missing")
    return {"status":"ECONOMIC_CUSTOM_FAILURE_PACKET_RECHECKED",
        "signature":signature,"source_slot":original["source_slot"],
        "manifest_sha256":original["manifest_sha256"],"amount":amount,
        "failure":context,"rpc_response_cryptographically_attested":False,
        "independent_svm_replay":False,"net_profit_verified":False,**SAFE}


def reserve_economic_rejected_signature(evidence,accepted,rejected):
    if evidence is None:
        return
    signature=evidence["signature"]
    if signature in accepted or signature in rejected:
        raise ValueError("economic rejected packet signature reused")
    rejected.add(signature)


def audit_economic_prefix(packet,fixture,original,amount):
    from arb.m5_signed_prefix_failure import audit_prefix_failure
    if (fixture.get("route_mints")!=[original["start_mint"]]+[l["output"] for l in original["legs"]]
            or fixture.get("route_venues")!=[l["venue"] for l in original["legs"]]
            or fixture.get("route_pool_addresses")!=[l["pool"] for l in original["legs"]]
            or fixture.get("state_accounts_observed_slot")!=original["source_slot"]
            or fixture.get("state_account_manifest_sha256")!=original["manifest_sha256"]):
        raise ValueError("economic rejected prefix original route differs")
    return audit_prefix_failure(packet,fixture,amount)


def reconcile_economic_signed_model(fixture,receipt,core,candidate,plan):
    """Recheck the exact pre-sign positive sample against signed amounts.

    Independently reprice the source model (not the ranked report alone).
    Report gross and estimated message-fee deltas in one start mint. A
    successful simulation can still lose money and is never proof of a
    paid network fee, live execution or a profitable strategy.
    """
    from arb.m5_source_indicative_route_chain import campaign_contextual_economic_model,compare_campaign_signed_time_models
    amount=candidate["amount"]
    samples=[s for s in plan["samples"] if s["amount"]==amount]
    if len(samples)!=1:
        raise ValueError("economic signed model selected sample missing or duplicated")
    sample=samples[0]
    if (candidate["start_mint"]!=plan["start_mint"]
            or candidate["modeled_net"]!=sample.get("estimated_net")
            or type(candidate["modeled_net"]) is not int or candidate["modeled_net"]<=0
            or sample["status"]!="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
            or plan["source_slot"]!=fixture["state_accounts_observed_slot"]
            or plan["manifest_sha256"]!=fixture["state_account_manifest_sha256"]
            or core["planned_inputs"][0]!=amount
            or any(any(r.get(k) is not False for k in SAFE) for r in (fixture,receipt,core,candidate,plan,sample))):
        raise ValueError("economic signed sample binding differs")
    model=campaign_contextual_economic_model(fixture,amount_in=amount,
        native_pricing_policy=plan.get("native_pricing_policy"))
    if (model.get("campaign_native_pricing_policy")!=sample.get("campaign_native_pricing_policy")
            or candidate.get("campaign_native_pricing_policy")!=sample.get("campaign_native_pricing_policy")):
        raise ValueError("economic selected native mode differs")
    for field,key in (("output_base_units","output"),("gross_delta","gross"),
                      ("estimated_message_fee_base_units","estimated_message_fee"),("estimated_net_delta","estimated_net")):
        if model.get(field)!=sample.get(key):
            raise ValueError("economic selected sample differs on fresh native repricing")
    if (model.get("status")!="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
            or model.get("pricing_clock")!=plan["pricing_clock"]
            or model.get("manifest_sha256")!=plan["manifest_sha256"]
            or model.get("source_slot")!=plan["source_slot"]
            or model.get("start_mint")!=plan["start_mint"]):
        raise ValueError("economic selected model source differs")
    observed=core["positive_post_balances"][-1]
    if type(observed) is not int or not 0<observed<2**64:
        raise ValueError("economic signed terminal amount invalid")
    comparison=compare_campaign_signed_time_models(fixture,receipt,core,model)
    return {"status":"SIGNED_ECONOMIC_MODEL_RECONCILED_RESEARCH_ONLY",
        **({"campaign_native_pricing_policy":model["campaign_native_pricing_policy"]}
           if model.get("campaign_native_pricing_policy") is not None else {}),
        "source_slot":plan["source_slot"],"manifest_sha256":plan["manifest_sha256"],
        "start_mint":plan["start_mint"],"input":amount,"modeled_terminal":sample["output"],
        "signed_terminal":observed,"signed_gross":observed-amount,
        "modeled_gross":sample["gross"],"terminal_delta":observed-sample["output"],
        "modeled_message_fee":sample["estimated_message_fee"],
        "signed_gross_less_original_fee_scenario":observed-amount-sample["estimated_message_fee"],
        "source_execution_time_comparison":comparison,
        "paid_fee_verified":False,"net_profit_verified":False,"independent_svm_replay":False,**SAFE}


ECONOMIC_CLOCK_POLICY="CONTEXTUAL_CLOCK_WHEN_FORWARD_REACHABLE_V1"


def economic_clock_selection(fixture,before):
    from arb.dlmm_offline_clock import contextual_replay_target
    target=contextual_replay_target(fixture)
    if (not isinstance(before,dict) or type(before.get("slot")) is not int
            or not 0<=before["slot"]<2**64 or type(before.get("unix_timestamp")) is not int
            or before["unix_timestamp"]<0):
        raise ValueError("economic offline Clock observation invalid")
    reachable=before["slot"]<=target["clock"]["slot"]
    return {"policy":ECONOMIC_CLOCK_POLICY,"source_pricing_clock":target,
        "offline_before_selection":before,"use_contextual_replay":reachable,
        "reason":"FORWARD_REACHABLE" if reachable else "OFFLINE_SLOT_ALREADY_AHEAD",
        "source_bank_reproduced":False,**SAFE}


def verify_economic_clock_selection(fixture,attempt,receipt):
    claim=attempt.get("clock_selection")
    if not isinstance(claim,dict) or claim!=economic_clock_selection(fixture,claim.get("offline_before_selection")):
        raise ValueError("economic signed clock selection differs")
    if claim["use_contextual_replay"]:
        from arb.dlmm_offline_clock import audit_contextual_replay_clock
        audit=audit_contextual_replay_clock(fixture,receipt)
        if audit["source_pricing_clock"]!=claim["source_pricing_clock"]:
            raise ValueError("economic signed clock replay target differs")
    elif "contextual_clock_replay" in receipt:
        raise ValueError("unexpected contextual replay evidence on nonaligned control")
    return claim


def signed_contextual_economic_replay(rpc,fixture,original,amount,*,model,
                                       retain_receipt,prior_signatures=(),
                                       nonpositive_coverage_control=False):
    """Replay one independently priced candidate at its retained Clock.

    The caller supplies a durable receipt writer. Preserve the raw signed
    receipt before verification, including rejected prefixes. No live RPC,
    fallback clock, interpolated output, or claim of profitable execution.
    """
    import os
    from arb.pumpswap_local_simulation import local_rpc_only
    from arb.source_snapshot_manifest import verify
    from arb.m5_source_indicative_route_chain import contextual_economic_model,compare_signed_time_models
    from arb.next_ten_signed_atomic_offline import run_four_to_six_venue
    from arb.atomic_graph_coordinator import SignedPrefixFailure
    from arb.blockzilla_multihop import audit_signed_core,reserve_receipt_signatures
    from arb.dlmm_offline_clock import audit_contextual_replay_clock,contextual_replay_target
    from arb.m5_signed_start_mint_economics import signed_net_economics,signed_priority_fee_sensitivity
    local_rpc_only(rpc)
    if os.environ.get("SURFPOOL_EXPLICITLY_OFFLINE")!="1" or os.environ.get("SURFPOOL_DATASOURCE_RPC_URL"):
        raise ValueError("economic contextual replay requires isolated offline fork")
    if (type(nonpositive_coverage_control) is not bool
            or not callable(retain_receipt) or type(amount) is not int or not 0<amount<2**64
            or not isinstance(prior_signatures,(list,tuple,set,frozenset))
            or any(not isinstance(x,str) or not x for x in prior_signatures)
            or len(set(prior_signatures))!=len(prior_signatures)):
        raise ValueError("invalid contextual economic replay parameters")
    verify(fixture)
    mints=fixture["route_mints"];pools=fixture["route_pool_addresses"];venues=fixture["route_venues"]
    slot=fixture["state_accounts_observed_slot"];manifest=fixture["state_account_manifest_sha256"]
    topology=[{"venue":v,"pool":p,"input":mints[i],"output":mints[i+1]}
              for i,(v,p) in enumerate(zip(venues,pools))]
    if (original["legs"]!=topology or original["source_slot"]!=slot
            or original["manifest_sha256"]!=manifest or original["start_mint"]!=mints[0]
            or original["hops"]!=len(pools) or any(original.get(k) is not False for k in SAFE)):
        raise ValueError("contextual economic replay original source identity differs")
    from arb.m5_source_indicative_route_chain import campaign_contextual_economic_model,compare_campaign_signed_time_models
    recomputed=campaign_contextual_economic_model(fixture,amount_in=amount,
        native_pricing_policy=model.get("campaign_native_pricing_policy"))
    if model!=recomputed:
        raise ValueError("contextual economic replay native model differs on recomputation")
    target=contextual_replay_target(fixture)
    if (model.get("pricing_clock")!=target or model.get("status")!="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
            or type(model.get("estimated_net_delta")) is not int
            or (model["estimated_net_delta"]>0 if nonpositive_coverage_control else model["estimated_net_delta"]<=0)
            or (nonpositive_coverage_control and len(pools) not in (4,5,6))
            or model.get("net_profit_verified") is not False
            or any(model.get(k) is not False for k in SAFE)):
        raise ValueError("contextual economic replay native model does not satisfy selected costed control policy")
    try:
        receipt=run_four_to_six_venue(rpc,fixture,amount_in=amount,
            ephemeral_source_registry=True,retain_audit_evidence=True,contextual_clock_replay=True)
    except SignedPrefixFailure as exc:
        retain_receipt(exc.packet)
        raise
    retain_receipt(receipt)
    core=audit_signed_core(receipt,fixture,original,amount)
    clock=audit_contextual_replay_clock(fixture,receipt)
    seen=set(prior_signatures)
    reserve_receipt_signatures(receipt,seen)
    if len(seen)!=len(prior_signatures)+2:
        raise ValueError("contextual economic replay signature coverage differs")
    comparison=compare_campaign_signed_time_models(fixture,receipt,core,model)
    policy_options=({"native_pricing_policy":model["campaign_native_pricing_policy"]}
                    if model.get("campaign_native_pricing_policy") is not None else {})
    economics=signed_net_economics(receipt,start_mint=mints[0],source_slot=slot,
        fixture=fixture,observed_unix=target["clock"]["unix_timestamp"],**policy_options)
    sensitivity=signed_priority_fee_sensitivity(fixture,receipt,core,**policy_options)
    matched=core["positive_post_balances"][-1]==model["output_base_units"]
    return {"status":"CONTEXTUAL_SIGNED_ECONOMIC_REPLAY_RECHECKED",
        "id":original["id"],"amount":amount,"source_slot":slot,"manifest_sha256":manifest,
        "start_mint":mints[0],"source_model":model,"signed_core":core,"clock_audit":clock,
        "source_execution_time_comparison":comparison,"signed_economics":economics,
        "priority_fee_sensitivity":sensitivity,"source_terminal_matches":matched,
        "distinct_prior_and_replay_packets":len(seen),"packet_signatures":sorted(seen),
        "excluded_from_primary_inventory":True,"fresh_source_capture":False,
        "nonpositive_coverage_control":nonpositive_coverage_control,
        "excluded_from_positive_economic_inventory":nonpositive_coverage_control,
        "independent_svm_replay":False,"net_profit_verified":False,**SAFE}


def audit_contextual_positive_replay(fixture,original,old_receipt,replay_receipt,recorded,*,amount):
    """Re-open two retained receipts in a source-disconnected audit job.

    Independent recorded-evidence audit only, not another SVM execution.
    Reconstruct the source model, both packet identities, native amounts,
    source/actual execution Clock comparison and message-fee scenarios.
    Never count an archived replay as a new economic candidate.
    """
    from arb.source_snapshot_manifest import verify
    from arb.blockzilla_multihop import audit_signed_core,reserve_receipt_signatures
    from arb.dlmm_offline_clock import audit_contextual_replay_clock,contextual_replay_target
    from arb.m5_source_indicative_route_chain import contextual_economic_model,compare_signed_time_models
    from arb.m5_signed_start_mint_economics import signed_net_economics,signed_priority_fee_sensitivity
    verify(fixture)
    if (type(amount) is not int or not 0<amount<2**64
            or not isinstance(recorded,dict) or recorded.get("amount")!=amount
            or recorded.get("status")!="CONTEXTUAL_SIGNED_ECONOMIC_REPLAY_RECHECKED"
            or recorded.get("id")!=original["id"]
            or recorded.get("source_fixture_sha256")!=original["fixture_sha256"]
            or any(recorded.get(k) is not False for k in (*SAFE,"net_profit_verified",
                "independent_svm_replay","fresh_source_capture","nonpositive_coverage_control"))
            or recorded.get("excluded_from_primary_inventory") is not True):
        raise ValueError("invalid positive replay recorded evidence identity")
    clock=contextual_replay_target(fixture)
    model=contextual_economic_model(fixture,amount_in=amount)
    if (model.get("status")!="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
            or model.get("pricing_clock")!=clock
            or type(model.get("estimated_net_delta")) is not int or model["estimated_net_delta"]<=0
            or model.get("source_slot")!=original["source_slot"]
            or model.get("manifest_sha256")!=original["manifest_sha256"]
            or model.get("start_mint")!=original["start_mint"]
            or model!=recorded.get("source_model")):
        raise ValueError("positive replay source model differs")
    cores=[];comparisons=[];economics=[];sensitivities=[]
    seen=set()
    for receipt in (old_receipt,replay_receipt):
        core=audit_signed_core(receipt,fixture,original,amount)
        reserve_receipt_signatures(receipt,seen)
        comparison=compare_signed_time_models(fixture,receipt,core,model)
        econ=signed_net_economics(receipt,start_mint=original["start_mint"],
            source_slot=original["source_slot"],fixture=fixture,
            observed_unix=clock["clock"]["unix_timestamp"])
        sensitivity=signed_priority_fee_sensitivity(fixture,receipt,core)
        if (core["positive_post_balances"][-1]!=model["output_base_units"]
                or comparison.get("all_execution_leg_outputs_match") is not True
                or econ.get("estimated_net_delta_start_mint_base_units")!=model["estimated_net_delta"]):
            raise ValueError("positive replay signed amount or cost differs")
        cores.append(core);comparisons.append(comparison);economics.append(econ);sensitivities.append(sensitivity)
    replay_clock=audit_contextual_replay_clock(fixture,replay_receipt)
    if (len(seen)!=4 or recorded.get("distinct_prior_and_replay_packets")!=4
            or recorded.get("packet_signatures")!=sorted(seen)
            or recorded.get("signed_core")!=cores[1]
            or recorded.get("clock_audit")!=replay_clock
            or recorded.get("source_execution_time_comparison")!=comparisons[1]
            or recorded.get("signed_economics")!=economics[1]
            or recorded.get("priority_fee_sensitivity")!=sensitivities[1]
            or recorded.get("original_priority_fee_sensitivity")!=sensitivities[0]
            or recorded.get("source_terminal_matches") is not True):
        raise ValueError("positive replay recorded independent reconciliation differs")
    return {"status":"ARCHIVED_POSITIVE_REPLAY_INDEPENDENTLY_RECHECKED",
        "id":original["id"],"source_slot":original["source_slot"],
        "manifest_sha256":original["manifest_sha256"],"amount":amount,
        "terminal":model["output_base_units"],"estimated_net":model["estimated_net_delta"],
        "distinct_audited_packets":len(seen),"packet_signatures":sorted(seen),
        "original_signed_core":cores[0],"replay_signed_core":cores[1],
        "original_comparison":comparisons[0],"replay_comparison":comparisons[1],
        "replay_clock":replay_clock,"fee_sensitivities":sensitivities,
        "excluded_from_primary_inventory":True,"new_economic_candidate":False,
        "fresh_source_capture":False,"independent_svm_replay":False,
        "net_profit_verified":False,**SAFE}


PRIMARY_327_COVERAGE_BASELINE=46428596952
PRIMARY_327_REPORT_SHA256="eef9f437b58ba58fc4c4e3613440e982712628819b95ceaf3c28bec12166821b"
PRIMARY_327_SOURCE_SHA256="2d9d1372b6697f575c6af6fcdbe6d73599cdab15454e9a3fd65870f52e4374b5"


FRESH_COVERAGE_POLICY="INDEPENDENTLY_PRICED_FRESH_NONPOSITIVE_LONG_HOPS_V1"


def verified_economic_packet_partition(report,audit):
    """Return all already audited accepted, rejected and prefix signatures."""
    if (audit.get("status")!="ECONOMIC_CAMPAIGN_ARTIFACTS_INDEPENDENTLY_RECHECKED"
            or any(audit.get(k) is not False for k in (*SAFE,"net_profit_verified","independent_svm_replay"))):
        raise ValueError("fresh long-hop selection requires independent economic audit")
    seen=set();groups={}
    for key in ("packet_signatures","rejected_packet_signatures","rejected_prefix_packet_signatures"):
        values=audit.get(key)
        if (not isinstance(values,list) or any(not isinstance(v,str) or not v for v in values)
                or values!=sorted(set(values)) or values!=report.get(key) or seen.intersection(values)):
            raise ValueError("fresh long-hop original signature partition differs")
        seen.update(values);groups[key]=values
    if (type(audit.get("independently_accepted")) is not int
            or audit["independently_accepted"]<0
            or 2*audit["independently_accepted"]!=len(groups["packet_signatures"])
            or audit["independently_accepted"]!=report.get("independently_accepted")):
        raise ValueError("fresh long-hop original acceptance count differs")
    return seen


PUMP_FLAT_329_PINNED_RUN=46501401372
PUMP_FLAT_329_DIGESTS={
    "economic-source-inventory.json":"3bd81d493365464f76c3d40d122147475fa40faacb3c1757b03d48cb8fbcf012",
    "economic-offline-report.json":"3a25cdc7e15e8eea478d6db6d9ad233faa630ff185c11ead65c613b99e277d67",
    "economic-independent-audit.json":"1133b81e124f823e8067ea365de25fc091d9eef41f116ef242911a1bd73a8933"}
PUMP_FLAT_CONTROL_POLICY="ARCHIVED_NON_WSOL_CREATOR_FREE_FLAT_FEE_CONTROL_V1"


def archived_pump_flat_inputs(source_directory,results_directory,audit_directory):
    """Pin the original independently audited #329 campaign, not new prices."""
    roots=(Path(source_directory),Path(results_directory),Path(audit_directory))
    payloads=[]
    for root,(name,digest) in zip(roots,PUMP_FLAT_329_DIGESTS.items()):
        raw=(root/name).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=digest:
            raise ValueError("archived PumpSwap campaign digest differs: "+name)
        payloads.append(json.loads(raw))
    inventory,report,audit=payloads
    captured=validate_source_inventory(inventory)
    validate_candidate_manifest(inventory)
    journal=verify_capture_journal(roots[0],inventory)
    if (journal!=report.get("capture_journal_audit") or len(captured)!=147
            or audit.get("captured_fixtures_rechecked")!=len(captured)
            or audit.get("size_plans_recomputed")!=147
            or report.get("source_inventory_sha256")!=PUMP_FLAT_329_DIGESTS["economic-source-inventory.json"]
            or audit.get("offline_report_sha256")!=PUMP_FLAT_329_DIGESTS["economic-offline-report.json"]
            or audit.get("source_inventory_sha256")!=report["source_inventory_sha256"]
            or any(a.get("candidate_inventory_sha256")!=inventory["candidate_inventory_sha256"]
                   for a in (report,audit))
            or report.get("primary_exclusion_rechecked") is not True
            or report.get("ranked_positive")!=rank_positive(report["pricing_rows"])):
        raise ValueError("archived PumpSwap campaign independent binding differs")
    counts=pricing_coverage(captured,report["pricing_rows"])
    if any(report.get(k)!=v for k,v in counts.items()):
        raise ValueError("archived PumpSwap campaign pricing partition differs")
    originals={r["id"]:r for r in captured}
    for row in report["pricing_rows"]:
        original=originals[row["id"]]
        if any(row.get(k)!=v for k,v in original.items()):
            raise ValueError("archived PumpSwap priced route differs from captured source")
    seen=verified_economic_packet_partition(report,audit)
    return originals,report,seen


def experimental_pump_flat_sample(fixture,original,sample):
    """Reprice a formerly blocked sample only under explicit alternate mode.

    Never copy an inferred output from the archived report. A full model
    may exist but is excluded from the ordinary economic ranking until
    independently measured signed parity supports the new fee-mode scope.
    """
    from arb.m5_source_indicative_route_chain import contextual_economic_model
    prefix=sample.get("blocked_native_prefix")
    if (sample.get("status")!="PRIMARY_SOURCE_ECONOMICS_UNAVAILABLE"
            or not isinstance(prefix,dict) or prefix.get("blocked_venue")!="pumpswap"):
        return None
    i=prefix.get("completed_legs");amount=sample.get("amount")
    if (type(i) is not int or not 0<=i<original["hops"]
            or original["legs"][i]["venue"]!="pumpswap"
            or prefix.get("blocked_pool")!=original["legs"][i]["pool"]
            or prefix.get("blocked_leg_input_mint")!=original["legs"][i]["input"]
            or type(amount) is not int or not 0<amount<2**64):
        raise ValueError("archived blocked PumpSwap sample identity differs")
    model=contextual_economic_model(fixture,amount_in=amount,allow_non_wsol_flat_pumpswap=True)
    chain=model.get("native_chain") or {}
    trace=chain.get("quoted_legs") or []
    if len(trace)<=i or not isinstance(trace[i].get("experimental_non_wsol_flat_model"),dict):
        return None
    if (model.get("source_slot")!=original["source_slot"]
            or model.get("manifest_sha256")!=original["manifest_sha256"]
            or model.get("start_mint")!=original["start_mint"]
            or model.get("ordinary_economic_ranking_allowed") is not False
            or model.get("experimental_non_wsol_flat_pumpswap") is not True
            or any(model.get(k) is not False for k in (*SAFE,"net_profit_verified"))):
        raise ValueError("experimental PumpSwap model source or policy differs")
    current=amount;modeled=[]
    for j,leg in enumerate(trace):
        expected=original["legs"][j];out=leg.get("output_base_units")
        if (leg.get("index")!=j or leg.get("pool")!=expected["pool"]
                or leg.get("venue")!=expected["venue"] or leg.get("input_base_units")!=current
                or leg.get("source_slot")!=original["source_slot"]
                or type(out) is not int or not 0<out<2**64):
            raise ValueError("experimental PumpSwap native route amount continuity differs")
        chosen=leg.get("experimental_non_wsol_flat_model")
        if chosen is not None:
            if (chosen.get("pool")!=expected["pool"] or chosen.get("input_mint")!=expected["input"]
                    or chosen.get("output_mint")!=expected["output"] or chosen.get("amount_in")!=current
                    or chosen.get("amount_out")!=out or chosen.get("source_slot")!=original["source_slot"]
                    or chosen.get("ordinary_economic_ranking_allowed") is not False
                    or chosen.get("experimental_non_wsol_flat_model") is not True
                    or any(chosen.get(k) is not False for k in (*SAFE,"protocol_exact_verified","effective_fee_verified"))):
                raise ValueError("experimental selected PumpSwap leg differs")
            modeled.append({"index":j,"pool":expected["pool"],"scenario":chosen["scenario"],
                "input":current,"output":out,"input_mint":expected["input"],"output_mint":expected["output"]})
        current=out
    complete=model.get("status")=="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
    if complete:
        if len(trace)!=original["hops"] or current!=model["output_base_units"] or model["gross_delta"]!=current-amount:
            raise ValueError("experimental full native model terminal differs")
    elif model.get("output_base_units") is not None:
        raise ValueError("incomplete experimental model contains terminal")
    return {"id":original["id"],"hops":original["hops"],"start_mint":original["start_mint"],
        "source_slot":original["source_slot"],"manifest_sha256":original["manifest_sha256"],
        "fixture_sha256":original["fixture_sha256"],"amount":amount,"complete":complete,
        "experimental_legs":modeled,"completed_legs":len(trace),
        "output":model["output_base_units"],"gross":model["gross_delta"],
        "estimated_message_fee":model["estimated_message_fee_base_units"],
        "estimated_net":model["estimated_net_delta"],"ordinary_economic_ranking_allowed":False,
        "net_profit_verified":False,**SAFE}


def select_experimental_pump_flat_controls(samples):
    """Cover direction and short/long route classes without net rankings.

    Prefer distinct route/pool identities and complete source models.
    Deterministic selection is reproducible independently; no price
    interpolation or comparing raw net across starting denominations.
    """
    if not isinstance(samples,list):
        raise ValueError("invalid experimental PumpSwap sample inventory")
    seen=set();choices=[];used_routes=set();used_pools=set()
    for sample in samples:
        key=(sample["id"],sample["amount"])
        if (key in seen or type(sample["hops"]) is not int or not 2<=sample["hops"]<=6
                or type(sample["complete"]) is not bool
                or not sample["experimental_legs"]
                or sample.get("ordinary_economic_ranking_allowed") is not False
                or any(sample.get(k) is not False for k in (*SAFE,"net_profit_verified"))):
            raise ValueError("invalid experimental PumpSwap control sample")
        seen.add(key)
    for group in ("long","short"):
        for direction in ("SELL_QUOTE_OUTPUT_COMPONENT_CEIL","BUY_NET_QUOTE_PLUS_COMPONENT_CEIL_MINUS_ONE"):
            candidates=[s for s in samples if s["complete"] and s["id"] not in used_routes
                and (s["hops"]>=4)==(group=="long")
                and any(l["scenario"]==direction for l in s["experimental_legs"])]
            if not candidates:
                continue
            best=min(candidates,key=lambda s:(sum(l["pool"] in used_pools for l in s["experimental_legs"]),
                -s["hops"] if group=="long" else s["hops"],
                s["estimated_net"] is None,s["id"],s["amount"]))
            choices.append({"control":"%s-%s"%(group,"sell" if direction.startswith("SELL") else "buy"),
                **best})
            used_routes.add(best["id"])
            used_pools.update(l["pool"] for l in best["experimental_legs"])
    return choices


def archived_pump_flat_plan(source_directory,results_directory,audit_directory):
    originals,report,seen=archived_pump_flat_inputs(source_directory,results_directory,audit_directory)
    from arb.fixture_quote_execution_pipeline import fixture_decode_scope
    samples=[];attempted=0;attempted_routes=set()
    for row in report["pricing_rows"]:
        blocked=[s for s in (row.get("size_plan") or {}).get("samples",[])
                 if (s.get("blocked_native_prefix") or {}).get("blocked_venue")=="pumpswap"]
        if not blocked:
            continue
        original=originals[row["id"]]
        f=_fixture(Path(source_directory),original)
        with fixture_decode_scope(f):
            for sample in blocked:
                attempted+=1;attempted_routes.add(row["id"])
                result=experimental_pump_flat_sample(f,original,sample)
                if result is not None:
                    samples.append(result)
    controls=select_experimental_pump_flat_controls(samples)
    return {"status":"ARCHIVED_EXPERIMENTAL_PUMPSWAP_FLAT_PLAN","policy":PUMP_FLAT_CONTROL_POLICY,
        "baseline_run":PUMP_FLAT_329_PINNED_RUN,"baseline_artifact_digests":PUMP_FLAT_329_DIGESTS,
        "original_packets":sorted(seen),"blocked_samples_repriced":attempted,
        "blocked_routes_repriced":len(attempted_routes),"experimental_samples":samples,
        "experimental_complete_samples":sum(s["complete"] for s in samples),
        "experimental_complete_routes":len({s["id"] for s in samples if s["complete"]}),
        "selected":controls,"excluded_from_primary_inventory":True,
        "excluded_from_positive_economic_inventory":True,"fresh_source_capture":False,
        "ordinary_economic_ranking_allowed":False,"net_profit_verified":False,**SAFE}


def experimental_pump_flat_control_binding(source_directory,results_directory,audit_directory,plan,control):
    originals,report,seen=archived_pump_flat_inputs(source_directory,results_directory,audit_directory)
    if (not isinstance(plan,dict) or plan.get("policy")!=PUMP_FLAT_CONTROL_POLICY
            or plan.get("baseline_artifact_digests")!=PUMP_FLAT_329_DIGESTS
            or plan.get("original_packets")!=sorted(seen)
            or plan.get("selected")!=select_experimental_pump_flat_controls(plan["experimental_samples"])
            or any(plan.get(k) is not False for k in (*SAFE,"ordinary_economic_ranking_allowed",
                "net_profit_verified","fresh_source_capture"))):
        raise ValueError("experimental PumpSwap control plan differs")
    selected=[s for s in plan["selected"] if s["control"]==control]
    if len(selected)!=1:
        raise ValueError("experimental PumpSwap control selection absent or duplicated")
    selected=selected[0];original=originals[selected["id"]]
    row=next(r for r in report["pricing_rows"] if r["id"]==selected["id"])
    matches=[s for s in row["size_plan"]["samples"] if s["amount"]==selected["amount"]]
    if len(matches)!=1:
        raise ValueError("experimental PumpSwap selected source sample differs")
    f=_fixture(Path(source_directory),original)
    rebuilt=experimental_pump_flat_sample(f,original,matches[0])
    if rebuilt is None or not rebuilt["complete"] or selected!={"control":control,**rebuilt}:
        raise ValueError("experimental PumpSwap selected model failed native recomputation")
    from arb.m5_source_indicative_route_chain import contextual_economic_model
    model=contextual_economic_model(f,amount_in=selected["amount"],allow_non_wsol_flat_pumpswap=True)
    if (model["output_base_units"]!=selected["output"]
            or model["estimated_net_delta"]!=selected["estimated_net"]
            or model["gross_delta"]!=selected["gross"]):
        raise ValueError("experimental PumpSwap model changed during independent repricing")
    return f,original,selected,model,seen


def reconcile_experimental_pump_flat_receipt(fixture,original,selected,model,receipt,*,prior_signatures):
    """Re-open an actual packet; treat parity and signed rollback separately."""
    from arb.blockzilla_multihop import audit_signed_core,reserve_receipt_signatures
    from arb.dlmm_offline_clock import audit_contextual_replay_clock
    from arb.m5_source_indicative_route_chain import compare_signed_time_models
    from arb.m5_signed_start_mint_economics import signed_net_economics
    amount=selected["amount"];seen=set(prior_signatures)
    if receipt.get("status")=="SIGNED_PREFIX_REJECTED_NOT_ATOMIC_ACCEPTANCE":
        failure=audit_economic_prefix(receipt,fixture,original,amount)
        reserve_economic_rejected_signature(failure,seen,set())
        return {"status":"SIGNED_PREFIX_REJECTED","rejection":failure,
            "new_packet_signatures":[failure["signature"]],"signed_terminal":None,
            "experimental_leg_parity":None,"all_leg_parity":None,**SAFE}
    if not (receipt.get("signed_atomic_simulation_verified") is True
            and receipt.get("rollback_failure_case_verified") is True):
        failure=audit_economic_rejected_packet(receipt,fixture,original,amount)
        reserve_economic_rejected_signature(failure,seen,set())
        return {"status":"SIGNED_RECEIPT_NOT_ACCEPTED","rejection":failure,
            "new_packet_signatures":[failure["signature"]] if failure is not None else [],
            "signed_terminal":None,"experimental_leg_parity":None,"all_leg_parity":None,**SAFE}
    core=audit_signed_core(receipt,fixture,original,amount)
    reserve_receipt_signatures(receipt,seen)
    if len(seen)!=len(prior_signatures)+2:
        raise ValueError("experimental PumpSwap accepted packet partition differs")
    clock=audit_contextual_replay_clock(fixture,receipt)
    comparison=compare_signed_time_models(fixture,receipt,core,model,allow_non_wsol_flat_pumpswap=True)
    if (comparison.get("status")!="SIGNED_TIME_ONLY_NATIVE_LEG_COMPARISON"
            or len(comparison.get("legs",[]))!=original["hops"]):
        raise ValueError("experimental PumpSwap accepted clock/model comparison missing")
    experimental=[]
    for leg in selected["experimental_legs"]:
        index=leg["index"];actual=comparison["legs"][index]
        if actual.get("pool")!=leg["pool"] or actual.get("index")!=index:
            raise ValueError("experimental signed leg identity differs")
        experimental.append({"index":index,"pool":leg["pool"],"scenario":leg["scenario"],
            "pre_sign_input":leg["input"],"pre_sign_output":leg["output"],
            "actual_input":actual["input"],"actual_output":actual["signed_output"],
            "native_output_at_execution_input":actual["execution"].get("output"),
            "native_delta":actual["execution"].get("delta"),
            "actual_matches_pre_sign":actual["input"]==leg["input"] and actual["signed_output"]==leg["output"]})
    econ=signed_net_economics(receipt,start_mint=original["start_mint"],
        source_slot=original["source_slot"],fixture=fixture,
        observed_unix=model["pricing_clock"]["clock"]["unix_timestamp"])
    return {"status":"INDEPENDENT_SIGNED_ROLLBACK_ACCEPTED",
        "new_packet_signatures":sorted(seen-set(prior_signatures)),
        "signed_terminal":core["positive_post_balances"][-1],
        "source_terminal_matches":core["positive_post_balances"][-1]==model["output_base_units"],
        "experimental_leg_parity":all(l["native_delta"]==0 and l["actual_matches_pre_sign"]
                                      for l in experimental),
        "all_leg_parity":comparison["all_execution_leg_outputs_match"],
        "experimental_legs":experimental,"core":core,"clock":clock,"comparison":comparison,
        "signed_economics":econ,"net_profit_verified":False,**SAFE}


def run_experimental_pump_flat_control(rpc,source_directory,results_directory,audit_directory,plan,output,*,control):
    import os
    from arb.pumpswap_local_simulation import local_rpc_only
    from arb.next_ten_signed_atomic_offline import run_four_to_six_venue
    from arb.atomic_graph_coordinator import SignedPrefixFailure
    local_rpc_only(rpc)
    if os.environ.get("SURFPOOL_EXPLICITLY_OFFLINE")!="1" or os.environ.get("SURFPOOL_DATASOURCE_RPC_URL"):
        raise ValueError("experimental PumpSwap controls require disconnected offline simulator")
    f,original,selected,model,seen=experimental_pump_flat_control_binding(
        source_directory,results_directory,audit_directory,plan,control)
    root=Path(output);root.mkdir(parents=True,exist_ok=False)
    _write(root/"source-model.json",model)
    result={"control":control,"selected":selected,"policy":PUMP_FLAT_CONTROL_POLICY,
        "status":"SIGNED_PREPARATION_BLOCKED","receipt_sha256":None,
        "new_packet_signatures":[],"excluded_from_primary_inventory":True,
        "excluded_from_positive_economic_inventory":True,"ordinary_economic_ranking_allowed":False,
        "fresh_source_capture":False,"independent_svm_replay":False,"net_profit_verified":False,**SAFE}
    packet=None
    try:
        packet=run_four_to_six_venue(rpc,f,amount_in=selected["amount"],ephemeral_source_registry=True,
            retain_audit_evidence=True,contextual_clock_replay=True)
    except SignedPrefixFailure as exc:
        packet=exc.packet
    except (ValueError,RuntimeError,KeyError,TypeError,OSError) as exc:
        result.update(error_class=type(exc).__name__,diagnostic=str(exc)[:450])
    if packet is not None:
        path=root/"signed-receipt.json"
        _write(path,packet)
        result["receipt_sha256"]=hashlib.sha256(path.read_bytes()).hexdigest()
        result.update(reconcile_experimental_pump_flat_receipt(f,original,selected,model,packet,
            prior_signatures=seen))
    _write(root/"control-result.json",result)
    return result


def audit_experimental_pump_flat_controls(source_directory,results_directory,audit_directory,plan,controls_directory):
    """Recompute selection and replay evidence in a separate no-simulator job."""
    fresh=archived_pump_flat_plan(source_directory,results_directory,audit_directory)
    if plan!=fresh:
        raise ValueError("experimental PumpSwap plan differs on independent native recomputation")
    expected={s["control"] for s in fresh["selected"]};root=Path(controls_directory)
    actual={p.name for p in root.iterdir() if p.is_dir()}
    if actual!=expected:
        raise ValueError("experimental PumpSwap signed control coverage differs")
    seen=set(plan["original_packets"]);rows=[]
    for selected in fresh["selected"]:
        control=selected["control"];folder=root/control
        f,original,chosen,model,prior=experimental_pump_flat_control_binding(
            source_directory,results_directory,audit_directory,plan,control)
        result=json.loads((folder/"control-result.json").read_bytes())
        if (result.get("control")!=control or result.get("selected")!=chosen
                or result.get("policy")!=PUMP_FLAT_CONTROL_POLICY
                or json.loads((folder/"source-model.json").read_bytes())!=model
                or any(result.get(k) is not False for k in (*SAFE,"ordinary_economic_ranking_allowed",
                    "fresh_source_capture","independent_svm_replay","net_profit_verified"))
                or result.get("excluded_from_primary_inventory") is not True
                or result.get("excluded_from_positive_economic_inventory") is not True):
            raise ValueError("experimental PumpSwap control result source binding differs")
        path=folder/"signed-receipt.json"
        if result.get("receipt_sha256") is None:
            if (path.exists() or result.get("status")!="SIGNED_PREPARATION_BLOCKED"
                    or not isinstance(result.get("error_class"),str) or result.get("new_packet_signatures")!=[]):
                raise ValueError("experimental PumpSwap preparation rejection differs")
        else:
            raw=path.read_bytes()
            if hashlib.sha256(raw).hexdigest()!=result["receipt_sha256"]:
                raise ValueError("experimental PumpSwap packet digest differs")
            recomputed=reconcile_experimental_pump_flat_receipt(f,original,chosen,model,json.loads(raw),
                prior_signatures=prior)
            if any(result.get(k)!=v for k,v in recomputed.items()):
                raise ValueError("experimental PumpSwap independent packet reconciliation differs")
            signatures=result["new_packet_signatures"]
            if len(signatures)!=len(set(signatures)) or seen.intersection(signatures):
                raise ValueError("experimental PumpSwap packet reused across controls")
            seen.update(signatures)
        rows.append(result)
    accepted=[r for r in rows if r["status"]=="INDEPENDENT_SIGNED_ROLLBACK_ACCEPTED"]
    return {"status":"EXPERIMENTAL_NON_WSOL_PUMPSWAP_RECORDED_EVIDENCE_RECHECKED",
        "policy":PUMP_FLAT_CONTROL_POLICY,"selected_controls":len(expected),
        "independently_accepted":len(accepted),"experimental_leg_parity":sum(
            r.get("experimental_leg_parity") is True for r in accepted),
        "complete_route_parity":sum(r.get("all_leg_parity") is True and r.get("source_terminal_matches") is True
                                   for r in accepted),
        "distinct_new_packets":len(seen)-len(plan["original_packets"]),
        "new_packet_signatures":sorted(seen-set(plan["original_packets"])),
        "rows":rows,"ordinary_economic_ranking_allowed":False,"excluded_from_primary_inventory":True,
        "excluded_from_positive_economic_inventory":True,"fresh_source_capture":False,
        "independent_svm_replay":False,"net_profit_verified":False,**SAFE}


PRIMARY_332_RUN=46761767448
PRIMARY_332_DIGESTS={
    "economic-source-inventory.json":"2c76e083fb78aa09bbff8c12b434584762f9912e51cc0fdd20104c3915470e9d",
    "economic-offline-report.json":"962ecde9ac9939f068290d02031ac9f3facaee5048a57ccc0d7a3580e31cd495",
    "economic-independent-audit.json":"68f0d58d38cbb327ef1177c4b41388bc13e257136e6e784bc0dc894d60db1887",
}
PRIMARY_332_TIMESTAMP_POSITIVE_POLICY="ARCHIVED_332_TIMESTAMP_POSITIVE_PREPARATION_REPLAY_V1"


def archived_capacity_inputs(source_directory,results_directory,audit_directory,*,baseline_run):
    """Resolve only digest-pinned historical inputs, never a fresh source."""
    if baseline_run==PUMP_FLAT_329_PINNED_RUN:
        originals,report,prior=archived_pump_flat_inputs(source_directory,results_directory,audit_directory)
        return originals,report,prior,PUMP_FLAT_329_DIGESTS
    if baseline_run==PRIMARY_332_RUN:
        for root,name in zip((source_directory,results_directory,audit_directory),PRIMARY_332_DIGESTS):
            if hashlib.sha256((Path(root)/name).read_bytes()).hexdigest()!=PRIMARY_332_DIGESTS[name]:
                raise ValueError("archived #332 original artifact digest differs: "+name)
        originals,binding,report,prior=fresh_coverage_inputs(source_directory,results_directory,audit_directory)
        if (len(originals)!=221 or prior or binding["original_distinct_packets"]!=0
                or len(report["ranked_positive"])!=1 or len(report["attempts"])!=1
                or report["attempts"][0].get("status")!="SIGNED_PREPARATION_BLOCKED"):
            raise ValueError("archived #332 positive preparation failure identity differs")
        return originals,report,prior,PRIMARY_332_DIGESTS
    from arb.m5_retained_positive_replay import DEC15_RUN,DEC15_DIGESTS
    if baseline_run==DEC15_RUN:
        names=("economic-source-inventory.json","economic-offline-report.json","economic-independent-audit.json")
        digests={name:DEC15_DIGESTS[name] for name in names}
        for root,name in zip((source_directory,results_directory,audit_directory),names):
            if hashlib.sha256((Path(root)/name).read_bytes()).hexdigest()!=digests[name]:
                raise ValueError("archived Dec15 native boundary artifact digest differs: "+name)
        originals,binding,report,prior=fresh_coverage_inputs(source_directory,results_directory,audit_directory)
        if len(originals)!=220 or len(prior)!=2 or binding["original_distinct_packets"]!=2:
            raise ValueError("archived Dec15 boundary population differs")
        return originals,report,prior,digests
    from arb.m5_primary_331_replay import RUN,SOURCE_HASH,REPORT_HASH,AUDIT_HASH
    if baseline_run!=RUN:
        raise ValueError("unknown archived native capacity baseline")
    digests={"economic-source-inventory.json":SOURCE_HASH,
        "economic-offline-report.json":REPORT_HASH,"economic-independent-audit.json":AUDIT_HASH}
    for root,name in zip((source_directory,results_directory,audit_directory),digests):
        if hashlib.sha256((Path(root)/name).read_bytes()).hexdigest()!=digests[name]:
            raise ValueError("archived #331 native capacity source digest differs: "+name)
    originals,binding,report,prior=fresh_coverage_inputs(source_directory,results_directory,audit_directory)
    if len(originals)!=215 or len(prior)!=4 or binding["original_distinct_packets"]!=4:
        raise ValueError("archived #331 native capacity population differs")
    return originals,report,prior,digests


def compare_native_refinement_grids(legacy,observed):
    """Compare two actual complete grids for the same retained source state.

    A V5 target can replace, rather than add to, a V4 target. Report both
    directions so a recovered sample against an older campaign cannot be
    mislabeled an improvement over the immediately preceding policy.
    """
    if any(legacy.get(k)!=observed.get(k) for k in ("source_slot","manifest_sha256",
            "start_mint","pricing_clock","requested_input","native_pricing_policy",*SAFE)):
        raise ValueError("native refinement comparison source identity differs")
    def samples(plan):
        rows=plan["samples"]
        amounts=[r["amount"] for r in rows]
        if amounts!=sorted(set(amounts)) or plan["grid"]!=amounts:
            raise ValueError("native refinement comparison grid differs")
        for row in rows:
            if (type(row["amount"]) is not int or row["amount"]<=0
                    or any(row.get(k) is not False for k in (*SAFE,"net_profit_verified"))):
                raise ValueError("native refinement comparison sample identity differs")
        return {r["amount"]:r for r in rows}
    old=samples(legacy);new=samples(observed)
    shared=old.keys()&new.keys()
    if any(old[n]!=new[n] for n in shared):
        raise ValueError("native refinement comparison changed a shared source quote")
    complete=lambda r:r["status"]=="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
    old_complete={n for n,r in old.items() if complete(r)}
    new_complete={n for n,r in new.items() if complete(r)}
    return {"shared_samples":len(shared),"legacy_samples":len(old),"observed_samples":len(new),
        "legacy_complete_samples":len(old_complete),"observed_complete_samples":len(new_complete),
        "new_complete_amounts":sorted(new_complete-old_complete),
        "legacy_only_complete_amounts":sorted(old_complete-new_complete),
        "legacy_route_complete":bool(old_complete),"observed_route_complete":bool(new_complete),
        "legacy_best_positive":best_positive_sample(list(old.values())),
        "observed_best_positive":best_positive_sample(list(new.values())),
        "net_profit_verified":False,**SAFE}


def archived_dlmm_capacity_plan(source_directory,results_directory,audit_directory,*,baseline_run=PUMP_FLAT_329_PINNED_RUN,
                                extended_range=False,exact_boundary=False,observed_boundary=False,downstream_boundary=False):
    """Replay only archived DLMM-blocked rows, retaining original grid coverage.

    This uses the same fresh grid refinement, source-byte decoder and rank
    as the live-source research pipeline. Historical result bytes are
    unchanged; newly observed complete samples are an isolated experiment.
    """
    from arb.m5_source_indicative_route_chain import (
        DLMM_CAPACITY_REFINEMENT_POLICY,DUST_CAPACITY_REFINEMENT_POLICY,DUST_REASONS,
        RANGE_CAPACITY_REFINEMENT_POLICY,EXACT_BOUNDARY_REFINEMENT_POLICY,OBSERVED_BOUNDARY_REFINEMENT_POLICY,DOWNSTREAM_BOUNDARY_REFINEMENT_POLICY,native_range_blocked)
    if type(downstream_boundary) is not bool or (downstream_boundary and
            (observed_boundary or exact_boundary or extended_range or baseline_run!=49496468555)):
        raise ValueError("downstream native boundary experiment requires pinned Dec15 source")
    if type(observed_boundary) is not bool or (observed_boundary and
            (exact_boundary or extended_range or baseline_run!=49496468555)):
        raise ValueError("observed DLMM boundary experiment requires pinned Dec15 source")
    if type(exact_boundary) is not bool or (exact_boundary and (extended_range or baseline_run!=49496468555)):
        raise ValueError("exact native boundary experiment requires pinned Dec15 source")
    if type(extended_range) is not bool or (extended_range and baseline_run not in (46540030543,PRIMARY_332_RUN)):
        raise ValueError("extended native range experiment requires pinned #331 or #332 source")
    originals,report,prior,digests=archived_capacity_inputs(source_directory,results_directory,audit_directory,
        baseline_run=baseline_run)
    dust_mode=baseline_run!=PUMP_FLAT_329_PINNED_RUN
    native_policy=report.get("native_pricing_policy") if dust_mode else None
    rows=[];recovered=[];blocked_samples=0
    blocked_by_venue=defaultdict(int)
    dlmm_blockers=defaultdict(int)
    dlmm_observations=[]
    policy_comparisons=[]
    for old in report["pricing_rows"]:
        old_plan=old.get("size_plan")
        def eligible(sample):
            prefix=sample.get("blocked_native_prefix") or {}
            venue=prefix.get("blocked_venue")
            if downstream_boundary:
                return venue in ("raydium_cpmm","raydium_amm_v4") and prefix.get("native_reason") in DUST_REASONS[venue]
            if observed_boundary:
                return venue=="meteora_dlmm"
            if exact_boundary:
                return ((venue=="raydium_amm_v4" and prefix.get("native_reason") in DUST_REASONS[venue])
                        or (venue=="meteora_damm_v2" and native_range_blocked(venue,prefix.get("native_reason"))))
            if extended_range:
                return venue=="meteora_dlmm" or native_range_blocked(venue,prefix.get("native_reason"))
            return (prefix.get("native_reason") in DUST_REASONS.get(venue,()) if dust_mode
                    else venue=="meteora_dlmm")
        blocked=[s for s in (old_plan or {}).get("samples",[]) if eligible(s)]
        if not blocked:
            continue
        blocked_samples+=len(blocked)
        if extended_range or exact_boundary or observed_boundary or downstream_boundary:
            for sample in blocked:
                blocked_by_venue[sample["blocked_native_prefix"]["blocked_venue"]]+=1
        original=originals[old["id"]]
        f=_fixture(Path(source_directory),original)
        if extended_range or observed_boundary:
            from arb.fixture_quote_execution_pipeline import fixture_decode_scope
            from arb.fixture_all_venue_signed_quotes import quote_leg
            from arb.next_ten_fork_pool_probe import contextual_pricing_clock
            clock=contextual_pricing_clock(f)
            if clock is None or old_plan.get("pricing_clock")!=clock:
                raise ValueError("extended native blocker source Clock differs")
            with fixture_decode_scope(f):
                for sample in blocked:
                    prefix=sample["blocked_native_prefix"]
                    if prefix["blocked_venue"]!="meteora_dlmm":
                        continue
                    index=prefix["completed_legs"];amount=prefix["blocked_leg_input"]
                    q=quote_leg(f,leg_index=index,amount_in=amount,
                        observed_unix=clock["clock"]["unix_timestamp"],
                        pricing_clock_slot=clock["clock"]["slot"])
                    if (q.get("pool")!=prefix["blocked_pool"] or q.get("venue")!="meteora_dlmm"
                            or q.get("source_slot")!=original["source_slot"]
                            or any(q.get(k) is not False for k in SAFE)):
                        raise ValueError("archived DLMM blocker quote identity differs")
                    envelope=q.get("native_fee_envelope") or {}
                    effective=envelope.get("source_derived_dynamic_fee_quote") or {}
                    if type(effective.get("amount_out")) is int:
                        raise ValueError("archived blocked DLMM leg now has complete native output")
                    reason=effective.get("reason") or envelope.get("status") or q.get("reason")
                    if not isinstance(reason,str) or not reason:
                        raise ValueError("missing underlying archived DLMM native blocker")
                    dlmm_blockers[reason]+=1
                    dlmm_observations.append({"id":old["id"],"start_input":sample["amount"],
                        "leg_index":index,"leg_input":amount,"pool":prefix["blocked_pool"],
                        "source_slot":original["source_slot"],"manifest_sha256":original["manifest_sha256"],
                        "reason":reason,**SAFE})
        grid=source_size_grid(f)
        plan,meta=economic_size_plan(f,grid,optimize_positive=True,native_pricing_policy=native_policy,
            capacity_refinement=(DOWNSTREAM_BOUNDARY_REFINEMENT_POLICY if downstream_boundary else
                OBSERVED_BOUNDARY_REFINEMENT_POLICY if observed_boundary else
                EXACT_BOUNDARY_REFINEMENT_POLICY if exact_boundary else
                RANGE_CAPACITY_REFINEMENT_POLICY if extended_range else
                DUST_CAPACITY_REFINEMENT_POLICY if dust_mode else True))
        if observed_boundary or downstream_boundary:
            legacy_plan,_=economic_size_plan(f,grid,optimize_positive=True,native_pricing_policy=native_policy,
                capacity_refinement=OBSERVED_BOUNDARY_REFINEMENT_POLICY if downstream_boundary else EXACT_BOUNDARY_REFINEMENT_POLICY)
            policy_comparisons.append({"id":original["id"],"fixture_sha256":original["fixture_sha256"],
                "source_slot":original["source_slot"],**compare_native_refinement_grids(legacy_plan,plan)})
        old_by_size={s["amount"]:s for s in old_plan["samples"]}
        for sample in plan["samples"]:
            if sample["amount"] in old_by_size and sample!=old_by_size[sample["amount"]]:
                raise ValueError("DLMM capacity experiment changed original native sample")
        row={**original,"size_grid":grid,"size_plan":plan,"net_profit_verified":False,
             **({"size_refinement":meta} if meta is not None else {})}
        rows.append(row)
        capacity=(meta or {}).get("native_dust_refinement" if dust_mode else "dlmm_capacity_refinement") or {}
        amounts=set(capacity.get("additional_amounts",[]))
        range_amount_sources={}
        if extended_range or exact_boundary or observed_boundary or downstream_boundary:
            amounts=set()
            for key in (("native_dust_refinement",) if downstream_boundary else
                        ("dlmm_capacity_refinement",) if observed_boundary else
                        ("native_dust_refinement","native_range_refinement") if exact_boundary else
                        ("dlmm_capacity_refinement","native_range_refinement")):
                for amount in ((meta or {}).get(key) or {}).get("additional_amounts",[]):
                    if amount in range_amount_sources:
                        raise ValueError("duplicate extended native refinement amount")
                    range_amount_sources[amount]=key
                    amounts.add(amount)
        for sample in plan["samples"]:
            if sample["amount"] not in amounts:
                continue
            if sample["amount"] in old_by_size or sample["status"]!="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY":
                # A measured native chain can still lose a model on repeated
                # runtime unavailability. Never count that as a recovered sample.
                continue
            recovered.append({"id":original["id"],"hops":original["hops"],
                "start_mint":original["start_mint"],"source_slot":original["source_slot"],
                "manifest_sha256":original["manifest_sha256"],"fixture_sha256":original["fixture_sha256"],
                "amount":sample["amount"],"output":sample["output"],"gross":sample["gross"],
                "estimated_net":sample["estimated_net"],
                **({"refinement_source":range_amount_sources[sample["amount"]]} if extended_range or exact_boundary or observed_boundary or downstream_boundary else {}),
                **({"campaign_native_pricing_policy":sample["campaign_native_pricing_policy"]}
                   if sample.get("campaign_native_pricing_policy") is not None else {}),
                "original_route_complete":any(
                    s["status"]=="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY" for s in old_plan["samples"]),
                "net_profit_verified":False,**SAFE})
    if observed_boundary or downstream_boundary:
        comparison_by_id={r["id"]:r for r in policy_comparisons}
        for item in recovered:
            key="new_complete_size_vs_v5" if downstream_boundary else "new_complete_size_vs_v4"
            item[key]=item["amount"] in comparison_by_id[item["id"]]["new_complete_amounts"]
    ranked=rank_positive(rows)
    eligible={(r["id"],r["amount"]):r for r in recovered}
    positive=[eligible[(c["id"],c["amount"])] for c in ranked if (c["id"],c["amount"]) in eligible]
    # Positive candidates are ranked within their own mint by rank_positive.
    # A nonpositive long-hop control demonstrates coverage, not an opportunity.
    selected=[];used=set()
    for item in positive[:3]:
        selected.append({**item,"control":"positive-"+item["id"],"nonpositive":False})
        used.add(item["id"])
    for h in (6,5,4):
        choices=[r for r in recovered if r["hops"]==h and r["id"] not in used
            and type(r["estimated_net"]) is int and r["estimated_net"]<=0]
        if choices:
            item=min(choices,key=lambda r:(
                not r["new_complete_size_vs_v5"] if downstream_boundary else
                not r["new_complete_size_vs_v4"] if observed_boundary else False,
                r["original_route_complete"],r["id"],abs(r["amount"]-BASE),r["amount"]))
            selected.append({**item,"control":"coverage-"+str(h),"nonpositive":True})
            used.add(item["id"])
    return {"status":"ARCHIVED_DLMM_CAPACITY_REFINEMENT_RESEARCH_ONLY",
        "policy":(DOWNSTREAM_BOUNDARY_REFINEMENT_POLICY if downstream_boundary else
            OBSERVED_BOUNDARY_REFINEMENT_POLICY if observed_boundary else
            EXACT_BOUNDARY_REFINEMENT_POLICY if exact_boundary else
            RANGE_CAPACITY_REFINEMENT_POLICY if extended_range else
            DUST_CAPACITY_REFINEMENT_POLICY if dust_mode else DLMM_CAPACITY_REFINEMENT_POLICY),
        **({"original_blocked_samples_by_venue":dict(sorted(blocked_by_venue.items())),
            "dlmm_blocker_counts":dict(sorted(dlmm_blockers.items())),
            "dlmm_blocker_observations":dlmm_observations,
            "recovered_by_refinement":{key:sum(r["refinement_source"]==key for r in recovered)
                for key in (("native_dust_refinement",) if downstream_boundary else
                        ("dlmm_capacity_refinement",) if observed_boundary else
                            ("native_dust_refinement","native_range_refinement") if exact_boundary else
                            ("dlmm_capacity_refinement","native_range_refinement"))}} if extended_range or exact_boundary or observed_boundary or downstream_boundary else {}),
        **({"observed_policy_comparison":{"legacy_policy":EXACT_BOUNDARY_REFINEMENT_POLICY,
            "compared_routes":len(policy_comparisons),
            "new_complete_samples_vs_v4":sum(len(r["new_complete_amounts"]) for r in policy_comparisons),
            "legacy_only_complete_samples":sum(len(r["legacy_only_complete_amounts"]) for r in policy_comparisons),
            "newly_priced_routes_vs_v4":sum(r["observed_route_complete"] and not r["legacy_route_complete"]
                for r in policy_comparisons),
            "lost_complete_routes_vs_v4":sum(r["legacy_route_complete"] and not r["observed_route_complete"]
                for r in policy_comparisons),
            "rows":policy_comparisons,"net_profit_verified":False,**SAFE}} if observed_boundary else {}),
        **({"downstream_policy_comparison":{"legacy_policy":OBSERVED_BOUNDARY_REFINEMENT_POLICY,
            "compared_routes":len(policy_comparisons),
            "new_complete_samples_vs_v5":sum(len(r["new_complete_amounts"]) for r in policy_comparisons),
            "legacy_only_complete_samples":sum(len(r["legacy_only_complete_amounts"]) for r in policy_comparisons),
            "newly_priced_routes_vs_v5":sum(r["observed_route_complete"] and not r["legacy_route_complete"] for r in policy_comparisons),
            "lost_complete_routes_vs_v5":sum(r["legacy_route_complete"] and not r["observed_route_complete"] for r in policy_comparisons),
            "rows":policy_comparisons,"net_profit_verified":False,**SAFE}} if downstream_boundary else {}),
        "baseline_run":baseline_run,"baseline_artifact_digests":digests,"original_packets":sorted(prior),
        "original_blocked_samples":blocked_samples,"original_blocked_routes":len(rows),
        "new_complete_samples":len(recovered),"new_complete_routes":len({r["id"] for r in recovered}),
        "previously_unpriced_routes_recovered":len({r["id"] for r in recovered if not r["original_route_complete"]}),
        "new_positive_ranked_samples":len(positive),"pricing_rows":rows,"recovered":recovered,"selected":selected,
        "excluded_from_primary_inventory":True,"excluded_from_positive_economic_inventory":True,
        "fresh_source_capture":False,"net_profit_verified":False,**SAFE}


TIMESTAMP_ACTIVATION_REPLAY_POLICY="ARCHIVED_SOURCE_CLOCK_DLMM_TIMESTAMP_ACTIVATION_V1"


def archived_timestamp_activation_plan(source_directory,results_directory,audit_directory):
    """Select independently priced timestamp-activated controls, not new profit.

    Reopen every DLMM-bearing original fixture from the pinned inventory.
    Retain unavailable Clock and native model outcomes, never infer activation
    from wall time or choose a different route to make an experiment pass.
    """
    from arb.m5_primary_331_replay import RUN
    from arb.fixture_quote_execution_pipeline import extract_pool_states
    from arb.next_ten_fork_pool_probe import contextual_pricing_clock
    from arb.dlmm_offline_clock import contextual_dlmm_activation_requirements
    from arb.m5_source_indicative_route_chain import campaign_contextual_economic_model
    originals,report,prior,digests=archived_capacity_inputs(source_directory,results_directory,audit_directory,
        baseline_run=RUN)
    by_id={r["id"]:r for r in report["pricing_rows"]}
    observations=[];selected=[]
    for rid,original in sorted(originals.items()):
        if not any(l["venue"]=="meteora_dlmm" for l in original["legs"]):
            continue
        fixture=_fixture(Path(source_directory),original)
        timestamp_pools=[]
        for row in extract_pool_states(fixture):
            if row["venue"]!="meteora_dlmm":
                continue
            state=row["decoded_pool_state"]
            if state["pair_type"] in (1,2) and state["activation_type"]==1:
                timestamp_pools.append({"pool":row["address"],"pair_type":state["pair_type"],
                    "activation_point":state["activation_point"],"pool_status":state["status"]})
        if not timestamp_pools:
            continue
        clock=contextual_pricing_clock(fixture)
        old=by_id[rid];plan=old.get("size_plan") or {}
        observation={"id":rid,"source_slot":original["source_slot"],
            "fixture_sha256":original["fixture_sha256"],"manifest_sha256":original["manifest_sha256"],
            "timestamp_pools":timestamp_pools,"pricing_clock":clock,"status":"CLOCK_UNAVAILABLE",**SAFE}
        observations.append(observation)
        if clock is None:
            continue
        if plan.get("pricing_clock")!=clock:
            raise ValueError("timestamp activation original pricing Clock differs")
        try:
            activation=contextual_dlmm_activation_requirements(fixture,clock)
        except ValueError as exc:
            observation.update(status="SOURCE_ACTIVATION_BLOCKED",diagnostic=str(exc))
            continue
        observation["activation_evidence"]=activation
        samples=[s for s in plan.get("samples",[]) if s["status"]=="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
            and type(s.get("estimated_net")) is int and s["estimated_net"]<=0]
        observation["costed_nonpositive_samples"]=len(samples)
        observation["status"]="NO_COSTED_NONPOSITIVE_CONTROL"
        if not samples or original["hops"] not in (4,5,6):
            continue
        sample=min(samples,key=lambda s:(abs(s["amount"]-BASE),s["amount"]))
        model=campaign_contextual_economic_model(fixture,amount_in=sample["amount"],
            native_pricing_policy=sample.get("campaign_native_pricing_policy"))
        if (model.get("status")!="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
                or model.get("pricing_clock")!=clock
                or model.get("output_base_units")!=sample["output"]
                or model.get("gross_delta")!=sample["gross"]
                or model.get("estimated_net_delta")!=sample["estimated_net"]):
            raise ValueError("timestamp activation source quote differs from original control")
        selected.append({"control":"timestamp-"+rid,"id":rid,"hops":original["hops"],
            "start_mint":original["start_mint"],"source_slot":original["source_slot"],
            "manifest_sha256":original["manifest_sha256"],"fixture_sha256":original["fixture_sha256"],
            "amount":sample["amount"],"output":sample["output"],"gross":sample["gross"],
            "estimated_net":sample["estimated_net"],"nonpositive":True,
            **({"campaign_native_pricing_policy":sample["campaign_native_pricing_policy"]}
                if sample.get("campaign_native_pricing_policy") is not None else {}),
            "net_profit_verified":False,**SAFE})
        observation["status"]="SOURCE_COSTED_TIMESTAMP_CONTROL_SELECTED"
    return {"status":"ARCHIVED_TIMESTAMP_ACTIVATION_CONTROLS_ONLY",
        "policy":TIMESTAMP_ACTIVATION_REPLAY_POLICY,"baseline_run":RUN,
        "baseline_artifact_digests":digests,"original_packets":sorted(prior),
        "observations":observations,"selected":selected,
        "timestamp_routes":len(observations),"new_complete_samples":0,"new_complete_routes":0,
        "previously_unpriced_routes_recovered":0,
        "excluded_from_primary_inventory":True,"excluded_from_positive_economic_inventory":True,
        "fresh_source_capture":False,"net_profit_verified":False,**SAFE}


def archived_332_timestamp_positive_plan(source_directory,results_directory,audit_directory):
    """Reopen the sole #332 positive model previously blocked before signing."""
    from arb.dlmm_offline_clock import contextual_dlmm_activation_requirements
    from arb.next_ten_fork_pool_probe import contextual_pricing_clock
    from arb.m5_source_indicative_route_chain import campaign_contextual_economic_model
    originals,report,prior,digests=archived_capacity_inputs(source_directory,results_directory,audit_directory,
        baseline_run=PRIMARY_332_RUN)
    candidate=report["ranked_positive"][0];attempt=report["attempts"][0]
    original=originals[candidate["id"]]
    if (candidate["id"]!="EC-00102" or candidate["amount"]!=3162
            or candidate["modeled_net"]!=97136 or original["source_slot"]!=476364937
            or original["fixture_sha256"]!="2b79360d477a6af626cadc74d9834c60129a73486303386cdedc6c6f96706019"
            or original["manifest_sha256"]!="92f39b5d1c036569628d7033b1de3b71766ba995a2b1f8d57507511e25503b6d"
            or any(attempt.get(k)!=candidate[k] for k in candidate)
            or attempt.get("error_class")!="ValueError" or original["hops"]!=4):
        raise ValueError("archived #332 original positive identity differs")
    fixture=_fixture(Path(source_directory),original)
    clock=contextual_pricing_clock(fixture)
    row=next(r for r in report["pricing_rows"] if r["id"]==original["id"])
    matches=[s for s in row["size_plan"]["samples"] if s["amount"]==candidate["amount"]]
    if len(matches)!=1 or clock is None or clock!=row["size_plan"]["pricing_clock"]:
        raise ValueError("archived #332 positive sample Clock differs")
    sample=matches[0]
    activation=contextual_dlmm_activation_requirements(fixture,clock)
    timestamp=[x for x in activation if x["pair_type"] in (1,2) and x["activation_type"]==1]
    if not any(x["pool"]=="D212j6ejH145U5TcEz9BXeENR5eip9itNcUPJbj1B5jd" for x in timestamp):
        raise ValueError("archived #332 timestamp activation source identity differs")
    model=campaign_contextual_economic_model(fixture,amount_in=candidate["amount"],
        native_pricing_policy=sample.get("campaign_native_pricing_policy"))
    if (model.get("status")!="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
            or model.get("pricing_clock")!=clock or model.get("output_base_units")!=sample["output"]
            or model.get("gross_delta")!=sample["gross"] or model.get("estimated_net_delta")!=sample["estimated_net"]
            or model.get("estimated_message_fee_base_units")!=sample["estimated_message_fee"]
            or sample["estimated_net"]!=candidate["modeled_net"]):
        raise ValueError("archived #332 positive native model differs")
    selected={k:original[k] for k in ("id","hops","start_mint","source_slot","manifest_sha256","fixture_sha256")}
    selected.update(control="positive-"+original["id"],amount=candidate["amount"],
        output=sample["output"],gross=sample["gross"],estimated_net=sample["estimated_net"],
        nonpositive=False,net_profit_verified=False,**SAFE)
    if sample.get("campaign_native_pricing_policy") is not None:
        selected["campaign_native_pricing_policy"]=sample["campaign_native_pricing_policy"]
    return {"status":"ARCHIVED_332_POSITIVE_PREPARATION_REPLAY_ONLY",
        "policy":PRIMARY_332_TIMESTAMP_POSITIVE_POLICY,"baseline_run":PRIMARY_332_RUN,
        "baseline_artifact_digests":digests,"original_packets":sorted(prior),
        "original_preparation_failure":attempt,"timestamp_activation":timestamp,
        "selected":[selected],"new_complete_samples":0,"new_complete_routes":0,
        "previously_unpriced_routes_recovered":0,"excluded_from_primary_inventory":True,
        "excluded_from_positive_economic_inventory":True,"fresh_source_capture":False,
        "net_profit_verified":False,**SAFE}


def archived_dlmm_control_binding(source_directory,results_directory,audit_directory,plan,control):
    originals,_,prior,digests=archived_capacity_inputs(source_directory,results_directory,audit_directory,
        baseline_run=plan.get("baseline_run"))
    if (plan.get("original_packets")!=sorted(prior)
            or plan.get("baseline_artifact_digests")!=digests
            or any(plan.get(k) is not False for k in (*SAFE,"fresh_source_capture","net_profit_verified"))):
        raise ValueError("DLMM archive control baseline differs")
    matches=[s for s in plan["selected"] if s["control"]==control]
    if len(matches)!=1:
        raise ValueError("DLMM archive control selection differs")
    selected=matches[0];original=originals[selected["id"]]
    fixture=_fixture(Path(source_directory),original)
    from arb.m5_source_indicative_route_chain import campaign_contextual_economic_model
    model=campaign_contextual_economic_model(fixture,amount_in=selected["amount"],
        native_pricing_policy=selected.get("campaign_native_pricing_policy"))
    if "downstream_policy_comparison" in plan:
        comparisons=[r for r in plan["downstream_policy_comparison"]["rows"] if r["id"]==selected["id"]]
        if (len(comparisons)!=1 or comparisons[0]["fixture_sha256"]!=original["fixture_sha256"]
                or comparisons[0]["source_slot"]!=original["source_slot"]
                or selected.get("new_complete_size_vs_v5") is not (selected["amount"] in comparisons[0]["new_complete_amounts"])):
            raise ValueError("downstream signed control comparison differs")
    if "observed_policy_comparison" in plan:
        comparisons=[r for r in plan["observed_policy_comparison"]["rows"] if r["id"]==selected["id"]]
        if (len(comparisons)!=1 or comparisons[0]["fixture_sha256"]!=original["fixture_sha256"]
                or comparisons[0]["source_slot"]!=original["source_slot"]
                or selected.get("new_complete_size_vs_v4") is not (
                    selected["amount"] in comparisons[0]["new_complete_amounts"])):
            raise ValueError("DLMM observed signed control policy comparison differs")
    if (model.get("status")!="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
            or model.get("campaign_native_pricing_policy")!=selected.get("campaign_native_pricing_policy")
            or model.get("source_slot")!=selected["source_slot"]
            or model.get("manifest_sha256")!=selected["manifest_sha256"]
            or model.get("output_base_units")!=selected["output"]
            or model.get("gross_delta")!=selected["gross"]
            or model.get("estimated_net_delta")!=selected["estimated_net"]
            or type(selected.get("estimated_net")) is not int
            or selected["nonpositive"] is not (selected["estimated_net"]<=0)
            or (selected["nonpositive"] and original["hops"] not in (4,5,6))
            or any(model.get(k) is not False for k in (*SAFE,"net_profit_verified"))):
        raise ValueError("DLMM archive selected model differs")
    return fixture,original,selected,model,prior


def reconcile_archived_dlmm_receipt(fixture,original,selected,model,receipt,prior):
    from arb.blockzilla_multihop import audit_signed_core,reserve_receipt_signatures
    from arb.dlmm_offline_clock import audit_contextual_replay_clock
    from arb.m5_source_indicative_route_chain import compare_campaign_signed_time_models
    from arb.m5_signed_start_mint_economics import signed_net_economics,signed_priority_fee_sensitivity
    amount=selected["amount"];seen=set(prior)
    if receipt.get("status")=="SIGNED_PREFIX_REJECTED_NOT_ATOMIC_ACCEPTANCE":
        evidence=audit_economic_prefix(receipt,fixture,original,amount)
        reserve_economic_rejected_signature(evidence,seen,set())
        return {"status":"SIGNED_PREFIX_REJECTED","rejection":evidence,"new_packets":[evidence["signature"]],**SAFE}
    if not (receipt.get("signed_atomic_simulation_verified") is True and receipt.get("rollback_failure_case_verified") is True):
        evidence=audit_economic_rejected_packet(receipt,fixture,original,amount)
        reserve_economic_rejected_signature(evidence,seen,set())
        return {"status":"SIGNED_RECEIPT_NOT_ACCEPTED","rejection":evidence,
            "new_packets":[evidence["signature"]] if evidence is not None else [],**SAFE}
    core=audit_signed_core(receipt,fixture,original,amount)
    reserve_receipt_signatures(receipt,seen)
    if len(seen)!=len(prior)+2:
        raise ValueError("DLMM archive control packet coverage differs")
    clock=audit_contextual_replay_clock(fixture,receipt)
    comparison=compare_campaign_signed_time_models(fixture,receipt,core,model)
    policy_options=({"native_pricing_policy":model["campaign_native_pricing_policy"]}
                    if model.get("campaign_native_pricing_policy") is not None else {})
    costs=signed_net_economics(receipt,start_mint=original["start_mint"],source_slot=original["source_slot"],
        fixture=fixture,observed_unix=model["pricing_clock"]["clock"]["unix_timestamp"],**policy_options)
    sensitivity=signed_priority_fee_sensitivity(fixture,receipt,core,**policy_options)
    return {"status":"INDEPENDENT_SIGNED_ROLLBACK_ACCEPTED","new_packets":sorted(seen-set(prior)),
        "core":core,"clock":clock,"comparison":comparison,"economics":costs,"priority_sensitivity":sensitivity,
        "source_terminal_matches":core["positive_post_balances"][-1]==model["output_base_units"],
        "net_profit_verified":False,**SAFE}


def run_archived_dlmm_control(rpc,source_directory,results_directory,audit_directory,plan,output,*,control):
    fixture,original,selected,model,prior=archived_dlmm_control_binding(
        source_directory,results_directory,audit_directory,plan,control)
    return run_bound_native_control(rpc,fixture,original,selected,model,prior,output,control=control)


def bound_native_control_cost_matches(selected,model,*,allow_uncosted=False):
    """Unknown cost is permitted only for explicitly opted-in parity controls."""
    if type(allow_uncosted) is not bool:
        return False
    net=selected.get("estimated_net")
    if net is None:
        return (allow_uncosted and selected.get("nonpositive") is None
                and model.get("estimated_net_delta") is None
                and model.get("estimated_message_fee_base_units") is None)
    return (type(net) is int and model.get("estimated_net_delta")==net
            and selected.get("nonpositive") is (net<=0))


def run_bound_native_control(rpc,fixture,original,selected,model,prior,output,*,control,allow_uncosted=False):
    """Shared isolated source-bound signed control; never uses source RPC."""
    import os
    from arb.pumpswap_local_simulation import local_rpc_only
    from arb.next_ten_signed_atomic_offline import run_four_to_six_venue
    from arb.atomic_graph_coordinator import SignedPrefixFailure
    local_rpc_only(rpc)
    if os.environ.get("SURFPOOL_EXPLICITLY_OFFLINE")!="1" or os.environ.get("SURFPOOL_DATASOURCE_RPC_URL"):
        raise ValueError("DLMM archive controls require isolated offline fork")
    from arb.blockzilla_multihop import fixture_identity
    from arb.m5_source_indicative_route_chain import campaign_contextual_economic_model
    fixture_identity(fixture,original)
    if (selected["id"]!=original["id"] or selected["control"]!=control
            or any(selected[k]!=original[k] for k in ("source_slot","manifest_sha256","fixture_sha256","start_mint","hops"))
            or any(selected.get(k) is not False for k in (*SAFE,"net_profit_verified"))
            or model!=campaign_contextual_economic_model(fixture,amount_in=selected["amount"],
                native_pricing_policy=selected.get("campaign_native_pricing_policy"))
            or model.get("status")!="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
            or model.get("output_base_units")!=selected["output"]
            or model.get("gross_delta")!=selected["gross"]
            or not bound_native_control_cost_matches(selected,model,allow_uncosted=allow_uncosted)):
        raise ValueError("isolated native control binding differs")
    root=Path(output);root.mkdir(parents=True,exist_ok=False)
    _write(root/"source-model.json",model)
    result={"control":control,"selected":selected,"status":"SIGNED_PREPARATION_BLOCKED",
        "receipt_sha256":None,"new_packets":[],"fresh_source_capture":False,
        "excluded_from_primary_inventory":True,"excluded_from_positive_economic_inventory":True,
        "independent_svm_replay":False,"net_profit_verified":False,**SAFE}
    packet=None
    try:
        packet=run_four_to_six_venue(rpc,fixture,amount_in=selected["amount"],
            ephemeral_source_registry=True,retain_audit_evidence=True,contextual_clock_replay=True)
    except SignedPrefixFailure as exc:
        packet=exc.packet
    except (ValueError,RuntimeError,KeyError,TypeError,OSError) as exc:
        result.update(error_class=type(exc).__name__,diagnostic=str(exc)[:450])
    if packet is not None:
        _write(root/"signed-receipt.json",packet)
        result["receipt_sha256"]=hashlib.sha256((root/"signed-receipt.json").read_bytes()).hexdigest()
        result.update(reconcile_archived_dlmm_receipt(fixture,original,selected,model,packet,prior))
    _write(root/"control-result.json",result)
    return result


def audit_archived_dlmm_controls(source_directory,results_directory,audit_directory,plan,controls_directory):
    if plan.get("policy")==TIMESTAMP_ACTIVATION_REPLAY_POLICY:
        rebuilt=archived_timestamp_activation_plan(source_directory,results_directory,audit_directory)
    elif plan.get("policy")==PRIMARY_332_TIMESTAMP_POSITIVE_POLICY:
        rebuilt=archived_332_timestamp_positive_plan(source_directory,results_directory,audit_directory)
    else:
        from arb.m5_source_indicative_route_chain import RANGE_CAPACITY_REFINEMENT_POLICY,EXACT_BOUNDARY_REFINEMENT_POLICY,OBSERVED_BOUNDARY_REFINEMENT_POLICY,DOWNSTREAM_BOUNDARY_REFINEMENT_POLICY
        rebuilt=archived_dlmm_capacity_plan(source_directory,results_directory,audit_directory,
            baseline_run=plan.get("baseline_run"),extended_range=plan.get("policy")==RANGE_CAPACITY_REFINEMENT_POLICY,
            exact_boundary=plan.get("policy")==EXACT_BOUNDARY_REFINEMENT_POLICY,
            observed_boundary=plan.get("policy")==OBSERVED_BOUNDARY_REFINEMENT_POLICY,
            downstream_boundary=plan.get("policy")==DOWNSTREAM_BOUNDARY_REFINEMENT_POLICY)
    if rebuilt!=plan:
        raise ValueError("DLMM archive capacity search differs on independent recomputation")
    root=Path(controls_directory)
    expected={s["control"] for s in rebuilt["selected"]}
    if {p.name for p in root.iterdir() if p.is_dir()}!=expected:
        raise ValueError("DLMM archive control inventory differs")
    seen=set(plan["original_packets"]);rows=[]
    for selected in rebuilt["selected"]:
        control=selected["control"];folder=root/control
        fixture,original,chosen,model,prior=archived_dlmm_control_binding(
            source_directory,results_directory,audit_directory,plan,control)
        row=json.loads((folder/"control-result.json").read_bytes())
        if (row.get("control")!=control or row.get("selected")!=chosen
                or json.loads((folder/"source-model.json").read_bytes())!=model
                or any(row.get(k) is not False for k in (*SAFE,"fresh_source_capture","net_profit_verified",
                    "independent_svm_replay")) or row.get("excluded_from_primary_inventory") is not True
                or row.get("excluded_from_positive_economic_inventory") is not True):
            raise ValueError("DLMM archive result source binding differs")
        path=folder/"signed-receipt.json"
        if row.get("receipt_sha256") is None:
            if path.exists() or row.get("status")!="SIGNED_PREPARATION_BLOCKED" or row.get("new_packets")!=[] or not isinstance(row.get("error_class"),str):
                raise ValueError("DLMM archive preparation rejection differs")
        else:
            raw=path.read_bytes()
            if hashlib.sha256(raw).hexdigest()!=row["receipt_sha256"]:
                raise ValueError("DLMM archive retained packet digest differs")
            evidence=reconcile_archived_dlmm_receipt(fixture,original,chosen,model,json.loads(raw),prior)
            if any(row.get(k)!=v for k,v in evidence.items()) or seen.intersection(evidence["new_packets"]):
                raise ValueError("DLMM archive independent signed audit differs")
            seen.update(evidence["new_packets"])
        rows.append(row)
    accepted=[r for r in rows if r["status"]=="INDEPENDENT_SIGNED_ROLLBACK_ACCEPTED"]
    matched=[r for r in accepted if r["source_terminal_matches"] and r["comparison"]["all_execution_leg_outputs_match"] is True]
    return {"status":("ARCHIVED_332_POSITIVE_PREPARATION_PACKETS_INDEPENDENTLY_RECHECKED"
            if plan.get("policy")==PRIMARY_332_TIMESTAMP_POSITIVE_POLICY else
            "ARCHIVED_TIMESTAMP_ACTIVATION_PACKETS_INDEPENDENTLY_RECHECKED"
            if plan.get("policy")==TIMESTAMP_ACTIVATION_REPLAY_POLICY else
            "ARCHIVED_DLMM_CAPACITY_PACKETS_INDEPENDENTLY_RECHECKED"),
        **({"original_preparation_failure":rebuilt["original_preparation_failure"],
            "timestamp_activation":rebuilt["timestamp_activation"]}
            if plan.get("policy")==PRIMARY_332_TIMESTAMP_POSITIVE_POLICY else {}),
        **({"timestamp_observations":rebuilt["observations"]}
            if plan.get("policy")==TIMESTAMP_ACTIVATION_REPLAY_POLICY else {}),
        **({k:rebuilt[k] for k in ("original_blocked_samples_by_venue","recovered_by_refinement","dlmm_blocker_counts","dlmm_blocker_observations")}
            if "recovered_by_refinement" in rebuilt else {}),
        **({"observed_policy_comparison":rebuilt["observed_policy_comparison"],
            "accepted_new_v5_size_controls":sum(r["selected"]["new_complete_size_vs_v4"] for r in accepted),
            "exact_native_parity_new_v5_size_controls":sum(r["selected"]["new_complete_size_vs_v4"] for r in matched)}
            if "observed_policy_comparison" in rebuilt else {}),
        **({"downstream_policy_comparison":rebuilt["downstream_policy_comparison"],
            "accepted_new_v6_size_controls":sum(r["selected"]["new_complete_size_vs_v5"] for r in accepted),
            "exact_native_parity_new_v6_size_controls":sum(r["selected"]["new_complete_size_vs_v5"] for r in matched)}
            if "downstream_policy_comparison" in rebuilt else {}),
        "new_complete_samples":plan["new_complete_samples"],"new_complete_routes":plan["new_complete_routes"],
        "previously_unpriced_routes_recovered":plan["previously_unpriced_routes_recovered"],
        "selected_controls":len(expected),"independently_accepted":len(accepted),"exact_native_parity":len(matched),
        "positive_estimated_net_with_parity":sum(type(r["economics"]["estimated_net_delta_start_mint_base_units"]) is int
            and r["economics"]["estimated_net_delta_start_mint_base_units"]>0 for r in matched),
        "new_packets":sorted(seen-set(plan["original_packets"])),"rows":rows,
        "excluded_from_primary_inventory":True,"excluded_from_positive_economic_inventory":True,
        "fresh_source_capture":False,"independent_svm_replay":False,"net_profit_verified":False,**SAFE}


def fresh_coverage_inputs(source_directory,results_directory,audit_directory):
    """Select fresh nonpositive coverage only after independent native audit.

    Bind all three exact artifact byte streams, original fixture identities,
    pricing coverage and original signature partition. The primary inventory
    remains separate. Missing hop classes remain explicit rather than being
    filled by historical or synthetic controls.
    """
    source_raw=(Path(source_directory)/"economic-source-inventory.json").read_bytes()
    report_raw=(Path(results_directory)/"economic-offline-report.json").read_bytes()
    audit_raw=(Path(audit_directory)/"economic-independent-audit.json").read_bytes()
    inventory=json.loads(source_raw);report=json.loads(report_raw);audit=json.loads(audit_raw)
    source_digest=hashlib.sha256(source_raw).hexdigest()
    report_digest=hashlib.sha256(report_raw).hexdigest()
    candidate_digest=inventory["candidate_inventory_sha256"]
    captured=validate_source_inventory(inventory)
    verify_capture_journal(Path(source_directory),inventory)
    if (report.get("status")!="ECONOMIC_CAMPAIGN_OFFLINE_RESEARCH_ONLY"
            or report.get("historical_source_identity") is not None
            or audit.get("historical_source_identity") is not None
            or audit.get("native_pricing_policy")!=report.get("native_pricing_policy")
            or audit.get("capacity_refinement_policy")!=report.get("capacity_refinement_policy")
            or audit.get("dlmm_bin_policy")!=report.get("dlmm_bin_policy")
            or audit.get("orca_sparse_policy")!=report.get("orca_sparse_policy")
            or any(report.get(k) is not False for k in (*SAFE,"net_profit_verified"))
            or report.get("primary_exclusion_rechecked") is not True
            or report.get("source_inventory_sha256")!=source_digest
            or audit.get("source_inventory_sha256")!=source_digest
            or audit.get("offline_report_sha256")!=report_digest
            or report.get("candidate_inventory_sha256")!=candidate_digest
            or audit.get("candidate_inventory_sha256")!=candidate_digest
            or report.get("source_captured")!=len(captured)
            or audit.get("captured_fixtures_rechecked")!=len(captured)
            or report.get("ranked_positive")!=rank_positive(report["pricing_rows"])
            or audit.get("positive_modeled_candidates")!=len(report["ranked_positive"])):
        raise ValueError("fresh long-hop source/economic audit binding differs")
    originals={r["id"]:r for r in captured}
    if len(originals)!=len(captured):
        raise ValueError("duplicate fresh coverage source identity")
    for row in report["pricing_rows"]:
        original=originals.get(row["id"])
        if original is None or any(row.get(k)!=v for k,v in original.items()):
            raise ValueError("fresh coverage pricing row source differs")
    counts=pricing_coverage(captured,report["pricing_rows"])
    if any(report.get(k)!=v for k,v in counts.items()):
        raise ValueError("fresh long-hop original pricing coverage differs")
    if audit.get("size_plans_recomputed")!=sum(r.get("size_plan") is not None for r in report["pricing_rows"]):
        raise ValueError("fresh long-hop independently recomputed plan count differs")
    seen=verified_economic_packet_partition(report,audit)
    # Preserve the historical #327 all-seven rehearsal exactly. Only the
    # immutable source/report pair is eligible for the historical policy;
    # ordinary fresh artifacts always use source-bound footprint selection.
    if (source_digest,report_digest)==(PRIMARY_327_SOURCE_SHA256,PRIMARY_327_REPORT_SHA256):
        selection=select_nonpositive_coverage_controls(report["pricing_rows"])
    else:
        from arb.blockzilla_source_footprint import source_footprint
        positives={r["id"] for r in report["ranked_positive"]}
        six_hop_footprints={}
        for row in report["pricing_rows"]:
            if (row.get("hops")!=6 or row["id"] in positives or row.get("size_plan") is None
                    or not any(s["status"]=="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
                               and type(s["estimated_net"]) is int and s["estimated_net"]<=0
                               for s in row["size_plan"]["samples"])):
                continue
            original=originals[row["id"]]
            fixture=pinned_coverage_fixture(source_directory,original,row)
            six_hop_footprints[row["id"]]=source_footprint(fixture,contextual_v2=True)
        selection=select_nonpositive_coverage_controls(report["pricing_rows"],
            six_hop_footprints=six_hop_footprints)
    # Only original source fixtures with the exact recomputed plan and
    # contextual Clock are eligible. Reopen each selected fixture before
    # exposing it to the signer, even though the earlier audit did so.
    by_id={r["id"]:r for r in report["pricing_rows"]}
    for selected in selection["selected"]:
        original=originals[selected["id"]]
        f=pinned_coverage_fixture(source_directory,original,selected)
        row=by_id[selected["id"]]
        from arb.next_ten_fork_pool_probe import contextual_pricing_clock
        clock=contextual_pricing_clock(f)
        if clock is None or row["size_plan"].get("pricing_clock")!=clock:
            raise ValueError("fresh coverage selected sample lacks bound source Clock")
    binding={"status":"FRESH_LONG_HOP_COVERAGE_INPUTS_RECHECKED","policy":FRESH_COVERAGE_POLICY,
        "source_inventory_sha256":source_digest,"offline_report_sha256":report_digest,
        "economic_independent_audit_sha256":hashlib.sha256(audit_raw).hexdigest(),
        "candidate_inventory_sha256":candidate_digest,"source_captured":len(captured),
        "original_distinct_packets":len(seen),"selection":selection,
        **({"dlmm_bin_policy":report["dlmm_bin_policy"]} if report.get("dlmm_bin_policy") is not None else {}),
        **({"orca_sparse_policy":report["orca_sparse_policy"]} if report.get("orca_sparse_policy") is not None else {}),
        "primary_exclusion_rechecked":True,"excluded_from_primary_inventory":True,
        "excluded_from_positive_economic_inventory":True,"net_profit_verified":False,**SAFE}
    return originals,binding,report,seen


def selected_coverage_model(fixture,original,selected):
    """Recompute the chosen exact sample; never reinterpret a loss as profit."""
    from arb.m5_source_indicative_route_chain import campaign_contextual_economic_model
    if (selected["id"]!=original["id"] or selected["hops"]!=original["hops"]
            or selected.get("positive_economic_candidate") is not False
            or any(selected.get(k) is not False for k in (*SAFE,"net_profit_verified"))
            or type(selected.get("amount")) is not int or not 0<selected["amount"]<2**64
            or type(selected.get("original_modeled_net")) is not int or selected["original_modeled_net"]>0):
        raise ValueError("invalid selected fresh long-hop control")
    model=campaign_contextual_economic_model(fixture,amount_in=selected["amount"],
        native_pricing_policy=selected.get("campaign_native_pricing_policy"))
    if (model.get("status")!="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
            or model.get("campaign_native_pricing_policy")!=selected.get("campaign_native_pricing_policy")
            or model.get("output_base_units")!=selected["original_output"]
            or model.get("estimated_net_delta")!=selected["original_modeled_net"]
            or model.get("net_profit_verified") is not False
            or any(model.get(k) is not False for k in SAFE)):
        raise ValueError("fresh long-hop exact sample changed during native recomputation")
    return model


def retained_coverage_dlmm_policy(results_directory,audit_directory):
    """The supplemental signed controls must reprice under their parent policy."""
    from arb.meteora_dlmm_bin_quote import SDK_ZERO_OUTPUT_STEP_POLICY
    report=json.loads((Path(results_directory)/"economic-offline-report.json").read_bytes())
    audit=json.loads((Path(audit_directory)/"economic-independent-audit.json").read_bytes())
    policy=report.get("dlmm_bin_policy")
    if policy not in (None,SDK_ZERO_OUTPUT_STEP_POLICY) or audit.get("dlmm_bin_policy")!=policy:
        raise ValueError("fresh coverage DLMM bin policy mismatch")
    return policy


def retained_coverage_orca_policy(results_directory,audit_directory):
    from arb.whirlpool_ticks import SPARSE_ZERO_RANGE_POLICY
    report=json.loads((Path(results_directory)/"economic-offline-report.json").read_bytes())
    audit=json.loads((Path(audit_directory)/"economic-independent-audit.json").read_bytes())
    policy=report.get("orca_sparse_policy")
    if policy not in (None,SPARSE_ZERO_RANGE_POLICY) or audit.get("orca_sparse_policy")!=policy:
        raise ValueError("fresh coverage Whirlpool sparse policy mismatch")
    return policy


def run_fresh_coverage_control(rpc,source_directory,results_directory,audit_directory,output,*,hops):
    from arb.meteora_dlmm_bin_quote import sdk_zero_output_step_scope
    from arb.whirlpool_ticks import sparse_zero_range_scope
    policy=retained_coverage_dlmm_policy(results_directory,audit_directory)
    orca=retained_coverage_orca_policy(results_directory,audit_directory)
    with sdk_zero_output_step_scope(policy is not None),sparse_zero_range_scope(orca is not None):
        return _run_fresh_coverage_control(rpc,source_directory,results_directory,audit_directory,output,hops=hops)


def _run_fresh_coverage_control(rpc,source_directory,results_directory,audit_directory,output,*,hops):
    """One independently selected nonpositive control in its own offline fork."""
    from arb.atomic_graph_coordinator import SignedPrefixFailure
    if type(hops) is not int or hops not in (4,5,6):
        raise ValueError("invalid fresh long-hop coverage length")
    originals,binding,report,seen=fresh_coverage_inputs(source_directory,results_directory,audit_directory)
    root=Path(output);root.mkdir(parents=True,exist_ok=True)
    _write(root/"binding.json",binding)
    selected=next((r for r in binding["selection"]["selected"] if r["hops"]==hops),None)
    result={"status":"NO_ELIGIBLE_COSTED_CONTROL","hops":hops,"selected":selected,
            "receipt_sha256":None,"excluded_from_positive_economic_inventory":True,
            "net_profit_verified":False,**SAFE}
    if selected is None:
        _write(root/"coverage-result.json",result)
        return result
    original=originals[selected["id"]]
    fixture=pinned_coverage_fixture(source_directory,original,selected)
    model=selected_coverage_model(fixture,original,selected)
    _write(root/"source-model.json",model)
    receipt_path=root/"signed-receipt.json"
    if receipt_path.exists():
        raise ValueError("fresh coverage output already contains a signed packet")
    def retain(receipt):
        if receipt_path.exists():
            raise ValueError("multiple fresh coverage receipts for same control")
        _write(receipt_path,receipt)
    try:
        replay=signed_contextual_economic_replay(rpc,fixture,original,selected["amount"],
            model=model,retain_receipt=retain,prior_signatures=seen,nonpositive_coverage_control=True)
    except SignedPrefixFailure as exc:
        if not receipt_path.exists():
            raise ValueError("fresh long-hop rejected prefix receipt not retained") from exc
        raw=receipt_path.read_bytes();packet=json.loads(raw)
        evidence=audit_economic_prefix(packet,fixture,original,selected["amount"])
        if evidence["signature"] in seen:
            raise ValueError("fresh long-hop prefix reuses original economic signature")
        result.update(status="SIGNED_PREFIX_REJECTED",receipt_sha256=hashlib.sha256(raw).hexdigest(),
                      rejection=evidence)
    except (ValueError,RuntimeError,KeyError,TypeError,OSError) as exc:
        if not receipt_path.exists():
            result.update(status="SIGNED_PREPARATION_BLOCKED",diagnostic=str(exc)[:450],error_class=type(exc).__name__)
        else:
            raw=receipt_path.read_bytes();receipt=json.loads(raw)
            if receipt.get("signed_atomic_simulation_verified") is True and receipt.get("rollback_failure_case_verified") is True:
                raise
            evidence=audit_economic_rejected_packet(receipt,fixture,original,selected["amount"])
            if evidence is not None and evidence["signature"] in seen:
                raise ValueError("fresh long-hop rejection reuses original economic signature")
            result.update(status="SIGNED_RECEIPT_NOT_ACCEPTED",receipt_sha256=hashlib.sha256(raw).hexdigest(),
                          rejection=evidence)
    else:
        result.update(status="INDEPENDENT_SIGNED_ROLLBACK_ACCEPTED",
            receipt_sha256=hashlib.sha256(receipt_path.read_bytes()).hexdigest(),replay=replay)
    _write(root/"coverage-result.json",result)
    return result


def audit_fresh_coverage_results(source_directory,results_directory,audit_directory,coverage_directory):
    from arb.meteora_dlmm_bin_quote import sdk_zero_output_step_scope
    from arb.whirlpool_ticks import sparse_zero_range_scope
    policy=retained_coverage_dlmm_policy(results_directory,audit_directory)
    orca=retained_coverage_orca_policy(results_directory,audit_directory)
    with sdk_zero_output_step_scope(policy is not None),sparse_zero_range_scope(orca is not None):
        return _audit_fresh_coverage_results(source_directory,results_directory,audit_directory,coverage_directory)


def _audit_fresh_coverage_results(source_directory,results_directory,audit_directory,coverage_directory):
    """Recompute source model and every retained acceptance/rejection independently."""
    from arb.blockzilla_multihop import audit_signed_core,reserve_receipt_signatures
    from arb.dlmm_offline_clock import audit_contextual_replay_clock
    from arb.m5_source_indicative_route_chain import compare_signed_time_models
    from arb.m5_signed_start_mint_economics import signed_net_economics,signed_priority_fee_sensitivity
    originals,binding,report,prior=fresh_coverage_inputs(source_directory,results_directory,audit_directory)
    root=Path(coverage_directory)
    selected={r["hops"]:r for r in binding["selection"]["selected"]}
    accepted=set();rejected=set();prefix=set();rows=[]
    def reserve(signature,group):
        if not isinstance(signature,str) or not signature or signature in prior|accepted|rejected|prefix:
            raise ValueError("fresh long-hop duplicate audited signature")
        group.add(signature)
    for h in (4,5,6):
        directory=root/("fresh-coverage-"+str(h))
        if json.loads((directory/"binding.json").read_text())!=binding:
            raise ValueError("fresh long-hop cross-job binding differs")
        r=json.loads((directory/"coverage-result.json").read_text())
        item=selected.get(h);status=r.get("status")
        if (r.get("hops")!=h or r.get("selected")!=item
                or r.get("excluded_from_positive_economic_inventory") is not True
                or any(r.get(k) is not False for k in (*SAFE,"net_profit_verified"))):
            raise ValueError("fresh long-hop result identity differs")
        receipt_path=directory/"signed-receipt.json"
        if item is None:
            if status!="NO_ELIGIBLE_COSTED_CONTROL" or receipt_path.exists() or r.get("receipt_sha256") is not None:
                raise ValueError("fresh long-hop missing eligibility promoted")
            rows.append({"hops":h,"status":status,**SAFE})
            continue
        original=originals[item["id"]]
        fixture=pinned_coverage_fixture(source_directory,original,item)
        model=selected_coverage_model(fixture,original,item)
        if json.loads((directory/"source-model.json").read_text())!=model:
            raise ValueError("fresh long-hop source model differs")
        row={"hops":h,"id":item["id"],"status":status,"source_slot":item["source_slot"],
             "amount":item["amount"],"source_fixture_sha256":item["fixture_sha256"],**SAFE}
        if status=="SIGNED_PREPARATION_BLOCKED":
            if receipt_path.exists() or r.get("receipt_sha256") is not None or not isinstance(r.get("error_class"),str):
                raise ValueError("fresh long-hop preparation block contains signed evidence")
            rows.append({**row,"diagnostic":r.get("diagnostic")})
            continue
        raw=receipt_path.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=r.get("receipt_sha256"):
            raise ValueError("fresh long-hop receipt digest differs")
        packet=json.loads(raw)
        row["receipt_sha256"]=r["receipt_sha256"]
        if status=="SIGNED_PREFIX_REJECTED":
            evidence=audit_economic_prefix(packet,fixture,original,item["amount"])
            if evidence!=r.get("rejection"):
                raise ValueError("fresh long-hop rejected prefix audit differs")
            reserve(evidence["signature"],prefix)
            row["rejection"]=evidence
        elif status=="SIGNED_RECEIPT_NOT_ACCEPTED":
            evidence=audit_economic_rejected_packet(packet,fixture,original,item["amount"])
            if evidence!=r.get("rejection"):
                raise ValueError("fresh long-hop rejected packet audit differs")
            if evidence is not None:
                reserve(evidence["signature"],rejected)
            row["rejection"]=evidence
        elif status=="INDEPENDENT_SIGNED_ROLLBACK_ACCEPTED":
            core=audit_signed_core(packet,fixture,original,item["amount"])
            clock=audit_contextual_replay_clock(fixture,packet)
            from arb.m5_source_indicative_route_chain import compare_campaign_signed_time_models
            comparison=compare_campaign_signed_time_models(fixture,packet,core,model)
            policy_options=({"native_pricing_policy":model["campaign_native_pricing_policy"]}
                            if model.get("campaign_native_pricing_policy") is not None else {})
            economics=signed_net_economics(packet,start_mint=original["start_mint"],
                source_slot=original["source_slot"],fixture=fixture,
                observed_unix=clock["signed_execution_clock"]["unix_timestamp"],**policy_options)
            sensitivity=signed_priority_fee_sensitivity(fixture,packet,core,**policy_options)
            match=core["positive_post_balances"][-1]==model["output_base_units"]
            replay=r["replay"]
            if (replay.get("nonpositive_coverage_control") is not True
                    or replay.get("excluded_from_positive_economic_inventory") is not True
                    or any(replay.get(k) is not False for k in (*SAFE,"net_profit_verified"))):
                raise ValueError("fresh long-hop replay promoted from control")
            for key,value in (("source_model",model),("signed_core",core),("clock_audit",clock),
                    ("source_execution_time_comparison",comparison),("signed_economics",economics),
                    ("priority_fee_sensitivity",sensitivity),("source_terminal_matches",match)):
                if replay.get(key)!=value:
                    raise ValueError("fresh long-hop independent acceptance differs: "+key)
            pair=set()
            reserve_receipt_signatures(packet,pair)
            for sig in pair:
                reserve(sig,accepted)
            if replay.get("packet_signatures")!=sorted(prior|pair):
                raise ValueError("fresh long-hop original packet binding differs")
            row.update(signed_terminal=core["positive_post_balances"][-1],source_terminal_matches=match,
                execution_leg_matches=comparison["all_execution_leg_outputs_match"],
                signed_economics=economics)
        else:
            raise ValueError("unsupported fresh long-hop result status")
        rows.append(row)
    count=sum(r["status"]=="INDEPENDENT_SIGNED_ROLLBACK_ACCEPTED" for r in rows)
    if len(accepted)!=2*count:
        raise ValueError("fresh long-hop accepted packet count differs")
    return {"status":"FRESH_LONG_HOP_COVERAGE_INDEPENDENTLY_RECHECKED",
        "binding":binding,"rows":rows,"independently_accepted":count,
        "packet_signatures":sorted(accepted),"rejected_packet_signatures":sorted(rejected),
        "rejected_prefix_packet_signatures":sorted(prefix),
        "distinct_new_packets":len(accepted|rejected|prefix),
        "source_terminal_matches":sum(r.get("source_terminal_matches") is True for r in rows),
        "excluded_from_primary_inventory":True,"excluded_from_positive_economic_inventory":True,
        "independent_svm_replay":False,"net_profit_verified":False,**SAFE}


def pinned_327_coverage_inputs(source_directory,prior_directory):
    """Pin source and original complete economic report before selection."""
    root=Path(source_directory);prior=Path(prior_directory)
    raw=(root/"economic-source-inventory.json").read_bytes()
    report_raw=(prior/"economic-offline-report.json").read_bytes()
    if (hashlib.sha256(raw).hexdigest()!=PRIMARY_327_SOURCE_SHA256
            or hashlib.sha256(report_raw).hexdigest()!=PRIMARY_327_REPORT_SHA256):
        raise ValueError("pinned 327 coverage source or report digest differs")
    inventory=json.loads(raw);report=json.loads(report_raw)
    captured=validate_source_inventory(inventory)
    if (report.get("source_inventory_sha256")!=PRIMARY_327_SOURCE_SHA256
            or report.get("candidate_inventory_sha256")!=inventory["candidate_inventory_sha256"]
            or report.get("ranked_positive")!=rank_positive(report["pricing_rows"])
            or any(report.get(k) is not False for k in (*SAFE,"net_profit_verified"))):
        raise ValueError("pinned coverage original economic report differs")
    originals={r["id"]:r for r in captured}
    for row in report["pricing_rows"]:
        original=originals.get(row["id"])
        if original is None or any(row.get(k)!=v for k,v in original.items()):
            raise ValueError("pinned coverage pricing row source differs")
    selection=select_nonpositive_coverage_controls(report["pricing_rows"])
    return originals,selection,report


def pinned_coverage_fixture(root,original,selected):
    from arb.source_snapshot_manifest import verify
    if (selected["id"]!=original["id"] or
            any(selected[k]!=original[k] for k in ("fixture_sha256","manifest_sha256","source_slot","start_mint","hops"))):
        raise ValueError("pinned coverage selection source identity differs")
    name=original["fixture"]
    if not isinstance(name,str) or Path(name).name!=name:
        raise ValueError("invalid coverage fixture name")
    raw=(Path(root)/name).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=selected["fixture_sha256"]:
        raise ValueError("pinned coverage fixture digest differs")
    f=json.loads(raw)
    verify(f)
    if (f["state_account_manifest_sha256"]!=selected["manifest_sha256"]
            or f["state_accounts_observed_slot"]!=selected["source_slot"]):
        raise ValueError("pinned coverage manifest differs")
    return f


def audit_pinned_327_coverage(source_directory,prior_directory,results_directory):
    """Independent cross-job replay audit without any signer or simulator RPC."""
    from arb.blockzilla_multihop import audit_signed_core,reserve_receipt_signatures
    from arb.dlmm_offline_clock import audit_contextual_replay_clock
    from arb.m5_source_indicative_route_chain import contextual_economic_model,compare_signed_time_models
    from arb.m5_signed_start_mint_economics import signed_net_economics,signed_priority_fee_sensitivity
    originals,selection,report=pinned_327_coverage_inputs(source_directory,prior_directory)
    if selection["missing_hop_counts"]:
        raise ValueError("pinned 327 long-hop selection incomplete")
    root=Path(results_directory)
    seen=set(report["packet_signatures"])
    prior_count=len(seen)
    rows=[]
    for item in selection["selected"]:
        h=item["hops"];rid=item["id"];original=originals[rid]
        f=pinned_coverage_fixture(source_directory,original,item)
        result_dir=root/("coverage-"+str(h))
        if json.loads((result_dir/"selection.json").read_text())!=selection:
            raise ValueError("signed coverage selection differs across jobs")
        recorded=json.loads((result_dir/"coverage-audit.json").read_text())
        model=contextual_economic_model(f,amount_in=item["amount"])
        if (recorded.get("source_model")!=model
                or recorded.get("id")!=rid or recorded.get("amount")!=item["amount"]
                or recorded.get("nonpositive_coverage_control") is not True
                or recorded.get("excluded_from_positive_economic_inventory") is not True
                or any(recorded.get(k) is not False for k in (*SAFE,"net_profit_verified"))
                or type(model.get("estimated_net_delta")) is not int or model["estimated_net_delta"]>0):
            raise ValueError("signed coverage model or control identity differs")
        receipt=json.loads((result_dir/"signed-receipt.json").read_text())
        core=audit_signed_core(receipt,f,original,item["amount"])
        clock=audit_contextual_replay_clock(f,receipt)
        comparison=compare_signed_time_models(f,receipt,core,model)
        economics=signed_net_economics(receipt,start_mint=original["start_mint"],
            source_slot=original["source_slot"],fixture=f,
            observed_unix=clock["signed_execution_clock"]["unix_timestamp"])
        sensitivity=signed_priority_fee_sensitivity(f,receipt,core)
        match=core["positive_post_balances"][-1]==model["output_base_units"]
        for key,value in (("signed_core",core),("clock_audit",clock),
                ("source_execution_time_comparison",comparison),("signed_economics",economics),
                ("priority_fee_sensitivity",sensitivity),("source_terminal_matches",match)):
            if recorded.get(key)!=value:
                raise ValueError("independent long-hop replay differs: "+key)
        reserve_receipt_signatures(receipt,seen)
        rows.append({"id":rid,"hops":h,"source_slot":original["source_slot"],
            "fixture_sha256":item["fixture_sha256"],"amount":item["amount"],
            "signed_terminal":core["positive_post_balances"][-1],
            "source_terminal_matches":match,"execution_leg_matches":comparison["all_execution_leg_outputs_match"],
            "signed_economics":economics,
            "receipt_sha256":hashlib.sha256((result_dir/"signed-receipt.json").read_bytes()).hexdigest(),
            "positive_signature":core["positive_signature"],"negative_signature":core["negative_signature"],**SAFE})
    if len(seen)!=prior_count+2*len(rows):
        raise ValueError("cross-job long-hop signed packet partition differs")
    return {"status":"PINNED_327_LONG_HOP_CONTROLS_INDEPENDENTLY_RECHECKED",
        "baseline_run":PRIMARY_327_COVERAGE_BASELINE,"selection":selection,"rows":rows,
        "independently_accepted":len(rows),"distinct_new_packets":len(seen)-prior_count,
        "distinct_packets_including_original_positive":len(seen),
        "source_terminal_matches":sum(r["source_terminal_matches"] for r in rows),
        "excluded_from_primary_inventory":True,"excluded_from_positive_economic_inventory":True,
        "fresh_source_capture":False,"independent_svm_replay":False,"net_profit_verified":False,**SAFE}


def campaign_native_parity_summary(attempts):
    """Count extended mode signed evidence separately from modeled net."""
    expanded=[a for a in attempts if a.get("campaign_native_pricing_policy") is not None]
    accepted=[a for a in expanded if a.get("status")=="INDEPENDENT_SIGNED_ROLLBACK_ACCEPTED"]
    matched=[a for a in accepted if a.get("source_signed_model_reconciliation",{}).get("terminal_delta")==0
        and a.get("source_signed_model_reconciliation",{}).get(
            "source_execution_time_comparison",{}).get("all_execution_leg_outputs_match") is True]
    return {"expanded_mode_attempts":len(expanded),"expanded_mode_signed_rollback_accepted":len(accepted),
        "expanded_mode_exact_native_parity":len(matched),"expanded_mode_positive_estimated_net_with_parity":sum(
            type(a.get("economics",{}).get("estimated_net_delta_start_mint_base_units")) is int
            and a["economics"]["estimated_net_delta_start_mint_base_units"]>0 for a in matched),
        "net_profit_verified":False,**SAFE}


def price_captured_route(fixture,original,*,optimize_positive=True,native_pricing_policy=None,
                         capacity_refinement=False,fee_acquisition=True):
    """Common source-native pricing stage for offline and read-only research.

    No RPC calls, signer, hydration or simulation. The caller authenticates
    fixture identity before entering; price errors remain explicit.
    """
    from arb.blockzilla_multihop import fixture_identity
    fixture_identity(fixture,original)
    if (fixture["state_accounts_observed_slot"]!=original["source_slot"]
            or fixture["state_account_manifest_sha256"]!=original["manifest_sha256"]
            or type(fee_acquisition) is not bool or any(original.get(k) is not False for k in SAFE)):
        raise ValueError("economic pricing source identity differs")
    f=fixture;r=original
    row = {**r,"size_plan":None,"net_profit_verified":False, **SAFE}
    try:
        row["size_grid"]=source_size_grid(f)
        row["size_plan"],refinement=economic_size_plan(f,row["size_grid"],
            optimize_positive=optimize_positive,native_pricing_policy=native_pricing_policy,
            capacity_refinement=capacity_refinement)
        if refinement is not None:
            row["size_refinement"]=refinement
    except (ValueError,RuntimeError,KeyError,TypeError,OSError,ArithmeticError) as exc:
        row["pricing_error_class"] = type(exc).__name__
    if fee_acquisition and row["size_plan"] is not None:
        scenario=economic_fee_acquisition_research(f,row["size_plan"])
        if scenario is not None:
            row["fee_acquisition_research"]=scenario
    return row


def offline(rpc, directory, *, pricing_seconds=900, signing_seconds=900, primary_rows=None,
            historical_baseline=False,native_pricing_policy=None,capacity_refinement=False,
            isolated_signing=False,dlmm_bin_policy=None,orca_sparse_policy=None):
    """Select explicit native bin arithmetic for the whole pricing/signing lifecycle."""
    from arb.meteora_dlmm_bin_quote import SDK_ZERO_OUTPUT_STEP_POLICY,sdk_zero_output_step_scope
    if dlmm_bin_policy not in (None,SDK_ZERO_OUTPUT_STEP_POLICY) or (historical_baseline and dlmm_bin_policy is not None):
        raise ValueError("invalid campaign DLMM bin policy")
    from arb.whirlpool_ticks import SPARSE_ZERO_RANGE_POLICY,sparse_zero_range_scope
    if orca_sparse_policy not in (None,SPARSE_ZERO_RANGE_POLICY) or (historical_baseline and orca_sparse_policy is not None):
        raise ValueError("invalid campaign Whirlpool sparse policy")
    with sdk_zero_output_step_scope(dlmm_bin_policy is not None),sparse_zero_range_scope(orca_sparse_policy is not None):
        return _offline(rpc,directory,pricing_seconds=pricing_seconds,signing_seconds=signing_seconds,
            primary_rows=primary_rows,historical_baseline=historical_baseline,
            native_pricing_policy=native_pricing_policy,capacity_refinement=capacity_refinement,
            isolated_signing=isolated_signing,dlmm_bin_policy=dlmm_bin_policy,orca_sparse_policy=orca_sparse_policy)


def _offline(rpc, directory, *, pricing_seconds, signing_seconds, primary_rows,
            historical_baseline,native_pricing_policy,capacity_refinement,
            isolated_signing,dlmm_bin_policy,orca_sparse_policy):
    import os
    from contextlib import nullcontext
    from arb.m5_offline_candidate_fork import POLICY as ISOLATED_SIGNING_POLICY,fresh_candidate_fork,audit_fork_attempt,OfflineForkLifecycleError
    if type(isolated_signing) is not bool or (isolated_signing and historical_baseline):
        raise ValueError("invalid isolated economic signing policy")
    from arb.m5_source_indicative_route_chain import FRESH_PUMP_FLAT_NATIVE_POLICY
    from arb.m5_source_indicative_route_chain import DUST_CAPACITY_REFINEMENT_POLICY,RANGE_CAPACITY_REFINEMENT_POLICY,EXACT_BOUNDARY_REFINEMENT_POLICY,OBSERVED_BOUNDARY_REFINEMENT_POLICY,DOWNSTREAM_BOUNDARY_REFINEMENT_POLICY
    if ((type(capacity_refinement) is not bool and capacity_refinement not in (DUST_CAPACITY_REFINEMENT_POLICY,RANGE_CAPACITY_REFINEMENT_POLICY,EXACT_BOUNDARY_REFINEMENT_POLICY,OBSERVED_BOUNDARY_REFINEMENT_POLICY,DOWNSTREAM_BOUNDARY_REFINEMENT_POLICY,UNPRICED_RECOVERY_POLICY))
            or native_pricing_policy not in (None,FRESH_PUMP_FLAT_NATIVE_POLICY)
            or (historical_baseline and (native_pricing_policy is not None or capacity_refinement))):
        raise ValueError("invalid fresh economic pricing policy")
    from arb.pumpswap_local_simulation import local_rpc_only
    from arb.m5_source_indicative_route_chain import primary_economic_size_plan
    from arb.next_ten_signed_atomic_offline import run_four_to_six_venue
    from arb.blockzilla_multihop import audit_signed_core, reserve_receipt_signatures
    from arb.dlmm_offline_clock import align_permissioned_dlmm_clock
    from arb.m5_signed_start_mint_economics import signed_net_economics
    from arb.next_ten_fork_pool_probe import contextual_pricing_clock
    local_rpc_only(rpc)
    if os.environ.get("SURFPOOL_EXPLICITLY_OFFLINE") != "1" or os.environ.get("SURFPOOL_DATASOURCE_RPC_URL"):
        raise ValueError("economic campaign requires isolated offline fork")
    if any(type(n) is not int or not 1 <= n <= 3600 for n in (pricing_seconds,signing_seconds)):
        raise ValueError("invalid economic offline runtime budgets")
    root = Path(directory)
    raw = (root/"economic-source-inventory.json").read_bytes()
    historical=historical_source_identity(raw,primary_rows,historical_baseline)
    source = json.loads(raw)
    captured = validate_source_inventory(source)
    validate_candidate_manifest(source,primary_rows)
    capture_journal=verify_capture_journal(root,source)
    rows = []; originals = {r["id"]:r for r in captured}
    if len(originals) != len(captured):
        raise ValueError("duplicate economic source candidate identity")
    deadline = time.monotonic()+pricing_seconds
    for r in captured:
        if time.monotonic() >= deadline:
            break
        f = _fixture(root,r,historical=True) if historical is not None else _fixture(root,r)
        row=price_captured_route(f,r,optimize_positive=historical is None,
            native_pricing_policy=native_pricing_policy,capacity_refinement=capacity_refinement)
        rows.append(row)
    ranked = rank_positive(rows)
    report = {"status":"ECONOMIC_CAMPAIGN_OFFLINE_RESEARCH_ONLY", "source_inventory_sha256":hashlib.sha256(raw).hexdigest(),
        "source_captured":len(captured),**pricing_coverage(captured,rows),
        "candidate_inventory_sha256":source["candidate_inventory_sha256"],
        "primary_exclusion_rechecked":primary_rows is not None,
        "positive_modeled_candidates":len(ranked),"ranked_positive":ranked,"pricing_rows":rows,
        "attempts":[],"excluded_from_primary_inventory":True,"net_profit_verified":False, **SAFE}
    if capture_journal is not None:
        report["capture_journal_audit"]=capture_journal
    if historical is None:
        report["economic_clock_policy"]=ECONOMIC_CLOCK_POLICY
        report["positive_peak_policy"]=PEAK_REFINEMENT_POLICY
        if native_pricing_policy is not None:
            report["native_pricing_policy"]=native_pricing_policy
        if capacity_refinement:
            from arb.m5_source_indicative_route_chain import DLMM_CAPACITY_REFINEMENT_POLICY
            report["capacity_refinement_policy"]=(DLMM_CAPACITY_REFINEMENT_POLICY
                if capacity_refinement is True else capacity_refinement)
    if dlmm_bin_policy is not None:
        report["dlmm_bin_policy"]=dlmm_bin_policy
    if orca_sparse_policy is not None:
        report["orca_sparse_policy"]=orca_sparse_policy
    report["priority_sensitivity_policy"]="NATIVE_TOTAL_FEE_REPRICING_V1"
    if isolated_signing:report["signing_fork_policy"]=ISOLATED_SIGNING_POLICY
    if historical is not None:
        report["historical_source_identity"]=historical
        if len(rows)!=len(captured):
            raise RuntimeError("historical economic replay pricing coverage incomplete")
    _write(root/"economic-offline-report.json",report)
    deadline = time.monotonic()+signing_seconds
    from arb.atomic_graph_coordinator import SignedPrefixFailure
    seen = set(); rejected_signatures=set(); prefix_signatures=set(); program_cache = {}
    fork_ids=set()
    for candidate in ranked:
        if time.monotonic() >= deadline:
            break
        r = originals[candidate["id"]]
        f = _fixture(root,r,historical=True) if historical is not None else _fixture(root,r)
        priced=next(x for x in rows if x["id"]==r["id"])
        grid=source_size_grid(f)
        if grid!=priced["size_grid"]:
            raise ValueError("economic source size grid differs on independent recomputation")
        recorded=priced["size_plan"]
        plan,refinement=economic_size_plan(f,grid,optimize_positive=historical is None,
            native_pricing_policy=native_pricing_policy,capacity_refinement=capacity_refinement)
        if plan!=recorded or refinement!=priced.get("size_refinement"):
            raise ValueError("economic size plan differs on independent recomputation")
        amount = candidate["amount"]
        attempt = {**candidate,"status":"SIGNED_PREPARATION_BLOCKED","net_profit_verified":False, **SAFE}
        try:
            options={}
            if historical is None:
                from arb.dlmm_offline_clock import select_contextual_signing_clock
                options["contextual_clock_selector"]=lambda: select_contextual_signing_clock(
                    rpc,f,attempt,economic_clock_selection)
            else:
                align_permissioned_dlmm_clock(rpc,f)
            # Never carry hydrated program or account state into a new fork.
            lifecycle=fresh_candidate_fork(rpc,r["id"],root/"candidate-fork-logs") if isolated_signing else nullcontext(None)
            with lifecycle as fork:
                if isolated_signing:
                    attempt["isolated_signing_fork"]=fork
                    def require_context():
                        if not select_contextual_signing_clock(rpc,f,attempt,economic_clock_selection):
                            raise ValueError("fresh candidate fork cannot reach retained contextual Clock")
                        return True
                    options["contextual_clock_selector"]=require_context
                receipt = run_four_to_six_venue(rpc,f,amount_in=amount,
                    program_cache={} if isolated_signing else program_cache,
                    ephemeral_source_registry=True,retain_audit_evidence=True,**options)
        except SignedPrefixFailure as exc:
            failure=audit_economic_prefix(exc.packet,f,r,amount)
            reserve_economic_rejected_signature(failure,seen|rejected_signatures,prefix_signatures)
            receipt_path=root/("receipt-"+r["id"]+".json")
            _write(receipt_path,exc.packet)
            attempt.update(status="SIGNED_PREFIX_REJECTED",receipt_sha256=hashlib.sha256(
                receipt_path.read_bytes()).hexdigest(),rejected_prefix_audit=failure)
        except OfflineForkLifecycleError:
            raise
        except (ValueError,RuntimeError,KeyError,TypeError,OSError) as exc:
            attempt["error_class"] = type(exc).__name__
            if isolated_signing:attempt["diagnostic"]=str(exc)[:450]
        else:
            receipt_path = root/("receipt-"+r["id"]+".json")
            _write(receipt_path,receipt)
            attempt["receipt_sha256"] = hashlib.sha256(receipt_path.read_bytes()).hexdigest()
            if receipt.get("signed_atomic_simulation_verified") is True and receipt.get("rollback_failure_case_verified") is True:
                # A runner acceptance that fails this independent audit is a
                # hard CI failure, not an ordinary candidate rejection.
                audit = audit_signed_core(receipt,f,r,amount)
                if historical is None:
                    verify_economic_clock_selection(f,attempt,receipt)
                reserve_receipt_signatures(receipt,seen)
                if seen&(rejected_signatures|prefix_signatures):
                    raise ValueError("economic accepted packet reuses rejected signature")
                clock = contextual_pricing_clock(f)
                policy_options=({"native_pricing_policy":candidate["campaign_native_pricing_policy"]}
                                if candidate.get("campaign_native_pricing_policy") is not None else {})
                economics = signed_net_economics(receipt,start_mint=r["start_mint"],source_slot=r["source_slot"],
                    fixture=f,observed_unix=clock["clock"]["unix_timestamp"] if clock else None,**policy_options)
                reconciliation=reconcile_economic_signed_model(f,receipt,audit,candidate,recorded)
                from arb.m5_signed_start_mint_economics import signed_priority_fee_sensitivity
                sensitivity=signed_priority_fee_sensitivity(f,receipt,audit,**policy_options)
                attempt.update(status="INDEPENDENT_SIGNED_ROLLBACK_ACCEPTED",audit=audit,economics=economics,
                    source_signed_model_reconciliation=reconciliation,
                    priority_fee_sensitivity=sensitivity)
            else:
                attempt["status"] = "SIGNED_RECEIPT_NOT_ACCEPTED"
                failure=audit_economic_rejected_packet(receipt,f,r,amount)
                reserve_economic_rejected_signature(failure,seen|prefix_signatures,rejected_signatures)
                attempt["rejected_packet_audit"]=failure
        if isolated_signing:audit_fork_attempt(attempt,f,fork_ids)
        report["attempts"].append(attempt)
        _write(root/"economic-offline-report.json",report)
    accepted = [a for a in report["attempts"] if a["status"]=="INDEPENDENT_SIGNED_ROLLBACK_ACCEPTED"]
    report.update(independently_accepted=len(accepted),distinct_packet_signatures=len(seen),
        packet_signatures=sorted(seen),rejected_packet_signatures=sorted(rejected_signatures),
        rejected_prefix_packet_signatures=sorted(prefix_signatures),
        unattempted_positive_candidates=len(ranked)-len(report["attempts"]),
        positive_estimated_net_accepted=sum(type(a["economics"]["estimated_net_delta_start_mint_base_units"]) is int
            and a["economics"]["estimated_net_delta_start_mint_base_units"]>0 for a in accepted))
    if native_pricing_policy is not None:
        report["extended_native_parity"]=campaign_native_parity_summary(report["attempts"])
    if len(seen) != 2*len(accepted):
        raise ValueError("economic campaign packet signature coverage mismatch")
    _write(root/"economic-offline-report.json",report)
    return report


def audit_economic_campaign(directory, *, primary_rows, results_directory=None,audit_seconds=1800,
                            historical_baseline=False):
    from arb.meteora_dlmm_bin_quote import SDK_ZERO_OUTPUT_STEP_POLICY,sdk_zero_output_step_scope
    results=Path(results_directory) if results_directory is not None else Path(directory)
    report=json.loads((results/"economic-offline-report.json").read_bytes())
    dlmm_bin_policy=report.get("dlmm_bin_policy")
    orca_sparse_policy=report.get("orca_sparse_policy")
    if dlmm_bin_policy not in (None,SDK_ZERO_OUTPUT_STEP_POLICY) or (historical_baseline and dlmm_bin_policy is not None):
        raise ValueError("invalid audited DLMM bin policy")
    from arb.whirlpool_ticks import SPARSE_ZERO_RANGE_POLICY,sparse_zero_range_scope
    if orca_sparse_policy not in (None,SPARSE_ZERO_RANGE_POLICY) or (historical_baseline and orca_sparse_policy is not None):
        raise ValueError("invalid campaign Whirlpool sparse policy")
    with sdk_zero_output_step_scope(dlmm_bin_policy is not None),sparse_zero_range_scope(orca_sparse_policy is not None):
        return _audit_economic_campaign(directory,primary_rows=primary_rows,
            results_directory=results_directory,audit_seconds=audit_seconds,
            historical_baseline=historical_baseline,dlmm_bin_policy=dlmm_bin_policy,orca_sparse_policy=orca_sparse_policy)


def _audit_economic_campaign(directory, *, primary_rows, results_directory,audit_seconds,
                            historical_baseline,dlmm_bin_policy,orca_sparse_policy):
    """Independent artifact recheck; no signer, network or simulator is used.

    Authenticate retained source identities, independently recompute every
    successful size plan, rank again and verify accepted packet/CPI/SPL and
    rollback evidence from the persisted receipts. An incomplete audit must
    fail the independent gate, not silently report zero profitable routes.
    """
    from arb.m5_source_indicative_route_chain import primary_economic_size_plan
    from arb.blockzilla_multihop import audit_signed_core,reserve_receipt_signatures
    from arb.m5_signed_start_mint_economics import signed_net_economics
    from arb.next_ten_fork_pool_probe import contextual_pricing_clock
    if type(audit_seconds) is not int or not 1<=audit_seconds<=3600:
        raise ValueError("invalid economic independent audit budget")
    root=Path(directory)
    results=Path(results_directory) if results_directory is not None else root
    source_raw=(root/"economic-source-inventory.json").read_bytes()
    report_raw=(results/"economic-offline-report.json").read_bytes()
    historical=historical_source_identity(source_raw,primary_rows,historical_baseline)
    source=json.loads(source_raw); report=json.loads(report_raw)
    if report.get("historical_source_identity")!=historical or report.get("dlmm_bin_policy")!=dlmm_bin_policy or report.get("orca_sparse_policy")!=orca_sparse_policy:
        raise ValueError("economic replay historical source or DLMM arithmetic identity differs")
    captured=validate_source_inventory(source)
    validate_candidate_manifest(source,primary_rows)
    capture_journal=verify_capture_journal(root,source)
    if report.get("capture_journal_audit")!=capture_journal:
        raise ValueError("economic independent capture journal differs")
    if (not isinstance(report,dict)
            or report.get("status")!="ECONOMIC_CAMPAIGN_OFFLINE_RESEARCH_ONLY"
            or report.get("source_inventory_sha256")!=hashlib.sha256(source_raw).hexdigest()
            or report.get("candidate_inventory_sha256")!=source["candidate_inventory_sha256"]
            or report.get("primary_exclusion_rechecked") is not True
            or report.get("excluded_from_primary_inventory") is not True
            or report.get("net_profit_verified") is not False
            or any(report.get(k) is not False for k in SAFE)
            or report.get("source_captured")!=len(captured)
            or not isinstance(report.get("pricing_rows"),list)
            or not isinstance(report.get("attempts"),list)):
        raise ValueError("invalid persisted economic campaign identity")
    from arb.m5_source_indicative_route_chain import FRESH_PUMP_FLAT_NATIVE_POLICY
    native_pricing_policy=report.get("native_pricing_policy")
    from arb.m5_source_indicative_route_chain import DLMM_CAPACITY_REFINEMENT_POLICY
    capacity_policy=report.get("capacity_refinement_policy")
    from arb.m5_source_indicative_route_chain import DUST_CAPACITY_REFINEMENT_POLICY,RANGE_CAPACITY_REFINEMENT_POLICY,EXACT_BOUNDARY_REFINEMENT_POLICY,OBSERVED_BOUNDARY_REFINEMENT_POLICY,DOWNSTREAM_BOUNDARY_REFINEMENT_POLICY
    if capacity_policy not in (None,DLMM_CAPACITY_REFINEMENT_POLICY,DUST_CAPACITY_REFINEMENT_POLICY,RANGE_CAPACITY_REFINEMENT_POLICY,EXACT_BOUNDARY_REFINEMENT_POLICY,OBSERVED_BOUNDARY_REFINEMENT_POLICY,DOWNSTREAM_BOUNDARY_REFINEMENT_POLICY,UNPRICED_RECOVERY_POLICY) or (historical is not None and capacity_policy is not None):
        raise ValueError("invalid audited DLMM capacity refinement policy")
    capacity_refinement=(capacity_policy if capacity_policy in
        (DUST_CAPACITY_REFINEMENT_POLICY,RANGE_CAPACITY_REFINEMENT_POLICY,EXACT_BOUNDARY_REFINEMENT_POLICY,OBSERVED_BOUNDARY_REFINEMENT_POLICY,DOWNSTREAM_BOUNDARY_REFINEMENT_POLICY,UNPRICED_RECOVERY_POLICY) else capacity_policy is not None)
    if native_pricing_policy not in (None,FRESH_PUMP_FLAT_NATIVE_POLICY) or (
            historical is not None and native_pricing_policy is not None):
        raise ValueError("invalid audited economic native pricing policy")
    from arb.m5_offline_candidate_fork import POLICY as ISOLATED_SIGNING_POLICY,audit_fork_attempt
    fork_policy=report.get("signing_fork_policy")
    if fork_policy not in (None,ISOLATED_SIGNING_POLICY) or (historical is not None and fork_policy is not None):
        raise ValueError("invalid audited economic signing fork policy")
    fork_ids=set()
    rows=report["pricing_rows"]; attempts=report["attempts"]
    if any(r.get("size_plan") is not None and r["size_plan"].get("native_pricing_policy")!=native_pricing_policy for r in rows):
        raise ValueError("economic grid pricing policy differs from campaign")
    if historical is not None and len(rows)!=len(captured):
        raise ValueError("historical economic replay pricing coverage incomplete")
    def load_fixture(row):
        return _fixture(root,row,historical=True) if historical is not None else _fixture(root,row)
    coverage=pricing_coverage(captured,rows)
    if any(report.get(k)!=v for k,v in coverage.items()):
        raise ValueError("economic persisted pricing coverage differs")
    deadline=time.monotonic()+audit_seconds
    def check_time():
        if time.monotonic()>=deadline:
            raise RuntimeError("economic independent artifact audit time budget exhausted")
    originals={r["id"]:r for r in captured}
    ranked=rank_positive(rows)
    if (report.get("ranked_positive")!=ranked or report.get("positive_modeled_candidates")!=len(ranked)
            or len(attempts)>len(ranked)
            or report.get("unattempted_positive_candidates")!=len(ranked)-len(attempts)):
        raise ValueError("economic persisted ranking or signed attempt coverage differs")
    for row,original in zip(rows,captured):
        if any(row.get(k)!=v for k,v in original.items()):
            raise ValueError("economic pricing row differs from captured source")
    # Validate every captured fixture, including those outside the pricing
    # deadline. Recompute all retained successful plans from their source bytes.
    checked=0;plans=0;blocked=0
    acquisition_research=[]
    fee_topology_counts=defaultdict(int)
    by_id={r["id"]:r for r in rows}
    for original in captured:
        check_time()
        f=load_fixture(original);checked+=1
        # Reopen the original topology record even for unpriced captures.
        fee_audit=(audit_historical_fee_partition(f) if historical is not None
                   else audit_economic_fee_topology(original,f))
        fee_topology_counts[fee_audit["status"]]+=1
        priced=by_id.get(original["id"])
        if priced is None:
            continue
        recorded=priced.get("size_plan")
        if recorded is None:
            blocked+=1
            if not isinstance(priced.get("pricing_error_class"),str):
                raise ValueError("economic blocked pricing lacks explicit error")
            if "size_grid" in priced and source_size_grid(f)!=priced["size_grid"]:
                raise ValueError("economic blocked pricing grid differs")
            if capacity_refinement in (OBSERVED_BOUNDARY_REFINEMENT_POLICY,DOWNSTREAM_BOUNDARY_REFINEMENT_POLICY,UNPRICED_RECOVERY_POLICY):
                rebuilt=price_captured_route(f,original,
                    optimize_positive=report.get("positive_peak_policy")==PEAK_REFINEMENT_POLICY,
                    native_pricing_policy=native_pricing_policy,capacity_refinement=capacity_refinement)
                if rebuilt!=priced:
                    raise ValueError("economic blocked V5 pricing does not reproduce independently")
            continue
        grid=source_size_grid(f)
        if grid!=priced.get("size_grid"):
            raise ValueError("economic independently derived size grid differs")
        plan,refinement=economic_size_plan(f,grid,
            optimize_positive=report.get("positive_peak_policy")==PEAK_REFINEMENT_POLICY,
            native_pricing_policy=native_pricing_policy,capacity_refinement=capacity_refinement)
        if plan!=recorded or refinement!=priced.get("size_refinement"):
            raise ValueError("economic independently recomputed native size plan differs")
        scenario=economic_fee_acquisition_research(f,plan)
        if scenario!=priced.get("fee_acquisition_research"):
            raise ValueError("economic fee acquisition scenario differs on independent recomputation")
        if scenario is not None:
            acquisition_research.append({"id":original["id"],"fixture_sha256":original["fixture_sha256"],
                "source_slot":original["source_slot"],"start_mint":original["start_mint"],**scenario})
        plans+=1
    seen=set();rejected_signatures=set();rejected_packet_evidence=[]
    prefix_signatures=set();prefix_evidence=[]
    accepted=[];receipt_names=set();rejected=0;preparation_blocked=0
    for attempt,candidate in zip(attempts,ranked):
        check_time()
        if (not isinstance(attempt,dict) or any(attempt.get(k)!=v for k,v in candidate.items())
                or attempt.get("net_profit_verified") is not False
                or any(attempt.get(k) is not False for k in SAFE)):
            raise ValueError("economic signed attempt differs from ranked candidate")
        rid=candidate["id"];original=originals[rid]
        if fork_policy is not None:audit_fork_attempt(attempt,load_fixture(original),fork_ids)
        elif "isolated_signing_fork" in attempt:raise ValueError("isolated fork evidence lacks campaign policy")
        name="receipt-"+rid+".json"
        if attempt.get("status")=="SIGNED_PREPARATION_BLOCKED":
            if (not isinstance(attempt.get("error_class"),str)
                    or any(k in attempt for k in ("receipt_sha256","audit","economics"))
                    or (results/name).exists()):
                raise ValueError("economic preparation blocker contains receipt claim")
            preparation_blocked+=1
            continue
        raw=(results/name).read_bytes();receipt_names.add(name)
        if hashlib.sha256(raw).hexdigest()!=attempt.get("receipt_sha256"):
            raise ValueError("economic retained signed receipt digest mismatch")
        receipt=json.loads(raw)
        if (not isinstance(receipt,dict) or any(receipt.get(k) is not False for k in SAFE)
                or receipt.get("state_accounts_observed_slot")!=original["source_slot"]
                or receipt.get("state_account_manifest_sha256")!=original["manifest_sha256"]):
            raise ValueError("economic retained receipt source or safety mismatch")
        runner_accepted=(receipt.get("signed_atomic_simulation_verified") is True
                         and receipt.get("rollback_failure_case_verified") is True)
        if attempt.get("status")=="SIGNED_PREFIX_REJECTED":
            if runner_accepted or "audit" in attempt or "economics" in attempt or "rejected_packet_audit" in attempt:
                raise ValueError("economic rejected prefix contains acceptance evidence")
            f=load_fixture(original)
            failure=audit_economic_prefix(receipt,f,original,candidate["amount"])
            if failure!=attempt.get("rejected_prefix_audit"):
                raise ValueError("economic rejected prefix audit differs on recomputation")
            reserve_economic_rejected_signature(failure,seen|rejected_signatures,prefix_signatures)
            prefix_evidence.append({"id":rid,"receipt_sha256":attempt["receipt_sha256"],**failure})
            continue
        if attempt.get("status")=="SIGNED_RECEIPT_NOT_ACCEPTED":
            if runner_accepted or "audit" in attempt or "economics" in attempt:
                raise ValueError("economic rejected attempt contains acceptance evidence")
            f=load_fixture(original)
            failure=audit_economic_rejected_packet(receipt,f,original,candidate["amount"])
            if failure!=attempt.get("rejected_packet_audit"):
                raise ValueError("economic rejected packet evidence differs on recomputation")
            reserve_economic_rejected_signature(failure,seen|prefix_signatures,rejected_signatures)
            if failure is not None:
                rejected_packet_evidence.append({"id":rid,"receipt_sha256":attempt["receipt_sha256"],**failure})
            rejected+=1
            continue
        if attempt.get("status")!="INDEPENDENT_SIGNED_ROLLBACK_ACCEPTED" or not runner_accepted:
            raise ValueError("economic invalid accepted attempt status")
        f=load_fixture(original)
        audit=audit_signed_core(receipt,f,original,candidate["amount"])
        if report.get("economic_clock_policy")==ECONOMIC_CLOCK_POLICY:
            verify_economic_clock_selection(f,attempt,receipt)
        elif "clock_selection" in attempt or "contextual_clock_replay" in receipt:
            raise ValueError("economic clock evidence lacks campaign policy")
        if audit!=attempt.get("audit"):
            raise ValueError("economic persisted signed audit differs")
        reserve_receipt_signatures(receipt,seen)
        if seen&(rejected_signatures|prefix_signatures):
            raise ValueError("economic accepted packet reuses rejected signature")
        clock=contextual_pricing_clock(f)
        policy_options=({"native_pricing_policy":candidate["campaign_native_pricing_policy"]}
                        if candidate.get("campaign_native_pricing_policy") is not None else {})
        economics=signed_net_economics(receipt,start_mint=original["start_mint"],
            source_slot=original["source_slot"],fixture=f,
            observed_unix=clock["clock"]["unix_timestamp"] if clock else None,**policy_options)
        if economics!=attempt.get("economics") or economics.get("net_profit_verified") is not False:
            raise ValueError("economic independently recomputed signed economics differ")
        reconciliation=reconcile_economic_signed_model(f,receipt,audit,candidate,by_id[rid]["size_plan"])
        if reconciliation!=attempt.get("source_signed_model_reconciliation"):
            raise ValueError("economic signed source model reconciliation differs")
        sensitivity=None
        if report.get("priority_sensitivity_policy")=="NATIVE_TOTAL_FEE_REPRICING_V1" and "priority_fee_sensitivity" not in attempt:
            raise ValueError("economic signed priority sensitivity missing")
        if "priority_fee_sensitivity" in attempt:
            from arb.m5_signed_start_mint_economics import signed_priority_fee_sensitivity
            sensitivity=signed_priority_fee_sensitivity(f,receipt,audit,**policy_options)
            if sensitivity!=attempt["priority_fee_sensitivity"]:
                raise ValueError("economic priority sensitivity differs on independent repricing")
        accepted.append({"id":rid,"source_slot":original["source_slot"],
                         "start_mint":original["start_mint"],"amount":candidate["amount"],
                         "receipt_sha256":attempt["receipt_sha256"],"economics":economics,
                         "source_signed_model_reconciliation":reconciliation,
                         **({"priority_fee_sensitivity":sensitivity} if sensitivity is not None else {}),**SAFE})
    if {p.name for p in results.glob("receipt-EC-*.json")}!=receipt_names:
        raise ValueError("economic retained signed receipt inventory differs")
    positive=sum(type(a["economics"]["estimated_net_delta_start_mint_base_units"]) is int
                 and a["economics"]["estimated_net_delta_start_mint_base_units"]>0 for a in accepted)
    if (report.get("independently_accepted")!=len(accepted)
            or report.get("distinct_packet_signatures")!=len(seen)
            or report.get("packet_signatures")!=sorted(seen)
            or report.get("rejected_packet_signatures",[])!=sorted(rejected_signatures)
            or report.get("rejected_prefix_packet_signatures",[])!=sorted(prefix_signatures)
            or report.get("positive_estimated_net_accepted")!=positive
            or len(seen)!=2*len(accepted)):
        raise ValueError("economic independent signed count or signature coverage differs")
    result={"status":"ECONOMIC_CAMPAIGN_ARTIFACTS_INDEPENDENTLY_RECHECKED",
        "source_inventory_sha256":hashlib.sha256(source_raw).hexdigest(),
        "offline_report_sha256":hashlib.sha256(report_raw).hexdigest(),
        "candidate_inventory_sha256":source["candidate_inventory_sha256"],
        "captured_fixtures_rechecked":checked,"size_plans_recomputed":plans,
        "fee_topology_status_counts":dict(sorted(fee_topology_counts.items())),
        "pricing_errors_not_recomputed":blocked,
        "fee_acquisition_research_rechecked":acquisition_research,
        "fee_acquisition_research_route_count":len(acquisition_research),
        "positive_modeled_candidates":len(ranked),"signed_attempts":len(attempts),
        "signed_preparation_blocked":preparation_blocked,"rejected_receipts_not_promoted":rejected,
        "independently_accepted":len(accepted),"positive_estimated_net_accepted":positive,
        "packet_signatures":sorted(seen),"accepted":accepted,
        "rejected_packet_signatures":sorted(rejected_signatures),
        "rejected_packet_evidence":rejected_packet_evidence,
        "rejected_prefix_packet_signatures":sorted(prefix_signatures),
        "rejected_prefix_packet_evidence":prefix_evidence,
        "signed_prefix_rejections":len(prefix_evidence),
        "independent_svm_replay":False,"net_profit_verified":False,**SAFE}
    if capture_journal is not None:
        result["capture_journal_audit"]=capture_journal
    if fork_policy is not None:
        result.update(signing_fork_policy=fork_policy,distinct_recorded_signing_forks=len(fork_ids),
            signing_process_identity_independently_attested=False)
    if native_pricing_policy is not None:
        result["native_pricing_policy"]=native_pricing_policy
        summary=campaign_native_parity_summary(attempts)
        if report.get("extended_native_parity")!=summary:
            raise ValueError("expanded native signed parity summary differs")
        result["extended_native_parity"]=summary
    if dlmm_bin_policy is not None:
        result["dlmm_bin_policy"]=dlmm_bin_policy
    if orca_sparse_policy is not None:
        result["orca_sparse_policy"]=orca_sparse_policy
    if capacity_refinement:
        result["capacity_refinement_policy"]=capacity_policy
    if historical is not None:
        result["historical_source_identity"]=historical
    _write(results/"economic-independent-audit.json",result)
    return result


HISTORICAL_EXPANDED_REPORT_SHA256="50f2d8760d45bf7dfa8dc0f81d75fcd2d669f1f05eb989628a8e53c622a36058"


def compare_economic_replay(previous_raw,current_raw,current_audit):
    """Bind a comparison to the exact earlier report and newly audited bytes.

    Changes to a native model can legitimately alter common size results.
    Report such changes rather than silently discarding or declaring them
    profitable. No different-source or different-mint comparison.
    """
    if hashlib.sha256(previous_raw).hexdigest()!=HISTORICAL_EXPANDED_REPORT_SHA256:
        raise ValueError("historical expanded pricing report digest differs")
    if (current_audit.get("status")!="ECONOMIC_CAMPAIGN_ARTIFACTS_INDEPENDENTLY_RECHECKED"
            or current_audit.get("offline_report_sha256")!=hashlib.sha256(current_raw).hexdigest()
            or any(current_audit.get(k) is not False for k in (*SAFE,"net_profit_verified","independent_svm_replay"))):
        raise ValueError("current independent pricing audit does not bind report")
    before=json.loads(previous_raw);after=json.loads(current_raw)
    for k in ("historical_source_identity","source_inventory_sha256","candidate_inventory_sha256",
              "source_captured"):
        if before.get(k)!=after.get(k):
            raise ValueError("historical economic comparison source differs")
    if (after.get("historical_source_identity")!=current_audit.get("historical_source_identity")
            or after.get("source_captured")!=current_audit.get("captured_fixtures_rechecked")
            or after.get("candidate_inventory_sha256")!=current_audit.get("candidate_inventory_sha256")
            or current_audit.get("source_inventory_sha256")!=after.get("source_inventory_sha256")):
        raise ValueError("historical economic comparison independent audit coverage differs")
    old=before["pricing_rows"];new=after["pricing_rows"]
    if len(old)!=after["source_captured"] or len(new)!=len(old):
        raise ValueError("historical comparison pricing coverage differs")
    if [r["id"] for r in old]!=[r["id"] for r in new]:
        raise ValueError("historical economic comparison route order differs")
    changed=[];added=[];unchanged=0;rows=[]
    def sample_key(s):
        return tuple(s[k] for k in ("status","output","gross","estimated_message_fee","estimated_net","reason"))
    def summarize(samples):
        return {"samples":len(samples),
            "complete":sum(s["status"]=="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY" for s in samples),
            "costed":sum(type(s["estimated_net"]) is int for s in samples),
            "gross_positive":sum(type(s["gross"]) is int and s["gross"]>0 for s in samples),
            "net_positive":sum(type(s["estimated_net"]) is int and s["estimated_net"]>0 for s in samples),
            "gross_positive_unknown_fee":sum(type(s["gross"]) is int and s["gross"]>0
                and s["estimated_message_fee"] is None for s in samples)}
    for a,b in zip(old,new):
        for k in ("id","fixture_sha256","manifest_sha256","source_slot","start_mint","legs","hops","size_grid"):
            if a.get(k)!=b.get(k):
                raise ValueError("historical comparison fixture or base grid differs")
        if not a.get("size_plan") or not b.get("size_plan"):
            raise ValueError("historical comparison requires retained pricing plans")
        if a["size_plan"]["pricing_clock"]!=b["size_plan"]["pricing_clock"]:
            raise ValueError("historical comparison source pricing clock differs")
        earlier={s["amount"]:s for s in a["size_plan"]["samples"]}
        later={s["amount"]:s for s in b["size_plan"]["samples"]}
        if (len(earlier)!=len(a["size_plan"]["samples"]) or len(later)!=len(b["size_plan"]["samples"])
                or not set(earlier)<=set(later)):
            raise ValueError("historical comparison lost original sample coverage")
        differences=[]
        for amount,s in earlier.items():
            t=later[amount]
            if sample_key(s)==sample_key(t):
                unchanged+=1
            else:
                differences.append({"amount":amount,"before":s,"after":t})
        extra=[later[n] for n in sorted(set(later)-set(earlier))]
        changed.extend({"id":a["id"],**s} for s in differences)
        added.extend({"id":a["id"],**s} for s in extra)
        rows.append({"id":a["id"],"start_mint":a["start_mint"],"source_slot":a["source_slot"],
            "fixture_sha256":a["fixture_sha256"],"before":summarize(list(earlier.values())),
            "after":summarize(list(later.values())),"additional":summarize(extra),
            "changed_common_samples":len(differences)})
    ranked=rank_positive(new)
    if (ranked!=after.get("ranked_positive") or len(ranked)!=current_audit.get("positive_modeled_candidates")
            or after.get("independently_accepted")!=current_audit.get("independently_accepted")
            or after.get("packet_signatures")!=current_audit.get("packet_signatures")):
        raise ValueError("historical comparison signed selection differs from independent audit")
    return {"status":"SAME_SOURCE_ECONOMIC_SAMPLE_COMPARISON_ONLY",
        "previous_report_sha256":HISTORICAL_EXPANDED_REPORT_SHA256,
        "current_report_sha256":current_audit["offline_report_sha256"],
        "source_inventory_sha256":after["source_inventory_sha256"],
        "unchanged_common_samples":unchanged,"changed_common_samples":len(changed),
        "additional_samples":summarize(added),"changed_samples":changed,
        "added_samples":added,"rows":rows,"ranked_positive":ranked,
        "independently_accepted":current_audit["independently_accepted"],
        "fresh_source_capture":False,"independent_svm_replay":False,"net_profit_verified":False,**SAFE}


def audit_signature_partition(primary_reports,economic_audit,coverage_audit=None):
    """Keep independently audited primary and economic packet sets disjoint.

    This is a cross-artifact identity check, not another execution claim.
    The primary shard and economic auditors separately decode raw packets.
    """
    if (not isinstance(primary_reports,list) or len(primary_reports)!=10
            or any(not isinstance(r,dict) or type(r.get("shard")) is not int for r in primary_reports)
            or {r["shard"] for r in primary_reports}!=set(range(10))):
        raise ValueError("missing or duplicate primary signature shards")
    if (not isinstance(economic_audit,dict)
            or economic_audit.get("status")!="ECONOMIC_CAMPAIGN_ARTIFACTS_INDEPENDENTLY_RECHECKED"
            or any(economic_audit.get(k) is not False for k in (*SAFE,"net_profit_verified","independent_svm_replay"))):
        raise ValueError("independent economic acceptance artifact required")
    def signatures(items,expected=None):
        if (not isinstance(items,list) or any(not isinstance(s,str) or not s for s in items)
                or len(items)!=len(set(items)) or (expected is not None and len(items)!=expected)):
            raise ValueError("invalid or duplicate audited signature inventory")
        return set(items)
    accepted=set();rejected=set();terminal=set();prefix=set()
    for report in primary_reports:
        count=report.get("verified")
        if type(count) is not int or not 0<=count<=14 or report.get("independently_audited")!=count:
            raise ValueError("primary independently audited count differs")
        a=signatures(report.get("distinct_packet_signatures"),2*count)
        r=signatures(report.get("distinct_rejected_retry_packet_signatures"))
        t=signatures(report.get("distinct_final_rejected_packet_signatures",[]))
        p=signatures(report.get("distinct_rejected_prefix_packet_signatures",[]))
        if a&r or (a|r)&t or (a|r|t)&p or (accepted|rejected|terminal|prefix)&(a|r|t|p):
            raise ValueError("duplicate packet between primary audit shards")
        accepted.update(a);rejected.update(r);terminal.update(t);prefix.update(p)
    count=economic_audit.get("independently_accepted")
    if type(count) is not int or count<0:
        raise ValueError("invalid independent economic accepted count")
    economic=signatures(economic_audit.get("packet_signatures"),2*count)
    economic_rejected=signatures(economic_audit.get("rejected_packet_signatures",[]))
    economic_prefix=signatures(economic_audit.get("rejected_prefix_packet_signatures",[]))
    if economic&economic_rejected or (economic|economic_rejected)&economic_prefix:
        raise ValueError("economic accepted or rejected packet reuses rejected signature")
    if (economic|economic_rejected|economic_prefix)&(accepted|rejected|terminal|prefix):
        raise ValueError("economic packet reuses primary signature")
    extra={}
    all_packets=accepted|rejected|terminal|prefix|economic|economic_rejected|economic_prefix
    if coverage_audit is not None:
        if (coverage_audit.get("status")!="FRESH_LONG_HOP_COVERAGE_INDEPENDENTLY_RECHECKED"
                or coverage_audit.get("excluded_from_primary_inventory") is not True
                or coverage_audit.get("excluded_from_positive_economic_inventory") is not True
                or any(coverage_audit.get(k) is not False for k in (*SAFE,"net_profit_verified","independent_svm_replay"))
                or coverage_audit.get("binding",{}).get("offline_report_sha256")!=economic_audit.get("offline_report_sha256")
                or coverage_audit.get("binding",{}).get("source_inventory_sha256")!=economic_audit.get("source_inventory_sha256")):
            raise ValueError("fresh coverage independent audit binding differs")
        count=coverage_audit.get("independently_accepted")
        if type(count) is not int or not 0<=count<=3:
            raise ValueError("invalid fresh coverage acceptance count")
        ca=signatures(coverage_audit.get("packet_signatures"),2*count)
        cr=signatures(coverage_audit.get("rejected_packet_signatures"))
        cp=signatures(coverage_audit.get("rejected_prefix_packet_signatures"))
        if ca&cr or (ca|cr)&cp or all_packets&(ca|cr|cp):
            raise ValueError("fresh coverage packet reuses primary or economic signature")
        if coverage_audit.get("distinct_new_packets")!=len(ca|cr|cp):
            raise ValueError("fresh coverage packet partition count differs")
        all_packets|=ca|cr|cp
        extra={"fresh_long_hop_accepted_packet_count":len(ca),
            "fresh_long_hop_rejected_packet_count":len(cr),
            "fresh_long_hop_rejected_prefix_packet_count":len(cp),
            "fresh_long_hop_controls_counted_separately":True}
    return {"status":"PRIMARY_AND_ECONOMIC_SIGNATURE_PARTITION_RECHECKED",
        "primary_accepted_packet_count":len(accepted),"primary_rejected_retry_packet_count":len(rejected),
        "primary_final_rejected_packet_count":len(terminal),
        "primary_rejected_prefix_packet_count":len(prefix),
        "economic_accepted_packet_count":len(economic),
        "economic_rejected_packet_count":len(economic_rejected),
        "economic_rejected_prefix_packet_count":len(economic_prefix),
        "distinct_audited_packet_count":len(all_packets),**extra,
        "primary_and_economic_routes_counted_separately":True,
        "independent_svm_replay":False,"net_profit_verified":False,**SAFE}

