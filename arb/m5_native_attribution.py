"""Factorial attribution of a source-bound, independently signed recovery."""
from contextlib import ExitStack
from itertools import combinations
from pathlib import Path
from arb.m5_current_native_replay import bind,SAFE
from arb.m5_economic_campaign import _fixture,economic_size_plan,UNPRICED_RECOVERY_POLICY
from arb.m5_retained_unpriced_recovery import load,complete
from arb.meteora_dlmm_bin_quote import sdk_zero_output_step_scope,sdk_order_fee_scope
from arb.whirlpool_ticks import sparse_zero_range_scope
from arb.orca_native_step_math import native_step_scope
from arb.meteora_dlmm_consumed_input_targets import consumed_input_scope
from arb.m5_unpriced_route_recovery import measured_target_recovery_scope
from arb.meteora_damm_v2_sdk_boundaries import boundary_scope

FACTORS={"order_fee":sdk_order_fee_scope,"orca_steps":native_step_scope,
    "consumed_input":consumed_input_scope,"measured_targets":measured_target_recovery_scope,
    "damm_boundaries":boundary_scope}

def subsets():
    keys=tuple(FACTORS)+("recovery_policy",)
    return [frozenset(c) for n in range(len(keys)+1) for c in combinations(keys,n)]

def minimal_success(rows):
    successes=[frozenset(r["factors"]) for r in rows if r["signed_sample_reproduced"]]
    return [sorted(s) for s in successes if not any(t<s for t in successes)]

def attribute(root):
    p=Path(root);captured,report,prior=bind(p)
    archived,_=load(p/"replay/current-native-replay.json")
    audit,_=load(p/"audit/current-native-audit.json")
    if (archived["recovered_routes"]!=["EC-00088"] or audit["accepted_ids"]!=["EC-00088"]
            or audit["signed_recovery_verified"] is not True or len(audit["new_packets"])!=2
            or set(audit["new_packets"])&prior):
        raise ValueError("signed recovery identity differs")
    target=archived["selected_controls"][0]["sample"]
    original=next(r for r in captured if r["id"]=="EC-00088")
    old=next(r for r in report["pricing_rows"] if r["id"]==original["id"])
    fixture=_fixture(p/"source",original)
    rows=[]
    for enabled in subsets():
        with ExitStack() as stack:
            stack.enter_context(sdk_zero_output_step_scope())
            stack.enter_context(sparse_zero_range_scope())
            for name,scope in FACTORS.items():
                stack.enter_context(scope(name in enabled))
            plan,meta=economic_size_plan(fixture,old["size_grid"],optimize_positive=True,
                native_pricing_policy=report["native_pricing_policy"],
                capacity_refinement=UNPRICED_RECOVERY_POLICY if "recovery_policy" in enabled else report["capacity_refinement_policy"])
        samples=complete(plan)
        match=any(all(s.get(k)==target.get(k) for k in ("amount","output","gross","estimated_net")) for s in samples)
        rows.append({"factors":sorted(enabled),"complete_samples":len(samples),
            "signed_sample_reproduced":match,**SAFE})
    if len(rows)!=64 or rows[0]["complete_samples"] or not rows[-1]["signed_sample_reproduced"]:
        raise ValueError("factorial baseline or composed endpoint differs")
    return {"policy":"SIGNED_RECOVERY_FACTORIAL_ATTRIBUTION_V1","id":original["id"],
        "attempted":len(rows),"minimal_signed_sample_factor_sets":minimal_success(rows),
        "rows":rows,"fresh_source_capture":False,"net_profit_verified":False,**SAFE}
