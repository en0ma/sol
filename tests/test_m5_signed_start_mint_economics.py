import unittest
from arb.m5_signed_start_mint_economics import signed_net_economics,WSOL
SAFE={"actionable":False,"broadcast":False,"live_execution_approved":False}
class SignedStartMintEconomicsTests(unittest.TestCase):
    def receipt(self):
        return {"state_accounts_observed_slot":42,
            "planned_inputs":[100000,90000,80000,70000],
            "positive_post_balances_base_units":[0,0,0,0,120000],
            "signed_atomic_simulation_verified":True,
            "signed_message_fee_estimate":{"status":"SIGNED_MESSAGE_FEE_ESTIMATE_ONLY",
                "estimated_fee_lamports":5000,"fee_payer_asset":"SOL",**SAFE},**SAFE}
    def test_wsol_signer_payer_fee_converted_only_as_estimate(self):
        result=signed_net_economics(self.receipt(),start_mint=WSOL,source_slot=42)
        self.assertEqual(result["observed_local_fork_gross_delta_start_mint_base_units"],20000)
        self.assertEqual(result["estimated_cost_start_mint_base_units"],5000)
        self.assertEqual(result["estimated_net_delta_start_mint_base_units"],15000)
        self.assertFalse(result["net_profit_verified"])
        self.assertFalse(result["paid_network_fee_verified"])
    def test_non_sol_mint_requires_source_conversion(self):
        result=signed_net_economics(self.receipt(),start_mint="non-wsol",source_slot=42)
        self.assertIsNone(result["estimated_cost_start_mint_base_units"])
        self.assertIsNone(result["estimated_net_delta_start_mint_base_units"])
    def test_missing_or_untrusted_fee_never_becomes_zero(self):
        r=self.receipt()
        r["signed_message_fee_estimate"]["broadcast"]=True
        result=signed_net_economics(r,start_mint=WSOL,source_slot=42)
        self.assertIsNone(result["estimated_net_delta_start_mint_base_units"])
        r=self.receipt()
        r["signed_message_fee_estimate"]["estimated_fee_lamports"]=None
        result=signed_net_economics(r,start_mint=WSOL,source_slot=42)
        self.assertIsNone(result["estimated_net_delta_start_mint_base_units"])
    def test_cross_slot_receipt_refused(self):
        with self.assertRaisesRegex(ValueError,"source identity"):
            signed_net_economics(self.receipt(),start_mint=WSOL,source_slot=43)
    def test_incomplete_signed_post_balances_refused(self):
        r=self.receipt()
        r.pop("positive_post_balances_base_units")
        with self.assertRaisesRegex(ValueError,"accounting"):
            signed_net_economics(r,start_mint=WSOL,source_slot=42)


class CampaignExtendedFeeTests(unittest.TestCase):
    def test_extension_requires_missing_legacy_cost_and_source_identity(self):
        from unittest.mock import patch
        from arb.m5_signed_start_mint_economics import campaign_source_native_fee_conversion,SAFE
        from arb.m5_source_indicative_route_chain import FRESH_PUMP_FLAT_NATIVE_POLICY
        args=dict(start_mint="A",source_slot=42,fee_lamports=5000,observed_unix=100)
        proof={"source_slot":42,"source_fee_lamports":5000,"modeled_start_mint_fee_units":7,
            "protocol_exact_verified":False,"paid_fee_verified":False,
            "conversion_is_guaranteed_upper_bound":False,**SAFE}
        with patch("arb.m5_signed_start_mint_economics.source_native_fee_conversion",
                   side_effect=[(None,None,"unknown"),(7,proof,"modeled")]) as q:
            cost,evidence,_=campaign_source_native_fee_conversion({},**args,native_pricing_policy=FRESH_PUMP_FLAT_NATIVE_POLICY)
            self.assertEqual(cost,7)
            self.assertEqual(evidence["campaign_native_pricing_policy"],FRESH_PUMP_FLAT_NATIVE_POLICY)
            self.assertTrue(q.call_args.kwargs["allow_non_wsol_flat_pumpswap"])
        with patch("arb.m5_signed_start_mint_economics.source_native_fee_conversion",return_value=(7,proof,"modeled")) as q:
            self.assertEqual(campaign_source_native_fee_conversion({},**args,native_pricing_policy=FRESH_PUMP_FLAT_NATIVE_POLICY),(7,proof,"modeled"))
            q.assert_called_once()
        with patch("arb.m5_signed_start_mint_economics.source_native_fee_conversion",
                   side_effect=[(None,None,"unknown"),(7,{**proof,"source_slot":43},"modeled")]):
            with self.assertRaises(ValueError):
                campaign_source_native_fee_conversion({},**args,native_pricing_policy=FRESH_PUMP_FLAT_NATIVE_POLICY)

if __name__=="__main__":unittest.main()

