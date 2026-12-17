"""Quote-only fee-path capture and manifest binding; never signer accounts."""
from arb.m5_fee_conversion_paths import WSOL, VENUES, SAFE
from arb.source_snapshot_manifest import digest, verify

KIND = "AUTHENTICATED_FEE_CONVERSION_SOURCE_PATH"


def validate_path(legs, start_mint):
    if (not isinstance(legs, list) or not 1 <= len(legs) <= 2
            or not isinstance(start_mint, str) or not start_mint or start_mint == WSOL):
        raise ValueError("invalid fee-only path topology")
    mints, pools, venues = [WSOL], [], []
    for leg in legs:
        if (not isinstance(leg, dict) or leg.get("venue") not in VENUES
                or not isinstance(leg.get("pool"), str) or not leg["pool"]
                or leg.get("input") != mints[-1]
                or not isinstance(leg.get("output"), str) or not leg["output"]
                or leg["output"] in mints or leg["pool"] in pools):
            raise ValueError("invalid fee-only directed leg")
        pools.append(leg["pool"])
        venues.append(leg["venue"])
        mints.append(leg["output"])
    if mints[-1] != start_mint:
        raise ValueError("fee-only path does not reach starting mint")
    return mints, pools, venues


def prepare_fee_capture(candidate_plan, start_mint, route_addresses, *, load_leg,
                        optional_addresses, max_accounts=100, prefer_external=False,
                        allow_canonical_orca_sparse=False):
    """Select one account-ready path without consuming the route's account budget.

    Loader must independently reauthenticate each directed pool and return its
    requested source keys and preliminary evidence. No bytes from these reads
    enter the final fixture; only the later combined contextual RPC does.
    """
    if (type(allow_canonical_orca_sparse) is not bool
            or type(prefer_external) is not bool or type(max_accounts) is not int or not 1 <= max_accounts <= 100
            or not isinstance(route_addresses, list)
            or len(route_addresses) != len(set(route_addresses))
            or len(route_addresses) > max_accounts):
        raise ValueError("invalid fee-only contextual account budget")
    if (not isinstance(candidate_plan, dict)
            or candidate_plan.get("status") != "FEE_CONVERSION_TOPOLOGY_ONLY"
            or candidate_plan.get("start_mint") != start_mint
            or any(candidate_plan.get(k) is not False for k in SAFE)
            or candidate_plan.get("conversion_quoted") is not False
            or not isinstance(candidate_plan.get("paths"), list)
            or len(candidate_plan["paths"]) > 16):
        raise ValueError("invalid fee conversion topology plan")
    failures = []
    # Keep original plan indices: the independent audit binds to this exact
    # sample. A path through an external pool offers a distinct fallback when
    # a native forward route already contains WSOL. Validate every sampled
    # path before prioritization; do not hide invalid topology by reordering.
    candidates = [(i, candidate["legs"], validate_path(candidate["legs"], start_mint))
                  for i, candidate in enumerate(candidate_plan["paths"])]
    if prefer_external:
        candidates.sort(key=lambda item: all(p in route_addresses for p in item[2][1]))
    for i, legs, (mints, pools, venues) in candidates:
        required, optional, evidence = [], [], []
        try:
            for leg in legs:
                keys, proof = load_leg(leg)
                if (not isinstance(keys, (tuple, list)) or not isinstance(proof, dict)
                        or proof.get("pool") != leg["pool"]
                        or proof.get("venue") != leg["venue"]
                        or not {leg["pool"], leg["input"], leg["output"]} <= set(keys)
                        or any(not isinstance(k, str) or not k for k in keys)):
                    raise ValueError("fee-only leg source inventory mismatch")
                sparse=[]
                if allow_canonical_orca_sparse and leg["venue"]=="orca":
                    from arb.whirlpool_ticks import CANONICAL_SWAP_ARRAY_POLICY
                    aux=proof.get("auxiliary",{})
                    if aux.get("orca_tick_array_policy")==CANONICAL_SWAP_ARRAY_POLICY:
                        sparse=aux.get("tick_arrays")
                        if (not isinstance(sparse,list) or not 1<=len(sparse)<=3
                                or len(set(sparse))!=len(sparse) or not set(sparse)<=set(keys)
                                or set(sparse)&{leg["pool"],leg["input"],leg["output"],aux.get("oracle")}):
                            raise ValueError("invalid optional Whirlpool fee-array inventory")
                required.extend(k for k in keys if k not in sparse)
                optional.extend(sparse)
                optional.extend(optional_addresses(leg))
                evidence.append(proof)
            required = list(dict.fromkeys(required))
            optional = sorted(set(optional) - set(required))
            combined = list(dict.fromkeys([*route_addresses, *required, *optional]))
            if len(combined) > max_accounts:
                raise ValueError("fee-only path exceeds remaining contextual account budget")
        except (ValueError, KeyError, TypeError, RuntimeError, OSError) as exc:
            failures.append({"candidate_index": i, "diagnostic": str(exc)[:240]})
            continue
        return {"status": "FEE_ONLY_PATH_PREPARED", "candidate_index": i,
                "legs": legs, "route_mints": mints, "route_pool_addresses": pools,
                "route_venues": venues, "leg_evidence_by_index": evidence,
                "required_addresses": required, "optional_addresses": optional,
                "combined_addresses": combined, "preflight_failures": failures, **SAFE}
    return {"status": "FEE_ONLY_PATH_UNAVAILABLE", "preflight_failures": failures, **SAFE}


