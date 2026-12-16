"""Bounded empirical graph-selected three-hop build and simulate inventory.

Source phase on read-only upstream fork; offline phase after destroying source
fork. Never mark a discovered edge as a signed packet or simulated swap.
"""
import argparse
import json
from pathlib import Path

SAFE={"actionable":False,"live_execution_approved":False,"broadcast":False}

def choose_pool_diverse_candidate(queue, selected_identities, used_pools, *,
                                  start_used_pools=None, window=256,
                                  recovery_ordering=False):
    """Pick a fresh route maximizing pool coverage within a bounded queue window.

    Retain start-token round robin; do not treat candidate discovery as execution.
    """
    eligible=[(i,identity,route) for i,(identity,route) in enumerate(queue)
              if identity not in selected_identities]
    if not eligible:
        return None
    # Look past the lexicographically earliest 3-hop combinations, which can
    # repeatedly sample the same large pool cluster.
    if start_used_pools is None:
        start_used_pools=set()
    if type(recovery_ordering) is not bool:
        raise ValueError("invalid historical recovery ordering")
    if recovery_ordering:
        from arb.m5_historical_capture_priority import recovery_order
        best=min(recovery_order(item[2]) for item in eligible)
        eligible=[item for item in eligible if recovery_order(item[2])==best]
    def score(item):
        index,identity,route=item
        pools={(leg["venue"],leg["pool"]) for leg in route["legs"]}
        # A distinct starting mint needs independently capturable pool
        # alternatives. Global novelty alone can repeatedly choose the same
        # unusable pool for a mint's second and third route rotations.
        return (len(pools-start_used_pools),len(pools-used_pools),
                len(pools),-index)
    position,identity,route=max(eligible[:window],key=score)
    del queue[position]
    return identity,route

def failed_instruction_context(row, error):
    """Identify the failed top-level swap leg without guessing a DEX error meaning."""
    import re
    if not isinstance(error,str):
        return {}
    match=re.search(r"InstructionError.*?\[\s*(\d+)\s*,\s*\{.*?Custom.*?:\s*(\d+)\s*\}",error)
    if not match:
        return {}
    index,code=map(int,match.groups())
    venues=row.get("venues",[])
    pools=row.get("pools",[])
    if index>=len(venues) or index>=len(pools):
        return {"failed_instruction_index":index,"program_error_code":code}
    result={"failed_instruction_index":index,"program_error_code":code,
            "failed_venue":venues[index],"failed_pool":pools[index]}
    if venues[index]=="meteora_dlmm" and code==6042:
        result["program_error_name"]="PoolDisabled"
        result["diagnostic_class"]="DLMM_SWAP_BLOCKED_BY_POOL_STATUS_OR_ACTIVATION"
    elif venues[index]=="meteora_dlmm" and code==6036:
        result["program_error_name"]="BitmapExtensionAccountIsNotProvided"
        result["diagnostic_class"]="DLMM_BITMAP_EXTENSION_ACCOUNT_MISSING"
    elif venues[index]=="meteora_damm_v2" and code==6002:
        result["program_error_name"]="ExceededSlippage"
        result["diagnostic_class"]="DAMM_V2_SIGNED_SLIPPAGE_REJECTION"
    elif venues[index]=="raydium_clmm" and code==6024:
        result["program_error_name"]="InvalidFirstTickArrayAccount"
        result["diagnostic_class"]="CLMM_FIRST_INITIALIZED_TICK_ARRAY_MISMATCH"
    return result

def diversified_three_hop_graph(readiness, maximum=100, *,
                                allow_start_rotations=False,recovery_ordering=False):
    """Bounded round-robin across authenticated token cycles and pool identities."""
    from collections import defaultdict, deque
    from arb.m5_seven_venue_route_scan import analyze, ORDER, SAFE
    from arb.opportunity_graph import cycles
    if type(maximum)is not int or maximum<1 or (maximum>200
            and readiness.get("source_pool_count_limit",200) is not None):
        raise ValueError("invalid cycle budget")
    if type(allow_start_rotations) is not bool or type(recovery_ordering) is not bool:
        raise ValueError("invalid start-token rotation policy")
    from arb.m5_historical_capture_priority import reverse_triangle,failure_direction_count,RECOVERY_FAILURES
    recovery_starts={row[0] for row in RECOVERY_FAILURES} if recovery_ordering else set()
    pools=[{"venue":v,"address":p["pool"],"mints":p["mints"],"verified":True}
           for v in ORDER for p in readiness["authenticated_pools"][v]]
    graph=analyze(readiness,max_cycles=100)
    # Keep rotations as alternative start-token choices for each genuine pool
    # cycle. Select one unique pool cycle per round-robin starting token.
    candidates=defaultdict(deque)
    seen_by_start=defaultdict(set)
    unique_identities=set()
    full_inventory=readiness.get("source_pool_count_limit",200) is None
    search_truncated_starts=[]
    anchors=sorted({m for p in pools for m in p["mints"]})
    for anchor,anchor_routes,stats in cycles(
            pools,anchors=anchors,min_hops=3,max_hops=3,
            max_cycles=1000,truncate=True,
            maximum_pools=None if full_inventory else 200,per_anchor=True):
        for route in anchor_routes:
            variants=[route]
            if anchor in recovery_starts:
                variants.append(reverse_triangle(route))
            for variant in variants:
                keys=tuple((x["venue"],x["pool"],x["input"]) for x in variant["legs"])
                identity=min(keys[i:]+keys[:i] for i in range(3))
                unique_identities.add(identity)
                if identity in seen_by_start[anchor]:
                    continue
                seen_by_start[anchor].add(identity)
                candidates[anchor].append((identity,variant))
        if stats.get("stop_reason"):
            search_truncated_starts.append(anchor)
    result=[]
    selected_identities=set()
    used_pools=set()
    used_pools_by_start=defaultdict(set)
    starts=sorted(candidates)
    while starts and len(result)<maximum:
        next_starts=[]
        for start in starts:
            q=candidates[start]
            # Distinct token starting balances make a rotation an independent
            # signed route, even when underlying pool cycle is shared. Keep
            # canonical pool-cycle de-dup within each anchor, but allow
            # alternate source mints to prove their own signed execution.
            scoped_seen=({identity for anchor,identity in selected_identities
                          if anchor==start} if allow_start_rotations
                          else selected_identities)
            choice=choose_pool_diverse_candidate(
                q,scoped_seen,used_pools,
                start_used_pools=used_pools_by_start[start],
                recovery_ordering=start in recovery_starts)
            if choice is not None:
                identity,r=choice
                selected_identities.add((start,identity) if allow_start_rotations else identity)
                selected_route_pools={(leg["venue"],leg["pool"]) for leg in r["legs"]}
                used_pools.update(selected_route_pools)
                used_pools_by_start[start].update(selected_route_pools)
                result.append({"start_mint":r["start_mint"],"hops":3,
                    "legs":r["legs"],"venue_count":len(r["venues"]),
                    "quote_status":"NOT_QUOTED",
                    "signed_simulation_status":"NOT_ATTEMPTED",**SAFE})
            if any(((start,identity) if allow_start_rotations else identity)
                   not in selected_identities for identity,_ in q):
                next_starts.append(start)
            if len(result)>=maximum:
                break
        starts=next_starts
    if not result:
        raise ValueError("no authenticated triangles found")
    if full_inventory:
        from arb.m5_fee_conversion_paths import FeeConversionIndex
        fee_index=FeeConversionIndex(pools)
        for row in result:
            row["fee_conversion_path_candidates"]=fee_index.candidates(
                row["start_mint"],row["legs"],diverse=True)
        graph["fee_conversion_topology_pool_count"]=fee_index.pool_count
        graph["fee_conversion_topology_routes_with_candidates"]=sum(
            r["fee_conversion_path_candidates"]["candidate_count"]>0 for r in result)
    graph.update(routes=result,connected_cycles=len(result),
        cycle_budget=maximum,cycle_inventory_truncated=True,
        cycle_count_is_exhaustive=False,
        source_swap_eligibility_rejections=readiness.get("source_swap_eligibility_rejections",[]),
        source_swap_eligibility_rejection_count=len(readiness.get("source_swap_eligibility_rejections",[])),
        three_hop_candidate_identities_considered=len(unique_identities),
        three_hop_candidate_start_mints=len(candidates),
        three_hop_unselected_candidate_start_mints=sorted(set(candidates)-{r["start_mint"] for r in result}),
        three_hop_per_start_search_truncated_mints=search_truncated_starts,
        three_hop_distinct_token_paths=len({tuple([r["start_mint"]]+[leg["output"] for leg in r["legs"][:2]]) for r in result}),
        three_hop_distinct_start_mints=len({r["start_mint"] for r in result}),
        three_hop_distinct_selected_pools=len(used_pools),
        three_hop_distinct_selected_venues=len({v for v,_ in used_pools}),
        historical_recovery_ordering=recovery_ordering,
        historical_recovery_start_mints=sorted(recovery_starts&{r["start_mint"] for r in result}),
        historical_recovery_avoids_failed_direction=sorted({r["start_mint"] for r in result
            if r["start_mint"] in recovery_starts and not failure_direction_count(r)}),
        three_hop_sample_policy=("START_MINT_ROUND_ROBIN_PER_START_POOL_NOVELTY_256_ROTATIONS" if allow_start_rotations else
                                 "START_MINT_ROUND_ROBIN_PER_START_POOL_NOVELTY_256_ROTATION_DEDUP"),
        cycle_coverage_by_hops={"3":{"returned":len(result),
            "budget":maximum,"truncated":bool(search_truncated_starts) or len(unique_identities)>len(result)
                or len(candidates)>len({r["start_mint"] for r in result})}})
    return graph

def capture_priority_indices(routes, *, retries_per_start=3):
    """Schedule scarce mint starts before route-volume fill.

    Order one distinct candidate for each mint, then retry up to two
    alternatives for still-uncaptured mints before assigning remaining
    source capture budget. This is only ordering, never authentication.
    """
    from collections import defaultdict
    by_start=defaultdict(list)
    for index,route in enumerate(routes):
        if route.get("hops")==3:
            by_start[route["start_mint"]].append(index)
    # Keep deterministic mint-level first appearance. Within a mint only,
    # favor an *exact* previously signed+rollback-verified route identity
    # as a source-capture hypothesis. The historical record is NOT a current
    # source authentication or an accepted signed verification.
    starts=sorted(by_start,key=lambda mint:by_start[mint][0])
    from arb.m5_historical_capture_priority import is_historical_priority
    from arb.m5_historical_capture_priority import recovery_order,RECOVERY_FAILURES
    recovery_starts={r[0] for r in RECOVERY_FAILURES}
    for mint in starts:
        indices=by_start[mint]
        if mint in recovery_starts:
            by_start[mint]=sorted(indices,key=lambda i:recovery_order(routes[i]))
            continue
        preferred=[i for i in indices
                   if is_historical_priority(routes[i])]
        if preferred:
            preferred_indices=set(preferred)
            others=[i for i in indices if i not in preferred_indices]
            by_start[mint]=preferred+others
    return by_start,starts


