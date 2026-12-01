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
            or len(amounts)>42 or amounts!=sorted(set(amounts))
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


def economic_size_plan(fixture,grid,*,optimize_positive=False,native_pricing_policy=None,
                       capacity_refinement=False):
    """Reuse only decoded source rows; all amounts still use native models."""
    if type(optimize_positive) is not bool or type(capacity_refinement) is not bool:
        raise ValueError("explicit economic refinement policies required")
    from arb.fixture_quote_execution_pipeline import fixture_decode_scope
    with fixture_decode_scope(fixture):
        return _economic_size_plan(fixture,grid,optimize_positive=optimize_positive,
            native_pricing_policy=native_pricing_policy,capacity_refinement=capacity_refinement)


def _economic_size_plan(fixture,grid,*,optimize_positive=False,native_pricing_policy=None,
                        capacity_refinement=False):
    from arb.m5_source_indicative_route_chain import primary_economic_size_plan,FRESH_PUMP_FLAT_NATIVE_POLICY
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
    if capacity_refinement:
        from arb.m5_source_indicative_route_chain import source_dlmm_capacity_refinement
        capacity=source_dlmm_capacity_refinement(fixture,plan["samples"],
            upper=grid["additional_size_bound_base_units"],native_pricing_policy=native_pricing_policy)
        amounts=capacity["additional_amounts"]
        if capacity["eligible_blocked_legs"]:
            meta["dlmm_capacity_refinement"]=capacity
        if amounts:
            refined=primary_economic_size_plan(fixture,amount_in=BASE,amounts=sorted({BASE,*amounts}),
                retain_blocked_prefix=True,**options)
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
    return plan,meta if extras or rounds or "dlmm_capacity_refinement" in meta else None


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
        from arb.m5_source_indicative_route_chain import DLMM_CAPACITY_REFINEMENT_POLICY
        amounts=capacity.get("additional_amounts");legs=capacity.get("legs")
        if (capacity.get("policy")!=DLMM_CAPACITY_REFINEMENT_POLICY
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
    for proposal in rounds:
        prior=[s for s in samples if s["amount"] in known]
        if (not isinstance(proposal,dict) or len(prior)!=len(known)
                or proposal!=positive_peak_proposal(prior,row["size_grid"]["additional_size_bound_base_units"])):
            raise ValueError("economic positive peak refinement differs")
        known.update(proposal["additional_amounts"])
    if rounds:
        expected["positive_peak_rounds"]=rounds
    if meta!=expected or (not expected["additional_amounts"] and not rounds and capacity is None):
        raise ValueError("economic refinement selection differs")
    return sorted(known)


def identity(legs):
    return tuple((l["venue"], l["pool"], l["input"], l["output"]) for l in legs)


def primary_identity(row):
    return tuple((v, p, row["mints"][i], row["mints"][i+1])
                 for i, (v, p) in enumerate(zip(row["venues"], row["pools"])))


DIVERSE_CAPTURE_ORDER="WSOL_THEN_START_ROUNDS_BALANCED_FIRST_VENUE_AND_DIRECTION_V1"


def diverse_capture_order(routes,primary_rows):
    """Schedule the sampled topology, not price or profitability predictions.

    Keep all candidates. Preserve direct-WSOL priority and interleave hop
    lengths, but within each length visit each start before its next route.
    Balance first-leg venue representation and reduce repeated directed
    pool coverage before repeating already observed route combinations.
    The independent auditor can reconstruct this order without RPC.
    """
    from collections import Counter
    known={r["mints"][0] for r in primary_rows}
    groups={h:defaultdict(list) for h in range(2,7)}
    directions={}
    cycles={}
    for route in routes:
        key=identity(route["legs"])
        if key in directions:
            raise ValueError("duplicate economic diversity schedule route")
        directions[key]=frozenset(key)
        cycles[key]=min(key[i:]+key[:i] for i in range(len(key)))
        groups[route["hops"]][route["start_mint"]].append(route)
    first_venues=Counter()
    used_directions=Counter()
    used_cycles=Counter()
    selected=[]
    def score(route):
        key=identity(route["legs"])
        return (route["start_mint"] in known,
                first_venues[key[0][0]],
                used_cycles[cycles[key]],
                sum(used_directions[d]>0 for d in directions[key]),
                sum(used_directions[d] for d in directions[key]),
                key)
    def take(route):
        key=identity(route["legs"])
        first_venues[key[0][0]]+=1
        used_cycles[cycles[key]]+=1
        used_directions.update(directions[key])
        selected.append(route)
    for direct in (True,False):
        phase={h:{mint:list(rows) for mint,rows in by_start.items()
                    if (mint==WSOL)==direct}
               for h,by_start in groups.items()}
        while any(phase.values()):
            pending={h:set(by_start) for h,by_start in phase.items()}
            while any(pending.values()):
                for h in range(2,7):
                    if not pending[h]:
                        continue
                    # Each anchor competes using its best remaining route.
                    # Only the chosen anchor is removed for this round.
                    best=min((r for mint in pending[h] for r in phase[h][mint]),key=score)
                    mint=best["start_mint"]
                    pending[h].remove(mint)
                    phase[h][mint].remove(best)
                    if not phase[h][mint]:
                        del phase[h][mint]
                    take(best)
    if len(selected)!=len(routes):
        raise ValueError("economic diversity schedule lost candidate routes")
    return selected


def candidate_routes(pools, primary_rows, *, search, anchors, deadline, now=time.monotonic,
                     diversify_capture=False,hop_counts=None):
    """Share all eligible pools; independent bounded searches per anchor/length."""
    if hop_counts is None:
        selected_hops=tuple(range(2,7))
    elif (not isinstance(hop_counts,(list,tuple)) or not hop_counts
            or any(type(h) is not int or not 2<=h<=6 for h in hop_counts)
            or len(set(hop_counts))!=len(hop_counts)):
        raise ValueError("invalid economic hop partition")
    else:
        selected_hops=tuple(sorted(hop_counts))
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
        maximum_pools=None, per_anchor=True)) for h in selected_hops} if anchors else {}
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
    if diversify_capture:
        selected=diverse_capture_order(selected,primary_rows)
    return selected, {"per_length": stats, "search_time_exhausted": bool(streams),
        "search_anchor_order":"WSOL_THEN_NONPRIMARY_THEN_CANONICAL_MINT",
        "capture_order":DIVERSE_CAPTURE_ORDER if diversify_capture else
            "ALL_SAMPLED_WSOL_THEN_ROUND_ROBIN_OTHER_STARTS_INTERLEAVE_LENGTHS",
        "primary_routes_excluded": len(excluded), "candidate_pool_count_limit": None,
        "per_anchor_cycle_sample": 4, "per_anchor_edge_visit_budget": 10000,
        **({"requested_hops":list(selected_hops)} if hop_counts is not None else {}),**SAFE}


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