def bind_fee_capture(parent, prepared, contextual_accounts, *, validate_fixture):
    """Partition a single contextual read; retain no fee-only account in parent."""
    verify(parent)
    if prepared.get("status") != "FEE_ONLY_PATH_PREPARED":
        raise ValueError("prepared fee-only path required")
    slot = parent["state_accounts_observed_slot"]
    keys = prepared["required_addresses"]
    if any(not isinstance(contextual_accounts.get(k), dict) for k in keys):
        raise ValueError("fee-only required contextual account missing")
    if any(k in contextual_accounts and not isinstance(contextual_accounts[k], dict)
           for k in prepared["optional_addresses"]):
        raise ValueError("fee-only optional contextual account malformed")
    keys = [*keys, *(k for k in prepared["optional_addresses"] if k in contextual_accounts)]
    accounts = {k: contextual_accounts[k] for k in keys}
    for k in parent["state_account_addresses"]:
        if contextual_accounts.get(k) != parent["accounts"][k]:
            raise ValueError("signed route differs from combined contextual read")
    fee = {"source": parent["source"], "fixture_kind": KIND,
           "route_mints": prepared["route_mints"],
           "route_venues": prepared["route_venues"],
           "route_pool_addresses": prepared["route_pool_addresses"],
           "leg_evidence_by_index": prepared["leg_evidence_by_index"],
           "state_accounts_observed_slot": slot, "state_account_addresses": keys,
           "state_account_count": len(keys), "accounts": accounts,
           "state_account_manifest_sha256": digest(accounts, keys, slot),
           "contextual_source_clock": parent.get("contextual_source_clock"),
           "signed_atomic_simulation_verified": False,
           "rollback_failure_case_verified": False, **SAFE}
    validate_fixture(fee)
    union = {**{k: parent["accounts"][k] for k in parent["state_account_addresses"]}, **accounts}
    envelope = {"status": "FEE_ONLY_CONTEXTUAL_SOURCE_CAPTURED",
                "candidate_index": prepared["candidate_index"],
                "preflight_failures": prepared["preflight_failures"],
                "parent_manifest_sha256": parent["state_account_manifest_sha256"],
                "combined_manifest_sha256": digest(union, list(union), slot),
                "combined_requested_addresses": prepared["combined_addresses"],
                "fixture": fee, "conversion_quoted": False, **SAFE}
    verify_fee_capture(parent, envelope)
    return envelope


def verify_fee_capture(parent, envelope):
    """Recompute partition/union binding independently before native pricing."""
    verify(parent)
    if (not isinstance(envelope, dict) or envelope.get("status") != "FEE_ONLY_CONTEXTUAL_SOURCE_CAPTURED"
            or envelope.get("parent_manifest_sha256") != parent["state_account_manifest_sha256"]
            or any(parent.get(k) is not False or envelope.get(k) is not False for k in SAFE)
            or envelope.get("conversion_quoted") is not False):
        raise ValueError("invalid fee-only parent manifest binding")
    fee = envelope["fixture"]
    verify(fee)
    slot = parent["state_accounts_observed_slot"]
    if (fee.get("fixture_kind") != KIND or fee.get("source") != parent.get("source")
            or fee.get("state_accounts_observed_slot") != slot
            or fee.get("contextual_source_clock") != parent.get("contextual_source_clock")
            or any(fee.get(k) is not False for k in SAFE)
            or fee.get("signed_atomic_simulation_verified") is not False
            or fee.get("rollback_failure_case_verified") is not False):
        raise ValueError("fee-only source slot, clock or safety mismatch")
    mints, pools, venues = fee["route_mints"], fee["route_pool_addresses"], fee["route_venues"]
    if not (len(mints) == len(pools) + 1 == len(venues) + 1):
        raise ValueError("fee-only path length mismatch")
    legs = [dict(venue=v, pool=p, input=mints[i], output=mints[i+1])
            for i, (v, p) in enumerate(zip(venues, pools))]
    validate_path(legs, parent["route_mints"][0])
    evidence = fee["leg_evidence_by_index"]
    if (not isinstance(evidence, list) or len(evidence) != len(legs)
            or any(not isinstance(p, dict) or p.get("venue") != v or p.get("pool") != a
                   for p, v, a in zip(evidence, venues, pools))):
        raise ValueError("fee-only leg evidence mismatch")
    pk, fk = set(parent["state_account_addresses"]), set(fee["state_account_addresses"])
    if set(fee["accounts"]) != fk or not set(pools + mints) <= fk:
        raise ValueError("fee-only account partition mismatch")
    if any(parent["accounts"][k] != fee["accounts"][k] for k in pk & fk):
        raise ValueError("fee-only shared contextual account differs")
    requested = envelope["combined_requested_addresses"]
    if (not isinstance(requested, list) or len(requested) != len(set(requested))
            or not 1 <= len(requested) <= 100 or not pk | fk <= set(requested)):
        raise ValueError("fee-only combined contextual request mismatch")
    from arb.whirlpool_ticks import verify_sparse_tick_fixture
    absent=verify_sparse_tick_fixture(fee)
    if not set(absent)<=set(requested) or set(absent)&(pk|fk):
        raise ValueError("fee-only sparse Whirlpool absence differs from combined request")
    union = {**{k: parent["accounts"][k] for k in pk}, **fee["accounts"]}
    if digest(union, list(union), slot) != envelope.get("combined_manifest_sha256"):
        raise ValueError("fee-only combined manifest mismatch")
    return fee


