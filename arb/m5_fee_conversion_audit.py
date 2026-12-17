"""Independent supplemental fee research coverage, including rejected controls."""
from collections import Counter
from arb.m5_fee_conversion_source import validate_path, verify_fee_capture
from arb.m5_fee_conversion_paths import SAFE, WSOL

BLOCKED = frozenset(("FEE_ONLY_PATH_UNAVAILABLE", "FEE_ONLY_COMBINED_READ_BLOCKED",
                     "FEE_ONLY_CONTEXTUAL_SOURCE_BLOCKED"))
CAPTURED = "FEE_ONLY_CONTEXTUAL_SOURCE_CAPTURED"
MODEL = "SOURCE_NATIVE_SUPPLEMENTAL_START_MINT_FEE_MODEL_ONLY"
STATUSES = BLOCKED | frozenset(("NOT_REQUESTED", "NO_TOPOLOGY_CANDIDATE",
    "NOT_CAPTURED", "CAPTURED_CLOCK_UNAVAILABLE", "CAPTURED_NATIVE_QUOTE_BLOCKED",
    "CAPTURED_NATIVE_FEE_MODELED"))


def _plan(row, mint):
    plan = row.get("fee_conversion_path_candidates")
    if plan is None:
        return None, []
    if (not isinstance(plan, dict) or any(plan.get(k) is not False for k in SAFE)
            or plan.get("status") != "FEE_CONVERSION_TOPOLOGY_ONLY"
            or plan.get("start_mint") != mint or plan.get("conversion_quoted") is not False
            or plan.get("source_context_captured") is not False):
        raise ValueError("invalid original fee topology plan")
    count, paths = plan.get("candidate_count"), plan.get("paths")
    if (type(count) is not int or count < 0 or not isinstance(paths, list)
            or len(paths) > 16 or len(paths) > count or bool(paths) != bool(count)):
        raise ValueError("invalid original fee topology coverage")
    identities = []
    for p in paths:
        legs = p["legs"]
        validate_path(legs, mint)
        identities.append(legs)
    return count, identities


def audit_fee_source(row, fixture, *, fixture_sha256, fee_lamports, pricing_clock, quote_conversion):
    """Authenticate candidate selection and recompute an independent fee model.

    The parent fixture digest is checked by the caller against original source
    bytes. Price with the original contextual Clock, not a new slot or signed
    terminal output. No accepted signed route is inferred from this audit.
    """
    if fixture.get("fee_conversion_portfolio") is not None:
        from arb.m5_fee_path_portfolio import verify_portfolio,isolated_parent
        portfolio=fixture["fee_conversion_portfolio"]
        envelopes=verify_portfolio(fixture,portfolio,candidate_plan=row["fee_conversion_path_candidates"])
        outcomes=[audit_fee_source(row,isolated_parent(fixture,e),fixture_sha256=fixture_sha256,
            fee_lamports=fee_lamports,pricing_clock=pricing_clock,quote_conversion=quote_conversion)
            for e in envelopes]
        if outcomes:
            selected=next((r for r in outcomes if r["status"]=="CAPTURED_NATIVE_FEE_MODELED"),outcomes[0])
        else:
            selected=audit_fee_source(row,isolated_parent(fixture,fixture["fee_conversion_source"]),
                fixture_sha256=fixture_sha256,fee_lamports=fee_lamports,
                pricing_clock=pricing_clock,quote_conversion=quote_conversion)
        return {**selected,"portfolio_audits":outcomes,
            "portfolio_contextual_outcomes":portfolio["contextual_outcomes"]}
    mint = fixture["route_mints"][0]
    slot = fixture["state_accounts_observed_slot"]
    count, paths = _plan(row, mint)
    if type(fee_lamports) is not int or not 0 < fee_lamports < 2**64:
        raise ValueError("invalid independent fee scenario")
    result = {"id":row["id"], "fixture_sha256":fixture_sha256, "start_mint":mint,
        "source_slot":slot, "candidate_count":count, "candidate_index":None,
        "path":None, "fee_manifest_sha256":None, "combined_manifest_sha256":None,
        "fee_lamports":fee_lamports, "modeled_fee":None, "conversion":None,
        "diagnostic":None, "net_profit_verified":False, **SAFE}
    envelope = fixture.get("fee_conversion_source")
    if envelope is None:
        status = ("NOT_REQUESTED" if count is None or mint == WSOL
                  else "NO_TOPOLOGY_CANDIDATE" if count == 0 else "NOT_CAPTURED")
        return {**result, "status":status}
    if (not isinstance(envelope, dict) or any(envelope.get(k) is not False for k in SAFE)
            or envelope.get("conversion_quoted") is not False or count is None):
        raise ValueError("unsafe supplemental fee evidence")
    status = envelope.get("status")
    if status in BLOCKED:
        if "fixture" in envelope:
            raise ValueError("blocked supplemental evidence contains fixture")
        return {**result, "status":status, "diagnostic":envelope.get("diagnostic")}
    if status != CAPTURED:
        raise ValueError("unknown supplemental fee capture status")
    fee = verify_fee_capture(fixture, envelope)
    index = envelope.get("candidate_index")
    if type(index) is not int or not 0 <= index < len(paths):
        raise ValueError("supplemental candidate not in original topology sample")
    mints, pools, venues = validate_path(paths[index], mint)
    if (fee["route_mints"], fee["route_pool_addresses"], fee["route_venues"]) != (mints,pools,venues):
        raise ValueError("supplemental candidate differs from original topology")
    result.update(candidate_index=index, path=paths[index],
        fee_manifest_sha256=fee["state_account_manifest_sha256"],
        combined_manifest_sha256=envelope["combined_manifest_sha256"])
    if pricing_clock is None:
        return {**result,"status":"CAPTURED_CLOCK_UNAVAILABLE"}
    if (not isinstance(pricing_clock, dict) or pricing_clock.get("source_slot") != slot
            or any(pricing_clock.get(k) is not False for k in SAFE)
            or type(pricing_clock.get("clock",{}).get("unix_timestamp")) is not int):
        raise ValueError("supplemental fee audit clock mismatch")
    cost, conversion, reason = quote_conversion(fixture,start_mint=mint,source_slot=slot,
        fee_lamports=fee_lamports,observed_unix=pricing_clock["clock"]["unix_timestamp"],
        supplemental_only=True)
    if cost is None:
        if conversion is not None:
            raise ValueError("blocked supplemental conversion contains price evidence")
        return {**result,"status":"CAPTURED_NATIVE_QUOTE_BLOCKED","diagnostic":reason}
    result.update(status="CAPTURED_NATIVE_FEE_MODELED",modeled_fee=cost,conversion=conversion)
    _validate_conversion(result)
    return result