def select_nonpositive_coverage_controls(rows,*,allow_uncosted_negative_gross=False):
    """Select one control per 4–6 hop count without comparing mint-valued net.

    All original pricing rows must first satisfy the ordinary independent
    grid arithmetic/ranking boundary. Positive routes are excluded entirely.
    Each eligible route contributes a single existing costed sample nearest
    its own historical BASE input (not a cross-token notion of capital).
    Try all six hop orders to diversify coverage greedily, with stable ties.
    """
    from itertools import permutations
    if type(allow_uncosted_negative_gross) is not bool:
        raise ValueError("explicit uncosted control policy required")
    positives={r["id"] for r in rank_positive(rows)}
    by_hops={h:[] for h in (4,5,6)}
    uncosted_by_hops={h:[] for h in by_hops}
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
        uncosted=False
        if not samples and allow_uncosted_negative_gross:
            samples=[s for s in row["size_plan"]["samples"]
                if s["status"]=="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
                and s.get("estimated_net") is None and s.get("estimated_message_fee") is None
                and type(s.get("gross")) is int and s["gross"]<=0
                and s["output"]-s["amount"]==s["gross"]]
            uncosted=bool(samples)
        if not samples:
            continue
        sample=min(samples,key=lambda s:(abs(s["amount"]-BASE),s["amount"]))
        target=uncosted_by_hops if uncosted else by_hops
        target[hops].append({"id":row["id"],"hops":hops,"source_slot":row["source_slot"],
            "fixture_sha256":row["fixture_sha256"],"manifest_sha256":row["manifest_sha256"],
            "start_mint":row["start_mint"],"amount":sample["amount"],
            "original_output":sample["output"],"original_modeled_net":sample["estimated_net"],
            **({"uncosted_negative_gross":True,"original_modeled_gross":sample["gross"]}
               if uncosted else {}),
            **({"campaign_native_pricing_policy":sample["campaign_native_pricing_policy"]}
               if sample.get("campaign_native_pricing_policy") is not None else {}),
            "venues":sorted({l["venue"] for l in legs}),"pools":sorted(l["pool"] for l in legs),
            "positive_economic_candidate":False,"net_profit_verified":False,**SAFE})
    if allow_uncosted_negative_gross:
        for h in by_hops:
            if not by_hops[h]:
                by_hops[h]=uncosted_by_hops[h]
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
            chosen.append(min(by_hops[h],key=score))
        selected=sorted(chosen,key=lambda c:c["hops"])
        venues,pools,mints=coverage(selected)
        orders.append(((-len(venues),-len(mints),-len(pools),
                        tuple(c["id"] for c in selected)),selected))
    selected=min(orders,key=lambda x:x[0])[1] if orders else []
    venues,pools,mints=coverage(selected)
    return {"status":"SEPARATE_NONPOSITIVE_SIGNED_COVERAGE_SELECTION",
        "policy":COVERAGE_CONTROL_POLICY,
        **({"uncosted_negative_gross_fallback":True,
            "uncosted_eligible_counts_by_hops":{str(h):len(uncosted_by_hops[h]) for h in uncosted_by_hops}}
           if allow_uncosted_negative_gross else {}),
        "eligible_counts_by_hops":{str(h):len(by_hops[h]) for h in by_hops},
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
    report.update(source_captured=captured,unattempted_candidates=report["candidate_count"]-attempted,
        stop_reason=("TIME_BUDGET_REACHED" if attempted<report["candidate_count"]
            else "CANDIDATES_EXHAUSTED") if completed else "SOURCE_CAPTURE_IN_PROGRESS",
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


def validate_candidate_manifest(source, primary_rows=None):
    rows=source.get("candidate_routes")
    canonical,checksum=candidate_manifest(rows)
    if (rows!=canonical or source.get("candidate_inventory_sha256")!=checksum
            or source.get("candidate_count")!=len(canonical)):
        raise ValueError("economic candidate inventory digest or identity mismatch")
    search=source.get("search",{})
    lengths=search.get("per_length",{})
    if set(lengths)!={str(h) for h in range(2,7)} or any(
            type(lengths[str(h)].get("routes")) is not int or
            lengths[str(h)]["routes"]!=sum(r["hops"]==h for r in canonical)
            for h in range(2,7)):
        raise ValueError("economic candidate length coverage mismatch")
    requested=search.get("requested_hops")
    if requested is not None and (not isinstance(requested,list) or not requested
            or any(type(h) is not int or not 2<=h<=6 for h in requested)
            or requested!=sorted(set(requested)) or any(r["hops"] not in requested for r in canonical)
            or any(lengths[str(h)]["anchors_searched"]!=0 for h in range(2,7) if h not in requested)):
        raise ValueError("economic source hop partition differs")
    if primary_rows is not None:
        if not isinstance(primary_rows,list):
            raise ValueError("invalid original primary inventory")
        excluded={primary_identity(r) for r in primary_rows}
        if len(excluded)!=len(primary_rows) or search.get("primary_routes_excluded")!=len(excluded):
            raise ValueError("economic primary exclusion coverage mismatch")
        if any(identity(r["legs"]) in excluded for r in canonical):
            raise ValueError("economic candidate duplicates original primary control")
        if search.get("capture_order")==DIVERSE_CAPTURE_ORDER:
            reordered=diverse_capture_order(canonical,primary_rows)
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



def prepare(rpc, directory, readiness, primary_rows, *, seconds=720,workers=1,hop_counts=None):
    from arb.m5_connectivity_discovery import topology
    from arb.m5_fee_conversion_paths import FeeConversionIndex
    from arb.m5_four_to_six_source_capture import capture, capture_with_context_refresh
    from arb.m5_seven_venue_route_scan import ORDER
    from arb.opportunity_graph import cycles
    from arb.pumpswap_local_simulation import local_rpc_only
    local_rpc_only(rpc)
    if type(seconds) is not int or not 60 <= seconds <= (7200 if hop_counts is not None else 1800):
        raise ValueError("invalid economic capture runtime budget")
    if type(workers) is not int or not 1<=workers<=4:
        raise ValueError("invalid economic source worker count")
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
    routes, search_report = candidate_routes(pools,primary_rows,search=cycles,
        anchors=sorted(lengths),deadline=start+seconds/4,diversify_capture=True,
        **({"hop_counts":hop_counts} if hop_counts is not None else {}))
    index = FeeConversionIndex(pools)
    graph = {"status":"SOURCE_AUTHENTICATED_ROUTE_DISCOVERY_ONLY", "routes":routes,
        "full_pool_discovery":{"pool_count_limit":None},
        "reuse_authenticated_preliminary_headers":True,
        "canonical_orca_tick_arrays":True, **SAFE}
    if hop_counts is not None:
        from arb.m5_four_to_six_source_capture import CLOCK_RECAPTURE_POLICY
        graph["clock_recapture_policy"]=CLOCK_RECAPTURE_POLICY
    if readiness.get("timestamp_research_admission_policy") is not None:
        if readiness["timestamp_research_admission_policy"]!="SOURCE_ELIGIBLE_CONTEXTUAL_CAPTURE_REQUIRED_V1":
            raise ValueError("unknown timestamp research discovery policy")
        graph["timestamp_research_admission_policy"]=readiness["timestamp_research_admission_policy"]
    candidate_rows,candidate_checksum=candidate_manifest(routes)
    report = {"status":"ECONOMIC_SOURCE_RESEARCH_ONLY", "source_pool_count":len(pools),
        "source_runtime_budget_seconds":seconds,"search":search_report,"candidate_count":len(routes),
        "candidate_routes":candidate_rows,"candidate_inventory_sha256":candidate_checksum,
        "excluded_from_primary_inventory":True,"routes":[], **SAFE}
    report["capture_workers"]=workers
    report["capture_schedule"]="BOUNDED_ROLLING_WINDOW_WORKER_LOCAL_PREFLIGHT_V2"
    report["source_capture_checkpoint_interval"]=16
    capture_inventory_checkpoint(root,report,completed=False,elapsed=time.monotonic()-start)
    def capture_one(i,cache):
        route=routes[i]
        row={**candidate_rows[i],"status":"SOURCE_CAPTURE_BLOCKED"}
        name=row["fixture"]
        # Each thread owns its route entry and fixture file. Fee candidates
        # are computed by the coordinator before submission, not by shared
        # mutable graph indexes inside workers.
        row["fee_conversion_path_candidates"]=route["fee_conversion_path_candidates"]
        partial=root/("."+name+".partial")
        try:
            refresh={}
            captured=capture_with_context_refresh(capture,rpc,graph,i,partial,
                venue_cache=cache,refresh_evidence=refresh,capture_context_clock=True,allow_sparse_orca=True)
            raw=partial.read_bytes()
            fixture=json.loads(raw)
            row.update(status="SOURCE_CAPTURED",source_slot=captured["source_slot"],
                fixture_sha256=hashlib.sha256(raw).hexdigest(),
                manifest_sha256=fixture["state_account_manifest_sha256"],source_context_refresh=refresh)
            partial.replace(root/name)
        except (ValueError,RuntimeError,KeyError,TypeError,OSError) as exc:
            row.update(status="SOURCE_CAPTURE_BLOCKED",error_class=type(exc).__name__,diagnostic=str(exc)[:400])
            for k in ("source_slot","fixture_sha256","manifest_sha256","source_context_refresh"):
                row.pop(k,None)
        finally:
            partial.unlink(missing_ok=True)
        return row
    from threading import Lock
    index_lock=Lock()
    def work(i,cache):
        route=routes[i]
        with index_lock:
            route["fee_conversion_path_candidates"]=index.candidates(route["start_mint"],route["legs"],diverse=True)
        return capture_one(i,cache)
    checkpoint=0
    journal=root/"economic-source-attempts.jsonl"
    with journal.open("w") as stream:
        for batch in ordered_capture_batches(len(routes),workers=workers,deadline=deadline,work=work):
            for row in batch:
                if row["id"]!=candidate_rows[len(report["routes"])]["id"]:
                    raise ValueError("economic capture completion order differs")
                report["routes"].append(row)
                stream.write(json.dumps(row,sort_keys=True,separators=(",",":"))+"\n")
            stream.flush()
            if len(report["routes"])-checkpoint>=report["source_capture_checkpoint_interval"]:
                capture_inventory_checkpoint(root,report,completed=False,elapsed=time.monotonic()-start)
                checkpoint=len(report["routes"])
    report["capture_journal_sha256"]=hashlib.sha256(journal.read_bytes()).hexdigest()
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
    if plan.get("sample_policy")!="DIRECT_EXTERNAL_TWO_LEG_DIVERSITY_V1":
        raise ValueError("economic original fee topology policy differs")
    paths=plan.get("paths")
    if (not isinstance(paths,list) or any(not isinstance(p,dict) for p in paths)
            or type(plan.get("direct_candidate_count")) is not int
            or type(plan.get("two_leg_candidate_count")) is not int
            or min(plan["direct_candidate_count"],plan["two_leg_candidate_count"])<0
            or plan.get("candidate_count")!=plan["direct_candidate_count"]+plan["two_leg_candidate_count"]
            or type(plan.get("candidate_sample_limit")) is not int
            or not 1<=plan["candidate_sample_limit"]<=16
            or len(paths)!=min(plan["candidate_sample_limit"],plan["candidate_count"])
            or plan.get("candidate_sample_truncated") is not (plan["candidate_count"]>len(paths))):
        raise ValueError("economic original fee topology sample coverage differs")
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
    if historical:
        audit_historical_fee_partition(f)
    else:
        audit_economic_fee_topology(row,f)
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
    return {"status":"ECONOMIC_CAPTURE_JOURNAL_RECHECKED",
        "journal_sha256":claimed,"attempts":len(lines),"captured":len(expected),
        "workers":source["capture_workers"],"independent_svm_replay":False,**SAFE}


def validate_source_inventory(source):
    """Require completed capture coverage before supplemental pricing."""
    if (not isinstance(source,dict) or source.get("status") != "ECONOMIC_SOURCE_RESEARCH_ONLY"
            or source.get("excluded_from_primary_inventory") is not True
            or any(source.get(k) is not False for k in SAFE)
            or not isinstance(source.get("routes"),list)
            or type(source.get("candidate_count")) is not int
            or source["candidate_count"] < len(source["routes"])
            or source.get("unattempted_candidates") != source["candidate_count"]-len(source["routes"])
            or source.get("stop_reason") != ("TIME_BUDGET_REACHED" if source["unattempted_candidates"]
                else "CANDIDATES_EXHAUSTED")):
        raise ValueError("incomplete economic source inventory")
    captured = []
    for i,r in enumerate(source["routes"]):
        if (r.get("id") != "EC-%05d" % i or r.get("fixture") != "economic-source-%05d.json" % i
                or any(r.get(k) is not False for k in SAFE)
                or r.get("status") not in ("SOURCE_CAPTURED","SOURCE_CAPTURE_BLOCKED")):
            raise ValueError("invalid economic source candidate inventory")
        if r["status"] == "SOURCE_CAPTURED":
            if (type(r.get("source_slot")) is not int or r["source_slot"] < 0
                    or any(not isinstance(r.get(k),str) or len(r[k]) != 64
                           for k in ("fixture_sha256","manifest_sha256"))):
                raise ValueError("invalid captured economic source identity")
            captured.append(r)
    if source.get("source_captured") != len(captured):
        raise ValueError("economic source captured count mismatch")
    return captured


ACCOUNT_LOCK_AUDIT_POLICY="SOURCE_BOUND_ACCOUNT_LOCK_REJECTIONS_V1"


def audit_economic_account_lock(receipt,fixture,original,amount):
    from arb.blockzilla_multihop import audit_account_lock_rejection
    from arb.source_snapshot_manifest import verify
    verify(fixture)
    if (fixture["state_account_manifest_sha256"]!=original["manifest_sha256"]
            or fixture["state_accounts_observed_slot"]!=original["source_slot"]
            or type(amount) is not int or not 0<amount<2**64
            or any(original.get(k) is not False for k in SAFE)):
        raise ValueError("economic account lock rejection source differs")
    evidence=audit_account_lock_rejection(receipt,fixture,original,amount)
    signature=receipt.get("signed_transaction_signature")
    if not isinstance(signature,str) or not signature:
        raise ValueError("economic account lock rejection signature missing")
    return {**evidence,"status":"ECONOMIC_ACCOUNT_LOCK_PACKET_RECHECKED",
        "signature":signature,"source_slot":original["source_slot"],
        "manifest_sha256":original["manifest_sha256"],"amount":amount,
        "independent_svm_replay":False,"net_profit_verified":False,**SAFE}


def audit_economic_rejected_packet(receipt,fixture,original,amount,*,audit_account_locks=False):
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
    if type(audit_account_locks) is not bool:
        raise ValueError("explicit account lock audit policy required")
    if audit_account_locks and (receipt.get("runtime_account_lock_rejected") is True
            or receipt.get("status")=="SIGNED_ACCOUNT_LOCK_LIMIT_REJECTED"
            or receipt.get("positive_error")=="TooManyAccountLocks"):
        return audit_economic_account_lock(receipt,fixture,original,amount)
    error=recorded_positive_failure(receipt,fixture,amount)
    if error is None:
        return None
    legs=original["legs"]
    if (fixture.get("route_venues")!=[l["venue"] for l in legs]
            or fixture.get("route_pool_addresses")!=[l["pool"] for l in legs]
            or fixture.get("route_mints")!=[original["start_mint"]]+[l["output"] for l in legs]):
        raise ValueError("economic rejected packet original route differs")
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
    control=candidate.get("nonpositive_coverage_control",False)
    unknown=candidate.get("uncosted_negative_gross",False)
    net=candidate["modeled_net"]
    eligible=(type(net) is int and net<=0 and not unknown) or (
        unknown and net is None and sample.get("estimated_message_fee") is None
        and type(sample.get("gross")) is int and sample["gross"]<=0)
    if (type(control) is not bool or type(unknown) is not bool
            or (control and (not eligible or candidate.get("modeled_gross")!=sample.get("gross")))
            or (not control and (unknown or type(net) is not int or net<=0))
            or candidate["start_mint"]!=plan["start_mint"]
            or net!=sample.get("estimated_net")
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
        "signed_gross_less_original_fee_scenario":(observed-amount-sample["estimated_message_fee"]
            if sample["estimated_message_fee"] is not None else None),
        **({"nonpositive_coverage_control":True,"uncosted_negative_gross":unknown} if control else {}),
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
    else:
        from arb.dlmm_offline_clock import contextual_dlmm_activation_requirements,verify_dlmm_activation_readback
        from arb.meteora_dlmm_signed_event_audit import stable_execution_clock
        requirements=contextual_dlmm_activation_requirements(fixture,claim["source_pricing_clock"])
        if any(r["activation_type"]==1 for r in requirements):
            before=claim["offline_before_selection"]
            expected={"status":"TIMESTAMP_ACTIVATED_DLMM_ACTUAL_CLOCK_RECHECKED",
                "source_pricing_clock":claim["source_pricing_clock"],"offline_before":before,
                "offline_after":before,"requirements":requirements,
                "source_clock_timestamp_parity_claimed":False,**SAFE}
            if attempt.get("offline_clock_alignment")!=expected:
                raise ValueError("timestamp-activation nonaligned evidence differs")
            actual=stable_execution_clock(receipt["recorded_n_leg_audit_evidence"])
            verify_dlmm_activation_readback(requirements,before)
            verify_dlmm_activation_readback(requirements,actual)
            if actual!=before:
                raise ValueError("timestamp-activation execution Clock changed after selection")
    return claim


def signed_contextual_economic_replay(rpc,fixture,original,amount,*,model,
                                       retain_receipt,prior_signatures=(),
                                       nonpositive_coverage_control=False,uncosted_negative_gross=False):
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
    if (type(nonpositive_coverage_control) is not bool or type(uncosted_negative_gross) is not bool
            or (uncosted_negative_gross and not nonpositive_coverage_control)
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
    net=model.get("estimated_net_delta")
    gross=model.get("gross_delta")
    eligible=(net is None and model.get("estimated_message_fee_base_units") is None
        and type(gross) is int and gross<=0 and gross==model["output_base_units"]-amount) if uncosted_negative_gross else (
        type(net) is int and (net<=0 if nonpositive_coverage_control else net>0))
    if (model.get("pricing_clock")!=target or model.get("status")!="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
            or not eligible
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
        **({"uncosted_negative_gross":True} if uncosted_negative_gross else {}),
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


def archived_dlmm_capacity_plan(source_directory,results_directory,audit_directory):
    """Replay only archived DLMM-blocked rows, retaining original grid coverage.

    This uses the same fresh grid refinement, source-byte decoder and rank
    as the live-source research pipeline. Historical result bytes are
    unchanged; newly observed complete samples are an isolated experiment.
    """
    from arb.m5_source_indicative_route_chain import DLMM_CAPACITY_REFINEMENT_POLICY
    originals,report,prior=archived_pump_flat_inputs(source_directory,results_directory,audit_directory)
    rows=[];recovered=[];blocked_samples=0
    for old in report["pricing_rows"]:
        old_plan=old.get("size_plan")
        blocked=[s for s in (old_plan or {}).get("samples",[])
            if (s.get("blocked_native_prefix") or {}).get("blocked_venue")=="meteora_dlmm"]
        if not blocked:
            continue
        blocked_samples+=len(blocked)
        original=originals[old["id"]]
        f=_fixture(Path(source_directory),original)
        grid=source_size_grid(f)
        plan,meta=economic_size_plan(f,grid,optimize_positive=True,capacity_refinement=True)
        old_by_size={s["amount"]:s for s in old_plan["samples"]}
        for sample in plan["samples"]:
            if sample["amount"] in old_by_size and sample!=old_by_size[sample["amount"]]:
                raise ValueError("DLMM capacity experiment changed original native sample")
        row={**original,"size_grid":grid,"size_plan":plan,"net_profit_verified":False,
             **({"size_refinement":meta} if meta is not None else {})}
        rows.append(row)
        capacity=(meta or {}).get("dlmm_capacity_refinement") or {}
        amounts=set(capacity.get("additional_amounts",[]))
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
                "estimated_net":sample["estimated_net"],"original_route_complete":any(
                    s["status"]=="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY" for s in old_plan["samples"]),
                "net_profit_verified":False,**SAFE})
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
            item=min(choices,key=lambda r:(r["original_route_complete"],r["id"],abs(r["amount"]-BASE),r["amount"]))
            selected.append({**item,"control":"coverage-"+str(h),"nonpositive":True})
            used.add(item["id"])
    # One independently recovered but formerly entirely unpriced route
    # with nonpositive gross and unknown cost is a valid execution-only
    # control. Prefer the longest route; never compare its net across mints.
    # Keep it separate from the costed controls and the positive inventory.
    uncosted=[r for r in recovered if r["id"] not in used and not r["original_route_complete"]
        and r["hops"] in (4,5,6) and r["estimated_net"] is None and type(r["gross"]) is int
        and r["gross"]<=0 and r["output"]-r["amount"]==r["gross"]]
    if uncosted:
        item=min(uncosted,key=lambda r:(-r["hops"],r["id"],abs(r["amount"]-BASE),r["amount"]))
        selected.append({**item,"control":"uncosted-"+item["id"],"nonpositive":True,
            "uncosted_negative_gross":True})
    return {"status":"ARCHIVED_DLMM_CAPACITY_REFINEMENT_RESEARCH_ONLY",
        "policy":DLMM_CAPACITY_REFINEMENT_POLICY,"baseline_run":PUMP_FLAT_329_PINNED_RUN,
        "baseline_artifact_digests":PUMP_FLAT_329_DIGESTS,"original_packets":sorted(prior),
        "original_blocked_samples":blocked_samples,"original_blocked_routes":len(rows),
        "new_complete_samples":len(recovered),"new_complete_routes":len({r["id"] for r in recovered}),
        "previously_unpriced_routes_recovered":len({r["id"] for r in recovered if not r["original_route_complete"]}),
        "new_positive_ranked_samples":len(positive),"pricing_rows":rows,"recovered":recovered,"selected":selected,
        "excluded_from_primary_inventory":True,"excluded_from_positive_economic_inventory":True,
        "fresh_source_capture":False,"net_profit_verified":False,**SAFE}


ORCA_ROUNDED_CROSSING_POLICY="ARCHIVED_ORCA_ROUNDED_INITIALIZED_CROSSING_V1"


def archived_orca_rounded_crossing_plan(source_directory,results_directory,audit_directory):
    """Reprice genuine archived zero-output-crossing blockers, without ordinary ranking."""
    from arb.m5_source_indicative_route_chain import contextual_economic_model
    from arb.fixture_quote_execution_pipeline import fixture_decode_scope
    originals,report,prior=archived_pump_flat_inputs(source_directory,results_directory,audit_directory)
    rows=[];recovered=[];selected=[];blocked_samples=0;blocked_routes=0
    for old in report["pricing_rows"]:
        old_plan=old.get("size_plan") or {}
        blocked=[sample for sample in old_plan.get("samples",[])
            if (sample.get("blocked_native_prefix") or {}).get("blocked_venue")=="orca"
            and sample["blocked_native_prefix"].get("native_reason")=="dust at tick crossing"]
        if not blocked:
            continue
        blocked_samples+=len(blocked);blocked_routes+=1
        original=originals[old["id"]];fixture=_fixture(Path(source_directory),original)
        candidates=[]
        with fixture_decode_scope(fixture):
            for sample in blocked:
                amount=sample["amount"]
                prefix=sample["blocked_native_prefix"]
                baseline=contextual_economic_model(fixture,amount_in=amount)
                from arb.m5_source_indicative_route_chain import source_blocked_prefix_summary
                if source_blocked_prefix_summary(fixture,baseline,amount)!=prefix:
                    raise ValueError("archived Orca original blocked prefix changed")
                model=contextual_economic_model(fixture,amount_in=amount,allow_orca_zero_output_crossings=True)
                trace=(model.get("native_chain") or {}).get("quoted_legs",[])
                crossings=[{"index":leg["index"],"pool":leg["pool"],"input":leg["input_base_units"],
                    "output":leg["output_base_units"],"ticks":leg["experimental_orca_zero_output_crossings"]}
                    for leg in trace if leg.get("experimental_orca_zero_output_crossings")]
                if (model.get("source_slot")!=original["source_slot"]
                        or model.get("manifest_sha256")!=original["manifest_sha256"]
                        or model.get("input_base_units")!=amount
                        or model.get("ordinary_economic_ranking_allowed") is not False
                        or any(model.get(k) is not False for k in (*SAFE,"net_profit_verified"))):
                    raise ValueError("experimental Orca model source binding differs")
                complete=model.get("status")=="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
                rows.append({"id":original["id"],"amount":amount,"complete":complete,
                    "blocked_venue":model.get("blocked_venue"),"crossings":crossings,
                    "output":model["output_base_units"],"gross":model["gross_delta"],"estimated_net":model["estimated_net_delta"],
                    "net_profit_verified":False,**SAFE})
                if not complete or not crossings:
                    continue
                if not any(leg["index"]==prefix["completed_legs"] and leg["pool"]==prefix["blocked_pool"]
                           for leg in crossings):
                    raise ValueError("experimental Orca crossing did not recover original blocked leg")
                output=model["output_base_units"];gross=model["gross_delta"];cost=model["estimated_message_fee_base_units"]
                net=model["estimated_net_delta"]
                if (type(output) is not int or not 0<output<2**64 or gross!=output-amount
                        or (cost is None and net is not None)
                        or (cost is not None and (type(cost) is not int or cost<0 or net!=gross-cost))):
                    raise ValueError("experimental Orca route economics invalid")
                candidate={"id":original["id"],"hops":original["hops"],"source_slot":original["source_slot"],
                    "start_mint":original["start_mint"],"manifest_sha256":original["manifest_sha256"],
                    "fixture_sha256":original["fixture_sha256"],"amount":amount,"output":output,
                    "gross":gross,"estimated_net":net,"crossings":crossings,
                    "original_route_complete":any(v["status"]=="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
                        for v in old_plan["samples"]), "net_profit_verified":False,**SAFE}
                recovered.append(candidate)
                if type(net) is int or gross<=0:
                    candidates.append(candidate)
        if candidates:
            # Compare only amounts of this exact starting mint and route.
            # Unknown fees never substitute a zero fee in positive ranking.
            best=min(candidates,key=lambda c:(c["estimated_net"] is None,
                -(c["estimated_net"] if c["estimated_net"] is not None else c["gross"]),c["amount"]))
            selected.append({**best,"control":"orca-"+best["id"],
                "nonpositive":best["estimated_net"] is None or best["estimated_net"]<=0,
                "uncosted_negative_gross":best["estimated_net"] is None,
                "experimental_orca_zero_output_crossings":True})
    return {"status":"ARCHIVED_ORCA_ROUNDED_CROSSING_RESEARCH_ONLY",
        "policy":ORCA_ROUNDED_CROSSING_POLICY,"baseline_run":PUMP_FLAT_329_PINNED_RUN,
        "baseline_artifact_digests":PUMP_FLAT_329_DIGESTS,"original_packets":sorted(prior),
        "original_blocked_samples":blocked_samples,"original_blocked_routes":blocked_routes,
        "new_complete_samples":len(recovered),"new_complete_routes":len({r["id"] for r in recovered}),
        "previously_unpriced_routes_recovered":len({r["id"] for r in recovered if not r["original_route_complete"]}),
        "experimental_positive_net_samples":sum(type(r["estimated_net"]) is int and r["estimated_net"]>0 for r in recovered),
        "pricing_rows":rows,"recovered":recovered,"selected":selected,
        "excluded_from_primary_inventory":True,"excluded_from_positive_economic_inventory":True,
        "ordinary_economic_ranking_allowed":False,"fresh_source_capture":False,"net_profit_verified":False,**SAFE}


def archived_dlmm_control_binding(source_directory,results_directory,audit_directory,plan,control):
    originals,_,prior=archived_pump_flat_inputs(source_directory,results_directory,audit_directory)
    from arb.m5_source_indicative_route_chain import DLMM_CAPACITY_REFINEMENT_POLICY
    policy=plan.get("policy")
    if (policy not in (DLMM_CAPACITY_REFINEMENT_POLICY,ORCA_ROUNDED_CROSSING_POLICY)
            or plan.get("original_packets")!=sorted(prior)
            or plan.get("baseline_artifact_digests")!=PUMP_FLAT_329_DIGESTS
            or any(plan.get(k) is not False for k in (*SAFE,"fresh_source_capture","net_profit_verified"))):
        raise ValueError("DLMM archive control baseline differs")
    matches=[s for s in plan["selected"] if s["control"]==control]
    if len(matches)!=1:
        raise ValueError("DLMM archive control selection differs")
    selected=matches[0];original=originals[selected["id"]]
    fixture=_fixture(Path(source_directory),original)
    from arb.m5_source_indicative_route_chain import contextual_economic_model
    orca_mode=policy==ORCA_ROUNDED_CROSSING_POLICY
    model=contextual_economic_model(fixture,amount_in=selected["amount"],
        **({"allow_orca_zero_output_crossings":True} if orca_mode else {}))
    net=selected.get("estimated_net")
    uncosted=selected.get("uncosted_negative_gross") is True
    if uncosted and not orca_mode and (original["hops"] not in (4,5,6)
            or selected.get("original_route_complete") is not False):
        raise ValueError("archived uncosted DLMM control not a recovered long-hop route")
    if orca_mode:
        crossings=[{"index":leg["index"],"pool":leg["pool"],"input":leg["input_base_units"],
            "output":leg["output_base_units"],"ticks":leg["experimental_orca_zero_output_crossings"]}
            for leg in (model.get("native_chain") or {}).get("quoted_legs",[])
            if leg.get("experimental_orca_zero_output_crossings")]
        if (not crossings or selected.get("crossings")!=crossings
                or selected.get("experimental_orca_zero_output_crossings") is not True
                or model.get("ordinary_economic_ranking_allowed") is not False):
            raise ValueError("experimental Orca selected crossing evidence differs")
    if (model.get("status")!="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
            or model.get("source_slot")!=selected["source_slot"]
            or model.get("manifest_sha256")!=selected["manifest_sha256"]
            or model.get("output_base_units")!=selected["output"]
            or model.get("gross_delta")!=selected["gross"]
            or model.get("estimated_net_delta")!=selected["estimated_net"]
            or (uncosted and (net is not None or type(selected["gross"]) is not int or selected["gross"]>0
                or selected["gross"]!=selected["output"]-selected["amount"]
                or model.get("estimated_message_fee_base_units") is not None
                or selected["nonpositive"] is not True))
            or (not uncosted and (type(net) is not int or selected["nonpositive"] is not (net<=0)))
            or (not orca_mode and selected["nonpositive"] and original["hops"] not in (4,5,6))
            or any(model.get(k) is not False for k in (*SAFE,"net_profit_verified"))):
        raise ValueError("DLMM archive selected model differs")
    return fixture,original,selected,model,prior


def reconcile_archived_dlmm_receipt(fixture,original,selected,model,receipt,prior):
    from arb.blockzilla_multihop import audit_signed_core,reserve_receipt_signatures
    from arb.dlmm_offline_clock import audit_contextual_replay_clock
    from arb.m5_source_indicative_route_chain import compare_signed_time_models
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
    comparison=compare_signed_time_models(fixture,receipt,core,model,
        **({"allow_orca_zero_output_crossings":True} if selected.get("experimental_orca_zero_output_crossings") is True else {}))
    costs=signed_net_economics(receipt,start_mint=original["start_mint"],source_slot=original["source_slot"],
        fixture=fixture,observed_unix=model["pricing_clock"]["clock"]["unix_timestamp"])
    sensitivity=signed_priority_fee_sensitivity(fixture,receipt,core)
    return {"status":"INDEPENDENT_SIGNED_ROLLBACK_ACCEPTED","new_packets":sorted(seen-set(prior)),
        **({"uncosted_negative_gross":True} if selected.get("uncosted_negative_gross") is True else {}),
        "core":core,"clock":clock,"comparison":comparison,"economics":costs,"priority_sensitivity":sensitivity,
        "source_terminal_matches":core["positive_post_balances"][-1]==model["output_base_units"],
        "net_profit_verified":False,**SAFE}


def run_archived_dlmm_control(rpc,source_directory,results_directory,audit_directory,plan,output,*,control):
    import os
    from arb.pumpswap_local_simulation import local_rpc_only
    from arb.next_ten_signed_atomic_offline import run_four_to_six_venue
    from arb.atomic_graph_coordinator import SignedPrefixFailure
    local_rpc_only(rpc)
    if os.environ.get("SURFPOOL_EXPLICITLY_OFFLINE")!="1" or os.environ.get("SURFPOOL_DATASOURCE_RPC_URL"):
        raise ValueError("DLMM archive controls require isolated offline fork")
    fixture,original,selected,model,prior=archived_dlmm_control_binding(
        source_directory,results_directory,audit_directory,plan,control)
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
    builder=archived_orca_rounded_crossing_plan if plan.get("policy")==ORCA_ROUNDED_CROSSING_POLICY else archived_dlmm_capacity_plan
    rebuilt=builder(source_directory,results_directory,audit_directory)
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
    return {"status":("ARCHIVED_ORCA_ROUNDED_CROSSING_PACKETS_INDEPENDENTLY_RECHECKED"
            if plan.get("policy")==ORCA_ROUNDED_CROSSING_POLICY else "ARCHIVED_DLMM_CAPACITY_PACKETS_INDEPENDENTLY_RECHECKED"),
        "new_complete_samples":plan["new_complete_samples"],"new_complete_routes":plan["new_complete_routes"],
        "previously_unpriced_routes_recovered":plan["previously_unpriced_routes_recovered"],
        "selected_controls":len(expected),"independently_accepted":len(accepted),"exact_native_parity":len(matched),
        **({"uncosted_negative_gross_controls":sum(s.get("uncosted_negative_gross") is True for s in rebuilt["selected"]),
            "uncosted_negative_gross_accepted":sum(r.get("uncosted_negative_gross") is True for r in accepted)}
           if any(s.get("uncosted_negative_gross") is True for s in rebuilt["selected"]) else {}),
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
    from arb.m5_source_indicative_route_chain import DLMM_CAPACITY_REFINEMENT_POLICY
    capacity_policy=report.get("capacity_refinement_policy")
    if capacity_policy not in (None,DLMM_CAPACITY_REFINEMENT_POLICY):
        raise ValueError("unknown fresh coverage size policy")
    selection=select_nonpositive_coverage_controls(report["pricing_rows"],
        allow_uncosted_negative_gross=capacity_policy==DLMM_CAPACITY_REFINEMENT_POLICY)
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
        "primary_exclusion_rechecked":True,"excluded_from_primary_inventory":True,
        "excluded_from_positive_economic_inventory":True,"net_profit_verified":False,**SAFE}
    return originals,binding,report,seen


def selected_coverage_model(fixture,original,selected):
    """Recompute the chosen exact sample; never reinterpret a loss as profit."""
    from arb.m5_source_indicative_route_chain import campaign_contextual_economic_model
    uncosted=selected.get("uncosted_negative_gross",False)
    net=selected.get("original_modeled_net")
    if type(uncosted) is not bool:
        raise ValueError("invalid coverage cost policy")
    if (selected["id"]!=original["id"] or selected["hops"]!=original["hops"]
            or selected.get("positive_economic_candidate") is not False
            or any(selected.get(k) is not False for k in (*SAFE,"net_profit_verified"))
            or type(selected.get("amount")) is not int or not 0<selected["amount"]<2**64
            or (uncosted and (net is not None or type(selected.get("original_modeled_gross")) is not int
                or selected["original_modeled_gross"]>0
                or selected["original_modeled_gross"]!=selected["original_output"]-selected["amount"]))
            or (not uncosted and (type(net) is not int or net>0))):
        raise ValueError("invalid selected fresh long-hop control")
    model=campaign_contextual_economic_model(fixture,amount_in=selected["amount"],
        native_pricing_policy=selected.get("campaign_native_pricing_policy"))
    if (model.get("status")!="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
            or model.get("campaign_native_pricing_policy")!=selected.get("campaign_native_pricing_policy")
            or model.get("output_base_units")!=selected["original_output"]
            or model.get("estimated_net_delta")!=selected["original_modeled_net"]
            or (uncosted and (model.get("gross_delta")!=selected["original_modeled_gross"]
                or model.get("estimated_message_fee_base_units") is not None))
            or model.get("net_profit_verified") is not False
            or any(model.get(k) is not False for k in SAFE)):
        raise ValueError("fresh long-hop exact sample changed during native recomputation")
    return model


def run_fresh_coverage_control(rpc,source_directory,results_directory,audit_directory,output,*,hops):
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
            model=model,retain_receipt=retain,prior_signatures=seen,nonpositive_coverage_control=True,
            **({"uncosted_negative_gross":True} if selected.get("uncosted_negative_gross") is True else {}))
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
                    or replay.get("uncosted_negative_gross",False) is not item.get("uncosted_negative_gross",False)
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
            a.get("nonpositive_coverage_control") is not True
            and type(a.get("economics",{}).get("estimated_net_delta_start_mint_base_units")) is int
            and a["economics"]["estimated_net_delta_start_mint_base_units"]>0 for a in matched),
        "net_profit_verified":False,**SAFE}


