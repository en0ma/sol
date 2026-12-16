import unittest
from unittest.mock import patch
from arb.whirlpool_ticks import authenticated_sparse_model_arrays,sparse_zero_range_scope,OBSERVED_EMPTY_RANGE,CANONICAL_SWAP_ARRAY_POLICY,valid_quote_array_status
from arb.orca_multitick_quote import quote_from_decoded_arrays,Q


class SparseZeroRangeTests(unittest.TestCase):
    def test_bound_absence_not_fabricated_liquidity(self):
        state={"token_mint_a":"A","token_mint_b":"B","tick_current_index":10,"tick_spacing":1,
            "sqrt_price_x64":Q,"liquidity":1000000,"fee_rate_hundredths_bps":0}
        claim=dict(array_policy=CANONICAL_SWAP_ARRAY_POLICY,pool="P",input_mint="A",source_slot=42,
            ordered_array_starts=[0,-88,-176],ordered_arrays=["p0","p1","p2"],
            present_arrays=["p0","p2"],absent_arrays=["p1"])
        f=dict(state_accounts_observed_slot=42,accounts={"p0":{},"p2":{}},
            leg_evidence_by_index=[{"auxiliary":{"sparse_tick_source":claim}}])
        arrays=[{"start_tick":0,"ticks":[],"status":"FIXED_VALID"},
                {"start_tick":-176,"ticks":[],"status":"DYNAMIC_VALID"}]
        args=dict(pool="P",state=state,mint_in="A",decoded_arrays=arrays,claim=claim)
        with self.assertRaises(ValueError):
            authenticated_sparse_model_arrays(f,**args)
        with sparse_zero_range_scope(),patch("arb.whirlpool_ticks.verify_sparse_tick_fixture",return_value=["p1"]),patch("arb.whirlpool_ticks.addresses",return_value=claim["ordered_arrays"]):
            model=authenticated_sparse_model_arrays(f,**args)
            self.assertEqual(model[1],{"start_tick":-88,"ticks":[],"status":OBSERVED_EMPTY_RANGE})
            self.assertNotIn("p1",f["accounts"])
            self.assertTrue(valid_quote_array_status(model[1]))
            with self.assertRaisesRegex(ValueError,"present sparse"):
                authenticated_sparse_model_arrays(f,**{**args,"decoded_arrays":arrays[:1]})
            with self.assertRaises(ValueError):
                authenticated_sparse_model_arrays({**f,"accounts":{**f["accounts"],"p1":{}}},**args)
        self.assertFalse(valid_quote_array_status(model[1]))

    def test_empty_range_crosses_only_authenticated_sequence(self):
        from arb.orca_tick_math import sqrt_price_from_tick_index
        state={"token_mint_a":"A","token_mint_b":"B","tick_current_index":10,"tick_spacing":1,
            "sqrt_price_x64":sqrt_price_from_tick_index(10),"liquidity":1000000,"fee_rate_hundredths_bps":0}
        arrays=[{"start_tick":0,"ticks":[],"status":"FIXED_VALID"},
                {"start_tick":-88,"ticks":[],"status":OBSERVED_EMPTY_RANGE},
                {"start_tick":-176,"ticks":[],"status":"DYNAMIC_VALID"}]
        with self.assertRaises(ValueError):
            quote_from_decoded_arrays(state,"A",2000,arrays,canonical_sequence=True)
        with sparse_zero_range_scope():
            result=quote_from_decoded_arrays(state,"A",2000,arrays,canonical_sequence=True)
            self.assertEqual(result["tick_arrays_examined"],3)
            self.assertEqual(result["ticks_crossed"],0)
            self.assertGreater(result["estimated_output_base_units"],0)
            with self.assertRaises(ValueError):
                quote_from_decoded_arrays(state,"A",100000,arrays,canonical_sequence=True)