class AuthenticatedSourceMintFeeConversionTests(unittest.TestCase):
    def receipt(self):
        return SignedStartMintEconomicsTests().receipt()

    def test_native_wsol_to_start_mint_cost_remains_model(self):
        from unittest.mock import patch
        fixture={"route_mints":["RAY",WSOL,"RAY"],
                 "state_accounts_observed_slot":42,**SAFE}
        rows=[{"venue":"raydium_cpmm","address":"p0"},
              {"venue":"orca","address":"p1"}]
        def quote(fixture,*,leg_index,amount_in,observed_unix):
            self.assertEqual((leg_index,amount_in,observed_unix),(1,5000,100))
            return {"quote_status":"SOURCE_BOUND_INDICATIVE",
                    "predicted_output_base_units":250,
                    "venue":"orca","pool":"p1","source_slot":42,**SAFE}
        with patch("arb.fixture_quote_execution_pipeline.extract_pool_states",
                   return_value=rows),patch("arb.fixture_all_venue_signed_quotes.quote_leg",
                                            side_effect=quote):
            result=signed_net_economics(self.receipt(),start_mint="RAY",
                source_slot=42,fixture=fixture,observed_unix=100)
        self.assertEqual(result["estimated_cost_start_mint_base_units"],250)
        self.assertFalse(result["net_profit_verified"])
        self.assertFalse(result["cost_conversion_protocol_exact_verified"])

    def test_supplemental_audit_does_not_reuse_forward_route_quote(self):
        from unittest.mock import patch
        from arb.m5_signed_start_mint_economics import source_native_fee_conversion
        fee_fixture={"route_mints":[WSOL,"RAY"],
                     "state_account_manifest_sha256":"fee"}
        envelope={"status":"FEE_ONLY_CONTEXTUAL_SOURCE_CAPTURED",
                  "combined_manifest_sha256":"combined","fixture":fee_fixture}
        fixture={"route_mints":["RAY",WSOL,"RAY"],
                 "state_accounts_observed_slot":42,"fee_conversion_source":envelope,**SAFE}
        rows=[{"venue":"raydium_cpmm","address":"p0"},{"venue":"orca","address":"p1"}]
        fee_rows=[{"venue":"orca","address":"alternate"}]
        def decode(f):
            return rows if f is fixture else fee_rows
        def quote(f,*,leg_index,amount_in,observed_unix):
            row=decode(f)[leg_index]
            return {"venue":row["venue"],"pool":row["address"],"source_slot":42,**SAFE}
        def output(f,*a,**k):
            return "SOURCE_BOUND_INDICATIVE",250 if f is fixture else 300,False
        with patch("arb.fixture_quote_execution_pipeline.extract_pool_states",side_effect=decode),patch(
             "arb.fixture_all_venue_signed_quotes.quote_leg",side_effect=quote),patch(
             "arb.m5_source_indicative_route_chain.source_model_output",side_effect=output),patch(
             "arb.m5_fee_conversion_source.verify_fee_capture",return_value=fee_fixture):
            kw=dict(start_mint="RAY",source_slot=42,fee_lamports=5000,observed_unix=100)
            cost,conversion,_=source_native_fee_conversion(fixture,**kw)
            self.assertEqual(cost,250)
            self.assertEqual(conversion["pool"],"p1")
            cost,conversion,_=source_native_fee_conversion(fixture,**kw,supplemental_only=True)
            self.assertEqual(cost,300)
            self.assertEqual(conversion["conversion_legs"][0]["pool"],"alternate")
            self.assertFalse(conversion["paid_fee_verified"])
            self.assertFalse(conversion["broadcast"])

    def test_source_fee_acquisition_scenario_never_scales_dust_or_credits_excess(self):
        from unittest.mock import patch
        from arb.m5_signed_start_mint_economics import source_fee_acquisition_scenario
        fixture={"route_mints":["RAY",WSOL,"RAY"],"state_accounts_observed_slot":42,
                 "state_account_manifest_sha256":"x"*64,**SAFE}
        rows=[{"venue":"meteora_damm_v2","address":"p0"}]
        clock={"clock":{"unix_timestamp":100}}
        def quote(f,*,leg_index,amount_in,observed_unix):
            self.assertEqual(leg_index,0)
            return {"venue":"meteora_damm_v2","pool":"p0","source_slot":42,
                "quote_status":"BLOCKED" if amount_in==1 else "SOURCE_BOUND_INDICATIVE",
                "predicted_output_base_units":None if amount_in==1 else amount_in*1000,**SAFE}
        kw=dict(start_mint="RAY",source_slot=42,fee_lamports=5000,observed_unix=100)
        with patch("arb.source_snapshot_manifest.verify"),patch(
             "arb.next_ten_fork_pool_probe.contextual_pricing_clock",return_value=clock),patch(
             "arb.fixture_quote_execution_pipeline.extract_pool_states",return_value=rows),patch(
             "arb.m5_economic_campaign.source_size_grid",return_value={"additional_size_bound_base_units":100}),patch(
             "arb.fixture_all_venue_signed_quotes.quote_leg",side_effect=quote):
            result=source_fee_acquisition_scenario(fixture,**kw)
            self.assertEqual(result["modeled_start_mint_fee_units"],10)
            self.assertEqual(result["modeled_acquired_lamports"],10000)
            self.assertEqual(result["extra_lamports_not_credited"],5000)
            self.assertFalse(result["minimum_cost_verified"])
            self.assertFalse(result["additional_swap_cost_included"])
            self.assertIsNone(result["samples"][0]["output_lamports"])
            self.assertIsNone(source_fee_acquisition_scenario(fixture,**{**kw,"fee_lamports":1000000}))
            with self.assertRaises(ValueError):
                source_fee_acquisition_scenario(fixture,**{**kw,"source_slot":43})

    def test_multileg_acquisition_prefix_consumes_exact_previous_output(self):
        from unittest.mock import patch
        from arb.m5_signed_start_mint_economics import source_fee_acquisition_prefix
        f={"route_mints":["A","B",WSOL,"A"],"route_pool_addresses":["p","q","r"],
            "route_venues":["orca","raydium_cpmm","orca"],
            "state_accounts_observed_slot":42,"state_account_manifest_sha256":"a"*64,**SAFE}
        rows=[{"venue":v,"address":p,"mints":f["route_mints"][i:i+2]}
              for i,(v,p) in enumerate(zip(f["route_venues"],f["route_pool_addresses"]))]
        def quote(f,*,leg_index,amount_in,observed_unix):
            self.assertLess(leg_index,2)
            r=rows[leg_index]
            return {"venue":r["venue"],"pool":r["address"],"source_slot":42,
                "quote_status":"SOURCE_BOUND_INDICATIVE",
                "predicted_output_base_units":amount_in*2 if leg_index==0 else amount_in*3,**SAFE}
        with patch("arb.source_snapshot_manifest.verify"),patch(
                "arb.next_ten_fork_pool_probe.contextual_pricing_clock",return_value={"clock":{"unix_timestamp":100}}),patch(
                "arb.fixture_quote_execution_pipeline.extract_pool_states",return_value=rows),patch(
                "arb.m5_economic_campaign.source_size_grid",return_value={"additional_size_bound_base_units":1000}),patch(
                "arb.fixture_all_venue_signed_quotes.quote_leg",side_effect=quote):
            e=source_fee_acquisition_prefix(f,start_mint="A",source_slot=42,fee_lamports=500,observed_unix=100)
            self.assertEqual(e["modeled_start_mint_fee_units"],84)
            self.assertEqual(e["modeled_acquired_lamports"],504)
            self.assertEqual(e["conversion_legs"][1]["input_base_units"],168)
            self.assertFalse(e["minimum_cost_verified"])
            self.assertFalse(e["conversion_is_guaranteed_upper_bound"])
            self.assertIsNone(source_fee_acquisition_prefix(f,start_mint="A",source_slot=42,fee_lamports=10000,observed_unix=100))

    def test_cross_slot_fee_conversion_rejected(self):
        fixture={"route_mints":["RAY",WSOL,"RAY"],
                 "state_accounts_observed_slot":41,**SAFE}
        with self.assertRaisesRegex(ValueError,"fee conversion source"):
            signed_net_economics(self.receipt(),start_mint="RAY",
                source_slot=42,fixture=fixture,observed_unix=100)

    def test_no_conversion_source_preserves_unconverted_status(self):
        result=signed_net_economics(self.receipt(),start_mint="RAY",
            source_slot=42)
        self.assertIsNone(result["source_native_fee_conversion"])
        self.assertIsNone(result["estimated_cost_start_mint_base_units"])