HOP_COVERAGE_POLICY="DISTINCT_ROUTE_NATIVE_SIGNED_COVERAGE_V1"


def coverage_scope(captured,hop,limit):
    if type(hop) is not int or not 2<=hop<=6 or type(limit) is not int or not 1<=limit<=1000:
        raise ValueError("invalid economic signed hop coverage scope")
    selected=[r for r in captured if r["hops"]==hop]
    return selected,{"policy":HOP_COVERAGE_POLICY,"hop":hop,"signing_control_limit":limit,
        "source_total_captured":len(captured),"source_scope_captured":len(selected),
        "source_target":200,"signed_target":100,**SAFE}


LEGACY_SOURCE_FOOTPRINT_COVERAGE_POLICY="SOURCE_BOUND_UNSIGNED_KEY_PRESSURE_SELECTION_V1"
SOURCE_FOOTPRINT_COVERAGE_POLICY="SOURCE_BOUND_UNSIGNED_KEY_PRESSURE_SELECTION_V2"


def coverage_source_footprint(fixture,*,policy=SOURCE_FOOTPRINT_COVERAGE_POLICY):
    """Use existing unsigned venue builders, never approximate runtime metas."""
    from arb.blockzilla_source_footprint import source_footprint,PREFERRED_KEYS
    from arb.source_snapshot_manifest import verify
    verify(fixture)
    if policy not in (LEGACY_SOURCE_FOOTPRINT_COVERAGE_POLICY,SOURCE_FOOTPRINT_COVERAGE_POLICY):
        raise ValueError("unknown coverage footprint policy")
    try:
        evidence=source_footprint(fixture,reauthenticate_bitmap=policy==SOURCE_FOOTPRINT_COVERAGE_POLICY)
    except (ValueError,KeyError,TypeError,RuntimeError,OverflowError,OSError) as exc:
        evidence={"status":"SOURCE_FOOTPRINT_BUILDER_UNAVAILABLE",
            "error_class":type(exc).__name__,"reason":str(exc)[:180],
            "source_slot":fixture["state_accounts_observed_slot"],
            "manifest_sha256":fixture["state_account_manifest_sha256"],
            "preferred_key_budget":PREFERRED_KEYS,"resolved_account_key_estimate":None,
            "signed_packet_verified":False,"runtime_acceptance_verified":False,**SAFE}
    coverage_footprint_priority(evidence)
    return evidence


