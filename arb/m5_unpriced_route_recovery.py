"""Deterministic native-only recovery of entirely unpriced routes.

Input amounts are sampled integers, not inferred prices or executable bounds.
Unknown observations never imply zero output or infinite capacity.
"""
from math import isqrt
from contextlib import contextmanager
from contextvars import ContextVar

POLICY = "SOURCE_CLOCK_UNPRICED_ROUTE_INTERVAL_RECOVERY_V7"
SAFE = {"actionable": False, "broadcast": False, "live_execution_approved": False}
COMPLETE = "PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY"
BLOCKED = "PRIMARY_SOURCE_ECONOMICS_UNAVAILABLE"
MAX_PROBES = 24
TARGET_POLICY = "SOURCE_CLOCK_MEASURED_LEG_TARGET_RECOVERY_V8"
TARGET_PROBES = 64
_target_scope = ContextVar("m5_target_recovery_scope", default=False)


@contextmanager
def measured_target_recovery_scope(enabled=True):
    """Explicit research opt-in, preserving historical V7 by default."""
    if type(enabled) is not bool:
        raise ValueError("explicit measured target recovery policy required")
    token = _target_scope.set(enabled)
    try:
        yield
    finally:
        _target_scope.reset(token)



def observation(sample, hops):
    amount = sample.get("amount")
    if type(amount) is not int or not 0 < amount < 2**64:
        raise ValueError("invalid recovery observation amount")
    if any(sample.get(k) is not False for k in (*SAFE, "net_profit_verified")):
        raise ValueError("unsafe recovery sample")
    if sample.get("status") == COMPLETE:
        out = sample.get("output")
        if type(out) is not int or not 0 < out < 2**64 or sample.get("gross") != out - amount:
            raise ValueError("invalid recovery complete output")
        return {"amount": amount, "depth": hops, "output": out, "blocker": None}
    if sample.get("status") != BLOCKED or any(sample.get(k) is not None for k in
            ("output", "gross", "estimated_message_fee", "estimated_net")):
        raise ValueError("invalid recovery blocked sample")
    prefix = sample.get("blocked_native_prefix")
    if prefix is None:
        return {"amount": amount, "depth": -1, "output": None, "blocker": None}
    depth = prefix.get("completed_legs")
    if (type(depth) is not int or not 0 <= depth < hops
            or type(prefix.get("blocked_leg_input")) is not int
            or not 0 < prefix["blocked_leg_input"] < 2**64
            or any(prefix.get(k) is not False for k in (*SAFE, "full_route_quoted"))):
        raise ValueError("invalid recovery prefix")
    return {"amount": amount, "depth": depth, "output": None,
        "blocker": [prefix.get("blocked_venue"), prefix.get("blocked_pool"),
                    prefix.get("native_reason")], "leg_input": prefix["blocked_leg_input"]}


def interval_probe(left, right):
    lo, hi = left["amount"], right["amount"]
    if hi - lo <= 1:
        return None
    # Geometric spacing explores orders of magnitude; arithmetic spacing
    # handles small integer rounding plateaus. Neither predicts output.
    mid = isqrt(lo * hi) if hi >= 4 * lo else (lo + hi) // 2
    return max(lo + 1, min(hi - 1, mid))


def interval_priority(left, right):
    # Prefer brackets where actual native progress changes, then deeper
    # prefixes. Interleave broad intervals using their bit-width so a
    # narrow failed branch cannot monopolize all remaining probes.
    lo, hi = left["amount"], right["amount"]
    depth = max(left["depth"], right["depth"])
    transition = (left["depth"] != right["depth"]
        or left["blocker"] != right["blocker"])
    return (int(transition), depth, (hi - lo).bit_length(), -lo)


