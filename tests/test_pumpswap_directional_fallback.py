import unittest
from arb.pumpswap_source_fee_envelope import source_direction_only_envelope,selected_directional_model,quote_component_rounding_scenarios
from arb.pumpswap_source_tier_selector import pump_directional_fallback_scope,active_pump_directional_policy

class PumpDirectionalFallbackTests(unittest.TestCase):
    def test_sell_fee_on_quote_not_base(self):
        tier={"status":"PUMP_NONCANONICAL_SOURCE_FLAT_FEE","ordinary_creator_free_wsol_mode":True,
            "quote_asset":"WSOL","tier_selected":True,"source_tier_account_authenticated":True,
            "fees":{"lp_fee_bps":20,"protocol_fee_bps":30,"creator_fee_bps":0}}
        args=dict(tier=tier,pool="P",source_slot=42,mint_in="A",mint_out="B",amount_in=1,
            from_base=True,base=100,quote=100000,virtual=0,accrued=0)
        with self.assertRaises(ValueError):
            quote_component_rounding_scenarios(amount_in=1,reserve_in=100,reserve_out=100000,component_fee_bps=[20,30,0])
        self.assertIsNone(source_direction_only_envelope(**args))
        with pump_directional_fallback_scope():
            result=source_direction_only_envelope(**args)
            self.assertIsNotNone(result)
            self.assertEqual(selected_directional_model(result)["amount_out"],985)
            self.assertNotIn("minimum_candidate_output",result)
            self.assertIsNone(source_direction_only_envelope(**{**args,"tier":{**tier,"ordinary_creator_free_wsol_mode":False}}))
            self.assertIsNone(source_direction_only_envelope(**{**args,"quote":1000,"accrued":999}))
        self.assertIsNone(active_pump_directional_policy())
        self.assertIsNone(selected_directional_model(result))

    def test_unspent_buy_budget_not_chained(self):
        tier={"status":"PUMP_NONCANONICAL_SOURCE_FLAT_FEE","ordinary_creator_free_wsol_mode":True,
            "quote_asset":"WSOL","tier_selected":True,"source_tier_account_authenticated":True,
            "fees":{"lp_fee_bps":20,"protocol_fee_bps":30,"creator_fee_bps":0}}
        with pump_directional_fallback_scope():
            self.assertIsNone(source_direction_only_envelope(tier=tier,pool="P",source_slot=42,mint_in="B",
                mint_out="A",amount_in=1,from_base=False,base=100000,quote=100,virtual=0,accrued=0))
