import unittest
from unittest.mock import patch
from arb.meteora_damm_v2_native_quote import partial_capacity_exact_targets,active_damm_partial_target_policy,damm_partial_target_scope


class DammPartialTargetsTests(unittest.TestCase):
    def test_fee_excluded_remainder_not_subtracted_from_gross(self):
        partial={"included_fee_input_amount":81,"excluded_fee_input_amount":80,"amount_left":19,"amount_out":20}
        with patch("arb.meteora_damm_v2_native_quote._quote_pool_account",return_value=partial), \
             patch("arb.meteora_damm_v2_native_quote.quote_pool_account",side_effect=[ValueError("range"),{"amount_out":18},{"amount_out":9}]) as exact:
            result=partial_capacity_exact_targets({},mint_in="A",amount_in=101,fork_unix_timestamp=2,fork_clock_slot=3)
        self.assertEqual([c.kwargs["amount_in"] for c in exact.call_args_list],[81,80,40])
        self.assertEqual(result["candidate_amounts"],[80,40])
        self.assertEqual(result["partial_gross_consumed"],81)
        self.assertFalse(result["net_profit_verified"])

    def test_policy_scope_resets(self):
        self.assertIsNone(active_damm_partial_target_policy())
        with damm_partial_target_scope():
            self.assertIsNotNone(active_damm_partial_target_policy())
            with damm_partial_target_scope(False):
                self.assertIsNone(active_damm_partial_target_policy())
        self.assertIsNone(active_damm_partial_target_policy())