def coverage_footprint_priority(evidence):
    """Defer heavy known footprints under a finite signing budget.

    Unknown and oversize estimates remain eligible. The actual simulator,
    rather than this preference, decides runtime account-lock acceptance.
    """
    from arb.blockzilla_source_footprint import PREFERRED_KEYS
    if evidence is None:
        return (1,0)
    if (not isinstance(evidence,dict) or evidence.get("preferred_key_budget")!=PREFERRED_KEYS
            or any(evidence.get(k) is not False for k in (*SAFE,"signed_packet_verified","runtime_acceptance_verified"))):
        raise ValueError("invalid coverage unsigned footprint")
    count=evidence.get("resolved_account_key_estimate")
    if count is None:
        if evidence.get("status") not in ("SOURCE_FOOTPRINT_RUNTIME_ACCOUNTS_UNAVAILABLE","SOURCE_FOOTPRINT_BUILDER_UNAVAILABLE"):
            raise ValueError("unknown source footprint lacks explicit reason")
        return (1,0)
    if (type(count) is not int or count<=0
            or evidence.get("status")!="SOURCE_UNSIGNED_INSTRUCTION_KEY_UNION"
            or evidence.get("within_preferred_key_budget") is not (count<=PREFERRED_KEYS)):
        raise ValueError("invalid source footprint key union")
    return (0,count) if count<=PREFERRED_KEYS else (2,count)


