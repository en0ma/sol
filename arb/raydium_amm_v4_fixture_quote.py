"""Manifest-backed AMM v4 indicative exact-input quote path.

Reuses pool-native fee, SPL vault balances, and OpenOrders/PnL net reserve
derivation. Inputs are read from a single captured contextual inventory.
Outputs are *indicative* until compared against signed isolated simulations.
"""
from arb.raydium_amm_v4_fee_state import derive_v4,quote_native_fraction
from arb.authenticated_quote_provider import from_snapshot
SAFE={"actionable":False,"live_execution_approved":False,"broadcast":False}
def quote_from_fixture(fixture,*,pool,input_mint,amount_in,observed_unix):
    if type(observed_unix)is not int or observed_unix<0:
        raise ValueError("observation timestamp required")
    report=derive_v4(fixture)
    matching=[r for r in report["pricing"] if r["address"]==pool]
    if len(matching)!=1:
        raise ValueError("AMM v4 pool not in authenticated captured fixture")
    row=matching[0]
    a,b=row["mints"]
    if input_mint not in (a,b):
        raise ValueError("quote input mint mismatch")
    if type(amount_in)is not int or not 0<amount_in<2**64:
        raise ValueError("valid exact input amount required")
    # The quote adapter checks both directions, effective reserves, fee,
    # and market account authentication before computing any output.
    if not (row.get("market_accounts_authenticated") is True
            and row.get("effective_reserves_authenticated") is True
            and row.get("native_fraction_fee_authenticated") is True):
        raise ValueError("AMM v4 native fee and adjusted reserves not authenticated")
    native=quote_native_fraction(row["effective_reserves_base_units"],row["mints"],
        input_mint,amount_in,row["native_fee_numerator"],row["native_fee_denominator"])
    # Raydium AMM processor SwapBaseIn computes ceil(amount * swap_fee /
    # denominator) before applying the integer constant-product calculation.
    # Retain the rational scenario for diagnostic comparisons only.
    predicted=native["protocol_fee_ceiling_amount_out"]
    if type(predicted) is not int or predicted<=0:
        raise ValueError("AMM v4 rounded swap fee leaves no output")
    leg={"venue":"raydium_amm_v4","pool":pool,
        "input_mint":input_mint,"output_mint":b if input_mint==a else a}
    quoted={"venue":"raydium_amm_v4","pool":pool,
        "input_mint":input_mint,"output_mint":leg["output_mint"],
        "amount_in":amount_in,"amount_out":predicted,
        "rational_fee_reference_amount_out":native["amount_out"],
        "snapshot_slot":row["slot"],"observed_unix":observed_unix,
        "quote_model":"AMM_V4_NATIVE_CEIL_FEE_ADJUSTED_RESERVE_INDICATIVE",
        "protocol_exact_quote_verified":False}
    # Retain an independently computed ppm-model cross-check whenever
    # the chain fraction is exactly representable in the existing provider.
    if row["trade_fee_authenticated"] is True:
        record={"venue":"raydium_amm_v4","address":pool,"mints":row["mints"],
            "slot":row["slot"],"observed_unix":observed_unix,
            "source_authenticated":True,"verified":True,
            "account_owner_verified":True,
            "snapshot_origin":"READ_ONLY_MAINNET_BACKED_SURFPOOL",
            "base_mint":a,"quote_mint":b,
            "trade_fee_ppm":row["trade_fee_ppm"],
            "trade_fee_authenticated":row["trade_fee_authenticated"],
            "market_accounts_authenticated":row["market_accounts_authenticated"],
            "effective_reserves_authenticated":row["effective_reserves_authenticated"],
            "effective_reserves_base_units":row["effective_reserves_base_units"]}
        provider,registry=from_snapshot([record],now=observed_unix)
        if registry["pool_count"]!=1:
            raise ValueError("AMM v4 source snapshot rejected")
        previous=provider(leg,amount_in)
        quoted["legacy_ppm_model_amount_out"]=previous["amount_out"]
        quoted["legacy_ppm_model_difference_base_units"]=predicted-previous["amount_out"]
    return {"status":"AMM_V4_ACCOUNT_DERIVED_INDICATIVE_QUOTE",
        "quote":quoted,"snapshot_slot":row["slot"],
        "native_fee_fraction_reference":native,
        "integer_fee_rounding_quote_interval_base_units":
            native["fee_rounding_output_interval_base_units"],
        "signed_swap_accuracy_verified":False,
        "source_rpc_provenance_independently_attested":False,**SAFE}


def source_amm_v4_output_boundaries(fixture,*,leg_index,targets,maximum_input):
    """Derive dust thresholds only from retained native fee and effective reserves."""
    from arb.raydium_amm_v4_fee_state import minimum_input_for_native_output
    from arb.source_snapshot_manifest import verify
    verify(fixture)
    venues=fixture["route_venues"];pools=fixture["route_pool_addresses"];mints=fixture["route_mints"]
    if (fixture.get("source")!="READ_ONLY_MAINNET_BACKED_SURFPOOL"
            or any(fixture.get(k) is not False for k in SAFE)
            or type(leg_index) is not int or not 0<=leg_index<len(venues)
            or venues[leg_index]!="raydium_amm_v4" or len(pools)!=len(venues)
            or len(mints)!=len(pools)+1 or type(maximum_input) is not int
            or not 0<maximum_input<2**64 or not isinstance(targets,(tuple,list))
            or not 1<=len(targets)<=16 or any(type(n) is not int or not 0<n<2**64 for n in targets)):
        raise ValueError("invalid AMM v4 source output boundary request")
    pool=pools[leg_index]
    rows=[r for r in derive_v4(fixture)["pricing"] if r["address"]==pool]
    if len(rows)!=1:
        raise ValueError("AMM v4 inverse source pool absent")
    row=rows[0]
    if (set(row["mints"])!={mints[leg_index],mints[leg_index+1]}
            or row["slot"]!=fixture["state_accounts_observed_slot"]
            or any(row.get(k) is not True for k in ("market_accounts_authenticated",
                "effective_reserves_authenticated","native_fraction_fee_authenticated"))):
        raise ValueError("AMM v4 inverse source reserves or fee not authenticated")
    boundaries=[]
    for target in sorted(set(targets)):
        boundary=minimum_input_for_native_output(row["effective_reserves_base_units"],row["mints"],
            mints[leg_index],target,row["native_fee_numerator"],row["native_fee_denominator"])
        if boundary is None or boundary["minimum_input"]>maximum_input:
            continue
        direct=quote_native_fraction(row["effective_reserves_base_units"],row["mints"],
            mints[leg_index],boundary["minimum_input"],row["native_fee_numerator"],row["native_fee_denominator"])
        if direct["protocol_fee_ceiling_amount_out"]!=boundary["output_at_boundary"]:
            raise ValueError("AMM v4 inverse boundary differs from forward native quote")
        boundaries.append(boundary)
    return {"status":"SOURCE_AMM_V4_NATIVE_OUTPUT_BOUNDARIES_ONLY","pool":pool,
        "leg_index":leg_index,"input_mint":mints[leg_index],"output_mint":mints[leg_index+1],
        "source_slot":row["slot"],"manifest_sha256":fixture["state_account_manifest_sha256"],
        "effective_reserves_base_units":row["effective_reserves_base_units"],
        "fee_fraction":[row["native_fee_numerator"],row["native_fee_denominator"]],
        "maximum_input":maximum_input,"boundaries":boundaries,
        "candidate_amounts":sorted({r["minimum_input"] for r in boundaries}),
        "protocol_exact_verified":False,"net_profit_verified":False,**SAFE}
