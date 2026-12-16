"""Measured source-native leg targets and bounded, deterministic route exploration.

This module supplies only integer input proposals to the existing route
coordinator. Positive isolated quotes are not full-route quotes; unknown
observations are not zero liquidity. No price interpolation or RPC.
"""
from collections import Counter
from arb.m5_unpriced_route_recovery import (
    SAFE, TARGET_POLICY, TARGET_PROBES, observation, interval_probe,
)

LOCAL_PROBES=18


def target_seed_amounts(inputs):
    if not inputs or any(type(n) is not int or not 0<n<2**64 for n in inputs):
        raise ValueError("invalid measured leg inputs")
    ordered=sorted(set(inputs))
    anchors=list(dict.fromkeys((ordered[0],ordered[-1],ordered[len(ordered)//2])))
    proposed=[]
    for anchor in anchors:
        for n in (anchor,anchor-1,anchor+1,anchor//2,anchor*2,anchor//4,anchor*4,
                  anchor//16,anchor*16,anchor//64,anchor*64):
            if 0<n<2**64 and n not in proposed:
                proposed.append(n)
    return proposed


def measured_leg_targets(original, *, measure_leg, hops):
    """Probe three actually encountered blockers; keep three positive targets each."""
    groups={}
    for obs in original:
        if 0<=obs["depth"]<hops:
            groups.setdefault(obs["depth"],[]).append(obs["leg_input"])
    legs=sorted(groups,key=lambda i:(-len(groups[i]),-i))[:3]
    plans={i:iter(target_seed_amounts(groups[i])) for i in legs}
    rows=[];targets={}
    while len(rows)<LOCAL_PROBES and plans:
        for i in list(plans):
            if len(rows)>=LOCAL_PROBES:
                break
            if len(targets.get(i,[]))>=3:
                del plans[i]
                continue
            n=next(plans[i],None)
            if n is None:
                del plans[i]
                continue
            out=measure_leg(i,n)
            if out is not None and (type(out) is not int or not 0<out<2**64):
                raise ValueError("invalid native leg target observation")
            rows.append({"leg":i,"input":n,"output":out})
            if out is not None:
                targets.setdefault(i,[]).append(n)
    return rows,targets


def target_brackets(seen,targets):
    ordered=[seen[n] for n in sorted(seen)]
    result=[]
    for a,b in zip(ordered,ordered[1:]):
        if b["amount"]-a["amount"]<=1:
            continue
        i=a["depth"]
        if i!=b["depth"] or i not in targets:
            continue
        x,y=a["leg_input"],b["leg_input"]
        if x==y:
            continue
        for target in targets[i]:
            if min(x,y)<target<max(x,y):
                result.append((i,target,a,b))
    return result


def target_probe(seen,targets,turn,usage,upper):
    """Alternate measured leg target brackets, transitions and broad intervals."""
    if 1 not in seen:
        return 1,"LOW_ENDPOINT",None
    if upper not in seen:
        return upper,"HIGH_ENDPOINT",None
    ordered=[seen[n] for n in sorted(seen)]
    intervals=[(a,b) for a,b in zip(ordered,ordered[1:]) if interval_probe(a,b) is not None]
    if not intervals:
        return None,None,None
    brackets=target_brackets(seen,targets)
    if turn%3!=2 and brackets:
        i,target,a,b=min(brackets,key=lambda t:(usage[(t[0],t[1])],-t[0],
            -(t[3]["amount"]-t[2]["amount"]).bit_length(),t[1],t[2]["amount"]))
        return (a["amount"]+b["amount"])//2,"MEASURED_LEG_TARGET",[i,target]
    if turn%3==1:
        a,b=max(intervals,key=lambda p:(
            int(p[0]["depth"]!=p[1]["depth"] or p[0]["blocker"]!=p[1]["blocker"]),
            (p[1]["amount"]-p[0]["amount"]).bit_length(),
            max(p[0]["depth"],p[1]["depth"]),-p[0]["amount"]))
        return interval_probe(a,b),"PREFIX_TRANSITION",None
    a,b=max(intervals,key=lambda p:(
        (p[1]["amount"]//p[0]["amount"]).bit_length(),
        (p[1]["amount"]-p[0]["amount"]).bit_length(),
        max(p[0]["depth"],p[1]["depth"]),-p[0]["amount"]))
    return interval_probe(a,b),"BROAD_INTEGER_INTERVAL",None


def recover_targets(samples,*,upper,hops,measure,measure_leg):
    if (type(upper) is not int or not 0<=upper<2**64
            or type(hops) is not int or not 2<=hops<=6
            or not callable(measure) or not callable(measure_leg)
            or not isinstance(samples,list) or not samples):
        raise ValueError("invalid measured target recovery request")
    original=[observation(s,hops) for s in samples]
    amounts=[s["amount"] for s in original]
    if amounts!=sorted(set(amounts)):
        raise ValueError("invalid measured target original grid")
    result={"policy":TARGET_POLICY,"upper_start_input":upper,"hops":hops,
            "probe_budget":TARGET_PROBES,"local_probe_budget":LOCAL_PROBES,
            "local_observations":[],"observations":[],"probe_selections":[],
            "additional_amounts":[],"interpolated_prices_used":False,
            "exhaustive_search":False,"net_profit_verified":False,**SAFE}
    if any(o["depth"]==hops for o in original):
        return {**result,"stop_reason":"ALREADY_COMPLETE"}
    if upper<2 or not any(o["depth"]>=0 for o in original):
        return {**result,"stop_reason":"NO_MEASURED_PREFIX_OR_BOUND"}
    local,targets=measured_leg_targets(original,measure_leg=measure_leg,hops=hops)
    result["local_observations"]=local
    seen={o["amount"]:o for o in original if o["amount"]<=upper}
    usage=Counter()
    for turn in range(TARGET_PROBES):
        n,kind,target=target_probe(seen,targets,turn,usage,upper)
        if n is None:
            return {**result,"stop_reason":"NO_REMAINING_MEASURED_INTERVAL"}
        if n in seen or not 0<n<=upper:
            raise ValueError("invalid measured target probe selection")
        if target is not None:
            usage[tuple(target)]+=1
        sample=measure(n)
        if sample.get("amount")!=n:
            raise ValueError("measured target route amount differs")
        obs=observation(sample,hops)
        seen[n]=obs
        result["observations"].append(obs)
        result["probe_selections"].append({"amount":n,"kind":kind,"target":target})
        if obs["depth"]==hops:
            result["additional_amounts"]=[n]
            return {**result,"stop_reason":"NATIVE_ROUTE_RECOVERED"}
    return {**result,"stop_reason":"PROBE_BUDGET_EXHAUSTED"}


def native_leg_measure(fixture,plan,native_pricing_policy):
    """Use the same authenticated venue adapter and Clock as full chaining."""
    from arb.fixture_all_venue_signed_quotes import quote_leg
    from arb.fixture_quote_execution_pipeline import extract_pool_states
    from arb.m5_source_indicative_route_chain import source_model_output,FRESH_PUMP_FLAT_NATIVE_POLICY
    rows=extract_pool_states(fixture)
    clock=plan.get("pricing_clock")
    if clock is None:
        return lambda i,n:None
    observed=clock["clock"]["unix_timestamp"]
    slot=clock["clock"]["slot"]
    def measure(i,n):
        row=rows[i]
        if row["address"]!=fixture["route_pool_addresses"][i] or row["venue"]!=fixture["route_venues"][i]:
            raise ValueError("measured target source leg differs")
        try:
            q=quote_leg(fixture,leg_index=i,amount_in=n,observed_unix=observed,
                        **({"pricing_clock_slot":slot} if row["venue"] in
                            ("meteora_dlmm","meteora_damm_v2") else {}))
            status,out,modeled=source_model_output(fixture,row,i,n,observed,q,
                allow_modeled_dlmm=True,allow_modeled_pumpswap=True,
                allow_non_wsol_flat_pumpswap=native_pricing_policy==FRESH_PUMP_FLAT_NATIVE_POLICY)
        except (ValueError,RuntimeError,KeyError,TypeError,ArithmeticError,OSError):
            return None
        if (q.get("pool") not in (None,row["address"]) or q.get("venue") not in (None,row["venue"])
                or q.get("source_slot")!=plan["source_slot"] or any(q.get(k) is not False for k in SAFE)):
            raise ValueError("measured target quote identity differs")
        if status!="SOURCE_BOUND_INDICATIVE" and not modeled:
            return None
        if type(out) is not int or not 0<out<2**64:
            raise ValueError("invalid measured target native output")
        return out
    return measure


def validate_target_metadata(meta,samples,*,upper,hops):
    """Rebuild deterministic choices from measured observations; audit reprices separately."""
    local=meta.get("local_observations")
    selections=meta.get("probe_selections")
    observed=meta["observations"]
    if (meta.get("local_probe_budget")!=LOCAL_PROBES or not isinstance(local,list)
            or len(local)>LOCAL_PROBES or not isinstance(selections,list)
            or len(selections)!=len(observed)):
        raise ValueError("measured target metadata coverage differs")
    original=[observation(s,hops) for s in samples]
    if any(o["depth"]==hops for o in original) or upper<2 or not any(o["depth"]>=0 for o in original):
        if local or observed:
            raise ValueError("ineligible measured target probes")
        return
    local_values={(r["leg"],r["input"]):r["output"] for r in local}
    if len(local_values)!=len(local):
        raise ValueError("duplicate measured target local quote")
    def lookup(i,n):
        if (i,n) not in local_values:
            raise ValueError("missing measured local observation")
        return local_values[i,n]
    rebuilt,targets=measured_leg_targets(original,measure_leg=lookup,hops=hops)
    if rebuilt!=local:
        raise ValueError("measured target local quote order differs")
    seen={o["amount"]:o for o in original if o["amount"]<=upper}
    usage=Counter()
    for turn,(o,selection) in enumerate(zip(observed,selections)):
        n,kind,target=target_probe(seen,targets,turn,usage,upper)
        if selection!={"amount":n,"kind":kind,"target":target} or n!=o["amount"]:
            raise ValueError("measured target selection differs")
        if target is not None:
            usage[tuple(target)]+=1
        seen[n]=o
    if meta["stop_reason"]=="PROBE_BUDGET_EXHAUSTED" and len(observed)!=TARGET_PROBES:
        raise ValueError("premature measured target budget exhaustion")
    if meta["stop_reason"]=="NO_REMAINING_MEASURED_INTERVAL" and target_probe(seen,targets,len(observed),usage,upper)[0] is not None:
        raise ValueError("unattempted measured target interval")