def audit_coverage_footprint_binding(row,fixture,*,policy=SOURCE_FOOTPRINT_COVERAGE_POLICY):
    evidence=row.get("source_account_footprint")
    if evidence!=coverage_source_footprint(fixture,policy=policy):
        raise ValueError("independent economic source footprint differs")
    if (evidence["source_slot"]!=row["source_slot"]
            or evidence["manifest_sha256"]!=row["manifest_sha256"]):
        raise ValueError("economic source footprint route identity differs")
    return evidence


def coverage_footprint_summary(rows,attempts,*,policy=SOURCE_FOOTPRINT_COVERAGE_POLICY):
    from collections import Counter
    by_id={r["id"]:r.get("source_account_footprint") for r in rows}
    priorities=Counter(coverage_footprint_priority(ev)[0] for ev in by_id.values())
    outcomes=defaultdict(lambda:defaultdict(int))
    known_accepted=0;matched=0
    for a in attempts:
        evidence=by_id[a["id"]]
        band=("preferred","unknown","above_preferred")[coverage_footprint_priority(evidence)[0]]
        outcomes[band][a["status"]]+=1
        if a["status"]=="INDEPENDENT_SIGNED_ROLLBACK_ACCEPTED" and evidence is not None:
            estimate=evidence.get("resolved_account_key_estimate")
            actual=a["audit"].get("resolved_account_key_count")
            if type(estimate) is int and type(actual) is int:
                known_accepted+=1;matched+=int(estimate==actual)
    return {"policy":policy,"preferred":priorities[0],
        "unknown":priorities[1],"above_preferred":priorities[2],
        "signed_outcomes_by_estimate_band":{k:dict(v) for k,v in sorted(outcomes.items())},
        "accepted_known_estimates_compared":known_accepted,
        "accepted_exact_key_count_matches":matched,"runtime_limit_inferred":False,**SAFE}