def capture_attempt_order(routes, by_start, starts, captured_starts, attempted, *,
                          retries_per_start=3,fragile_by_start=None,observed_fragile=None):
    """Return a next untried route; reserve fresh starts before duplicates."""
    fragile_by_start={} if fragile_by_start is None else fragile_by_start
    observed_fragile=set() if observed_fragile is None else observed_fragile
    def avoids_fragile(mint,index):
        directions=fragile_by_start.get(mint,set())|observed_fragile
        return not any((leg.get("pool"),leg.get("input")) in directions
                       for leg in routes[index]["legs"])
    for depth in range(retries_per_start):
        for mint in starts:
            if mint in captured_starts:
                continue
            indices=by_start[mint]
            earlier=[routes[i] for i in indices if i in attempted]
            if depth==0:
                # First pass always covers every distinct starting token.
                if indices and not earlier:
                    return next((ix for ix in indices if avoids_fragile(mint,ix)),indices[0])
                continue
            # Later retries should test independent source-account hypotheses
            # before rotating the same failing pool direction. Direction
            # matters for Orca tick arrays and DLMM bin array source reads.
            if len(earlier)!=depth:
                continue
            seen={(leg["venue"],leg["pool"],leg.get("input"),
                   leg.get("output"))
                  for route in earlier for leg in route["legs"]}
            options=[]
            for i in indices:
                if i in attempted:
                    continue
                fresh=sum((leg["venue"],leg["pool"],leg.get("input"),
                           leg.get("output")) not in seen
                          for leg in routes[i]["legs"])
                if fresh:
                    options.append((fresh,i))
            if options:
                # Fresh authenticated directional fragility outranks ordinary
                # novelty; preserve canonical ordering for equally novel choices.
                return max(options,key=lambda x:(avoids_fragile(mint,x[1]),x[0],-x[1]))[1]
            # If genuine alternatives are absent, still try a different
            # route; never treat a repeated pool as proven unavailable.
            fallback=next((i for i in indices if i not in attempted and avoids_fragile(mint,i)),
                          next((i for i in indices if i not in attempted),None))
            if fallback is not None:
                return fallback
    # Preserve a fourth (or later) independent pool-path attempt for
    # still-uncaptured starting mints before assigning any remaining capacity
    # to starts already captured. Routes that merely permute the same pool
    # set (e.g. the two blocked all-DLMM triangles) do not become a new
    # source-liquidity hypothesis: they were already attempted in the first
    # three mint-priority rounds.
    for mint in starts:
        if mint in captured_starts:
            continue
        earlier=[routes[i] for i in by_start[mint] if i in attempted]
        previously_seen={(leg["venue"],leg["pool"])
                         for route in earlier for leg in route["legs"]}
        for index in by_start[mint]:
            if index in attempted:
                continue
            identities={(leg["venue"],leg["pool"])
                        for leg in routes[index]["legs"]}
            if identities-previously_seen:
                return index
    # After giving every mint three attempts and fresh unserved pool paths,
    # promote a genuine reverse orientation before redundant fill.
    # A pool with exhausted A->B liquidity can still have source-verifiable
    # B->A tick arrays. The alternative must pass its OWN capture and later
    # signed simulation; topology alone never counts as proof.
    # A pool with exhausted A->B liquidity can still have source-verifiable
    # B->A tick arrays. The alternative must pass its OWN capture and later
    # signed simulation; topology alone never counts as proof.
    if captured_starts:
        for mint in starts:
            if mint not in captured_starts:
                continue
            seen={(routes[i]["legs"][0]["venue"],
                   routes[i]["legs"][-1]["venue"])
                  for i in attempted if routes[i].get("start_mint")==mint}
            for index in by_start[mint]:
                if index in attempted:
                    continue
                route=routes[index]
                direction=(route["legs"][0]["venue"],
                           route["legs"][-1]["venue"])
                if (direction not in seen and direction[1]=="orca"
                        and ("orca",direction[0]) in seen):
                    return index
    for index,route in enumerate(routes):
        if route.get("hops")==3 and index not in attempted:
            return index
    return None

DAMM_RANGE_HINT_POLICY="SOURCE_DAMM_DIRECTIONAL_GROSS_RANGE_CAPACITY_V1"
DAMM_ZERO_RANGE_HINT="SOURCE_CAPTURED_DAMM_DIRECTION_HAS_ZERO_RANGE_OUTPUT"
DAMM_ZERO_RANGE_RETRY_POLICY="FIRST_SIGNED_FAILURE_SOURCE_ZERO_RANGE_V2"


def audit_source_damm_range_hints(row,fixture):
    """Reopen source bytes before a range hint can affect retry evidence."""
    recorded=[h for h in row.get("source_cliff_hints",[])
              if h.get("status")==DAMM_ZERO_RANGE_HINT]
    policy=row.get("source_damm_range_policy")
    if policy is None:
        if recorded:
            raise ValueError("DAMM range hint lacks explicit source policy")
        return None
    if policy!=DAMM_RANGE_HINT_POLICY:
        raise ValueError("unknown source DAMM range hint policy")
    from arb.meteora_damm_v2 import source_directional_range_capacity
    expected=[]
    errors=[]
    for index,venue in enumerate(fixture["route_venues"]):
        if venue!="meteora_damm_v2":
            continue
        try:
            cap=source_directional_range_capacity(fixture,index)
            if cap is not None and cap["gross_output_capacity"]=="0":
                expected.append({**cap,"status":DAMM_ZERO_RANGE_HINT})
        except (ValueError,KeyError,TypeError,RuntimeError,OSError,ArithmeticError) as exc:
            errors.append({"leg_index":index,"error_class":type(exc).__name__})
    recorded_errors=[e for e in row.get("source_cliff_hint_errors",[])
        if type(e.get("leg_index")) is int
        and 0<=e["leg_index"]<len(fixture["route_venues"])
        and fixture["route_venues"][e["leg_index"]]=="meteora_damm_v2"]
    if expected!=recorded or errors!=recorded_errors:
        raise ValueError("primary DAMM source range evidence differs on recomputation")
    return {"policy":DAMM_RANGE_HINT_POLICY,"source_slot":fixture["state_accounts_observed_slot"],
        "manifest_sha256":fixture["state_account_manifest_sha256"],
        "zero_output_directions":expected,"range_hint_errors":errors,
        "signed_simulation_verified":False,**SAFE}


def source_zero_range_retry_evidence(row,fixture,error):
    """After an actual DAMM 6015, bound retry suppression to the same leg.

    The original signed failure stays rejected. Source capacity is not a
    new receipt, nor evidence that a different route or direction will fail.
    """
    if row.get("source_damm_range_policy") is None:
        return None
    context=failed_instruction_context(row,str(error))
    if (not signed_swap_failure(error)
            or context.get("failed_venue")!="meteora_damm_v2"
            or context.get("program_error_code")!=6015):
        return None
    audit=audit_source_damm_range_hints(row,fixture)
    matches=[h for h in audit["zero_output_directions"]
        if h["leg_index"]==context["failed_instruction_index"]
        and h["pool"]==context["failed_pool"]]
    if len(matches)>1:
        raise ValueError("duplicate DAMM source capacity observation")
    if not matches:
        return None
    return {"status":"SOURCE_ZERO_OUTPUT_RANGE_RETRY_SUPPRESSED",
        "failed_instruction_index":context["failed_instruction_index"],
        "program_error_code":6015,"source_capacity":matches[0],
        "original_failure_retained":True,"signed_simulation_verified":False,
        "net_profit_verified":False,**SAFE}


DLMM_CAPACITY_HINT_POLICY="SOURCE_DLMM_CONTEXTUAL_DIRECTION_CAPACITY_V1"
DLMM_EMPTY_HINT="SOURCE_CAPTURED_DLMM_DIRECTION_HAS_NO_MM_OUTPUT"
DLMM_SINGLE_HINT="SOURCE_CAPTURED_DLMM_DIRECTION_HAS_SINGLE_MM_OUTPUT"
DLMM_FEE_ZERO_HINT="SOURCE_CAPTURED_DLMM_DIRECTION_HAS_ZERO_NET_MM_OUTPUT"


def source_dlmm_direction_hint(fixture,leg_index):
    """Use the same original bitmap for gross and contextual fee bounds."""
    from arb.meteora_dlmm_source_bin_decoder import (
        source_directional_mm_coverage,source_contextual_mm_output_ceiling)
    observation,_=source_directional_mm_coverage(fixture,leg_index)
    if (observation.get("status")!="SOURCE_DLMM_DIRECTIONAL_MM_CAPACITY_ONLY"
            or observation.get("matching_orders_blocked") is not False
            or observation.get("walked_bins",0)<=0
            or observation.get("bitmap_path_stop_reason")!="BITMAP_COVERAGE_END"
            or observation.get("coverage_status")!="CAPTURED_DIRECTIONAL_WINDOW_LIMIT"
            or any(observation.get(k) is not False for k in SAFE)):
        return None
    gross=observation.get("gross_output_capacity")
    funded=observation.get("funded_bins")
    if funded==0 and gross=="0":
        status=DLMM_EMPTY_HINT
    else:
        # A small output-fee window can be exhausted by per-bin rounding.
        # Do not model missing orders or use an execution-time Clock here.
        if (fixture.get("contextual_source_clock") is not None
                and observation.get("fee_on_input") is False
                and isinstance(gross,str) and gross.isdecimal() and 0<int(gross)<=64):
            ceiling=source_contextual_mm_output_ceiling(fixture,leg_index)
            if ceiling is not None and ceiling["net_output_ceiling"]=="0":
                return {**ceiling,"status":DLMM_FEE_ZERO_HINT,"leg_index":leg_index}
        if funded!=1 or gross!="1" or leg_index>=len(fixture["route_venues"])-1:
            return None
        status=DLMM_SINGLE_HINT
    return {**observation,"leg_index":leg_index,"status":status,
            "total_protocol_liquidity_absent_proven":False}


DLMM_CAPACITY_RETRY_POLICY="FIRST_SIGNED_FAILURE_SOURCE_DLMM_CAPACITY_V3"


def audit_source_dlmm_capacity_hints(row,fixture):
    """Recompute contextual DLMM bounds from the manifest in the offline job."""
    recorded=[h for h in row.get("source_cliff_hints",[])
        if h.get("status") in (DLMM_EMPTY_HINT,DLMM_SINGLE_HINT,DLMM_FEE_ZERO_HINT)]
    policy=row.get("source_dlmm_capacity_policy")
    if policy is None:
        if any(h["status"]==DLMM_FEE_ZERO_HINT for h in recorded):
            raise ValueError("DLMM contextual capacity hint lacks explicit source policy")
        return None
    if policy!=DLMM_CAPACITY_HINT_POLICY:
        raise ValueError("unknown DLMM contextual capacity policy")
    expected=[];errors=[]
    for index,venue in enumerate(fixture["route_venues"]):
        if venue!="meteora_dlmm":
            continue
        try:
            hint=source_dlmm_direction_hint(fixture,index)
            if hint is not None:
                expected.append(hint)
        except (ValueError,KeyError,TypeError,RuntimeError,OSError,ArithmeticError) as exc:
            errors.append({"leg_index":index,"error_class":type(exc).__name__})
    recorded_errors=[e for e in row.get("source_cliff_hint_errors",[])
        if type(e.get("leg_index")) is int
        and 0<=e["leg_index"]<len(fixture["route_venues"])
        and fixture["route_venues"][e["leg_index"]]=="meteora_dlmm"]
    if expected!=recorded or errors!=recorded_errors:
        raise ValueError("DLMM contextual source capacity differs on recomputation")
    return {"policy":DLMM_CAPACITY_HINT_POLICY,"source_slot":fixture["state_accounts_observed_slot"],
        "manifest_sha256":fixture["state_account_manifest_sha256"],
        "direction_hints":expected,"hint_errors":errors,"signed_simulation_verified":False,**SAFE}


def source_zero_dlmm_retry_evidence(row,fixture,error):
    """Bound a retry decision to a recorded failure, not a guessed swap.

    A contextual fee-zero ceiling alone is insufficient when the execution
    Clock selection differs. Keep ordinary retry behavior in that case.
    Even a matching selection is not cryptographic attestation of runtime
    fees or an accepted packet; retain the original signed rejection.
    """
    if row.get("source_dlmm_capacity_policy") is None:
        return None
    context=failed_instruction_context(row,str(error))
    code=context.get("program_error_code")
    if (not signed_swap_failure(error) or context.get("failed_venue")!="meteora_dlmm"
            or code not in (6036,6037,6039)):
        return None
    audit=audit_source_dlmm_capacity_hints(row,fixture)
    matches=[h for h in audit["direction_hints"]
        if h["leg_index"]==context["failed_instruction_index"] and h["pool"]==context["failed_pool"]
        and ((code in (6036,6037) and h["status"]==DLMM_EMPTY_HINT)
             or (code==6039 and h["status"]==DLMM_FEE_ZERO_HINT))]
    if len(matches)>1:
        raise ValueError("duplicate DLMM capacity observations")
    if not matches:
        return None
    hint=matches[0]
    if hint["status"]==DLMM_FEE_ZERO_HINT:
        attempts=row.get("signed_exact_input_attempts",[])
        selection=attempts[0].get("clock_selection") if attempts else None
        if (not isinstance(selection,dict) or selection.get("use_contextual_replay") is not True
                or selection.get("source_pricing_clock")!=hint.get("pricing_clock")):
            return None
        if selection!=primary_clock_selection(fixture,selection.get("offline_before_selection")):
            raise ValueError("DLMM fee-zero retry Clock selection differs")
    return {"status":"SOURCE_ZERO_DLMM_CAPACITY_RETRY_SUPPRESSED",
        "failed_instruction_index":context["failed_instruction_index"],"program_error_code":code,
        "source_capacity":hint,"original_failure_retained":True,
        "execution_clock_cryptographically_attested":False,
        "signed_simulation_verified":False,"net_profit_verified":False,**SAFE}