def recover(samples, *, upper, hops, measure, max_probes=MAX_PROBES):
    """Return measured evidence and at most one newly complete amount.

    Retain original samples, require real native progress and keep the
    work budget independent of the number of pool candidates.
    """
    if (type(upper) is not int or not 0 <= upper < 2**64
            or type(hops) is not int or not 2 <= hops <= 6
            or type(max_probes) is not int or not 1 <= max_probes <= MAX_PROBES
            or not callable(measure) or not isinstance(samples, list) or not samples):
        raise ValueError("invalid unpriced recovery request")
    original = [observation(s, hops) for s in samples]
    amounts = [s["amount"] for s in original]
    if amounts != sorted(set(amounts)):
        raise ValueError("invalid recovery original grid")
    result = {"policy": POLICY, "upper_start_input": upper, "hops": hops,
        "probe_budget": max_probes, "observations": [], "additional_amounts": [],
        "interpolated_prices_used": False, "exhaustive_search": False,
        "net_profit_verified": False, **SAFE}
    if any(s["depth"] == hops for s in original):
        return {**result, "stop_reason": "ALREADY_COMPLETE"}
    if upper < 2 or not any(s["depth"] >= 0 for s in original):
        return {**result, "stop_reason": "NO_MEASURED_PREFIX_OR_BOUND"}
    seen = {s["amount"]: s for s in original if s["amount"] <= upper}
    for _ in range(max_probes):
        if 1 not in seen:
            n = 1
        elif upper not in seen:
            n = upper
        else:
            ordered = [seen[n] for n in sorted(seen)]
            brackets = [(interval_priority(a,b), a,b) for a,b in zip(ordered,ordered[1:])
                if interval_probe(a,b) is not None and max(a["depth"],b["depth"]) >= 0]
            if not brackets:
                return {**result, "stop_reason": "NO_REMAINING_MEASURED_INTERVAL"}
            _, a, b = max(brackets, key=lambda t:t[0])
            n = interval_probe(a,b)
        sample = measure(n)
        if sample.get("amount") != n:
            raise ValueError("recovery measured amount differs")
        observed = observation(sample, hops)
        seen[n] = observed
        result["observations"].append(observed)
        if observed["depth"] == hops:
            result["additional_amounts"] = [n]
            return {**result, "stop_reason": "NATIVE_ROUTE_RECOVERED"}
    return {**result, "stop_reason": "PROBE_BUDGET_EXHAUSTED"}


def source_recovery(fixture, plan, *, upper, native_pricing_policy):
    """Run existing contextual native pricing, never RPC or simulated prices."""
    from arb.m5_economic_campaign import BASE
    from arb.m5_source_indicative_route_chain import primary_economic_size_plan
    def measure(n):
        measured = primary_economic_size_plan(fixture, amount_in=BASE,
            amounts=sorted({BASE,n}), retain_blocked_prefix=True,
            native_pricing_policy=native_pricing_policy)
        if any(measured.get(k)!=plan.get(k) for k in
            ("source_slot","manifest_sha256","pricing_clock","start_mint",*SAFE)):
            raise ValueError("recovery source binding differs")
        return next(s for s in measured["samples"] if s["amount"]==n)
    if _target_scope.get():
        from arb.m5_measured_target_recovery import recover_targets, native_leg_measure
        result=recover_targets(plan["samples"],upper=upper,hops=len(fixture["route_venues"]),
            measure=measure,measure_leg=native_leg_measure(fixture,plan,native_pricing_policy))
    else:
        result = recover(plan["samples"], upper=upper, hops=len(fixture["route_venues"]), measure=measure)
    return {**result, "source_slot":plan["source_slot"], "manifest_sha256":plan["manifest_sha256"],
        "pricing_clock":plan["pricing_clock"]}


def validate_metadata(meta, samples, known, *, upper, hops, slot, manifest, clock):
    """Verify shape and selection; independent economic audit re-runs native probes."""
    targeted=meta.get("policy")==TARGET_POLICY
    budget=TARGET_PROBES if targeted else MAX_PROBES
    if (meta.get("policy") not in (POLICY,TARGET_POLICY) or meta.get("upper_start_input") != upper
            or meta.get("hops") != hops or meta.get("source_slot") != slot
            or meta.get("manifest_sha256") != manifest or meta.get("pricing_clock") != clock
            or meta.get("probe_budget") != budget
            or any(meta.get(k) is not False for k in (*SAFE,"net_profit_verified",
                "interpolated_prices_used","exhaustive_search"))):
        raise ValueError("recovery metadata identity differs")
    observed = meta.get("observations"); selected = meta.get("additional_amounts")
    if (not isinstance(observed,list) or len(observed)>budget
            or not isinstance(selected,list) or len(selected)>1
            or any(type(o.get("amount")) is not int or not 0<o["amount"]<=upper
                or o["amount"] in known for o in observed)
            or len({o["amount"] for o in observed})!=len(observed)):
        raise ValueError("recovery probe coverage differs")
    if targeted:
        from arb.m5_measured_target_recovery import validate_target_metadata
        validate_target_metadata(meta,[s for s in samples if s["amount"] in known],upper=upper,hops=hops)
    full = [o for o in observed if o.get("depth")==hops]
    if [o["amount"] for o in full]!=selected:
        raise ValueError("recovery selected amount differs")
    if selected:
        if meta.get("stop_reason")!="NATIVE_ROUTE_RECOVERED" or full[-1]!=observed[-1]:
            raise ValueError("recovery terminal selection differs")
        sample=next((s for s in samples if s["amount"]==selected[0]),None)
        if sample is None or observation(sample,hops)!=full[0]:
            raise ValueError("recovery selected native output differs")
    elif meta.get("stop_reason") not in ("ALREADY_COMPLETE","NO_MEASURED_PREFIX_OR_BOUND",
            "NO_REMAINING_MEASURED_INTERVAL","PROBE_BUDGET_EXHAUSTED"):
        raise ValueError("invalid recovery stop reason")
    return selected