class SignedTimeComparisonTests(unittest.TestCase):
    def test_reprices_actual_signed_inputs_at_both_clocks(self):
        from unittest.mock import patch
        from arb.m5_source_indicative_route_chain import compare_signed_time_models
        f={"route_mints":["A","B","A"],"route_venues":["meteora_dlmm","orca"],
            "route_pool_addresses":["p","q"],"state_accounts_observed_slot":42,
            "state_account_manifest_sha256":"x"*64,**SAFE}
        core={"planned_inputs":[100,50],"positive_post_balances":[0,0,99],**SAFE}
        receipt={**f,"planned_inputs":[100,50],"positive_post_balances_base_units":[0,0,99],
            "signed_atomic_simulation_verified":True,"rollback_failure_case_verified":True,
            "recorded_n_leg_audit_evidence":{"positive_execution_clock_before":{"slot":1,"unix_timestamp":200},
                "positive_execution_clock_after":{"slot":1,"unix_timestamp":200}}}
        model={"source_slot":42,"manifest_sha256":"x"*64,"input_base_units":100,
            "output_base_units":98,"pricing_clock":{"clock":{"slot":42,"unix_timestamp":100}},**SAFE}
        rows=[{"venue":v,"address":p} for v,p in zip(f["route_venues"],f["route_pool_addresses"])]
        def quote(fixture,*,leg_index,amount_in,observed_unix,pricing_clock_slot=None):
            self.assertEqual(amount_in,[100,50][leg_index])
            self.assertEqual(pricing_clock_slot,(42 if observed_unix==100 else 1)
                if leg_index==0 else None)
            output=([49,99] if observed_unix==100 else [50,99])[leg_index]
            return {"pool":rows[leg_index]["address"],"venue":rows[leg_index]["venue"],
                "source_slot":42,"quote_status":"SOURCE_BOUND_INDICATIVE","predicted_output_base_units":output,**SAFE}
        with patch("arb.source_snapshot_manifest.verify"),patch(
                "arb.m5_source_indicative_route_chain.extract_pool_states",return_value=rows),patch(
                "arb.m5_source_indicative_route_chain.quote_leg",side_effect=quote):
            result=compare_signed_time_models(f,receipt,core,model)
            self.assertTrue(result["all_execution_leg_outputs_match"])
            self.assertEqual(result["legs"][0]["source"]["delta"],-1)
            self.assertFalse(result["same_bank_attested"])
            self.assertEqual(result["timestamp_delta_seconds"],100)
            with self.assertRaises(ValueError):
                compare_signed_time_models(f,{**receipt,"planned_inputs":[100,49]},core,model)

class PrimaryEconomicEvidenceTests(unittest.TestCase):
    def test_rank_groups_preserve_units_and_unconverted_costs(self):
        from arb.m5_signed_start_mint_economics import compact_primary_economic_evidence,rank_primary_economic_evidence
        def make(rid,mint,amount,terminal):
            return compact_primary_economic_evidence({"id":rid,"start_mint":mint,
                "source_slot":42,"amount":amount,"fixture_sha256":"fixture",
                "receipt_sha256":"receipt","audit":{"positive_post_balances":[0,0,0,terminal],
                "planned_inputs":[amount,2,3],**SAFE}})
        rows=[make("a","A",100,102),make("b","A",100,105),make("c","B",100,1000000),make("d","A",200,201)]
        report=rank_primary_economic_evidence(rows,expected_ids=["a","b","c","d"])
        self.assertEqual(report["groups"][0]["gross_ranked_ids"],["b","a"])
        self.assertEqual(report["comparable_group_count"],3)
        self.assertEqual(report["unconverted_cost_count"],4)
        self.assertEqual(report["positive_estimated_net_count"],0)
        self.assertFalse(report["net_profit_verified"])
        with self.assertRaisesRegex(ValueError,"net mismatch"):
            rank_primary_economic_evidence([{**rows[0],"estimated_net":1},*rows[1:]],expected_ids=["a","b","c","d"])