def coverage_signing_order(rows,ranked,scope):
    """One genuine full native size per distinct directed route.

    Preserve ordinary ranking separately. Costed controls precede unknown
    cost negative-gross controls when allocating the finite control budget.
    Run the selected set in source-slot order to avoid backwards Clock
    travel. Never turn an unknown cost into a positive economic rank.
    """
    by_id={r["id"]:r for r in rows}
    positive_ids={r["id"] for r in ranked}
    if len(by_id)!=len(rows) or any(r["hops"]!=scope["hop"] for r in rows):
        raise ValueError("invalid signed coverage pricing scope")
    costed=[];uncosted=[]
    for row in rows:
        if row["id"] in positive_ids or row.get("size_plan") is None:
            continue
        plan=row["size_plan"]
        if not isinstance(plan.get("pricing_clock"),dict):
            continue
        samples=[s for s in plan["samples"] if s["status"]=="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"]
        eligible=[s for s in samples if type(s.get("estimated_net")) is int and s["estimated_net"]<=0]
        unknown=False
        if not eligible:
            eligible=[s for s in samples if s.get("estimated_net") is None
                and s.get("estimated_message_fee") is None and type(s.get("gross")) is int and s["gross"]<=0]
            unknown=True
        if not eligible:
            continue
        # Choose a measured size with smallest relative loss, without
        # comparing raw monetary amounts between different start mints.
        from fractions import Fraction
        sample=max(eligible,key=lambda s:(Fraction(s["gross"],s["amount"]),
            s["amount"]==BASE,-s["amount"]))
        control={"id":row["id"],"start_mint":row["start_mint"],"amount":sample["amount"],
            "modeled_net":sample["estimated_net"],"nonpositive_coverage_control":True,
            "uncosted_negative_gross":unknown,"modeled_gross":sample["gross"],
            **({"campaign_native_pricing_policy":sample["campaign_native_pricing_policy"]}
                if sample.get("campaign_native_pricing_policy") is not None else {}),**SAFE}
        (uncosted if unknown else costed).append(control)
    def slot_key(c):
        r=by_id[c["id"]]
        clock=r["size_plan"]["pricing_clock"]["clock"]
        return (clock["slot"],r["source_slot"],r["id"])
    def allocation_key(c):
        ev=by_id[c["id"]].get("source_account_footprint")
        if ev is not None and (ev.get("source_slot")!=by_id[c["id"]]["source_slot"]
                or ev.get("manifest_sha256")!=by_id[c["id"]]["manifest_sha256"]):
            raise ValueError("unsigned footprint selection source identity differs")
        return (*coverage_footprint_priority(ev),*slot_key(c))
    controls=sorted(costed,key=allocation_key)+sorted(uncosted,key=allocation_key)
    plan=[*ranked,*controls[:scope["signing_control_limit"]]]
    return sorted(plan,key=slot_key)


def signed_hop_coverage_summary(captured,rows,attempts,plan,scope):
    from collections import Counter
    expected={r["id"]:r for r in captured}
    if len(expected)!=len(captured) or len({identity(r["legs"]) for r in captured})!=len(captured):
        raise ValueError("signed hop coverage must use distinct directed source routes")
    accepted=[a for a in attempts if a["status"]=="INDEPENDENT_SIGNED_ROLLBACK_ACCEPTED"]
    parity=[a for a in accepted if a["source_signed_model_reconciliation"]["terminal_delta"]==0
        and a["source_signed_model_reconciliation"]["source_execution_time_comparison"]["all_execution_leg_outputs_match"] is True]
    coverage=pricing_coverage(captured,rows)
    outcomes=Counter(a["status"] for a in attempts)
    result={"scope":scope,"source_captured":len(captured),"pricing_attempted":len(rows),
        "native_complete":coverage["priced_candidates"],"costed":coverage["costed_candidates"],
        "selected_distinct_routes":len(plan),"signed_attempts":len(attempts),
        "unattempted_selected_routes":len(plan)-len(attempts),
        "independently_accepted_distinct_routes":len(accepted),"exact_native_parity":len(parity),
        "accepted_coverage_controls":sum(a.get("nonpositive_coverage_control") is True for a in accepted),
        "accepted_uncosted_controls":sum(a.get("uncosted_negative_gross") is True for a in accepted),
        "accepted_ranked_positive":sum(a.get("nonpositive_coverage_control") is not True for a in accepted),
        "distinct_accepted_start_mints":len({expected[a["id"]]["start_mint"] for a in accepted}),
        "distinct_accepted_pools":len({l["pool"] for a in accepted for l in expected[a["id"]]["legs"]}),
        "accepted_route_identities":[{"id":a["id"],"legs":expected[a["id"]]["legs"],
            "source_slot":expected[a["id"]]["source_slot"],
            "manifest_sha256":expected[a["id"]]["manifest_sha256"]} for a in accepted],
        "outcomes":dict(sorted(outcomes.items())),
        "source_target_met":len(captured)>=scope["source_target"],
        "native_target_met":bool(captured) and 10*coverage["priced_candidates"]>=9*len(captured),
        "costed_target_met":bool(captured) and 10*coverage["costed_candidates"]>=9*len(captured),
        "signed_target_met":len(accepted)>=scope["signed_target"],
        "parity_target_met":bool(accepted) and 100*len(parity)>=99*len(accepted),
        "accepted_rollback_verified":len(accepted),"independent_svm_replay":False,
        "net_profit_verified":False,**SAFE}
    return result


def aggregate_signed_hop_coverage(audits,*,fresh_source_capture):
    """Reconcile all five independently audited partitions, not sample counts."""
    if type(fresh_source_capture) is not bool or not isinstance(audits,list) or len(audits)!=5:
        raise ValueError("five independent hop audits required")
    by_hop={};packets=set();route_keys=set();source_digests=set();totals=defaultdict(int)
    for audit in audits:
        if (audit.get("status")!="ECONOMIC_CAMPAIGN_ARTIFACTS_INDEPENDENTLY_RECHECKED"
                or audit.get("independent_svm_replay") is not False
                or any(audit.get(k) is not False for k in (*SAFE,"net_profit_verified"))):
            raise ValueError("untrusted independent hop audit")
        coverage=audit["hop_coverage"];scope=coverage["scope"];hop=scope["hop"]
        if (type(hop) is not int or not 2<=hop<=6 or hop in by_hop
                or scope["policy"]!=HOP_COVERAGE_POLICY or scope["source_target"]!=200
                or scope["signed_target"]!=100 or any(coverage.get(k) is not False for k in (*SAFE,"net_profit_verified"))
                or coverage["independently_accepted_distinct_routes"]!=audit["independently_accepted"]
                or coverage["signed_attempts"]!=audit["signed_attempts"]
                or len(coverage["accepted_route_identities"])!=audit["independently_accepted"]
                or coverage["accepted_rollback_verified"]!=audit["independently_accepted"]):
            raise ValueError("independent hop coverage counts differ")
        current=verified_economic_packet_partition(audit,audit)
        if current&packets:
            raise ValueError("signed hop partition reuses packet signatures")
        packets.update(current)
        accepted={r["id"]:r for r in audit["accepted"]}
        for item in coverage["accepted_route_identities"]:
            key=identity(item["legs"])
            row=accepted[item["id"]]
            if (key in route_keys or len(item["legs"])!=hop or item["source_slot"]!=row["source_slot"]
                    or item["manifest_sha256"]!=row["source_signed_model_reconciliation"]["manifest_sha256"]):
                raise ValueError("signed hop partition reuses or changes route identity")
            route_keys.add(key)
        source_digests.add(audit["source_inventory_sha256"])
        by_hop[hop]={**coverage,"positive_modeled_candidates":audit["positive_modeled_candidates"],
            "positive_estimated_net_accepted":audit["positive_estimated_net_accepted"],
            "source_inventory_sha256":audit["source_inventory_sha256"],
            "offline_report_sha256":audit["offline_report_sha256"],
            **({"independently_audited_account_lock_rejections":audit["independently_audited_account_lock_rejections"]}
               if audit.get("account_lock_audit_policy")==ACCOUNT_LOCK_AUDIT_POLICY else {}),
            **({"source_footprint_coverage":audit["source_footprint_coverage"]}
               if audit.get("source_footprint_coverage_policy") in (LEGACY_SOURCE_FOOTPRINT_COVERAGE_POLICY,SOURCE_FOOTPRINT_COVERAGE_POLICY) else {})}
        for k in ("source_captured","native_complete","costed","signed_attempts",
                  "independently_accepted_distinct_routes","exact_native_parity","accepted_rollback_verified"):
            totals[k]+=coverage[k]
    if len(source_digests)!=(5 if fresh_source_capture else 1):
        raise ValueError("unexpected source inventory partition binding")
    if len(route_keys)!=totals["independently_accepted_distinct_routes"]:
        raise ValueError("distinct audited route coverage differs")
    target_keys=("source_target_met","native_target_met","costed_target_met","signed_target_met","parity_target_met")
    return {"status":"ALL_FIVE_HOP_COVERAGE_PARTITIONS_INDEPENDENTLY_RECHECKED",
        "by_hops":{str(h):by_hop[h] for h in range(2,7)},"totals":dict(totals),
        "distinct_audited_packets":len(packets),"fresh_source_capture":fresh_source_capture,
        "all_proposed_coverage_targets_met":all(all(by_hop[h][k] for k in target_keys) for h in range(2,7)),
        "net_profit_verified":False,"independent_svm_replay":False,**SAFE}