def source_cliff_hints(fixture):
    """Fresh direction-specific observations, never signed rejection verdicts.

    An authenticated Orca downward liquidity cliff or an empty captured
    DLMM directional MM prefix can qualify. Neither proves the reverse
    direction or total protocol liquidity. Preserve captured fallback rows.
    """
    from arb.whirlpool_ticks import authenticated_downward_liquidity_cliff
    from arb.meteora_dlmm_source_bin_decoder import source_directional_mm_coverage
    hints=[]
    errors=[]
    for i,venue in enumerate(fixture.get("route_venues",[])):
        if venue=="meteora_damm_v2":
            from arb.meteora_damm_v2 import source_directional_range_capacity
            try:
                observation=source_directional_range_capacity(fixture,i)
                if observation is not None and observation["gross_output_capacity"]=="0":
                    hints.append({**observation,
                        "status":"SOURCE_CAPTURED_DAMM_DIRECTION_HAS_ZERO_RANGE_OUTPUT"})
            except (ValueError,KeyError,TypeError,RuntimeError,OSError,ArithmeticError) as exc:
                errors.append({"leg_index":i,"error_class":type(exc).__name__})
            continue
        if venue=="meteora_dlmm":
            try:
                hint=source_dlmm_direction_hint(fixture,i)
                if hint is not None:
                    hints.append(hint)
            except (ValueError,KeyError,TypeError,RuntimeError,OSError,ArithmeticError) as exc:
                errors.append({"leg_index":i,"error_class":type(exc).__name__})
            continue
        if venue!="orca":
            continue
        try:
            observation=authenticated_downward_liquidity_cliff(fixture,i)
            if (isinstance(observation,dict) and
                    observation.get("status")=="SOURCE_AUTHENTICATED_FIRST_DOWNWARD_TICK_DEPLETES_LIQUIDITY" and
                    observation.get("liquidity_after_first_crossing")=="0" and
                    observation.get("additional_initialized_ticks_below_in_three_arrays")==0 and
                    all(observation.get(k) is False for k in SAFE)):
                hints.append({"leg_index":i,**observation})
        except (ValueError,KeyError,TypeError,RuntimeError,OSError) as exc:
            errors.append({"leg_index":i,"error_class":type(exc).__name__})
    return hints,errors


def capture_selection(rows,deferred,*,target):
    """Retain exact primary count using authenticated fallback fixtures.

    Deferred rows were captured, not rejected or signed. Restore them in
    original order only when other source candidates cannot fill target.
    """
    if type(target) is not int or target<1 or len(rows)>target:
        raise ValueError("invalid primary capture selection target")
    if len({r["id"] for r in rows+deferred})!=len(rows)+len(deferred):
        raise ValueError("duplicate primary source capture identity")
    if any(r.get("source_status")!="CAPTURED" for r in rows+deferred):
        raise ValueError("uncaptured primary selection row")
    needed=target-len(rows)
    # Restore an unseen starting denomination before another route for a
    # served denomination. Keep deterministic capture order within each pass.
    served={r["mints"][0] for r in rows if r.get("mints")}
    restored=[];remaining=[]
    for row in deferred:
        mint=(row.get("mints") or [None])[0]
        if len(restored)<needed and mint is not None and mint not in served:
            restored.append(row);served.add(mint)
        else:
            remaining.append(row)
    fill=needed-len(restored)
    restored.extend(remaining[:fill])
    for row in restored:
        row["source_selection"]="CAPTURED_CLIFF_FALLBACK_FOR_FIXED_TARGET"
    return rows+restored,remaining[fill:]


def source_capture(rpc, graph, directory, *, shard_index=0, shard_count=1, target=None,
                   allow_sparse_orca=False,capture_context_clock=False,
                   canonical_orca_tick_arrays=False):
    from arb.m5_four_to_six_source_capture import capture,capture_with_context_refresh
    if type(canonical_orca_tick_arrays) is not bool or (canonical_orca_tick_arrays and not allow_sparse_orca):
        raise ValueError("canonical Orca capture requires explicit sparse account policy")
    if canonical_orca_tick_arrays:
        graph={**graph,"canonical_orca_tick_arrays":True}
    root=Path(directory)
    root.mkdir(parents=True,exist_ok=True)
    if graph.get("status")!="SOURCE_AUTHENTICATED_ROUTE_DISCOVERY_ONLY":
        raise ValueError("authenticated graph required")
    rows=[]
    blocked=[]
    deferred=[]
    venue_cache={}
    selected=[(i,r) for i,r in enumerate(graph["routes"]) if r.get("hops")==3]
    if (type(shard_index)is not int or type(shard_count)is not int
            or shard_count<1 or not 0<=shard_index<shard_count):
        raise ValueError("invalid three-hop route shard")
    if target is not None and (type(target)is not int or not 1<=target<=len(selected)):
        raise ValueError("invalid bounded source capture target")
    by_start,starts=capture_priority_indices(graph["routes"])
    from arb.m5_historical_capture_priority import is_historical_priority
    historical_priority_matches=sum(
        bool(by_start[mint]) and
        is_historical_priority(graph["routes"][by_start[mint][0]])
        for mint in starts)
    captured_starts=set()
    attempted=set()
    fragile_by_start={}
    observed_fragile=set()
    # For unsharded CI, try unserved mint starts first. Legacy shard paths
    # retain their original route modulo assignment.
    while True:
        if shard_count==1 and target is not None and len(rows)>=target:
            break
        if shard_count==1 and target is not None:
            index=capture_attempt_order(graph["routes"],by_start,starts,
                                        captured_starts,attempted,fragile_by_start=fragile_by_start,
                                        observed_fragile=observed_fragile)
            if index is None:
                break
            route=graph["routes"][index]
            j=next(j for j,(i,_) in enumerate(selected) if i==index)
        else:
            next_row=next(((j,i,r) for j,(i,r) in enumerate(selected)
                          if j%shard_count==shard_index and i not in attempted),None)
            if next_row is None:
                break
            j,index,route=next_row
        attempted.add(index)
        entry={"id":"3H-%02d"%(j+1),"graph_route_index":index,
               "mints":[route["start_mint"]]+[x["output"] for x in route["legs"]],
               "venues":[x["venue"] for x in route["legs"]],
               "pools":[x["pool"] for x in route["legs"]],
               "discovery_status":"AUTHENTICATED_CLOSED_CYCLE",
               "source_status":"NOT_CAPTURED",
               "atomic_build_status":"NOT_ATTEMPTED",
               "simulation_status":"NOT_ATTEMPTED",**SAFE}
        if "fee_conversion_path_candidates" in route:
            entry["fee_conversion_path_candidates"]=route["fee_conversion_path_candidates"]
        fixture=root/("source-%02d.json"%j)
        try:
            options={'allow_sparse_orca':True} if allow_sparse_orca else {}
            if capture_context_clock:
                options["capture_context_clock"]=True
            refresh={}
            entry["source_context_refresh"]=refresh
            capture_with_context_refresh(capture,rpc,graph,index,fixture,
                venue_cache=venue_cache,refresh_evidence=refresh,**options)
            entry["source_status"]="CAPTURED"
            entry["fixture"]=fixture.name
            import hashlib
            entry["source_fixture_sha256"]=hashlib.sha256(fixture.read_bytes()).hexdigest()
        except (ValueError,KeyError,TypeError,RuntimeError,OSError) as exc:
            entry["source_status"]="CAPTURE_BLOCKED"
            entry["diagnostic"]=str(exc)[:1000]
        if entry["source_status"]=="CAPTURED":
            hints=[];errors=[]
            if shard_count==1 and target is not None:
                try:
                    hints,errors=source_cliff_hints(json.loads(fixture.read_text()))
                except (ValueError,KeyError,TypeError,RuntimeError,OSError) as exc:
                    errors=[{"error_class":type(exc).__name__}]
            entry["source_cliff_hints"]=hints
            entry["source_cliff_hint_errors"]=errors
            # Only the active unsharded source selector computes these hints.
            if shard_count==1 and target is not None and not any(
                    "leg_index" not in error for error in errors):
                entry["source_damm_range_policy"]=DAMM_RANGE_HINT_POLICY
                if capture_context_clock:
                    entry["source_dlmm_capacity_policy"]=DLMM_CAPACITY_HINT_POLICY
            # A fresh DLMM zero-output observation is stronger than a
            # historical failure hint. Allow another candidate for the
            # same start if one remains, retaining the captured original
            # as a fallback. Do not add attempts for a mint with no
            # alternative, or apply this policy to an unsupported quote.
            mint=route["start_mint"]
            fragile_directions={(h.get("pool"),h.get("input_mint")) for h in hints
                if h.get("status") in ("SOURCE_CAPTURED_DLMM_DIRECTION_HAS_NO_MM_OUTPUT",
                                       "SOURCE_CAPTURED_DLMM_DIRECTION_HAS_SINGLE_MM_OUTPUT",
                                       "SOURCE_CAPTURED_DAMM_DIRECTION_HAS_ZERO_RANGE_OUTPUT",
                                       DLMM_FEE_ZERO_HINT)
                and isinstance(h.get("pool"),str) and isinstance(h.get("input_mint"),str)}
            if capture_context_clock:
                observed_fragile.update(fragile_directions)
            # Reorder only the remaining same-start queue: an alternative
            # must avoid every freshly observed fragile direction. A reverse
            # direction or a different pool is a new source hypothesis.
            alternative_indices=[ix for ix in by_start[mint] if ix not in attempted
                and not any((leg.get("pool"),leg.get("input")) in fragile_directions
                            for leg in graph["routes"][ix]["legs"])]
            independent_alternative=bool(fragile_directions and alternative_indices)
            # Avoid an unbounded sequence of cliff retries per starting
            # mint; ordinary capture coverage remains unrestricted by pool.
            prior_deferred=sum(r["mints"][0]==mint for r in deferred)
            if hints and mint in captured_starts:
                entry["source_selection"]="CAPTURED_REDUNDANT_START_CLIFF_DEFERRED"
                deferred.append(entry)
            elif independent_alternative and prior_deferred<1:
                if any(h.get("status")=="SOURCE_CAPTURED_DAMM_DIRECTION_HAS_ZERO_RANGE_OUTPUT" for h in hints):
                    entry["source_selection"]="CAPTURED_DAMM_ZERO_RANGE_DIRECTION_ALTERNATIVE_DEFERRED"
                elif any(h.get("status")==DLMM_FEE_ZERO_HINT for h in hints):
                    entry["source_selection"]="CAPTURED_DLMM_ZERO_NET_DIRECTION_ALTERNATIVE_DEFERRED"
                elif any(h.get("status")=="SOURCE_CAPTURED_DLMM_DIRECTION_HAS_NO_MM_OUTPUT" for h in hints):
                    entry["source_selection"]="CAPTURED_EMPTY_DLMM_DIRECTION_ALTERNATIVE_DEFERRED"
                else:
                    entry["source_selection"]="CAPTURED_SINGLE_DLMM_OUTPUT_ALTERNATIVE_DEFERRED"
                deferred.append(entry)
                fragile_by_start.setdefault(mint,set()).update(fragile_directions)
                # Move genuine alternatives ahead of other unattempted
                # routes without removing a candidate or claiming liquidity
                # is absent outside the retained source window.
                tried=[ix for ix in by_start[mint] if ix in attempted]
                other=[ix for ix in by_start[mint] if ix not in attempted and ix not in alternative_indices]
                by_start[mint]=tried+alternative_indices+other
            else:
                entry["source_selection"]="CAPTURED_PRIMARY_CANDIDATE"
                rows.append(entry)
                captured_starts.add(route["start_mint"])
        else:
            blocked.append(entry)
        (root/"three-hop-inventory.json").write_text(json.dumps(
            {"status":"SOURCE_THREE_HOP_INVENTORY",
             "cycle_count":len(selected),"shard_index":shard_index,
             "shard_count":shard_count,"shard_cycle_count":len(rows),
             "attempted_source_captures":len(rows)+len(blocked)+len(deferred),
             "captured_but_not_selected_routes":deferred,
             "captured_but_not_selected_count":len(deferred),
             "source_cliff_selection_is_heuristic":True,
             "selected_graph_start_mints":len(starts),
             "source_captured_start_mints":len(captured_starts),
             "uncaptured_graph_start_mints":sorted(set(starts)-captured_starts),
             "source_capture_policy":"HISTORICAL_SIGNED_HINT_PER_MINT_THEN_DIRECTIONAL_NOVELTY_AND_REDUNDANT_CLIFF_DEFER",
             "historically_signed_route_hints_matched":historical_priority_matches,
             "historical_hint_not_current_verification":True,
             "blocked_source_routes":blocked,
             "cached_distinct_pool_directions":len(venue_cache),
             "source_context_refresh_attempts":sum(
                 r.get("source_context_refresh",{}).get("fresh_capture_attempted") is True
                 for r in rows+blocked+deferred),
             "source_context_refresh_successes":sum(
                 r.get("source_context_refresh",{}).get("fresh_capture_succeeded") is True
                 for r in rows+blocked+deferred),
            "three_hop_truncated":graph.get("cycle_coverage_by_hops",{}).get("3",{}).get("truncated"),
             "routes":rows,**SAFE},indent=2)+"\n")
    if shard_count==1 and target is not None:
        rows,deferred=capture_selection(rows,deferred,target=target)
        captured_starts={r["mints"][0] for r in rows}
        # Persist final selected and deferred inventories even if the target
        # could not be met. Keep each original graph route identity unchanged.
        (root/"three-hop-inventory.json").write_text(json.dumps(
            {"status":"SOURCE_THREE_HOP_INVENTORY",
             "cycle_count":len(selected),"shard_index":shard_index,
             "shard_count":shard_count,"shard_cycle_count":len(rows),
             "attempted_source_captures":len(rows)+len(blocked)+len(deferred),
             "captured_but_not_selected_routes":deferred,
             "captured_but_not_selected_count":len(deferred),
             "source_cliff_selection_is_heuristic":True,
             "selected_graph_start_mints":len(starts),
             "source_captured_start_mints":len(captured_starts),
             "uncaptured_graph_start_mints":sorted(set(starts)-captured_starts),
             "source_capture_policy":"HISTORICAL_SIGNED_HINT_PER_MINT_THEN_DIRECTIONAL_NOVELTY_AND_REDUNDANT_CLIFF_DEFER",
             "historically_signed_route_hints_matched":historical_priority_matches,
             "historical_hint_not_current_verification":True,
             "blocked_source_routes":blocked,
             "cached_distinct_pool_directions":len(venue_cache),
             "source_context_refresh_attempts":sum(
                 r.get("source_context_refresh",{}).get("fresh_capture_attempted") is True
                 for r in rows+blocked+deferred),
             "source_context_refresh_successes":sum(
                 r.get("source_context_refresh",{}).get("fresh_capture_succeeded") is True
                 for r in rows+blocked+deferred),
            "three_hop_truncated":graph.get("cycle_coverage_by_hops",{}).get("3",{}).get("truncated"),
             "routes":rows,**SAFE},indent=2)+"\n")
    if shard_count==1 and target is not None and len(rows)<target:
        raise RuntimeError(f"only {len(rows)}/{target} source-capturable routes; {len(blocked)} blocked")
    return rows