class MultilegFeeConversionTests(unittest.TestCase):
    def test_forward_same_source_suffix_and_no_reverse_guess(self):
        from unittest.mock import patch
        fixture={"route_mints":["RAY",WSOL,"USDC","RAY"],
            "state_accounts_observed_slot":42,**SAFE}
        rows=[{"venue":"orca","address":"p0"},{"venue":"raydium_cpmm","address":"p1"},
              {"venue":"orca","address":"p2"}]
        seen=[]
        def quote(fixture,*,leg_index,amount_in,observed_unix):
            seen.append((leg_index,amount_in))
            row=rows[leg_index]
            return {"quote_status":"SOURCE_BOUND_INDICATIVE","predicted_output_base_units":amount_in//10,
                "venue":row["venue"],"pool":row["address"],"source_slot":42,**SAFE}
        with patch("arb.fixture_quote_execution_pipeline.extract_pool_states",return_value=rows),patch(
                "arb.fixture_all_venue_signed_quotes.quote_leg",side_effect=quote):
            result=signed_net_economics(SignedStartMintEconomicsTests().receipt(),start_mint="RAY",
                source_slot=42,fixture=fixture,observed_unix=100)
        self.assertEqual(seen,[(1,5000),(2,500)])
        self.assertEqual(result["estimated_cost_start_mint_base_units"],50)
        self.assertEqual(len(result["source_native_fee_conversion"]["conversion_legs"]),2)
        self.assertFalse(result["net_profit_verified"])


class SourceFeeModelReuseTests(unittest.TestCase):
    def test_damm_native_fee_conversion_reuses_existing_quote(self):
        from unittest.mock import patch
        from arb.m5_signed_start_mint_economics import source_native_fee_conversion
        fixture={"route_mints":["RAY",WSOL,"RAY"],"state_accounts_observed_slot":42,**SAFE}
        rows=[{"venue":"orca","address":"p0"},{"venue":"meteora_damm_v2","address":"p1"}]
        with patch("arb.fixture_quote_execution_pipeline.extract_pool_states",return_value=rows),patch(
                "arb.fixture_all_venue_signed_quotes.quote_leg",return_value={"quote_status":"SOURCE_BOUND_INDICATIVE",
                 "predicted_output_base_units":250,"venue":"meteora_damm_v2","pool":"p1","source_slot":42,**SAFE}) as quote:
            cost,proof,_=source_native_fee_conversion(fixture,start_mint="RAY",source_slot=42,
                fee_lamports=5000,observed_unix=100)
            self.assertEqual(cost,250)
            self.assertEqual(proof["source_fee_lamports"],5000)
            self.assertFalse(proof["paid_fee_verified"])
            quote.assert_called_once_with(fixture,leg_index=1,amount_in=5000,observed_unix=100)

class SelectedResearchFeeConversionTests(unittest.TestCase):
    def fixture(self,venue):
        return ({"route_mints":["RAY",WSOL,"RAY"],
                 "state_accounts_observed_slot":42,**SAFE},
                [{"venue":"orca","address":"p0"},
                 {"venue":venue,"address":"p1"}])

    def dlmm_quote(self):
        return {"venue":"meteora_dlmm","pool":"p1","source_slot":42,
            "quote_status":"NATIVE_QUOTE_SOURCE_DERIVED_NOT_EXACT",
            "predicted_output_base_units":None,
            "native_fee_envelope":{"pool":"p1","source_slot":42,
                "input_mint":WSOL,"output_mint":"RAY","input_base_units":5000,
                "source_derived_dynamic_fee_quote":{
                    "status":"SOURCE_VOLATILITY_DYNAMIC_FEE_MODELED",
                    "source_clock":100,"amount_out":250,
                    "protocol_exact_verified":False,**SAFE}},**SAFE}

    def convert(self,fixture,rows,quote):
        from unittest.mock import patch
        from arb.m5_signed_start_mint_economics import source_native_fee_conversion
        with patch("arb.fixture_quote_execution_pipeline.extract_pool_states",return_value=rows),patch(
                "arb.fixture_all_venue_signed_quotes.quote_leg",return_value=quote):
            return source_native_fee_conversion(fixture,start_mint="RAY",
                source_slot=42,fee_lamports=5000,observed_unix=100)

    def test_dlmm_fee_conversion_uses_original_clock_model_only(self):
        fixture,rows=self.fixture("meteora_dlmm")
        amount,proof,_=self.convert(fixture,rows,self.dlmm_quote())
        self.assertEqual(amount,250)
        self.assertTrue(proof["uses_unverified_dynamic_fee_model"])
        self.assertFalse(proof["protocol_exact_verified"])
        self.assertFalse(proof["paid_fee_verified"])
        self.assertFalse(proof["conversion_is_guaranteed_upper_bound"])
        for key,value in (("source_clock",101),("protocol_exact_verified",True),
                          ("broadcast",True)):
            q=self.dlmm_quote()
            q["native_fee_envelope"]["source_derived_dynamic_fee_quote"][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):
                self.convert(fixture,rows,q)

    def test_pumpswap_requires_source_selected_direction_and_full_input(self):
        from unittest.mock import patch
        fixture,rows=self.fixture("pumpswap")
        q={"venue":"pumpswap","pool":"p1","source_slot":42,
            "quote_status":"NATIVE_QUOTE_SELECTED_FEE_MODE_NOT_EXACT",
            "predicted_output_base_units":None,"native_fee_envelope":{},**SAFE}
        chosen={"pool":"p1","source_slot":42,"input_mint":WSOL,
                "output_mint":"RAY","amount_in":5000,"amount_out":220,**SAFE}
        with patch("arb.pumpswap_source_fee_envelope.selected_directional_model",
                   return_value=None):
            self.assertIsNone(self.convert(fixture,rows,q)[0])
        with patch("arb.pumpswap_source_fee_envelope.selected_directional_model",
                   return_value=chosen):
            amount,proof,_=self.convert(fixture,rows,q)
            self.assertEqual(amount,220)
            self.assertTrue(proof["uses_unverified_dynamic_fee_model"])
            self.assertFalse(proof["paid_fee_verified"])
        for key,value in (("input_mint","RAY"),("source_slot",43),("amount_in",4999)):
            with self.subTest(key=key),patch(
                    "arb.pumpswap_source_fee_envelope.selected_directional_model",
                    return_value={**chosen,key:value}),self.assertRaises(ValueError):
                self.convert(fixture,rows,q)

    def test_ambiguous_fee_scenarios_remain_unconverted(self):
        fixture,rows=self.fixture("pumpswap")
        q={"venue":"pumpswap","pool":"p1","source_slot":42,
            "quote_status":"NATIVE_QUOTE_MODELED_NOT_EXACT",
            "predicted_output_base_units":999,"native_fee_envelope":{},**SAFE}
        self.assertIsNone(self.convert(fixture,rows,q)[0])

