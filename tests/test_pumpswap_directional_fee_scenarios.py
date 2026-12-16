import unittest
from arb.pumpswap_source_fee_envelope import directional_quote_scenarios,compare_directional_scenarios

class DirectionalFeeTests(unittest.TestCase):
    def scenarios(self,from_base,amount=10000):
        return directional_quote_scenarios(amount_in=amount,base_reserve=1000000,
            quote_reserve=2000000,quote_spendable=2000000,
            from_base=from_base,component_fee_bps=[20,5,5])
    def test_sell_fees_are_quote_denominated_in_hypothesis(self):
        rows=self.scenarios(True)
        self.assertEqual(len(rows),3)
        for r in rows:
            self.assertEqual(r["gross_quote_base_units"],2000000*10000//1010000)
            self.assertEqual(r["modeled_output_base_units"],r["gross_quote_base_units"]-r["fee_quote_base_units"])
            self.assertEqual(r["input_budget_unspent_base_units"],0)
    def test_buy_budget_inversion_conserves_input(self):
        for r in self.scenarios(False):
            self.assertEqual(r["net_quote_input_base_units"]+r["fee_quote_base_units"]+
                r["input_budget_unspent_base_units"],10000)
            self.assertEqual(r["modeled_output_base_units"],
                1000000*r.get("curve_input_base_units",r["net_quote_input_base_units"])//(2000000+r.get("curve_input_base_units",r["net_quote_input_base_units"])))
    def test_matching_scenario_never_promoted(self):
        rows=self.scenarios(True)
        out=rows[0]["modeled_output_base_units"]
        c=compare_directional_scenarios({"candidates":[{"tier":"test","directional_fee_scenarios":rows}]},out)
        self.assertGreaterEqual(c["matching_scenario_count"],1)
        self.assertFalse(c["effective_fee_verified"])
        self.assertFalse(c["protocol_exact_verified"])
        self.assertFalse(c["broadcast"])
        self.assertEqual(compare_directional_scenarios(None,out)["scenario_count"],0)
    def test_captured_buy_one_unit_curve_adjustment(self):
        for amount,expected in ((100000,368289),(1000000,3682949)):
            rows=directional_quote_scenarios(amount_in=amount,
                base_reserve=31090881266967,quote_reserve=8416568018486-1051281,
                quote_spendable=8416568018486-1051281,from_base=False,
                component_fee_bps=[20,5,5])
            chosen=next(r for r in rows if r["scenario"]=="BUY_NET_QUOTE_PLUS_COMPONENT_CEIL_MINUS_ONE")
            self.assertEqual(chosen["modeled_output_base_units"],expected)
            self.assertEqual(chosen["curve_input_base_units"],chosen["net_quote_input_base_units"]-1)
    def test_invalid_fee_rate_refused(self):
        with self.assertRaises(ValueError):
            directional_quote_scenarios(amount_in=100,base_reserve=1000,quote_reserve=2000,
                quote_spendable=1000,from_base=False,component_fee_bps=[10000,0,0])

    def test_non_wsol_creator_free_flat_requires_explicit_experimental_policy(self):
        from arb.pumpswap_source_fee_envelope import selected_directional_model,SAFE
        fees={"lp_fee_bps":20,"protocol_fee_bps":5,"creator_fee_bps":0}
        tier={"status":"PUMP_NONCANONICAL_SOURCE_FLAT_FEE","tier_selected":True,
            "quote_asset":"OTHER","ordinary_creator_free_wsol_mode":False,
            "ordinary_creator_free_non_wsol_mode":True,"fees":fees,
            "source_tier_account_authenticated":True,"protocol_exact_verified":False,
            "onchain_fee_rounding_parity_verified":False,**SAFE}
        envelope={"status":"PUMPSWAP_SOURCE_FEE_TIER_SCENARIOS_NOT_EXHAUSTIVE",
            "fee_mode_selected_from_source":True,"canonical_source_tier_selection":tier,
            "pool":"P","source_slot":42,"input_mint":"A","output_mint":"B","amount_in":10000,
            "direction":"SELL_BASE","candidates":[{"tier":"selected_onchain_source_tier",
                "directional_fee_scenarios":directional_quote_scenarios(amount_in=10000,
                    base_reserve=1000000,quote_reserve=2000000,quote_spendable=2000000,
                    from_base=True,component_fee_bps=[20,5,0])}],**SAFE}
        self.assertIsNone(selected_directional_model(envelope))
        chosen=selected_directional_model(envelope,allow_non_wsol_flat=True)
        self.assertTrue(chosen["experimental_non_wsol_flat_model"])
        self.assertFalse(chosen["ordinary_economic_ranking_allowed"])
        self.assertFalse(chosen["protocol_exact_verified"])
        for key,value in (("ordinary_creator_free_non_wsol_mode",False),
                ("source_tier_account_authenticated",False),("broadcast",True),
                ("fees",{**fees,"creator_fee_bps":1})):
            self.assertIsNone(selected_directional_model({**envelope,
                "canonical_source_tier_selection":{**tier,key:value}},allow_non_wsol_flat=True))
if __name__=="__main__":unittest.main()