ARCHIVED_HOP_SOURCE_INVENTORIES={
    46527899399:"bc580563847ec48d46acdb29267b3824c64a297e99b18e45a3f297f451a15ea7",
    46501401372:"3bd81d493365464f76c3d40d122147475fa40faacb3c1757b03d48cb8fbcf012",
    46463513632:"a46e9abf9722937e7057d41842fac616cdf0f18aa6998f83669e5a784306afaf",
    46428596952:"2d9d1372b6697f575c6af6fcdbe6d73599cdab15454e9a3fd65870f52e4374b5"}


def rotation_independent_cycle_identity(legs):
    """Count directed pool cycles without inflating diversity via rotation."""
    route=identity(legs)
    if not 2<=len(route)<=6:
        raise ValueError("invalid coverage cycle length")
    return min(route[i:]+route[:i] for i in range(len(route)))


def aggregate_archived_hop_campaigns(campaigns):
    """Union independently audited routes across pinned actual source runs.

    Route IDs are local to each campaign. Repeated amounts, snapshots and
    signatures are not additional route identities. Directed cycles with
    another start mint are also reported separately from canonical cycles.
    No archive is promoted to fresh source evidence.
    """
    if not isinstance(campaigns,dict) or set(campaigns)!=set(ARCHIVED_HOP_SOURCE_INVENTORIES):
        raise ValueError("all four pinned source campaigns required")
    seen_packets=set()
    results={h:{"routes":{},"cycles":set(),"exact":set(),"positive":set(),"attempts":0,
                "accepted_observations":0,"first_campaign_routes":set()} for h in range(2,7)}
    per_run={}
    for run,source_digest in ARCHIVED_HOP_SOURCE_INVENTORIES.items():
        audits=campaigns[run]
        group=aggregate_signed_hop_coverage(audits,fresh_source_capture=False)
        per_run[str(run)]={"totals":group["totals"],"by_hops":{
            h:{"captured":row["source_captured"],"native_complete":row["native_complete"],
               "costed":row["costed"],"accepted":row["independently_accepted_distinct_routes"],
               "exact":row["exact_native_parity"]} for h,row in group["by_hops"].items()}}
        for audit in audits:
            if audit["source_inventory_sha256"]!=source_digest:
                raise ValueError("archived source campaign digest differs")
            packets=verified_economic_packet_partition(audit,audit)
            if seen_packets&packets:
                raise ValueError("cross-campaign packet signature reuse")
            seen_packets.update(packets)
            coverage=audit["hop_coverage"];hop=coverage["scope"]["hop"];result=results[hop]
            result["attempts"]+=coverage["signed_attempts"]
            result["accepted_observations"]+=coverage["independently_accepted_distinct_routes"]
            accepted={r["id"]:r for r in audit["accepted"]}
            if len(accepted)!=len(coverage["accepted_route_identities"]):
                raise ValueError("archived accepted identity coverage differs")
            exact_count=positive_count=0
            for item in coverage["accepted_route_identities"]:
                key=identity(item["legs"]);row=accepted[item["id"]]
                if (len(key)!=hop or row["source_slot"]!=item["source_slot"]
                        or row["source_signed_model_reconciliation"]["manifest_sha256"]!=item["manifest_sha256"]
                        or any(row.get(k) is not False for k in SAFE)):
                    raise ValueError("archived accepted route binding differs")
                comparison=row["source_signed_model_reconciliation"]
                exact=comparison["terminal_delta"]==0 and comparison["source_execution_time_comparison"]["all_execution_leg_outputs_match"] is True
                economic=row["economics"]["estimated_net_delta_start_mint_base_units"]
                positive=row.get("nonpositive_coverage_control") is not True and type(economic) is int and economic>0
                exact_count+=int(exact);positive_count+=int(positive)
                if exact:
                    result["exact"].add(key)
                if positive and exact:
                    result["positive"].add(key)
                if run==46527899399:
                    result["first_campaign_routes"].add(key)
                result["cycles"].add(rotation_independent_cycle_identity(item["legs"]))
                result["routes"].setdefault(key,[]).append({"source_run":run,
                    "id":item["id"],"source_slot":item["source_slot"],"manifest_sha256":item["manifest_sha256"],
                    "exact_native_parity":exact,"positive_estimated_net":positive})
            if exact_count!=coverage["exact_native_parity"] or positive_count!=audit["positive_estimated_net_accepted"]:
                raise ValueError("archived accepted parity or positive count differs")
    by_hops={}
    for hop,r in results.items():
        keys=set(r["routes"])
        by_hops[str(hop)]={"distinct_signed_routes":len(keys),"rotation_independent_directed_cycles":len(r["cycles"]),
            "distinct_exact_native_routes":len(r["exact"]),"distinct_positive_estimated_net_exact_routes":len(r["positive"]),
            "new_distinct_routes_vs_first_campaign":len(keys-r["first_campaign_routes"]),
            "accepted_source_observations":r["accepted_observations"],"signed_attempts":r["attempts"],
            "repeated_accepted_route_observations":r["accepted_observations"]-len(keys),
            "distinct_signed_target_met":len(keys)>=100,
            "route_evidence":[{"directed_identity":[list(x) for x in k],"observations":r["routes"][k]}
                for k in sorted(keys)]}
    total=lambda key:sum(r[key] for r in by_hops.values())
    return {"status":"ARCHIVED_DISTINCT_HOP_COVERAGE_UNION_RECHECKED","by_hops":by_hops,
        "campaigns":per_run,"distinct_signed_routes":total("distinct_signed_routes"),
        "rotation_independent_directed_cycles":total("rotation_independent_directed_cycles"),
        "distinct_exact_native_routes":total("distinct_exact_native_routes"),
        "new_distinct_routes_vs_first_campaign":total("new_distinct_routes_vs_first_campaign"),
        "accepted_source_observations":total("accepted_source_observations"),
        "distinct_audited_packets":len(seen_packets),"fresh_source_capture":False,
        "all_signed_targets_met":all(r["distinct_signed_target_met"] for r in by_hops.values()),
        "independent_svm_replay":False,"net_profit_verified":False,**SAFE}


def offline(rpc, directory, *, pricing_seconds=900, signing_seconds=900, primary_rows=None,
            historical_baseline=False,native_pricing_policy=None,capacity_refinement=False,
            coverage_hop=None,coverage_limit=200):
    import os
    from arb.m5_source_indicative_route_chain import FRESH_PUMP_FLAT_NATIVE_POLICY
    if (type(capacity_refinement) is not bool or native_pricing_policy not in (None,FRESH_PUMP_FLAT_NATIVE_POLICY)
            or (historical_baseline and (native_pricing_policy is not None or capacity_refinement or coverage_hop is not None))):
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
    if any(type(n) is not int or not 1 <= n <= (7200 if coverage_hop is not None else 1800)
           for n in (pricing_seconds,signing_seconds)):
        raise ValueError("invalid economic offline runtime budgets")
    root = Path(directory)
    raw = (root/"economic-source-inventory.json").read_bytes()
    historical=historical_source_identity(raw,primary_rows,historical_baseline)
    source = json.loads(raw)
    captured = validate_source_inventory(source)
    validate_candidate_manifest(source,primary_rows)
    capture_journal=verify_capture_journal(root,source)
    scope=None
    if coverage_hop is not None:
        captured,scope=coverage_scope(captured,coverage_hop,coverage_limit)
    rows = []; originals = {r["id"]:r for r in captured}
    if len(originals) != len(captured):
        raise ValueError("duplicate economic source candidate identity")
    deadline = time.monotonic()+pricing_seconds
    for r in captured:
        if time.monotonic() >= deadline:
            break
        f = _fixture(root,r,historical=True) if historical is not None else _fixture(root,r)
        row = {**r,"size_plan":None,"net_profit_verified":False, **SAFE}
        if scope is not None:
            row["source_account_footprint"]=coverage_source_footprint(f)
        try:
            row["size_grid"]=source_size_grid(f)
            row["size_plan"],refinement=economic_size_plan(f,row["size_grid"],
                optimize_positive=historical is None,native_pricing_policy=native_pricing_policy,
                capacity_refinement=capacity_refinement)
            if refinement is not None:
                row["size_refinement"]=refinement
        except (ValueError,RuntimeError,KeyError,TypeError,OSError,ArithmeticError) as exc:
            row["pricing_error_class"] = type(exc).__name__
        if row["size_plan"] is not None:
            scenario=economic_fee_acquisition_research(f,row["size_plan"])
            if scenario is not None:
                row["fee_acquisition_research"]=scenario
        rows.append(row)
    ranked = rank_positive(rows)
    signing_plan=ranked if scope is None else coverage_signing_order(rows,ranked,scope)
    report = {"status":"ECONOMIC_CAMPAIGN_OFFLINE_RESEARCH_ONLY", "source_inventory_sha256":hashlib.sha256(raw).hexdigest(),
        "source_captured":len(captured),**pricing_coverage(captured,rows),
        "candidate_inventory_sha256":source["candidate_inventory_sha256"],
        "primary_exclusion_rechecked":primary_rows is not None,
        "positive_modeled_candidates":len(ranked),"ranked_positive":ranked,"pricing_rows":rows,
        "attempts":[],"excluded_from_primary_inventory":True,"net_profit_verified":False, **SAFE}
    if capture_journal is not None:
        report["capture_journal_audit"]=capture_journal
    if scope is not None:
        report["hop_coverage_scope"]=scope
        report["hop_coverage_signing_plan"]=signing_plan
        report["account_lock_audit_policy"]=ACCOUNT_LOCK_AUDIT_POLICY
        report["source_footprint_coverage_policy"]=SOURCE_FOOTPRINT_COVERAGE_POLICY
    if historical is None:
        report["economic_clock_policy"]=ECONOMIC_CLOCK_POLICY
        report["positive_peak_policy"]=PEAK_REFINEMENT_POLICY
        if native_pricing_policy is not None:
            report["native_pricing_policy"]=native_pricing_policy
        if capacity_refinement:
            from arb.m5_source_indicative_route_chain import DLMM_CAPACITY_REFINEMENT_POLICY
            report["capacity_refinement_policy"]=DLMM_CAPACITY_REFINEMENT_POLICY
    report["priority_sensitivity_policy"]="NATIVE_TOTAL_FEE_REPRICING_V1"
    if historical is not None:
        report["historical_source_identity"]=historical
        if len(rows)!=len(captured):
            raise RuntimeError("historical economic replay pricing coverage incomplete")
    _write(root/"economic-offline-report.json",report)
    deadline = time.monotonic()+signing_seconds
    from arb.atomic_graph_coordinator import SignedPrefixFailure
    seen = set(); rejected_signatures=set(); prefix_signatures=set(); program_cache = {}
    for candidate in signing_plan:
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
            # An attempted aligned replay that fails never silently retries
            # using another clock; preserve its rejection or preparation error.
            receipt = run_four_to_six_venue(rpc,f,amount_in=amount,program_cache=program_cache,
                ephemeral_source_registry=True,retain_audit_evidence=True,**options)
        except SignedPrefixFailure as exc:
            failure=audit_economic_prefix(exc.packet,f,r,amount)
            reserve_economic_rejected_signature(failure,seen|rejected_signatures,prefix_signatures)
            receipt_path=root/("receipt-"+r["id"]+".json")
            _write(receipt_path,exc.packet)
            attempt.update(status="SIGNED_PREFIX_REJECTED",receipt_sha256=hashlib.sha256(
                receipt_path.read_bytes()).hexdigest(),rejected_prefix_audit=failure)
        except (ValueError,RuntimeError,KeyError,TypeError,OSError) as exc:
            attempt["error_class"] = type(exc).__name__
            if scope is not None:
                attempt["diagnostic"]=str(exc)[:450]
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
                failure=audit_economic_rejected_packet(receipt,f,r,amount,
                    **({"audit_account_locks":True} if scope is not None else {}))
                reserve_economic_rejected_signature(failure,seen|prefix_signatures,rejected_signatures)
                attempt["rejected_packet_audit"]=failure
        report["attempts"].append(attempt)
        _write(root/"economic-offline-report.json",report)
    accepted = [a for a in report["attempts"] if a["status"]=="INDEPENDENT_SIGNED_ROLLBACK_ACCEPTED"]
    report.update(independently_accepted=len(accepted),distinct_packet_signatures=len(seen),
        packet_signatures=sorted(seen),rejected_packet_signatures=sorted(rejected_signatures),
        rejected_prefix_packet_signatures=sorted(prefix_signatures),
        unattempted_positive_candidates=len(ranked)-sum(a.get("nonpositive_coverage_control") is not True
            for a in report["attempts"]),
        positive_estimated_net_accepted=sum(a.get("nonpositive_coverage_control") is not True
            and type(a["economics"]["estimated_net_delta_start_mint_base_units"]) is int
            and a["economics"]["estimated_net_delta_start_mint_base_units"]>0 for a in accepted))
    if scope is not None:
        report["hop_coverage"]=signed_hop_coverage_summary(captured,rows,report["attempts"],signing_plan,scope)
        report["source_footprint_coverage"]=coverage_footprint_summary(rows,report["attempts"])
    if native_pricing_policy is not None:
        report["extended_native_parity"]=campaign_native_parity_summary(report["attempts"])
    if len(seen) != 2*len(accepted):
        raise ValueError("economic campaign packet signature coverage mismatch")
    _write(root/"economic-offline-report.json",report)
    return report