def source_capture_gap_summary(report):
    """Summarize uncaptured starting mints without treating hints as proof.

    A blocked route is not an authenticated simulation failure; do not
    ascribe a failed swap venue to a source-capture exception. This report
    records attempted source-capture alternatives, unique pool identities,
    and coarse diagnostic families only.
    """
    if (not isinstance(report,dict)
            or not isinstance(report.get("uncaptured_graph_start_mints"),list)
            or not isinstance(report.get("blocked_source_routes"),list)):
        raise ValueError("source capture report required")
    from collections import Counter,defaultdict
    missing=report["uncaptured_graph_start_mints"]
    if len(set(missing))!=len(missing) or any(
            not isinstance(m,str) or not m for m in missing):
        raise ValueError("malformed uncaptured mint identities")
    grouped=defaultdict(list)
    for row in report["blocked_source_routes"]:
        if not isinstance(row,dict):
            raise ValueError("malformed blocked source capture")
        mints=row.get("mints")
        if not isinstance(mints,list) or not mints or not isinstance(mints[0],str):
            raise ValueError("blocked source route missing start mint")
        grouped[mints[0]].append(row)
    details={}
    for mint in sorted(missing):
        rows=grouped.get(mint,[])
        if any(row.get("source_status")!="CAPTURE_BLOCKED" for row in rows):
            raise ValueError("untrusted source capture status")
        pools={(venue,pool) for row in rows
               for venue,pool in zip(row.get("venues",[]),row.get("pools",[]))
               if isinstance(venue,str) and isinstance(pool,str)}
        family_counts=Counter()
        for row in rows:
            diagnostic=row.get("diagnostic","")
            if not isinstance(diagnostic,str):
                raise ValueError("invalid capture diagnostic")
            # Group exception-family prefixes, not potentially sensitive RPC
            # responses, endpoint URLs, or misleading swap error inferences.
            prefix=diagnostic.split(":",1)[0].strip()
            family=prefix if prefix in (
                "ValueError","KeyError","TypeError","RuntimeError",
                "OSError","TimeoutError") else "UNCLASSIFIED"
            family_counts[family]+=1
        details[mint]={"source_capture_attempts":len(rows),
                       "distinct_attempted_pools":len(pools),
                       "diagnostic_families":dict(sorted(family_counts.items())),
                       "no_source_capture_attempt":not bool(rows)}
    return {"status":"SOURCE_CAPTURE_START_MINT_GAP_AUDIT",
        "uncaptured_start_mints":len(missing),
        "uncaptured_with_attempts":sum(
            bool(details[m]["source_capture_attempts"]) for m in missing),
        "uncaptured_without_attempts":sum(
            details[m]["no_source_capture_attempt"] for m in missing),
        "per_start_mint":details,
        "not_signed_simulation_evidence":True,**SAFE}


def signed_swap_failure(error):
    return (isinstance(error,ValueError) and any(prefix in str(error) for prefix in
                ("signed prefix simulation failed","signed atomic simulation failed")))


def recorded_positive_failure(receipt,fixture,amount):
    """Re-decode a rejected positive packet before allowing a research retry.

    No RPC, no new signing and no acceptance: the response is retained local
    simulation evidence, not a cryptographically attested SVM execution.
    """
    if not isinstance(receipt,dict) or receipt.get("status")!="UNVERIFIED":
        return None
    response=receipt.get("recorded_rejected_positive_response")
    if not isinstance(response,dict):
        return None
    err=response.get("err")
    details=err.get("InstructionError") if isinstance(err,dict) else None
    if (not isinstance(details,list) or len(details)!=2
            or type(details[0]) is not int or not isinstance(details[1],dict)
            or type(details[1].get("Custom")) is not int):
        return None
    from arb.blockzilla_multihop import decode_packet
    from arb.next_ten_fork_pool_probe import PROGRAMS
    from arb.next_ten_signed_atomic_offline import top_level_events
    from arb.source_snapshot_manifest import verify
    verify(fixture)
    venues=fixture["route_venues"];pools=fixture["route_pool_addresses"];mints=fixture["route_mints"]
    n=len(venues);index=details[0]
    if (type(amount) is not int or not 0<amount<2**64 or not 0<=index<n
            or receipt.get("execution_environment")!="ISOLATED_SURFPOOL_OFFLINE"
            or any(fixture.get(k) is not False for k in SAFE)
            or any(receipt.get(k) is not False for k in (*SAFE,"signed_atomic_simulation_verified",
                "rollback_failure_case_verified","signed_cpi_per_leg_verified"))
            or receipt.get("signed_packet_crypto_bound") is not True
            or receipt.get("positive_error")!=str(err)
            or receipt.get("route_venues")!=venues or receipt.get("route_pool_addresses")!=pools
            or receipt.get("route_mints")!=mints
            or receipt.get("state_accounts_observed_slot")!=fixture["state_accounts_observed_slot"]
            or receipt.get("state_account_manifest_sha256")!=fixture["state_account_manifest_sha256"]
            or receipt.get("initial_balances_base_units")!=[amount]+[0]*n
            or not isinstance(receipt.get("planned_inputs"),list)
            or len(receipt["planned_inputs"])!=n or receipt["planned_inputs"][0]!=amount
            or any(type(a) is not int or not 0<a<2**64 for a in receipt["planned_inputs"])):
        raise ValueError("rejected positive receipt identity mismatch")
    context=receipt["recorded_rejected_packet_evidence"]
    if (context.get("persistent_before")!=[amount]+[0]*n
            or context.get("persistent_after_rejected")!=context["persistent_before"]):
        raise ValueError("rejected positive persistent balances mismatch")
    tx,_,keys=decode_packet(receipt["signed_transaction_wire_base64"],
        receipt["signed_transaction_sha256"],receipt["signed_transaction_signature"],
        context["isolated_lookup_account"])
    programs=[PROGRAMS[v] for v in venues]
    accounts=context["ephemeral_token_accounts"]
    if (len(accounts)!=n+1 or len(set(accounts))!=n+1
            or str(keys[0])!=context["ephemeral_authority"]
            or len(tx.message.instructions)!=n):
        raise ValueError("rejected positive packet account identity mismatch")
    from arb.fixture_quote_execution_pipeline import extract_pool_states
    from arb.venue_swap_adapter import audit_exact_input_payload
    source_rows=extract_pool_states(fixture)
    if len(source_rows)!=n:
        raise ValueError("rejected positive source pool inventory differs")
    static_count=len(tx.message.account_keys)
    counts=(receipt.get("resolved_account_key_count"),receipt.get("static_account_key_count"),
            receipt.get("lookup_account_key_count"))
    if (any(type(v) is not int for v in counts)
            or counts!=(len(keys),static_count,len(keys)-static_count)
            or len(keys)!=len(set(keys))):
        raise ValueError("rejected positive resolved account key counts differ")
    for i,ix in enumerate(tx.message.instructions):
        ordered=[str(keys[k]) for k in ix.accounts]
        metas=set(ordered)
        source=source_rows[i]
        if (str(keys[ix.program_id_index])!=programs[i] or pools[i] not in metas
                or not set(accounts[i:i+2])<=metas
                or source["venue"]!=venues[i] or source["address"]!=pools[i]):
            raise ValueError("rejected positive packet route mismatch")
        # Reuse the native ABI decoder with unchanged comparison bytes.
        # This checks encoded amount, direction and min-out=1; no negative
        # simulation or rollback acceptance is claimed for this packet.
        payload=bytes(ix.data)
        audit_exact_input_payload(venues[i],source["decoded_pool_state"],
            mints[i],mints[i+1],payload,payload,receipt["planned_inputs"][i],final_leg=False)
        aux=fixture["leg_evidence_by_index"][i].get("auxiliary",{})
        if venues[i]=="orca" and aux.get("orca_tick_array_policy") is not None:
            from arb.whirlpool_ticks import audit_canonical_whirlpool_instruction
            audit_canonical_whirlpool_instruction(fixture,i,ordered,
                authority=context["ephemeral_authority"],user_input=accounts[i],user_output=accounts[i+1])
        if venues[i]=="meteora_dlmm":
            from arb.meteora_dlmm_bin_preflight import BITMAP_PATH_MODE,audit_initialized_bitmap_instruction
            directional=aux.get("directional_bin_source")
            if isinstance(directional,dict) and directional.get("mode")==BITMAP_PATH_MODE:
                audit_initialized_bitmap_instruction(fixture,leg_index=i,
                    ordered_metas=ordered,authority=context["ephemeral_authority"],
                    user_input=accounts[i],user_output=accounts[i+1])
        elif venues[i]=="raydium_clmm":
            from arb.raydium_clmm_ticks import verify_captured_direction
            extension,directional=verify_captured_direction(pools[i],mints[i],aux,fixture)
            if extension is not None and not {extension,*aux["extended_tick_source"]["ordered_arrays"]}<=metas:
                raise ValueError("rejected positive CLMM extension accounts differ")
            if directional is not None and [a for a in ordered if a in set(directional)]!=directional:
                raise ValueError("rejected positive CLMM directional account order differs")
    logs=response.get("logs")
    expected=[event for p in programs[:index] for event in ([p,"invoke"],[p,"success"])]
    expected.extend(([programs[index],"invoke"],[programs[index],"failed"]))
    if (not isinstance(logs,list) or any(not isinstance(l,str) for l in logs)
            or top_level_events(logs,set(programs))!=expected):
        raise ValueError("rejected positive program trace mismatch")
    return ValueError("signed atomic simulation failed: "+str(err)+
                      "; program_log_tail="+repr(logs[-8:]))