class PrimaryPreSignSizeTests(unittest.TestCase):
    def fixture(self):
        from arb.source_snapshot_manifest import digest
        accounts={"p":{"test_fixture_only":True}}
        return {"route_mints":["A","B","C","A"],"state_accounts_observed_slot":42,
            "accounts":accounts,"state_account_count":1,"state_account_addresses":["p"],
            "state_account_manifest_sha256":digest(accounts,["p"],42),**SAFE}

    def evaluate(self,fixture,net_by_size,*,amount=100000,corrupt=None,amounts=None):
        from unittest.mock import patch
        from arb.m5_source_indicative_route_chain import primary_economic_size_plan
        def model(fixture,*,amount_in,_fee_scenario=None):
            net=net_by_size.get(amount_in)
            cost=500 if net is not None else None
            gross=net+cost if net is not None else 10000
            result={"status":"PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY",
                "input_base_units":amount_in,"start_mint":"A","source_slot":42,
                "manifest_sha256":fixture["state_account_manifest_sha256"],
                "pricing_clock":{"clock":{"unix_timestamp":100}},
                "output_base_units":amount_in+gross,"gross_delta":gross,
                "estimated_message_fee_base_units":cost,"estimated_net_delta":net,
                "net_profit_verified":False,**SAFE}
            if corrupt is not None:
                result.update(corrupt)
            return result
        with patch("arb.m5_source_indicative_route_chain.contextual_economic_model",
                   side_effect=model):
            return primary_economic_size_plan(fixture,amount_in=amount,amounts=amounts)

    def test_one_contextual_fee_quote_per_grid_and_fresh_audit(self):
        from unittest.mock import patch
        from arb.m5_source_indicative_route_chain import primary_economic_size_plan
        from arb.m5_economic_campaign import GRID,WSOL
        fixture=self.fixture()
        fixture["route_mints"]=["A",WSOL,"C","A"]
        clock={"clock":{"slot":43,"unix_timestamp":100}}
        def chain(fixture,*,amount_in,**kwargs):
            return {"status":"SOURCE_BOUND_INDICATIVE_CHAIN_NOT_EXECUTION_VERIFIED",
                "input_base_units":amount_in,"output_base_units":amount_in+600,
                "gross_delta_start_mint_base_units":600,"signed_simulation_verified":False,
                "net_profit_verified":False,**SAFE}
        with patch("arb.next_ten_fork_pool_probe.contextual_pricing_clock",return_value=clock),patch(
            "arb.m5_source_indicative_route_chain.research_chain",side_effect=chain) as native,patch(
            "arb.m5_signed_start_mint_economics.source_native_fee_conversion",
            return_value=(500,{"test_only":True},"model")) as fee:
            first=primary_economic_size_plan(fixture,amount_in=100000,amounts=GRID)
            self.assertEqual(native.call_count,len(GRID))
            self.assertEqual(fee.call_count,1)
            self.assertTrue(all(s["estimated_net"]==100 for s in first["samples"]))
            second=primary_economic_size_plan(fixture,amount_in=100000,amounts=GRID)
            self.assertEqual(first,second)
            self.assertEqual(fee.call_count,2)

    def test_damm_fee_conversion_clock_uses_parent_context_not_fee_fixture_slot(self):
        from unittest.mock import patch
        from arb.m5_signed_start_mint_economics import fee_conversion_clock_options
        f={"contextual_source_clock":{"status":"retained"}}
        clock={"clock":{"slot":43,"unix_timestamp":100}}
        with patch("arb.next_ten_fork_pool_probe.contextual_pricing_clock",return_value=clock):
            self.assertEqual(fee_conversion_clock_options(f,"meteora_damm_v2",100),
                {"pricing_clock_slot":43})
            self.assertEqual(fee_conversion_clock_options(f,"orca",100),{})
            self.assertEqual(fee_conversion_clock_options(f,"meteora_dlmm",100),
                {"pricing_clock_slot":43})
            self.assertEqual(fee_conversion_clock_options(f,"meteora_dlmm",101),{})
            with self.assertRaisesRegex(ValueError,"matching retained Clock"):
                fee_conversion_clock_options(f,"meteora_damm_v2",101)
        self.assertEqual(fee_conversion_clock_options({},"meteora_damm_v2",100),{})

    def test_priority_sensitivity_requotes_every_fee_without_scaling(self):
        from unittest.mock import patch
        from arb.m5_signed_start_mint_economics import signed_priority_fee_sensitivity
        f={"route_mints":["A","B","A"],"state_accounts_observed_slot":42,
           "state_account_manifest_sha256":"x"*64,**SAFE}
        receipt={"route_mints":f["route_mints"],"state_accounts_observed_slot":42,
            "state_account_manifest_sha256":"x"*64,"planned_inputs":[10000000,9],
            "positive_post_balances_base_units":[0,0,10037424],
            "positive_units_consumed":93603,"signed_atomic_simulation_verified":True,
            "rollback_failure_case_verified":True,**SAFE}
        core={"status":"N_LEG_PACKET_AND_RECORDED_RESPONSE_RECHECKED",
            "planned_inputs":receipt["planned_inputs"],"positive_post_balances":receipt["positive_post_balances_base_units"],
            "receipt_metadata":{"positive_units_consumed":93603,**SAFE},
            "signed_message_fee_estimate_audit":{"status":"SIGNED_MESSAGE_FEE_ESTIMATE_DIGEST_RECHECKED",
                "paid_fee_verified":False,"estimated_fee_lamports":5000,**SAFE},**SAFE}
        def quote(f,*,start_mint,source_slot,fee_lamports,observed_unix):
            if fee_lamports>20000:return None,None,"unknown"
            cost=fee_lamports//15
            return cost,{"source_slot":42,"source_fee_lamports":fee_lamports,
                "modeled_start_mint_fee_units":cost,**SAFE},"model"
        with patch("arb.source_snapshot_manifest.verify"),patch(
                "arb.next_ten_fork_pool_probe.contextual_pricing_clock",return_value={"clock":{"slot":43,"unix_timestamp":100}}),patch(
                "arb.m5_signed_start_mint_economics.source_native_fee_conversion",side_effect=quote) as native:
            result=signed_priority_fee_sensitivity(f,receipt,core)
            self.assertEqual(result["hypothetical_compute_limit"],103000)
            self.assertEqual([s["total_estimated_fee_lamports"] for s in result["scenarios"]],
                [5000,5103,6030,15300,108000])
            self.assertEqual(native.call_count,5)
            self.assertIsNone(result["scenarios"][-1]["modeled_net"])
            self.assertFalse(result["net_profit_verified"])
            receipt["positive_units_consumed"]=0
            self.assertEqual(signed_priority_fee_sensitivity(f,receipt,core)["scenarios"],[])

    def test_fee_scenario_rejects_cross_fixture_and_clock_reuse(self):
        from unittest.mock import patch
        from arb.m5_source_indicative_route_chain import _GridFeeScenario
        fixture=self.fixture()
        context=_GridFeeScenario(fixture)
        kw=dict(start_mint="A",source_slot=42,fee_lamports=5000,observed_unix=100)
        with patch("arb.m5_signed_start_mint_economics.source_native_fee_conversion",
                   return_value=(4,{"test_only":True},"model")) as fee:
            original=context.quote(fixture,**kw)
            original[1]["test_only"]=False
            self.assertTrue(context.quote(fixture,**kw)[1]["test_only"])
            with self.assertRaises(ValueError):context.quote(dict(fixture),**kw)
            with self.assertRaises(ValueError):context.quote(fixture,**{**kw,"observed_unix":101})
            self.assertEqual(fee.call_count,1)

    def test_transient_fee_runtime_unavailable_is_not_cached(self):
        from unittest.mock import patch
        from arb.m5_source_indicative_route_chain import _GridFeeScenario
        fixture=self.fixture();context=_GridFeeScenario(fixture)
        kw=dict(start_mint="A",source_slot=42,fee_lamports=5000,observed_unix=100)
        with patch("arb.m5_signed_start_mint_economics.source_native_fee_conversion",
                   side_effect=[(None,None,"source-native fee conversion runtime unavailable: 0:RuntimeError"),
                                (4,{"test_only":True},"model")]) as fee:
            self.assertIsNone(context.quote(fixture,**kw)[0])
            self.assertEqual(context.quote(fixture,**kw)[0],4)
            self.assertEqual(context.quote(fixture,**kw)[0],4)
            self.assertEqual(fee.call_count,2)

    def test_explicit_economic_grid(self):
        from arb.m5_economic_campaign import GRID
        result=self.evaluate(self.fixture(),{3000000:250,100000:-10},amounts=GRID)
        self.assertEqual(result["grid"],list(GRID))
        self.assertEqual(result["initial_signed_input"],3000000)
        for invalid in ([],[1],[100000,100000],[True,100000],[100000,2**64],list(range(1,18))+[100000]):
            with self.assertRaises(ValueError):
                self.evaluate(self.fixture(),{},amounts=invalid)

    def test_positive_net_preferred_only_with_same_source_cost(self):
        result=self.evaluate(self.fixture(),{10000:25,100000:-5,1000000:40})
        self.assertEqual(result["grid"],[10000,100000,1000000])
        self.assertEqual(result["initial_signed_input"],1000000)
        self.assertEqual(result["positive_estimated_net_samples"],2)
        self.assertFalse(result["signed_results_used"])
        self.assertFalse(result["net_profit_verified"])

    def test_gross_only_and_negative_keep_control(self):
        result=self.evaluate(self.fixture(),{100000:-10})
        self.assertEqual(result["initial_signed_input"],100000)
        self.assertEqual(result["positive_estimated_net_samples"],0)
        self.assertEqual(result["selection_reason"],"REQUESTED_CONTROL")

    def test_tie_prefers_requested_control(self):
        result=self.evaluate(self.fixture(),{10000:5,100000:5,1000000:5})
        self.assertEqual(result["initial_signed_input"],100000)

    def test_invalid_source_and_arithmetic_rejected(self):
        for corrupt in ({"source_slot":43},{"start_mint":"B"},{"broadcast":True},
                        {"estimated_net_delta":99},{"net_profit_verified":True}):
            with self.subTest(corrupt=corrupt),self.assertRaises(ValueError):
                self.evaluate(self.fixture(),{10000:25},corrupt=corrupt)

    def test_optional_size_exception_preserves_control(self):
        from unittest.mock import patch
        from arb.m5_source_indicative_route_chain import primary_economic_size_plan
        fixture=self.fixture()
        def model(fixture,*,amount_in,_fee_scenario=None):
            if amount_in!=100000:
                raise RuntimeError("optional SDK quote unavailable")
            return {"status":"PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY",
                "input_base_units":amount_in,"start_mint":"A","source_slot":42,
                "manifest_sha256":fixture["state_account_manifest_sha256"],
                "pricing_clock":{"clock":{"unix_timestamp":100}},
                "output_base_units":100005,"gross_delta":5,
                "estimated_message_fee_base_units":500,"estimated_net_delta":-495,
                "net_profit_verified":False,**SAFE}
        with patch("arb.m5_source_indicative_route_chain.contextual_economic_model",
                   side_effect=model):
            result=primary_economic_size_plan(fixture,amount_in=100000)
        self.assertEqual(result["initial_signed_input"],100000)
        self.assertEqual(result["samples"][0]["reason"],
                         "OPTIONAL_SIZE_MODEL_UNAVAILABLE:RuntimeError")
        self.assertIsNone(result["samples"][2]["estimated_net"])

