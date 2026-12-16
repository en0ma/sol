"""Reopen the five immutable historical queue windows for V7 coverage replay."""
import hashlib
import json
from pathlib import Path
from arb.m5_economic_campaign import (_fixture, source_size_grid, economic_size_plan,
    downstream_boundary_policy, UNPRICED_RECOVERY_POLICY, validate_source_inventory,
    pricing_coverage, SAFE)
from arb.m5_unpriced_route_recovery import COMPLETE

TERMINAL_SHA = "2359e4be06407f360aeb2e119c81551b1259796922d5c1d24cc40f08c8e50813"
EXPECTED = (58,225,226,250,83)


def load(path):
    raw=Path(path).read_bytes()
    return json.loads(raw),hashlib.sha256(raw).hexdigest()


def complete(plan):
    return [s for s in (plan or {}).get("samples",[]) if s["status"]==COMPLETE]


def replay(source_dir, evidence_dir, terminal_path, *, window, sdk_zero_steps=False):
    if type(sdk_zero_steps) is not bool or type(window) is not int or not 0<=window<len(EXPECTED):
        raise ValueError("invalid retained window")
    terminal,digest=load(terminal_path)
    if digest!=TERMINAL_SHA or terminal["coverage_complete"] is not True:
        raise ValueError("terminal baseline identity differs")
    source,source_hash=load(Path(source_dir)/"economic-source-inventory.json")
    report,report_hash=load(Path(evidence_dir)/"economic-offline-report.json")
    audit,audit_hash=load(Path(evidence_dir)/"economic-independent-audit.json")
    if window:
        checkpoint=terminal["windows"][window-1]
        if (source_hash,report_hash,audit_hash)!=(checkpoint["source_inventory_sha256"],
                checkpoint["offline_report_sha256"],checkpoint["independent_audit_sha256"]):
            raise ValueError("retained continuation digest differs")
        offset=checkpoint["planned_start"]
    else:
        if source_hash!=terminal["parent_source_inventory_sha256"]:
            raise ValueError("retained initial source digest differs")
        offset=0
    if (report["source_inventory_sha256"]!=source_hash or audit["source_inventory_sha256"]!=source_hash
            or audit["offline_report_sha256"]!=report_hash
            or any(any(r.get(k) is not False for k in (*SAFE,"net_profit_verified")) for r in (report,audit))):
        raise ValueError("retained source/offline/audit binding differs")
    captured=validate_source_inventory(source)
    counts=pricing_coverage(captured,report["pricing_rows"])
    if any(report.get(k)!=v for k,v in counts.items()) or counts["unattempted_pricing_candidates"]:
        raise ValueError("retained attempt coverage differs")
    originals={r["id"]:r for r in captured}
    rows=[]
    for old in report["pricing_rows"]:
        if complete(old["size_plan"]):
            continue
        original=originals[old["id"]]
        f=_fixture(Path(source_dir),original)
        grid=source_size_grid(f)
        if grid!=old["size_grid"]:
            raise ValueError("retained sizing bound differs")
        options=dict(optimize_positive=True,native_pricing_policy=report.get("native_pricing_policy"))
        v6,meta6=economic_size_plan(f,grid,capacity_refinement=downstream_boundary_policy(),**options)
        v7,meta7=economic_size_plan(f,grid,capacity_refinement=UNPRICED_RECOVERY_POLICY,**options)
        v7_again,meta_again=economic_size_plan(f,grid,capacity_refinement=UNPRICED_RECOVERY_POLICY,
            memoize_native_quotes=False,**options)
        if (v7,meta7)!=(v7_again,meta_again):
            raise ValueError("retained V7 cache-independent grid differs")
        by_size={s["amount"]:s for s in v7["samples"]}
        if any(by_size.get(s["amount"])!=s for s in v6["samples"]):
            raise ValueError("V7 changed or dropped an existing V6 sample")
        sdk={}
        if sdk_zero_steps:
            from arb.meteora_dlmm_bin_quote import sdk_zero_output_step_scope,SDK_ZERO_OUTPUT_STEP_POLICY
            # Scope the model and cache together, so historical baseline
            # quotes cannot be reused under the changed bin arithmetic.
            with sdk_zero_output_step_scope():
                fixed,metadata=economic_size_plan(f,grid,capacity_refinement=downstream_boundary_policy(),**options)
                uncached,uncached_meta=economic_size_plan(f,grid,capacity_refinement=downstream_boundary_policy(),
                    memoize_native_quotes=False,**options)
            if (fixed,metadata)!=(uncached,uncached_meta):
                raise ValueError("SDK zero-step native cache parity differs")
            fixed_by_size={s["amount"]:s for s in fixed["samples"]}
            if any(fixed_by_size.get(s["amount"])!=s for s in complete(v6)):
                raise ValueError("SDK zero-step model changed existing complete V6 samples")
            sdk={"sdk_policy":SDK_ZERO_OUTPUT_STEP_POLICY,"sdk_complete":bool(complete(fixed)),
                "sdk_complete_samples":complete(fixed)}
        rows.append({"id":"EC-%05d"%(offset+int(old["id"][3:])),
            "local_id":old["id"],"source_slot":original["source_slot"],
            "fixture_sha256":original["fixture_sha256"],"manifest_sha256":original["manifest_sha256"],
            "v6_complete":bool(complete(v6)),"v7_complete":bool(complete(v7)),
            "new_complete_samples":[s for s in complete(v7) if s["amount"] not in v6["grid"]],
            "recovery":(meta7 or {}).get("unpriced_route_recovery"),**sdk,**SAFE})
    if len(rows)!=EXPECTED[window]:
        raise ValueError("retained unpriced population differs")
    return {"status":"RETAINED_UNPRICED_ROUTE_REPLAY_NATIVE_ONLY","window":window,
        "original_unpriced":len(rows),"v6_recovered":sum(r["v6_complete"] for r in rows),
        "v7_recovered":sum(r["v7_complete"] for r in rows),
        "v7_incremental_routes":sum(r["v7_complete"] and not r["v6_complete"] for r in rows),
        "remaining_unpriced":sum(not r["v7_complete"] for r in rows),
        **({"sdk_recovered":sum(r["sdk_complete"] for r in rows),"sdk_remaining_unpriced":sum(not r["sdk_complete"] for r in rows)} if sdk_zero_steps else {}),
        "source_inventory_sha256":source_hash,"offline_report_sha256":report_hash,
        "independent_audit_sha256":audit_hash,"rows":rows,"net_profit_verified":False,**SAFE}