def orca_tick_array_input_retries(error, venues, amount):
    """Bounded smaller-input hypotheses for isolated Orca prefix error 6038.

    A range-exhaustion hypothesis is not proof of route success. Every retry
    still requires the same independently signed and rollback-verified receipt.
    """
    context=failed_instruction_context({"venues":venues,
                                        "pools":[""]*len(venues)},str(error))
    if (not isinstance(error,ValueError) or
            not signed_swap_failure(error) or
            context.get("failed_venue")!="orca" or
            context.get("program_error_code")!=6038):
        return []
    values=[amount//10,amount//100]
    return [a for i,a in enumerate(values) if a>0 and a<amount and
            a not in values[:i]]


def zero_output_input_retries(error, venues, amount):
    """Bounded higher-input hypotheses for signed prefix zero-output errors.

    Orca 6036 (AmountOutBelowMinimum) and Raydium CPMM 2505 (RequireGt)
    sometimes arise from amount quantization. Neither error establishes
    profitability, and only newly signed, rollback-verified receipts count.
    Keep trials bounded and avoid overflowing the signed u64 domain.
    """
    context=failed_instruction_context({"venues":venues,
                                        "pools":[""]*len(venues)},str(error))
    if not isinstance(error,ValueError) or not signed_swap_failure(error):
        return []
    venue,code=context.get("failed_venue"),context.get("program_error_code")
    if (venue,code) not in (("orca",6036),("raydium_cpmm",2505)):
        return []
    # Treat a CPMM 2505 as a potential amount-quantization issue only
    # when the program log explicitly reports a zero-side comparison.
    if venue=="raydium_cpmm" and not ("Left: 0" in str(error) and
                                    "Right: 0" in str(error)):
        return []
    return [amount*factor for factor in (10,100)
            if amount*factor<2**64]


def dlmm_bin_array_input_retries(error, venues, amount):
    """Test bounded smaller exact inputs only for proven DLMM bin-array 3005.

    Anchor 3005 is generic AccountNotEnoughKeys; never use it as a retry
    signal without both the signed-prefix failure and bin_array log identity.
    No missing bin array is created, and retries require full signed rollback
    evidence just like every original route.
    """
    context=failed_instruction_context(
        {"venues":venues,"pools":[""]*len(venues)},str(error))
    message=str(error)
    if (not isinstance(error,ValueError) or
            not signed_swap_failure(error) or
            context.get("failed_venue")!="meteora_dlmm" or
            context.get("program_error_code")!=3005 or
            "account: bin_array" not in message or
            "AccountNotEnoughKeys" not in message):
        return []
    values=[amount//10,amount//100]
    return [a for i,a in enumerate(values) if a>0 and a<amount and
            a not in values[:i]]



def dlmm_insufficient_output_input_retries(error, venues, amount):
    """Independent amount hypotheses for DLMM's observed 6039 prefix error.

    Do not alter the nonzero minimum output, accounts, or rollback gate.
    The error is not proof of quantization or executable liquidity.
    """
    message=str(error)
    if (not isinstance(error,ValueError)
            or type(amount) is not int or not 0<amount<2**64
            or not signed_swap_failure(error)
            or "Error Code: InsufficientOutAmount." not in message
            or "Error Number: 6039." not in message):
        return []
    context=failed_instruction_context(
        {"venues":venues,"pools":[""]*len(venues)},message)
    if (context.get("failed_venue")!="meteora_dlmm"
            or context.get("program_error_code")!=6039):
        return []
    return [candidate for candidate in (amount*10,amount//10)
            if 0<candidate<2**64 and candidate!=amount]


def raydium_amm_v4_slippage_input_retries(error, venues, amount):
    """Bounded larger signed inputs for AMM v4's explicit error 30.

    This is a quantization/liquidity hypothesis, NOT an assertion that
    slippage is acceptable or that any route is executable. The signed
    builder retains a nonzero minimum output; every attempt requires its
    own signed-prefix simulation plus atomic/rollback verification.
    """
    message=str(error)
    context=failed_instruction_context(
        {"venues":venues,"pools":[""]*len(venues)},message)
    if (not isinstance(error,ValueError) or
            not signed_swap_failure(error) or
            context.get("failed_venue")!="raydium_amm_v4" or
            context.get("program_error_code")!=30 or
            "AMM error: Exceeded desired slippage limit." not in message):
        return []
    return [amount*factor for factor in (10,100) if
            amount*factor<2**64]



def damm_v2_slippage_input_retries(error,venues,amount):
    """Try bounded independent sizes for the official DAMM v2 6002 error.

    The existing prefix and full atomic simulator retains nonzero output
    thresholds; a retry never changes slippage limits or proves liquidity.
    Larger amounts can resolve integer dust, while a smaller amount can
    fit bounded source liquidity. Neither hypothesis is acceptance.
    """
    message=str(error)
    context=failed_instruction_context({"venues":venues,"pools":[""]*len(venues)},message)
    if (not isinstance(error,ValueError)
            or type(amount) is not int or not 0<amount<2**64
            or not signed_swap_failure(error)
            or context.get("failed_venue")!="meteora_damm_v2"
            or context.get("program_error_code")!=6002):
        return []
    return [candidate for candidate in (amount*10,amount//10)
            if 0<candidate<2**64 and candidate!=amount]


def clmm_small_output_input_retries(error,venues,amount):
    """Bounded dust hypothesis for observed CLMM TooSmallInputOrOutputAmount."""
    if (not signed_swap_failure(error) or type(amount) is not int or not 0<amount<2**64
            or "Error Code: TooSmallInputOrOutputAmount." not in str(error)
            or "Error Number: 6022." not in str(error)):
        return []
    ctx=failed_instruction_context({"venues":venues,"pools":[""]*len(venues)},str(error))
    if (ctx.get("failed_venue"),ctx.get("program_error_code"))!=("raydium_clmm",6022):
        return []
    return [amount*f for f in (10,100,1000) if amount*f<2**64]


def dlmm_directional_exhaustion_retries(fixture,error,venues,amount):
    """Try smaller input only with real captured directional MM output depth."""
    if not signed_swap_failure(error) or type(amount) is not int or not 0<amount<2**64:
        return []
    ctx=failed_instruction_context({"venues":venues,"pools":[""]*len(venues)},str(error))
    code=ctx.get("program_error_code")
    if (ctx.get("failed_venue")!="meteora_dlmm" or code not in (6036,6037)
            or ("Error Code: BitmapExtensionAccountIsNotProvided." if code==6036 else
                "Error Code: CannotFindNonZeroLiquidityBinArrayId.") not in str(error)):
        return []
    from arb.meteora_dlmm_source_bin_decoder import source_directional_mm_coverage
    try:
        coverage,_=source_directional_mm_coverage(fixture,ctx["failed_instruction_index"])
    except (ValueError,KeyError,TypeError,ArithmeticError):
        return []
    if coverage["matching_orders_blocked"]:
        from arb.meteora_dlmm_source_bin_decoder import source_directional_order_capacity
        try:
            order=source_directional_order_capacity(fixture,ctx["failed_instruction_index"],amount_in=amount)
        except (ValueError,KeyError,TypeError,ArithmeticError):
            return []
        if order is None or not order["capacity"]["funded_bins"]:
            return []
    elif not coverage["funded_bins"]:
        return []
    return [a for a in (amount//10,amount//100,amount//1000) if a>0]


def first_leg_source_size_plan(fixture,error,amount):
    if not isinstance(error,ValueError) or not signed_swap_failure(error):
        return None
    venues=fixture.get("route_venues",[]);pools=fixture.get("route_pool_addresses",[])
    context=failed_instruction_context({"venues":venues,"pools":pools},str(error))
    if (context.get("failed_venue")=="meteora_damm_v2"
            and context.get("program_error_code")==6015
            and "Error Code: PriceRangeViolation." in str(error)
            and "Error Number: 6015." in str(error)):
        if context.get("failed_instruction_index")==0:
            from arb.meteora_damm_v2_native_quote import source_range_size_plan
            return source_range_size_plan(fixture,amount_in=amount)
        from arb.m5_source_indicative_route_chain import source_range_route_size_plan
        return source_range_route_size_plan(fixture,amount_in=amount,
            failed_leg=context["failed_instruction_index"])
    if context.get("failed_instruction_index")!=0:
        if (context.get("failed_venue")=="meteora_dlmm"
                and context.get("program_error_code") in (6036,6037)
                and ("Error Code: BitmapExtensionAccountIsNotProvided."
                     if context["program_error_code"]==6036 else
                     "Error Code: CannotFindNonZeroLiquidityBinArrayId.") in str(error)
                and fixture.get("contextual_source_clock") is not None):
            from arb.m5_source_indicative_route_chain import source_range_route_size_plan
            return source_range_route_size_plan(fixture,amount_in=amount,
                failed_leg=context["failed_instruction_index"],failed_venue="meteora_dlmm")
        return None
    if context.get("failed_venue")=="meteora_damm_v2" and context.get("program_error_code")==6002:
        from arb.meteora_damm_v2_native_quote import source_dust_size_plan
        return source_dust_size_plan(fixture,amount_in=amount)
    if (context.get("failed_venue")=="meteora_dlmm"
            and context.get("program_error_code") in (6036,6037)):
        from arb.meteora_dlmm_source_bin_decoder import (
            source_active_bin_size_plan,source_directional_bin_size_plan)
        active=None
        if context["program_error_code"]==6036:
            try:
                active=source_active_bin_size_plan(fixture,amount_in=amount)
            except (ValueError,KeyError,TypeError,ArithmeticError):
                # A missing active-bin sizing hypothesis is not a source
                # exemption; the alternative independently verifies the
                # original bitmap, accounts and directional bin sequence.
                pass
            if active is not None and active["candidate_amounts"]:
                return active
        try:
            directional=source_directional_bin_size_plan(fixture,amount_in=amount)
        except (ValueError,KeyError,TypeError,ArithmeticError):
            if active is not None:
                return active
            raise
        return directional
    return None


def dust_route_retry_plan(fixture,error,venues,initial,excluded):
    """Accept only observed amount-quantization error identities."""
    if not signed_swap_failure(error):
        return None
    context=failed_instruction_context({"venues":venues,"pools":[""]*len(venues)},str(error))
    venue=context.get("failed_venue");code=context.get("program_error_code")
    message=str(error)
    dust=(
        (venue=="meteora_damm_v2" and code==6002 and "Error Code: ExceededSlippage." in message)
        or (venue=="raydium_clmm" and code==6022 and "Error Code: TooSmallInputOrOutputAmount." in message)
        or (venue=="raydium_cpmm" and code==2505 and "Left: 0" in message and "Right: 0" in message)
        or (venue=="meteora_dlmm" and code==6039 and "Error Code: InsufficientOutAmount." in message)
        or (venue=="orca" and code==6036 and "Error Code: AmountOutBelowMinimum." in message)
        or (venue=="pumpswap" and code==6004 and "Error Code: ExceededSlippage." in message
            and "Error Number: 6004." in message and "Left: 0" in message and "Right: 1" in message))
    if not dust or not isinstance(fixture,dict) or fixture.get("contextual_source_clock") is None:
        return None
    from arb.m5_source_indicative_route_chain import source_dust_route_size_plan
    return source_dust_route_size_plan(fixture,amount_in=initial,
        failed_leg=context["failed_instruction_index"],excluded=excluded)


def primary_retry_amounts(row,fixture,error,initial,requested):
    """Apply one bounded retry schedule to either a signed prefix or full rejection."""
    venues=row["venues"]
    amounts=[initial]
    for fn in (orca_tick_array_input_retries,zero_output_input_retries,
               dlmm_bin_array_input_retries,dlmm_insufficient_output_input_retries,
               raydium_amm_v4_slippage_input_retries,clmm_small_output_input_retries):
        amounts.extend(fn(error,venues,initial))
    amounts.extend(dlmm_directional_exhaustion_retries(fixture,error,venues,initial))
    try:
        size_plan=first_leg_source_size_plan(fixture,error,initial)
    except (ValueError,KeyError,TypeError,ArithmeticError) as exc:
        size_plan=None
        row["source_size_plan_blocker"]=str(exc)[:180]
    if size_plan is not None:
        row["source_size_plan"]=size_plan
        row["source_size_plan_trigger"]=str(error)[:950]
        if size_plan["candidate_amounts"]:
            amounts=[initial,*size_plan["candidate_amounts"]]
    if size_plan is None or not size_plan["candidate_amounts"]:
        amounts.extend(damm_v2_slippage_input_retries(error,venues,initial))
        if initial!=requested:
            amounts.insert(1,requested)
    amounts=list(dict.fromkeys(amounts))
    # Keep the established native first-leg selection invariant. Extended
    # research is only added when that plan did not yield a candidate.
    if size_plan is None or not size_plan["candidate_amounts"]:
        try:
            extra=dust_route_retry_plan(fixture,error,venues,initial,amounts)
        except (ValueError,KeyError,TypeError,ArithmeticError,OSError,RuntimeError) as exc:
            extra=None
            row["source_dust_route_plan_blocker"]=type(exc).__name__
        if extra is not None:
            row["source_dust_route_plan"]=extra
            row["source_dust_route_plan_trigger"]=str(error)
            amounts.extend(extra["candidate_amounts"])
    return list(dict.fromkeys(amounts))


def record_retry_schedule(row,fixture,error,initial,requested):
    """Bind the immutable first-failure schedule before another signed trial."""
    if not signed_swap_failure(error):
        raise ValueError("retry schedule requires recorded signed failure")
    if "signed_retry_schedule" in row:
        raise ValueError("retry schedule cannot change after first rejection")
    range_evidence=source_zero_range_retry_evidence(row,fixture,error)
    dlmm_evidence=source_zero_dlmm_retry_evidence(row,fixture,error)
    amounts=([initial] if range_evidence is not None or dlmm_evidence is not None else
             primary_retry_amounts(row,fixture,error,initial,requested))
    row["signed_retry_schedule"]={"policy":(DAMM_ZERO_RANGE_RETRY_POLICY if range_evidence is not None
                                            else DLMM_CAPACITY_RETRY_POLICY if dlmm_evidence is not None
                                            else "FIRST_SIGNED_FAILURE_BOUNDED_RETRY_V1"),
        "trigger":str(error),"initial_amount":initial,"requested_amount":requested,
        "planned_amounts":amounts,"prefix_exception_cryptographically_attested":False,
        **({"source_range_evidence":range_evidence} if range_evidence is not None else {}),
        **({"source_dlmm_capacity_evidence":dlmm_evidence} if dlmm_evidence is not None else {}),**SAFE}
    return amounts


def audit_retry_schedule(row,fixture,requested):
    """Recompute all tried amounts, including schedules triggered by prefixes.

    A recorded prefix exception is NOT a retained signed packet. The audit
    checks schedule policy and source sizing, not the authenticity of a
    prefix RPC error. Full rejected packet evidence is checked separately.
    """
    attempts=row.get("signed_exact_input_attempts",[])
    if not isinstance(attempts,list) or any(not isinstance(a,dict)
            or type(a.get("amount_base_units")) is not int
            or not 0<a["amount_base_units"]<2**64 for a in attempts):
        raise ValueError("invalid signed retry attempt inventory")
    tried=[a["amount_base_units"] for a in attempts]
    if len(tried)!=len(set(tried)):
        raise ValueError("duplicate signed retry input")
    schedule=row.get("signed_retry_schedule")
    if schedule is None:
        if len(tried)>1:
            raise ValueError("multiple signed inputs without original retry schedule")
        return None
    if (not tried or not isinstance(schedule,dict)
            or schedule.get("policy") not in ("FIRST_SIGNED_FAILURE_BOUNDED_RETRY_V1",
                                              DAMM_ZERO_RANGE_RETRY_POLICY,DLMM_CAPACITY_RETRY_POLICY)
            or schedule.get("initial_amount")!=tried[0]
            or schedule.get("requested_amount")!=requested
            or any(schedule.get(k) is not False for k in (*SAFE,"prefix_exception_cryptographically_attested"))):
        raise ValueError("signed retry schedule identity differs")
    trigger=schedule.get("trigger")
    diagnostic=attempts[0].get("diagnostic")
    status=attempts[0].get("status")
    if (not isinstance(trigger,str) or not signed_swap_failure(ValueError(trigger))
            or status not in ("PREFIX_OR_PREPARATION_REJECTED","RECEIPT_REJECTED_RETRY","RECEIPT_RETURNED")
            or (status!="RECEIPT_RETURNED" and (not isinstance(diagnostic,str) or not diagnostic
                or diagnostic!=trigger[:450 if status=="PREFIX_OR_PREPARATION_REJECTED" else 950]))
            or (status=="RECEIPT_RETURNED" and (len(tried)!=1
                or row.get("simulation_status")!="SIGNED_SIMULATION_NOT_VERIFIED"))):
        raise ValueError("signed retry schedule first failure differs")
    scratch={"venues":row["venues"]}
    range_evidence=source_zero_range_retry_evidence(row,fixture,ValueError(trigger))
    dlmm_evidence=source_zero_dlmm_retry_evidence(row,fixture,ValueError(trigger))
    if schedule["policy"]==DLMM_CAPACITY_RETRY_POLICY:
        if dlmm_evidence is None or schedule.get("source_dlmm_capacity_evidence")!=dlmm_evidence:
            raise ValueError("signed DLMM capacity retry evidence differs")
        if "source_range_evidence" in schedule:
            raise ValueError("unexpected DAMM retry evidence")
        expected=[tried[0]]
    elif schedule["policy"]==DAMM_ZERO_RANGE_RETRY_POLICY:
        if (range_evidence is None or schedule.get("source_range_evidence")!=range_evidence
                or "source_dlmm_capacity_evidence" in schedule):
            raise ValueError("signed zero-range retry evidence differs")
        expected=[tried[0]]
    else:
        if (range_evidence is not None or "source_range_evidence" in schedule
                or dlmm_evidence is not None or "source_dlmm_capacity_evidence" in schedule):
            raise ValueError("signed zero-range retry policy missing or unexpected")
        expected=primary_retry_amounts(scratch,fixture,ValueError(trigger),tried[0],requested)
    if schedule.get("planned_amounts")!=expected or tried!=expected[:len(tried)]:
        raise ValueError("signed retry schedule amounts differ")
    for key in ("source_size_plan","source_size_plan_trigger","source_dust_route_plan","source_dust_route_plan_trigger"):
        if scratch.get(key)!=row.get(key):
            raise ValueError("signed retry schedule source model differs")
    if any(a.get("status")=="RECEIPT_RETURNED" for a in attempts[:-1]):
        raise ValueError("additional signed retry after returned receipt")
    return {"status":"SOURCE_RETRY_SCHEDULE_RECOMPUTED","attempted_amounts":tried,
        "planned_amounts":expected,"first_failure_status":status,
        **({"source_range_evidence":range_evidence} if range_evidence is not None else {}),
        **({"source_dlmm_capacity_evidence":dlmm_evidence} if dlmm_evidence is not None else {}),
        "prefix_exception_cryptographically_attested":False,**SAFE}


def retain_rejected_retry(root,row,attempt,receipt,error):
    import hashlib
    rid=row["id"]
    from arb.m5_primary_source_identity import source_identity
    # The route's canonical source name prevents an attacker-controlled path.
    source_identity(row)
    number=len(row["signed_exact_input_attempts"])
    name="rejected-retry-%s-%02d.json"%(rid,number)
    raw=(json.dumps(receipt,indent=2)+"\n").encode()
    (root/name).write_bytes(raw)
    attempt.update(status="RECEIPT_REJECTED_RETRY",diagnostic=str(error)[:950],
                   rejected_receipt=name,rejected_receipt_sha256=hashlib.sha256(raw).hexdigest())


def audit_rejected_retry_receipts(root,report):
    """Independently bind every retained full-packet retry to the source and schedule."""
    import hashlib
    from arb.m5_primary_source_identity import source_identity
    seen=set()
    for row in report["routes"]:
        attempts=row.get("signed_exact_input_attempts",[])
        if not any(a.get("status")=="RECEIPT_REJECTED_RETRY" for a in attempts):
            continue
        rid,name=source_identity(row)
        fixture_raw=(root/name).read_bytes()
        if hashlib.sha256(fixture_raw).hexdigest()!=row.get("source_fixture_sha256"):
            raise ValueError("rejected retry source differs from original capture")
        fixture=json.loads(fixture_raw)
        for i,attempt in enumerate(attempts):
            if attempt.get("status")!="RECEIPT_REJECTED_RETRY":
                continue
            expected="rejected-retry-%s-%02d.json"%(rid,i+1)
            if attempt.get("rejected_receipt")!=expected:
                raise ValueError("rejected retry receipt identity mismatch")
            raw=(root/expected).read_bytes()
            if hashlib.sha256(raw).hexdigest()!=attempt.get("rejected_receipt_sha256"):
                raise ValueError("rejected retry receipt digest mismatch")
            receipt=json.loads(raw)
            error=recorded_positive_failure(receipt,fixture,attempt["amount_base_units"])
            if error is None or attempt.get("diagnostic")!=str(error)[:950]:
                raise ValueError("rejected retry is not a source-bound signed failure")
            signature=receipt["signed_transaction_signature"]
            if signature in seen:
                raise ValueError("duplicate rejected retry packet signature")
            seen.add(signature)
            # No fresh retry schedule is chosen after the first attempt.
            # Recompute the exact schedule from the original failure.
            if i==0:
                scratch={"venues":row["venues"]}
                schedule=primary_retry_amounts(scratch,fixture,error,
                    attempt["amount_base_units"],report["requested_exact_input_base_units"])
                if len(schedule)<2 or schedule[:len(attempts)]!=[a["amount_base_units"] for a in attempts]:
                    raise ValueError("rejected retry amount schedule differs")
                for key in ("source_size_plan","source_size_plan_trigger",
                            "source_dust_route_plan","source_dust_route_plan_trigger"):
                    if scratch.get(key)!=row.get(key):
                        raise ValueError("rejected retry source sizing differs")
    return seen


PRIMARY_CLOCK_POLICY="ASCENDING_SOURCE_SLOT_CONTEXTUAL_REPLAY_WHEN_REACHABLE_V1"


def primary_clock_execution_order(root,rows):
    """Keep shard membership and persisted route order, execute by source slot."""
    import hashlib
    from arb.next_ten_fork_pool_probe import contextual_pricing_clock
    ranked=[]
    for i,row in enumerate(rows):
        if row["source_status"]!="CAPTURED":
            continue
        raw=(root/row["fixture"]).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=row["source_fixture_sha256"]:
            raise ValueError("primary clock schedule fixture digest differs")
        f=json.loads(raw)
        source_slot=f["state_accounts_observed_slot"]
        if type(source_slot) is not int or not 0<source_slot<2**64:
            raise ValueError("invalid primary clock schedule source slot")
        clock=contextual_pricing_clock(f)
        target=clock["clock"]["slot"] if clock is not None else source_slot
        ranked.append((target,i,row))
    return [row for _,_,row in sorted(ranked,key=lambda x:x[:2])]


def primary_clock_selection(fixture,before):
    from arb.next_ten_fork_pool_probe import contextual_pricing_clock
    from arb.m5_economic_campaign import economic_clock_selection
    clock=contextual_pricing_clock(fixture)
    if clock is not None:
        return economic_clock_selection(fixture,before)
    if (not isinstance(before,dict) or type(before.get("slot")) is not int
            or before["slot"]<0 or type(before.get("unix_timestamp")) is not int
            or before["unix_timestamp"]<0):
        raise ValueError("invalid offline primary Clock observation")
    return {"policy":PRIMARY_CLOCK_POLICY,"source_pricing_clock":None,
        "offline_before_selection":before,"use_contextual_replay":False,
        "reason":"SOURCE_CONTEXTUAL_CLOCK_UNAVAILABLE","source_bank_reproduced":False,**SAFE}


def verify_primary_clock_selection(fixture,attempt,receipt):
    claim=attempt.get("clock_selection")
    if not isinstance(claim,dict) or claim!=primary_clock_selection(fixture,claim.get("offline_before_selection")):
        raise ValueError("primary clock selection differs on recheck")
    if claim["source_pricing_clock"] is not None:
        from arb.m5_economic_campaign import verify_economic_clock_selection
        verify_economic_clock_selection(fixture,attempt,receipt)
    elif "contextual_clock_replay" in receipt:
        raise ValueError("unavailable source Clock cannot support contextual replay")
    return claim


def offline_simulate(rpc,directory,*,amount=100000,shard_index=0,shard_count=1,
                     contextual_clock=False):
    from arb.pumpswap_local_simulation import local_rpc_only
    from arb.next_ten_signed_atomic_offline import run_four_to_six_venue
    import os
    local_rpc_only(rpc)
    if os.environ.get("SURFPOOL_EXPLICITLY_OFFLINE")!="1" or os.environ.get("SURFPOOL_DATASOURCE_RPC_URL"):
        raise ValueError("source-disconnected explicit offline Surfpool required")
    if type(amount)is not int or not 0<amount<2**64:
        raise ValueError("positive u64 exact input required")
    root=Path(directory)
    report=json.loads((root/"three-hop-inventory.json").read_text())
    if (type(shard_index)is not int or type(shard_count)is not int
            or shard_count<1 or not 0<=shard_index<shard_count):
        raise ValueError("invalid offline route shard")
    report["routes"]=[row for j,row in enumerate(report["routes"])
                      if j % shard_count == shard_index]
    report["shard_index"]=shard_index
    report["shard_count"]=shard_count
    report["shard_cycle_count"]=len(report["routes"])
    report["requested_exact_input_base_units"]=amount
    if type(contextual_clock) is not bool:
        raise ValueError("explicit primary contextual clock policy required")
    execution_rows=primary_clock_execution_order(root,report["routes"]) if contextual_clock else report["routes"]
    if contextual_clock:
        report["primary_clock_policy"]=PRIMARY_CLOCK_POLICY
        report["clock_execution_route_ids"]=[r["id"] for r in execution_rows]
    for row in execution_rows:
        if row["source_status"]!="CAPTURED":
            continue
        row["atomic_build_status"]="BUILD_ATTEMPTED_NO_SIGNED_PACKET"
        row["simulation_status"]="NOT_ATTEMPTED"
        fixture=None
        try:
            fixture=json.loads((root/row["fixture"]).read_text())
            from arb.dlmm_offline_clock import align_permissioned_dlmm_clock
            if not contextual_clock:
                row["offline_clock_alignment"]=align_permissioned_dlmm_clock(rpc,fixture)
            row["signed_exact_input_attempts"]=[]
            initial_amount=amount
            if fixture.get("contextual_source_clock") is not None:
                from arb.m5_source_indicative_route_chain import primary_economic_size_plan
                plan=primary_economic_size_plan(fixture,amount_in=amount)
                row["pre_sign_economic_size_plan"]=plan
                initial_amount=plan["initial_signed_input"]
            retry_amounts=[initial_amount]
            receipt=None
            for amount_index,exact_input in enumerate(retry_amounts):
                try:
                    attempt={"amount_base_units":exact_input,"status":"RUNNING"}
                    row["signed_exact_input_attempts"].append(attempt)
                    if fixture.get("contextual_source_clock") is not None:
                        from arb.m5_source_indicative_route_chain import contextual_economic_model
                        attempt["pre_sign_source_economics"]=contextual_economic_model(
                            fixture,amount_in=exact_input)
                    options={}
                    if contextual_clock:
                        from arb.dlmm_offline_clock import select_contextual_signing_clock
                        options["contextual_clock_selector"]=lambda: select_contextual_signing_clock(
                            rpc,fixture,attempt,primary_clock_selection)
                    receipt=run_four_to_six_venue(
                        rpc,fixture,amount_in=exact_input,
                        ephemeral_source_registry=True,retain_audit_evidence=True,**options)
                    if contextual_clock and receipt.get("signed_atomic_simulation_verified") is True:
                        verify_primary_clock_selection(fixture,attempt,receipt)
                    error=recorded_positive_failure(receipt,fixture,exact_input)
                    if error is not None:
                        if amount_index==0:
                            retry_amounts[:]=record_retry_schedule(
                                row,fixture,error,initial_amount,amount)
                        if amount_index<len(retry_amounts)-1:
                            retain_rejected_retry(root,row,attempt,receipt,error)
                            continue
                    attempt["status"]="RECEIPT_RETURNED"
                    row["signed_exact_input_base_units"]=exact_input
                    break
                except ValueError as error:
                    attempt["status"]="PREFIX_OR_PREPARATION_REJECTED"
                    attempt["diagnostic"]=str(error)[:450]
                    from arb.atomic_graph_coordinator import SignedPrefixFailure
                    if isinstance(error,SignedPrefixFailure):
                        from arb.m5_signed_prefix_failure import retain_prefix_failure
                        retain_prefix_failure(root,row,attempt,amount_index,error.packet,fixture)
                    if amount_index==0 and signed_swap_failure(error):
                        retry_amounts[:]=record_retry_schedule(
                            row,fixture,error,initial_amount,amount)
                    if amount_index==len(retry_amounts)-1:
                        raise
            (root/("receipt-"+row["id"]+".json")).write_text(
                json.dumps(receipt,indent=2)+"\n")
            if receipt.get("signed_packet_crypto_bound") is True and receipt.get("signed_transaction_signature"):
                row["atomic_build_status"]="SIGNED_ATOMIC_PACKET_BUILT"
                row["signed_transaction_signature"]=receipt["signed_transaction_signature"]
                row["simulation_status"]=("SIGNED_SIMULATION_AND_ROLLBACK_VERIFIED"
                    if receipt.get("signed_atomic_simulation_verified") is True
                    and receipt.get("rollback_failure_case_verified") is True
                    else "SIGNED_SIMULATION_NOT_VERIFIED")
                row["simulation_detail"]=receipt.get("status")
                row["positive_error"]=receipt.get("positive_error")
                if receipt.get("positive_error") is not None:
                    rejected_response=receipt.get("recorded_rejected_positive_response") or {}
                    row["positive_program_log_tail"]=[str(x)[:180] for x in
                        (rejected_response.get("logs") or receipt.get("positive_logs") or [])[-8:]]
                row.update(failed_instruction_context(row,str(receipt.get("positive_error"))))
                if row["simulation_status"]=="SIGNED_SIMULATION_NOT_VERIFIED":
                    row["diagnostic"]=json.dumps({
                        "receipt_status":receipt.get("status"),
                        "positive_error":receipt.get("positive_error"),
                        "signed_atomic_simulation_verified":receipt.get("signed_atomic_simulation_verified"),
                        "rollback_failure_case_verified":receipt.get("rollback_failure_case_verified"),
                    },sort_keys=True)[:500]
                row["compute_units"]=receipt.get("positive_units_consumed")
            else:
                row["atomic_build_status"]="NO_VERIFIABLE_SIGNED_PACKET"
                row["simulation_status"]="NOT_ATTEMPTED"
                row["diagnostic"]=receipt.get("status")
        except (ValueError,KeyError,TypeError,RuntimeError,OSError) as exc:
            row["diagnostic"]=type(exc).__name__+": "+str(exc)[:950]
            row.update(failed_instruction_context(row,str(exc)))
            if (row.get("failed_venue")=="orca" and
                    row.get("program_error_code")==6038 and
                    isinstance(fixture,dict)):
                # Explain a source-verified zero-liquidity cliff when present.
                # This is diagnostic only: preserve the signed failure.
                from arb.whirlpool_ticks import authenticated_downward_liquidity_cliff
                try:
                    row["orca_source_liquidity_cliff"]=authenticated_downward_liquidity_cliff(
                        fixture,row["failed_instruction_index"])
                except (ValueError,KeyError,TypeError,RuntimeError,OSError) as audit_error:
                    row["orca_source_liquidity_audit_error"]=(
                        type(audit_error).__name__+": "+str(audit_error)[:240])
            row["simulation_status"]="NOT_ATTEMPTED_OR_ABORTED_DURING_PREPARATION"
        report["status"]="OFFLINE_THREE_HOP_ATOMIC_BUILD_AND_SIMULATION_INVENTORY"
        report["build_confirmed"]=sum(r["atomic_build_status"]=="SIGNED_ATOMIC_PACKET_BUILT" for r in report["routes"])
        report["simulations_verified"]=sum(r["simulation_status"]=="SIGNED_SIMULATION_AND_ROLLBACK_VERIFIED" for r in report["routes"])
        (root/"three-hop-inventory.json").write_text(json.dumps(report,indent=2)+"\n")
    return report

def audit_final_rejected_receipts(root,report):
    """Authenticate terminal full-packet custom failures separately from retries.

    Prefix exceptions and rollback-only failures are not full positive
    custom-failure packets. Do not promote them to this evidence category.
    """
    import hashlib
    from arb.m5_primary_source_identity import source_identity
    evidence=[];seen=set()
    for row in report["routes"]:
        if row.get("simulation_status")!="SIGNED_SIMULATION_NOT_VERIFIED":
            continue
        rid,name=source_identity(row,require_signed_build=True)
        raw=(root/("receipt-"+rid+".json")).read_bytes()
        receipt=json.loads(raw)
        if receipt.get("recorded_rejected_positive_response") is None:
            continue
        fixture_raw=(root/name).read_bytes()
        fixture_hash=hashlib.sha256(fixture_raw).hexdigest()
        if fixture_hash!=row.get("source_fixture_sha256"):
            raise ValueError("terminal rejection source fixture differs")
        fixture=json.loads(fixture_raw)
        attempts=row.get("signed_exact_input_attempts")
        amount=row.get("signed_exact_input_base_units")
        if (not isinstance(attempts,list) or not attempts
                or attempts[-1].get("status")!="RECEIPT_RETURNED"
                or attempts[-1].get("amount_base_units")!=amount
                or receipt.get("signed_transaction_signature")!=row.get("signed_transaction_signature")):
            raise ValueError("terminal rejection attempt identity differs")
        error=recorded_positive_failure(receipt,fixture,amount)
        if error is None:
            # Non-custom transaction errors retain their existing rejection
            # status but do not enter this custom-failure signature set.
            continue
        signature=receipt["signed_transaction_signature"]
        if signature in seen:
            raise ValueError("duplicate terminal rejected packet signature")
        seen.add(signature)
        evidence.append({"id":rid,"fixture_sha256":fixture_hash,
            "receipt_sha256":hashlib.sha256(raw).hexdigest(),"signature":signature,
            "source_slot":fixture["state_accounts_observed_slot"],"amount":amount,
            "failure":failed_instruction_context(row,str(error)),**SAFE})
    return evidence


def audit_primary_size_plans(root,report):
    """Recompute recorded size research for accepted AND rejected controls.

    Absent plans are reported explicitly. A failed signed attempt never
    becomes accepted because its pre-sign economics were positive.
    """
    import hashlib
    from arb.m5_primary_source_identity import source_identity
    from arb.m5_source_indicative_route_chain import primary_economic_size_plan
    from arb.source_snapshot_manifest import verify
    from arb.m5_signed_start_mint_economics import (
        compact_primary_size_evidence,source_native_fee_conversion)
    from arb.m5_fee_conversion_audit import audit_fee_source
    from arb.next_ten_fork_pool_probe import contextual_pricing_clock
    from arb.blockzilla_size_plan import MESSAGE_FEE_SCENARIO
    rows=[]
    requested=report.get("requested_exact_input_base_units")
    if type(requested) is not int or not 0<requested<2**64:
        raise ValueError("invalid primary requested size inventory")
    for row in report["routes"]:
        rid,name=source_identity(row)
        raw=(root/name).read_bytes()
        digest=hashlib.sha256(raw).hexdigest()
        if digest!=row.get("source_fixture_sha256"):
            raise ValueError("primary size research source digest mismatch")
        fixture=json.loads(raw)
        verify(fixture)
        if (fixture["route_mints"]!=row["mints"]
                or fixture["route_venues"]!=row["venues"]
                or fixture["route_pool_addresses"]!=row["pools"]
                or any(fixture.get(k) is not False for k in SAFE)):
            raise ValueError("primary size research route mismatch")
        range_hint_audit=audit_source_damm_range_hints(row,fixture)
        dlmm_hint_audit=audit_source_dlmm_capacity_hints(row,fixture)
        recorded=row.get("pre_sign_economic_size_plan")
        if recorded is None:
            if (fixture.get("contextual_source_clock") is not None
                    and (row.get("signed_exact_input_attempts") or
                         row.get("simulation_status")=="SIGNED_SIMULATION_AND_ROLLBACK_VERIFIED")):
                raise ValueError("missing primary pre-sign size research")
            plan=None
        else:
            if fixture.get("contextual_source_clock") is None:
                raise ValueError("size research without contextual source clock")
            plan=primary_economic_size_plan(fixture,amount_in=requested)
            if recorded!=plan:
                raise ValueError("primary size research differs on recomputation")
            attempts=row.get("signed_exact_input_attempts")
            if not attempts or attempts[0].get("amount_base_units")!=plan["initial_signed_input"]:
                raise ValueError("first primary signed attempt differs from size plan")
        extra=row.get("source_dust_route_plan")
        if extra is not None:
            attempts=row.get("signed_exact_input_attempts",[])
            if not attempts:
                raise ValueError("source dust research lacks original failure attempt")
            trigger=row.get("source_dust_route_plan_trigger")
            if not isinstance(trigger,str) or not trigger:
                raise ValueError("source dust research trigger missing")
            scratch={"venues":row["venues"]}
            schedule=primary_retry_amounts(scratch,fixture,ValueError(trigger),
                attempts[0]["amount_base_units"],requested)
            if (scratch.get("source_dust_route_plan")!=extra
                    or schedule[:len(attempts)]!=[a["amount_base_units"] for a in attempts]
                    or attempts[0].get("status") not in ("PREFIX_OR_PREPARATION_REJECTED","RECEIPT_REJECTED_RETRY")
                    or not trigger.startswith(attempts[0].get("diagnostic",""))):
                raise ValueError("source dust retry schedule differs on independent recomputation")
        retry_audit=audit_retry_schedule(row,fixture,requested)
        evidence=compact_primary_size_evidence(row,fixture,plan,
                    fixture_sha256=digest,requested=requested)
        evidence["retry_schedule_audit"]=retry_audit
        if range_hint_audit is not None:
            evidence["source_damm_range_hint_audit"]=range_hint_audit
        if dlmm_hint_audit is not None:
            evidence["source_dlmm_capacity_hint_audit"]=dlmm_hint_audit
        evidence["fee_source_audit"]=audit_fee_source(row,fixture,
            fixture_sha256=digest,fee_lamports=MESSAGE_FEE_SCENARIO,
            pricing_clock=contextual_pricing_clock(fixture),
            quote_conversion=source_native_fee_conversion)
        rows.append(evidence)
    return rows


def audit_primary_shard(directory):
    """Strict fourteen-route primary acceptance entry point."""
    return _audit_primary_inventory(directory,expected_count=14)


def _audit_primary_inventory(directory,*,expected_count,expected_ids=None):
    """Reuse the independent audit for a separately bound historical sample.

    Primary callers always require exactly fourteen rows. Historical callers
    must supply the exact ordered IDs derived from the original run artifacts.
    No new signing or RPC is performed here; native models use the pinned SDK.
    """
    import hashlib
    from arb.m5_primary_source_identity import source_identity
    from arb.blockzilla_multihop import audit_signed_core,reserve_receipt_signatures
    root=Path(directory)
    report=json.loads((root/"three-hop-inventory.json").read_text())
    if (report.get("status")!="OFFLINE_THREE_HOP_ATOMIC_BUILD_AND_SIMULATION_INVENTORY"
            or any(report.get(k) is not False for k in SAFE)
            or not isinstance(report.get("routes"),list)):
        raise ValueError("invalid primary offline shard inventory")
    routes=report["routes"]
    if (type(expected_count) is not int or not 1<=expected_count<=14
            or len(routes)!=expected_count or len({r["id"] for r in routes})!=len(routes)
            or (expected_ids is not None and [r["id"] for r in routes]!=expected_ids)):
        raise ValueError("invalid primary shard route coverage")
    if report.get("primary_clock_policy") is not None:
        if (report["primary_clock_policy"]!=PRIMARY_CLOCK_POLICY
                or report.get("clock_execution_route_ids")!=[r["id"] for r in primary_clock_execution_order(root,routes)]):
            raise ValueError("primary contextual clock execution schedule differs")
    size_rows=audit_primary_size_plans(root,report)
    fee_rows=[r.pop("fee_source_audit") for r in size_rows]
    size_by_id={r["id"]:r for r in size_rows}
    rejected_signatures=audit_rejected_retry_receipts(root,report)
    from arb.m5_signed_prefix_failure import audit_prefix_failures
    prefix_rejections=audit_prefix_failures(root,report)
    prefix_signatures={r["signature"] for r in prefix_rejections}
    terminal_rejections=audit_final_rejected_receipts(root,report)
    terminal_signatures={r["signature"] for r in terminal_rejections}
    if terminal_signatures&rejected_signatures or prefix_signatures&(terminal_signatures|rejected_signatures):
        raise ValueError("terminal rejected packet reuses retry signature")
    seen=set();accepted=[]
    for row in routes:
        if row.get("simulation_status")!="SIGNED_SIMULATION_AND_ROLLBACK_VERIFIED":
            continue
        rid,name=source_identity(row,require_signed_build=True)
        fixture_raw=(root/name).read_bytes()
        fixture_hash=hashlib.sha256(fixture_raw).hexdigest()
        if row.get("source_fixture_sha256")!=fixture_hash:
            raise ValueError("primary source fixture differs from source-phase digest")
        receipt_raw=(root/("receipt-"+rid+".json")).read_bytes()
        fixture=json.loads(fixture_raw);receipt=json.loads(receipt_raw)
        mints=row["mints"];venues=row["venues"];pools=row["pools"]
        if len(mints)!=4 or len(venues)!=3 or len(pools)!=3 or mints[0]!=mints[-1]:
            raise ValueError("invalid primary route topology")
        amount=row["signed_exact_input_base_units"]
        if row.get("signed_transaction_signature")!=receipt.get("signed_transaction_signature"):
            raise ValueError("primary signature inventory differs from retained receipt")
        source_row={"hops":3,"source_slot":fixture["state_accounts_observed_slot"],
            "legs":[{"venue":v,"pool":p,"input":mints[i],"output":mints[i+1]}
                    for i,(v,p) in enumerate(zip(venues,pools))]}
        audit=audit_signed_core(receipt,fixture,source_row,amount)
        if report.get("primary_clock_policy")==PRIMARY_CLOCK_POLICY:
            chosen=[a for a in row["signed_exact_input_attempts"] if a["status"]=="RECEIPT_RETURNED"
                    and a["amount_base_units"]==amount]
            if len(chosen)!=1:
                raise ValueError("primary accepted contextual clock attempt missing")
            audit["clock_selection"]=verify_primary_clock_selection(fixture,chosen[0],receipt)
        elif "contextual_clock_replay" in receipt:
            raise ValueError("primary contextual receipt lacks execution policy")
        if row.get("source_size_plan") is not None:
            plan=row["source_size_plan"]
            first=row["signed_exact_input_attempts"][0]
            recomputed=first_leg_source_size_plan(fixture,ValueError(row["source_size_plan_trigger"]),
                first["amount_base_units"])
            if recomputed!=plan:
                raise ValueError("primary source size plan differs from original bytes")
            if plan["candidate_amounts"] and amount not in plan["candidate_amounts"]:
                raise ValueError("accepted source-size input not in authenticated plan")
            audit["source_size_plan"]=recomputed
        from arb.m5_signed_start_mint_economics import signed_net_economics
        audit["signed_economics"]=signed_net_economics(receipt,start_mint=mints[0],
            source_slot=source_row["source_slot"])
        if fixture.get("contextual_source_clock") is not None:
            from arb.m5_source_indicative_route_chain import contextual_economic_model
            if size_by_id[rid]["status"]!="RECOMPUTED_SIZE_PLAN":
                raise ValueError("accepted route lacks independent contextual size plan")
            audit["pre_sign_economic_size_plan"]=row["pre_sign_economic_size_plan"]
            selected=[a for a in row["signed_exact_input_attempts"]
                      if a["amount_base_units"]==amount and a["status"]=="RECEIPT_RETURNED"]
            model=contextual_economic_model(fixture,amount_in=amount)
            if len(selected)!=1 or selected[0].get("pre_sign_source_economics")!=model:
                raise ValueError("primary pre-sign source economic model differs on recomputation")
            clock=model.get("pricing_clock")
            economics=signed_net_economics(receipt,start_mint=mints[0],
                source_slot=source_row["source_slot"],fixture=fixture,
                observed_unix=clock["clock"]["unix_timestamp"] if clock is not None else None)
            audit["source_economic_model"]=model
            audit["signed_economics"]=economics
            predicted=model.get("output_base_units")
            audit["source_model_matches_terminal"]=(predicted==audit["positive_post_balances"][-1]
                if type(predicted) is int else None)
            if audit["source_model_matches_terminal"] is False:
                from arb.m5_source_indicative_route_chain import compare_signed_time_models
                audit["source_execution_time_comparison"]=compare_signed_time_models(fixture,receipt,audit,model)
        reserve_receipt_signatures(receipt,seen)
        accepted.append({"id":rid,"start_mint":mints[0],"pools":pools,
            "source_slot":source_row["source_slot"],"amount":amount,
            "fixture_sha256":fixture_hash,
            "receipt_sha256":hashlib.sha256(receipt_raw).hexdigest(),"audit":audit})
    if seen & (rejected_signatures|terminal_signatures|prefix_signatures):
        raise ValueError("accepted packet reuses rejected packet signature")
    if len(accepted)!=report["simulations_verified"] or len(seen)!=2*len(accepted):
        raise ValueError("primary independent acceptance count mismatch")
    from arb.m5_signed_start_mint_economics import compact_primary_economic_evidence
    economic_rows=[compact_primary_economic_evidence(entry) for entry in accepted]
    return {"status":"PRIMARY_SHARD_RECORDED_PACKETS_INDEPENDENTLY_RECHECKED",
        "economic_rows":economic_rows,
        "pre_sign_size_rows":size_rows,
        "supplemental_fee_rows":fee_rows,
        "shard":report["shard_index"],"audited":len(accepted),
        "verified_route_ids":[r["id"] for r in accepted],
        "distinct_packet_signatures":sorted(seen),"attempts":accepted,
        "distinct_rejected_retry_packet_signatures":sorted(rejected_signatures),
        "distinct_final_rejected_packet_signatures":sorted(terminal_signatures),
        "distinct_rejected_prefix_packet_signatures":sorted(prefix_signatures),
        "rejected_prefix_packet_evidence":prefix_rejections,
        "final_rejected_packet_evidence":terminal_rejections,
        "rpc_response_cryptographically_attested":False,**SAFE}


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--phase",choices=("source","offline"),required=True)
    p.add_argument("--rpc",default="http://127.0.0.1:8899")
    p.add_argument("--graph")
    p.add_argument("--directory",required=True)
    p.add_argument("--amount",type=int,default=100000)
    p.add_argument("--source-target",type=int,default=None)
    p.add_argument("--allow-sparse-orca",action="store_true")
    p.add_argument("--capture-context-clock",action="store_true")
    p.add_argument("--canonical-orca-tick-arrays",action="store_true")
    p.add_argument("--contextual-clock-replay",action="store_true")
    p.add_argument("--shard-index",type=int,default=0)
    p.add_argument("--shard-count",type=int,default=1)
    args=p.parse_args()
    if args.phase=="source":
        if not args.graph: p.error("--graph required for source")
        result=source_capture(args.rpc,json.loads(Path(args.graph).read_text()),args.directory,
                              shard_index=args.shard_index,shard_count=args.shard_count,target=args.source_target,
                              allow_sparse_orca=args.allow_sparse_orca,
                              capture_context_clock=args.capture_context_clock,
                              canonical_orca_tick_arrays=args.canonical_orca_tick_arrays)
        print(json.dumps({"three_hop_capture_attempts":len(result),
                          "source_captured":sum(r["source_status"]=="CAPTURED" for r in result)}))
    else:
        r=offline_simulate(args.rpc,args.directory,amount=args.amount,
                           shard_index=args.shard_index,shard_count=args.shard_count,
                           contextual_clock=args.contextual_clock_replay)
        print(json.dumps({"cycle_count":r["cycle_count"],
                          "signed_builds":r.get("build_confirmed",0),
                          "verified_simulations":r.get("simulations_verified",0)}))

if __name__=="__main__":
    main()