def audit_economic_campaign(directory, *, primary_rows, results_directory=None,audit_seconds=1800,
                            historical_baseline=False):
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
    if type(audit_seconds) is not int or not 1<=audit_seconds<=7200:
        raise ValueError("invalid economic independent audit budget")
    root=Path(directory)
    results=Path(results_directory) if results_directory is not None else root
    source_raw=(root/"economic-source-inventory.json").read_bytes()
    report_raw=(results/"economic-offline-report.json").read_bytes()
    historical=historical_source_identity(source_raw,primary_rows,historical_baseline)
    source=json.loads(source_raw); report=json.loads(report_raw)
    if report.get("historical_source_identity")!=historical:
        raise ValueError("economic replay historical source identity differs")
    captured=validate_source_inventory(source)
    validate_candidate_manifest(source,primary_rows)
    capture_journal=verify_capture_journal(root,source)
    if report.get("capture_journal_audit")!=capture_journal:
        raise ValueError("economic independent capture journal differs")
    scope=report.get("hop_coverage_scope")
    if scope is not None:
        if historical is not None or not isinstance(scope,dict):
            raise ValueError("invalid independent signed hop scope")
        captured,expected_scope=coverage_scope(captured,scope.get("hop"),scope.get("signing_control_limit"))
        if scope!=expected_scope:
            raise ValueError("independent signed hop coverage scope differs")
    elif audit_seconds>1800:
        raise ValueError("extended audit runtime requires explicit hop scope")
    lock_policy=report.get("account_lock_audit_policy")
    if lock_policy not in (None,ACCOUNT_LOCK_AUDIT_POLICY) or (lock_policy is not None and scope is None):
        raise ValueError("invalid independent account lock audit policy")
    footprint_policy=report.get("source_footprint_coverage_policy")
    if footprint_policy not in (None,LEGACY_SOURCE_FOOTPRINT_COVERAGE_POLICY,SOURCE_FOOTPRINT_COVERAGE_POLICY) or (footprint_policy is not None and scope is None):
        raise ValueError("invalid independent source footprint coverage policy")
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
    if capacity_policy not in (None,DLMM_CAPACITY_REFINEMENT_POLICY) or (historical is not None and capacity_policy is not None):
        raise ValueError("invalid audited DLMM capacity refinement policy")
    capacity_refinement=capacity_policy is not None
    if native_pricing_policy not in (None,FRESH_PUMP_FLAT_NATIVE_POLICY) or (
            historical is not None and native_pricing_policy is not None):
        raise ValueError("invalid audited economic native pricing policy")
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
    signing_plan=ranked if scope is None else coverage_signing_order(rows,ranked,scope)
    if (scope is not None and report.get("hop_coverage_signing_plan")!=signing_plan):
        raise ValueError("independent hop signing plan differs")
    if (report.get("ranked_positive")!=ranked or report.get("positive_modeled_candidates")!=len(ranked)
            or len(attempts)>len(signing_plan)
            or report.get("unattempted_positive_candidates")!=len(ranked)-sum(
                a.get("nonpositive_coverage_control") is not True for a in attempts)):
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
        if footprint_policy is not None:
            audit_coverage_footprint_binding(priced,f,policy=footprint_policy)
        elif "source_account_footprint" in priced:
            raise ValueError("unsigned footprint missing coverage policy")
        recorded=priced.get("size_plan")
        if recorded is None:
            blocked+=1
            if not isinstance(priced.get("pricing_error_class"),str):
                raise ValueError("economic blocked pricing lacks explicit error")
            if "size_grid" in priced and source_size_grid(f)!=priced["size_grid"]:
                raise ValueError("economic blocked pricing grid differs")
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
    for attempt,candidate in zip(attempts,signing_plan):
        check_time()
        if (not isinstance(attempt,dict) or any(attempt.get(k)!=v for k,v in candidate.items())
                or attempt.get("nonpositive_coverage_control",False) is not candidate.get("nonpositive_coverage_control",False)
                or attempt.get("uncosted_negative_gross",False) is not candidate.get("uncosted_negative_gross",False)
                or attempt.get("net_profit_verified") is not False
                or any(attempt.get(k) is not False for k in SAFE)):
            raise ValueError("economic signed attempt differs from ranked candidate")
        rid=candidate["id"];original=originals[rid]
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
            failure=audit_economic_rejected_packet(receipt,f,original,candidate["amount"],
                **({"audit_account_locks":True} if lock_policy is not None else {}))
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
                         **({"nonpositive_coverage_control":True,"uncosted_negative_gross":candidate.get("uncosted_negative_gross",False)}
                            if candidate.get("nonpositive_coverage_control") is True else {}),
                         **({"priority_fee_sensitivity":sensitivity} if sensitivity is not None else {}),**SAFE})
    if {p.name for p in results.glob("receipt-EC-*.json")}!=receipt_names:
        raise ValueError("economic retained signed receipt inventory differs")
    positive=sum(a.get("nonpositive_coverage_control") is not True
                 and type(a["economics"]["estimated_net_delta_start_mint_base_units"]) is int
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
    if scope is not None:
        summary=signed_hop_coverage_summary(captured,rows,attempts,signing_plan,scope)
        if report.get("hop_coverage")!=summary or summary["independently_accepted_distinct_routes"]!=len(accepted):
            raise ValueError("independent signed hop coverage differs")
        result["hop_coverage"]=summary
    if footprint_policy is not None:
        footprint_summary=coverage_footprint_summary(rows,attempts,policy=footprint_policy)
        if report.get("source_footprint_coverage")!=footprint_summary:
            raise ValueError("independent source footprint coverage summary differs")
        result["source_footprint_coverage_policy"]=footprint_policy
        result["source_footprint_coverage"]=footprint_summary
    if lock_policy is not None:
        result["account_lock_audit_policy"]=lock_policy
        result["independently_audited_account_lock_rejections"]=sum(
            r["status"]=="ECONOMIC_ACCOUNT_LOCK_PACKET_RECHECKED" for r in rejected_packet_evidence)
    if native_pricing_policy is not None:
        result["native_pricing_policy"]=native_pricing_policy
        summary=campaign_native_parity_summary(attempts)
        if report.get("extended_native_parity")!=summary:
            raise ValueError("expanded native signed parity summary differs")
        result["extended_native_parity"]=summary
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
