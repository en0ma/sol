"""Retained source-bound DLMM blocker decomposition.

The route's historical generic reason stays immutable. Reopen exactly its
failed leg, amount, mint, and Clock through the existing venue dispatcher.
Count size samples separately from distinct candidates and pool directions.
Never classify a failed quote as exact liquidity capacity.
"""
from collections import Counter
from arb.fixture_all_venue_signed_quotes import quote_leg

SAFE={"actionable":False,"broadcast":False,"live_execution_approved":False}


def describe(result):
    if any(result.get(k) is not False for k in SAFE):
        raise ValueError("unsafe DLMM blocker evidence")
    env=result.get("native_fee_envelope")
    if not isinstance(env,dict):
        return {"status":result.get("quote_status"),"reason":result.get("reason"),
                "dynamic_status":None,"dynamic_reason":None,"fee_bounds":[]}
    if any(env.get(k) is not False for k in SAFE):
        raise ValueError("unsafe DLMM envelope evidence")
    d=env.get("source_derived_dynamic_fee_quote") or {}
    bounds=env.get("fee_bounds",[])
    if not isinstance(bounds,list) or len(bounds)>2:
        raise ValueError("DLMM fee bound inventory differs")
    return {"status":result.get("quote_status"),"envelope_status":env.get("status"),
            "reason":result.get("reason"),"dynamic_status":d.get("status"),
            "dynamic_reason":d.get("reason"),
            "fee_bounds":[{"bound":r.get("fee_bound"),"rate":r.get("fee_rate_numerator"),
                "complete_fill":r.get("complete_fill"),"blocker":r.get("blocker")} for r in bounds],
            "array_indices":env.get("array_indices",[]),
            "walked_bin_count":env.get("walked_bin_count"),
            "bitmap_coverage_status":env.get("bitmap_coverage_status"),
            "source_limit_order_support":env.get("source_limit_order_support"),
            "fee_on_input":env.get("fee_on_input"),
            "missing_arrays":env.get("missing_arrays",[])}


def route_dlmm_blockers(fixture,plan):
    clock=plan.get("pricing_clock")
    result=[];cache={}
    for s in plan["samples"]:
        p=s.get("blocked_native_prefix")
        if not isinstance(p,dict) or p.get("blocked_venue")!="meteora_dlmm":
            continue
        if s["status"]!="PRIMARY_SOURCE_ECONOMICS_UNAVAILABLE" or any(p.get(k) is not False for k in (*SAFE,"full_route_quoted")):
            raise ValueError("invalid blocked sample")
        i=p["completed_legs"];n=p["blocked_leg_input"]
        if (type(i) is not int or not 0<=i<len(fixture["route_venues"])
                or fixture["route_venues"][i]!="meteora_dlmm"
                or p["blocked_pool"]!=fixture["route_pool_addresses"][i]
                or p["blocked_leg_input_mint"]!=fixture["route_mints"][i]
                or type(n) is not int or not 0<n<2**64 or clock is None):
            raise ValueError("DLMM failed leg source identity differs")
        key=(i,n)
        if key not in cache:
            q=quote_leg(fixture,leg_index=i,amount_in=n,
                observed_unix=clock["clock"]["unix_timestamp"],
                pricing_clock_slot=clock["clock"]["slot"])
            if (q.get("pool") not in (None,p["blocked_pool"])
                    or q.get("venue") not in (None,"meteora_dlmm")
                    or q.get("source_slot")!=fixture["state_accounts_observed_slot"]):
                raise ValueError("DLMM recheck source identity differs")
            detail=describe(q)
            env=q.get("native_fee_envelope")
            if isinstance(env,dict) and env.get("pool") is not None:
                if (env["pool"]!=p["blocked_pool"] or env.get("source_slot")!=q["source_slot"]
                        or env.get("input_mint")!=p["blocked_leg_input_mint"]
                        or env.get("input_base_units")!=n):
                    raise ValueError("DLMM recheck envelope identity differs")
            cache[key]=detail
        result.append({"start_amount":s["amount"],"leg_index":i,"leg_input":n,
            "pool":p["blocked_pool"],"input_mint":p["blocked_leg_input_mint"],**cache[key]})
    return result


def summarize(rows):
    samples=Counter();routes={};directions={}
    for row in rows:
        for d in row["dlmm_blocker_details"]:
            reason=d.get("dynamic_reason") or d.get("envelope_status") or d.get("reason") or "UNKNOWN"
            samples[reason]+=1
            routes.setdefault(reason,set()).add(row["id"])
            directions.setdefault(reason,set()).add((d["pool"],d["input_mint"]))
    return [{"reason":r,"size_samples":n,"distinct_routes":len(routes[r]),
             "distinct_pool_directions":len(directions[r])}
            for r,n in samples.most_common()]