def read_contextual_accounts(route_addresses, prepared, *, read_accounts):
    """Read a combined snapshot, with one isolated route-only transport fallback.

    A malformed combined envelope or transport failure provides no retained
    account bytes. A missing/malformed required route account is not repaired
    here: ordinary route authentication must reject it. Optional fee failures
    never turn into zero cost or a mixed-slot source fixture.
    """
    if (not isinstance(route_addresses, list) or not 1 <= len(route_addresses) <= 100
            or len(route_addresses) != len(set(route_addresses))
            or any(not isinstance(k, str) or not k for k in route_addresses)):
        raise ValueError("invalid signed route contextual inventory")
    active = isinstance(prepared, dict) and prepared.get("status") == "FEE_ONLY_PATH_PREPARED"
    requested = prepared["combined_addresses"] if active else route_addresses
    if (not isinstance(requested, list) or not 1 <= len(requested) <= 100
            or len(requested) != len(set(requested))
            or any(not isinstance(k, str) or not k for k in requested)
            or not set(route_addresses) <= set(requested)):
        raise ValueError("invalid combined contextual inventory")

    def read(keys):
        result = read_accounts(list(keys))
        if not isinstance(result, dict) or not isinstance(result.get("context"), dict):
            raise ValueError("single-slot multi-hop source response malformed")
        slot = result["context"].get("slot")
        values = result.get("value")
        if (type(slot) is not int or slot < 0 or not isinstance(values, list)
                or len(values) != len(keys)):
            raise ValueError("single-slot multi-hop source response malformed")
        return result

    try:
        response = read(requested)
    except (RuntimeError, OSError, ValueError) as exc:
        if not active or requested == route_addresses:
            raise
        # Discard the entire first response; the fallback's slot and bytes
        # are the only source of truth. No fee-only fixture can be bound.
        prepared = {"status": "FEE_ONLY_COMBINED_READ_BLOCKED",
                    "candidate_index": prepared["candidate_index"],
                    "preflight_failures": prepared["preflight_failures"],
                    "diagnostic": str(exc)[:300],
                    "route_only_fallback_attempted": True,
                    "conversion_quoted": False, **SAFE}
        requested = route_addresses
        response = read(requested)
        prepared["route_only_fallback_succeeded"] = True
        return requested, response, prepared
    if active:
        # A valid envelope can contain malformed fee-only values. Retain the
        # original route snapshot without pretending the fee path is valid.
        malformed = [key for key, value in zip(requested, response["value"])
                     if key not in route_addresses and value is not None
                     and not isinstance(value, dict)]
        if malformed and prepared.get("portfolio_policy") is not None:
            # Retain the response for per-path partitioning. A malformed value
            # is not equivalent to an absent optional PDA.
            from arb.m5_fee_path_portfolio import POLICY
            if prepared["portfolio_policy"] != POLICY:
                raise ValueError("unknown fee portfolio policy")
            return requested, response, prepared
        if malformed:
            prepared = {"status": "FEE_ONLY_CONTEXTUAL_SOURCE_BLOCKED",
                        "candidate_index": prepared["candidate_index"],
                        "preflight_failures": prepared["preflight_failures"],
                        "diagnostic": "malformed fee-only contextual account data",
                        "conversion_quoted": False, **SAFE}
            by_key = dict(zip(requested, response["value"]))
            requested = route_addresses
            response = {**response, "value": [by_key[key] for key in requested]}
    return requested, response, prepared