def _validate_conversion(row):
    conversion = row["conversion"]
    cost = row["modeled_fee"]
    if (type(cost) is not int or not 0 < cost < 2**64 or not isinstance(conversion,dict)
            or conversion.get("status") != MODEL or any(conversion.get(k) is not False for k in SAFE)
            or conversion.get("source_slot") != row["source_slot"]
            or conversion.get("source_fee_lamports") != row["fee_lamports"]
            or conversion.get("modeled_start_mint_fee_units") != cost
            or conversion.get("fee_manifest_sha256") != row["fee_manifest_sha256"]
            or conversion.get("combined_manifest_sha256") != row["combined_manifest_sha256"]
            or any(conversion.get(k) is not False for k in ("protocol_exact_verified",
                "paid_fee_verified","conversion_is_guaranteed_upper_bound"))):
        raise ValueError("invalid supplemental fee conversion binding")
    trace = conversion.get("conversion_legs")
    if not isinstance(trace,list) or len(trace) != len(row["path"]):
        raise ValueError("supplemental conversion trace length mismatch")
    current = row["fee_lamports"]
    for i,(leg,step) in enumerate(zip(row["path"],trace)):
        if (step.get("leg_index") != i or step.get("venue") != leg["venue"]
                or step.get("pool") != leg["pool"] or step.get("input_mint") != leg["input"]
                or step.get("output_mint") != leg["output"] or step.get("source_slot") != row["source_slot"]
                or step.get("input_base_units") != current or type(step.get("output_base_units")) is not int
                or not 0 < step["output_base_units"] < 2**64):
            raise ValueError("supplemental fee conversion trace mismatch")
        current = step["output_base_units"]
    if current != cost:
        raise ValueError("supplemental fee conversion terminal mismatch")