class PrimarySizeEvidenceSummaryTests(unittest.TestCase):
    def row(self,rid,accepted):
        samples=[]
        for amount,net in ((10000,-5),(100000,20),(1000000,60)):
            cost=500
            gross=net+cost
            samples.append({"amount":amount,"status":"PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY",
                "output":amount+gross,"gross":gross,"estimated_message_fee":cost,
                "estimated_net":net,"net_profit_verified":False,**SAFE})
        return {"id":rid,"start_mint":"A","source_slot":42,"requested_input":100000,
            "status":"RECOMPUTED_SIZE_PLAN","initial_signed_input":1000000,
            "selection_reason":"POSITIVE_MODELED_MESSAGE_FEE_NET","samples":samples,
            "runner_signed_rollback_accepted":accepted,
            "accepted_signed_input":1000000 if accepted else None,
            "net_profit_verified":False,**SAFE}

    def test_rejected_positive_models_remain_visible_not_accepted(self):
        from arb.m5_signed_start_mint_economics import summarize_primary_size_evidence
        report=summarize_primary_size_evidence([self.row("a",True),self.row("b",False)],
            expected_ids=["a","b"],verified_ids=["a"])
        self.assertEqual(report["grid_samples"],6)
        self.assertEqual(report["positive_modeled_net_samples"],4)
        self.assertEqual(report["positive_model_routes_with_independent_signed_acceptance"],1)
        self.assertEqual(report["positive_model_routes_without_independent_signed_acceptance"],1)
        self.assertFalse(report["net_profit_verified"])

    def test_invalid_selection_or_acceptance_fails_closed(self):
        from arb.m5_signed_start_mint_economics import summarize_primary_size_evidence
        for corrupt in ({"initial_signed_input":100000},{"runner_signed_rollback_accepted":False},
                        {"samples":[]},{"net_profit_verified":True}):
            row={**self.row("a",True),**corrupt}
            with self.subTest(corrupt=corrupt),self.assertRaises(ValueError):
                summarize_primary_size_evidence([row],expected_ids=["a"],verified_ids=["a"])

    def test_unavailable_plan_counted_without_imputed_cost(self):
        from arb.m5_signed_start_mint_economics import summarize_primary_size_evidence
        row={**self.row("a",False),"status":"SIZE_PLAN_UNAVAILABLE","samples":[],
            "initial_signed_input":None,"selection_reason":None}
        report=summarize_primary_size_evidence([row],expected_ids=["a"],verified_ids=[])
        self.assertEqual(report["unavailable_size_plans"],1)
        self.assertEqual(report["grid_samples"],0)

    def test_fallback_acceptance_is_not_selected_positive_size_acceptance(self):
        from arb.m5_signed_start_mint_economics import summarize_primary_size_evidence
        rows=[self.row("a",True),{**self.row("b",True),"accepted_signed_input":100000}]
        report=summarize_primary_size_evidence(rows,expected_ids=["a","b"],verified_ids=["a","b"])
        self.assertEqual(report["positive_model_routes_accepted_at_selected_size"],1)
        self.assertEqual(report["positive_model_routes_accepted_at_other_size"],1)
        self.assertFalse(report["net_profit_verified"])
        for bad in ({**rows[0],"accepted_signed_input":None},
                    {**self.row("c",False),"accepted_signed_input":100000}):
            with self.assertRaisesRegex(ValueError,"accepted input mismatch"):
                summarize_primary_size_evidence([bad],expected_ids=[bad["id"]],
                    verified_ids=[bad["id"]] if bad["runner_signed_rollback_accepted"] else [])

    def test_randomized_complete_140_route_inventories(self):
        import random
        from copy import deepcopy
        from arb.m5_signed_start_mint_economics import summarize_primary_size_evidence
        rng=random.Random(314)
        for trial in range(50):
            rows=[];verified=[];positive=accepted_positive=rejected_positive=0
            for i in range(140):
                rid=str(i);accepted=rng.choice([True,False]);r=self.row(rid,accepted)
                if accepted:
                    verified.append(rid)
                for s in r["samples"]:
                    net=rng.randint(-100,100)
                    s.update(estimated_net=net,gross=500+net,output=s["amount"]+500+net)
                p=[s for s in r["samples"] if s["estimated_net"]>0]
                positive+=len(p)
                if p:
                    best=max(p,key=lambda s:(s["estimated_net"],s["amount"]==100000,-s["amount"]))
                    r["initial_signed_input"]=best["amount"]
                    accepted_positive+=accepted;rejected_positive+=not accepted
                else:
                    r.update(initial_signed_input=100000,selection_reason="REQUESTED_CONTROL")
                rows.append(r)
            ids=[r["id"] for r in rows]
            result=summarize_primary_size_evidence(rows,expected_ids=ids,verified_ids=verified)
            self.assertEqual(result["positive_modeled_net_samples"],positive)
            self.assertEqual(result["positive_model_routes_with_independent_signed_acceptance"],accepted_positive)
            self.assertEqual(result["positive_model_routes_without_independent_signed_acceptance"],rejected_positive)
            self.assertEqual(result["grid_samples"],420)
            bad=deepcopy(rows);bad[0]["samples"][0]["estimated_net"]+=1
            with self.assertRaises(ValueError):
                summarize_primary_size_evidence(bad,expected_ids=ids,verified_ids=verified)

class FeeConversionRuntimeAvailabilityTests(unittest.TestCase):
    def fixture(self):
        return {"route_mints":["RAY",WSOL,"USDC","RAY"],
            "state_accounts_observed_slot":42,**SAFE}

    def test_unavailable_native_fee_quote_preserves_signed_gross(self):
        from unittest.mock import patch
        rows=[{"venue":"orca","address":"p0"},
              {"venue":"meteora_damm_v2","address":"p1"},
              {"venue":"orca","address":"p2"}]
        for error in (RuntimeError("SDK unavailable"),OSError("process unavailable")):
            with self.subTest(error=type(error).__name__),patch(
                    "arb.fixture_quote_execution_pipeline.extract_pool_states",return_value=rows),patch(
                    "arb.fixture_all_venue_signed_quotes.quote_leg",side_effect=error):
                result=signed_net_economics(SignedStartMintEconomicsTests().receipt(),
                    start_mint="RAY",source_slot=42,fixture=self.fixture(),observed_unix=100)
                self.assertEqual(result["observed_local_fork_gross_delta_start_mint_base_units"],20000)
                self.assertIsNone(result["estimated_net_delta_start_mint_base_units"])
                self.assertIsNone(result["estimated_cost_start_mint_base_units"])
                self.assertIn(type(error).__name__,result["cost_reason"])
                self.assertFalse(result["net_profit_verified"])

    def test_unavailable_direct_path_does_not_mask_identity_failure(self):
        from unittest.mock import patch
        fixture={"route_mints":["RAY",WSOL,"RAY"],"state_accounts_observed_slot":42,**SAFE}
        rows=[{"venue":"orca","address":"p0"},{"venue":"orca","address":"p1"}]
        with patch("arb.fixture_quote_execution_pipeline.extract_pool_states",return_value=rows),patch(
                "arb.fixture_all_venue_signed_quotes.quote_leg",return_value={
                    "venue":"orca","pool":"p1","source_slot":41,
                    "quote_status":"SOURCE_BOUND_INDICATIVE","predicted_output_base_units":25,**SAFE}):
            with self.assertRaisesRegex(ValueError,"non-authenticated"):
                signed_net_economics(SignedStartMintEconomicsTests().receipt(),
                    start_mint="RAY",source_slot=42,fixture=fixture,observed_unix=100)