def summarize_fee_audits(rows, *, original_rows, verified_ids):
    """Bind every audited control to original source inventory; count, don't sum costs."""
    if (not isinstance(rows,list) or len(rows) != len(original_rows)
            or len({r["id"] for r in rows}) != len(rows)
            or {r["id"] for r in rows} != set(original_rows)
            or not set(verified_ids) <= set(original_rows)):
        raise ValueError("supplemental fee audit coverage mismatch")
    verified = set(verified_ids)
    counts, accepted_counts = Counter(), Counter()
    for r in rows:
        source = original_rows[r["id"]]
        count, paths = _plan(source,source["mints"][0])
        status = r.get("status")
        if (status not in STATUSES or any(r.get(k) is not False for k in SAFE)
                or r.get("net_profit_verified") is not False
                or r.get("fixture_sha256") != source["source_fixture_sha256"]
                or r.get("start_mint") != source["mints"][0] or r.get("candidate_count") != count
                or type(r.get("source_slot")) is not int or r["source_slot"] < 0
                or type(r.get("fee_lamports")) is not int or not 0 < r["fee_lamports"] < 2**64):
            raise ValueError("supplemental fee audit source identity mismatch")
        if status.startswith("CAPTURED_"):
            index = r.get("candidate_index")
            if (type(index) is not int or not 0 <= index < len(paths) or r.get("path") != paths[index]
                    or any(not isinstance(r.get(k),str) or len(r[k]) != 64
                           for k in ("fee_manifest_sha256","combined_manifest_sha256"))):
                raise ValueError("supplemental fee audit candidate binding mismatch")
        elif any(r.get(k) is not None for k in ("candidate_index","path","fee_manifest_sha256","combined_manifest_sha256")):
            raise ValueError("uncaptured supplemental fee audit contains manifest")
        if status == "CAPTURED_NATIVE_FEE_MODELED":
            _validate_conversion(r)
        elif r.get("modeled_fee") is not None or r.get("conversion") is not None:
            raise ValueError("unmodeled supplemental fee audit contains cost")
        validate_portfolio_audit(r,paths)
        counts[status] += 1
        if r["id"] in verified:
            accepted_counts[status] += 1
    return {"status":"PRIMARY_SUPPLEMENTAL_FEE_RESEARCH_ONLY","source_route_count":len(rows),
        "independently_accepted_route_count":len(verified),"status_counts":dict(sorted(counts.items())),
        "accepted_status_counts":dict(sorted(accepted_counts.items())),
        "modeled_fee_routes":counts["CAPTURED_NATIVE_FEE_MODELED"],
        "modeled_fee_accepted_routes":accepted_counts["CAPTURED_NATIVE_FEE_MODELED"],
        "paid_fee_verified":False,"net_profit_verified":False,
        "routes":sorted(rows,key=lambda r:r["id"]),**SAFE}

def validate_portfolio_audit(row,paths):
    """Validate nested independent path results before aggregating route costs."""
    if "portfolio_audits" not in row and "portfolio_contextual_outcomes" not in row:
        return
    audits=row.get("portfolio_audits")
    outcomes=row.get("portfolio_contextual_outcomes")
    if not isinstance(audits,list) or not isinstance(outcomes,list) or not 1<=len(outcomes)<=3:
        raise ValueError("invalid nested portfolio audit population")
    indices=[]
    successful=[]
    for outcome in outcomes:
        i=outcome.get("candidate_index")
        if (type(i) is not int or not 0<=i<len(paths) or i in indices
                or any(outcome.get(k) is not False for k in SAFE)):
            raise ValueError("invalid portfolio contextual outcome identity")
        indices.append(i)
        if outcome.get("status")=="FEE_ONLY_CONTEXTUAL_SOURCE_CAPTURED":
            successful.append(outcome)
        elif outcome.get("status")!="FEE_ONLY_CONTEXTUAL_SOURCE_BLOCKED":
            raise ValueError("invalid portfolio contextual outcome status")
    if len(audits)!=len(successful):
        raise ValueError("nested portfolio audit coverage differs")
    for nested,outcome in zip(audits,successful):
        i=outcome["candidate_index"]
        if (nested.get("candidate_index")!=i or nested.get("path")!=paths[i]
                or nested.get("fee_manifest_sha256")!=outcome.get("fee_manifest_sha256")
                or any(nested.get(k)!=row.get(k) for k in ("id","fixture_sha256","start_mint",
                    "source_slot","candidate_count","fee_lamports","net_profit_verified"))
                or any(nested.get(k) is not False for k in SAFE)
                or nested.get("status") not in ("CAPTURED_NATIVE_FEE_MODELED",
                    "CAPTURED_NATIVE_QUOTE_BLOCKED","CAPTURED_CLOCK_UNAVAILABLE")
                or any(not isinstance(nested.get(k),str) or len(nested[k])!=64
                    for k in ("fee_manifest_sha256","combined_manifest_sha256"))
                or "portfolio_audits" in nested or "portfolio_contextual_outcomes" in nested):
            raise ValueError("nested portfolio audit identity differs")
        if nested["status"]=="CAPTURED_NATIVE_FEE_MODELED":
            _validate_conversion(nested)
        elif nested.get("modeled_fee") is not None or nested.get("conversion") is not None:
            raise ValueError("blocked nested portfolio audit contains price")
    if audits:
        selected=next((r for r in audits if r["status"]=="CAPTURED_NATIVE_FEE_MODELED"),audits[0])
        if {k:v for k,v in row.items() if k not in ("portfolio_audits","portfolio_contextual_outcomes")}!=selected:
            raise ValueError("portfolio selected audit differs")
    elif row.get("status")!="FEE_ONLY_CONTEXTUAL_SOURCE_BLOCKED":
        raise ValueError("empty portfolio audit selected a captured path")