class PriorityBoundaryResearchTests(unittest.TestCase):
    def test_measured_integer_transition_without_global_threshold_claim(self):
        from arb.m5_signed_start_mint_economics import priority_transition_probes,SAFE
        def measure(rate):
            return {"micro_lamports_per_cu":rate,"modeled_net":31-rate,**SAFE}
        got=priority_transition_probes([measure(0),measure(100)],measure=measure,max_probes=16)
        self.assertEqual(got["highest_measured_positive_rate"],30)
        self.assertEqual(got["observed_sign_transitions"],
            [{"lower_rate":30,"upper_rate":31,"lower_modeled_net":1,"upper_modeled_net":0}])
        self.assertFalse(got["global_break_even_verified"])
        self.assertFalse(got["monotonicity_assumed"])
    def test_unknown_middle_never_becomes_zero_or_bound(self):
        from arb.m5_signed_start_mint_economics import priority_transition_probes,SAFE
        def measure(rate):
            return {"micro_lamports_per_cu":rate,"modeled_net":None if rate==50 else 25-rate,**SAFE}
        got=priority_transition_probes([measure(0),measure(100)],measure=measure,max_probes=8)
        self.assertEqual(got["new_measured_rates"],[50])
        self.assertEqual(got["unknown_conversion_count"],1)
        self.assertEqual(got["observed_sign_transitions"],[])
        self.assertFalse(got["global_break_even_verified"])
