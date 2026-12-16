import unittest
from arb.meteora_dlmm_bin_quote import Q,quote_bins,quote_order_layers,sdk_zero_net_order_fee_scope,active_dlmm_order_fee_policy


class DLMMOrderDustTests(unittest.TestCase):
    def test_zero_net_order_fee_split_matches_sdk(self):
        order=dict(bin_id=-1,price_q64=Q,amount_x=0,amount_y=0,open_order_amount=10,
            processed_order_remaining_amount=0,limit_order_ask_side=0,effective_fee_rate=200000000)
        args=dict(amount_in=1,bin_record=order,swap_x_for_y=True,rate=200000000,
            fee_on_input=True,protocol_share=1000)
        with self.assertRaisesRegex(ValueError,"fee-only"):
            quote_order_layers(**args)
        with sdk_zero_net_order_fee_scope():
            r=quote_order_layers(**args)
            self.assertEqual(r["gross_input_base_units"],1)
            self.assertEqual(r["fee_input_base_units"],1)
            self.assertEqual(r["output_base_units"],0)
            self.assertEqual(r["fee_split"]["user_fee"],0)
            self.assertEqual(r["fee_split"]["protocol_fee"],0)
            self.assertFalse(r["order_liquidity_consumed"])
            self.assertEqual(r["liquidity_layers"],[])
        self.assertIsNone(active_dlmm_order_fee_policy())

    def test_order_dust_preserves_prior_mm_output_but_not_zero_total(self):
        first=dict(bin_id=0,price_q64=Q,amount_x=0,amount_y=4,open_order_amount=0,
            processed_order_remaining_amount=0,limit_order_ask_side=0,effective_fee_rate=100000000)
        order=dict(bin_id=-1,price_q64=Q,amount_x=0,amount_y=0,open_order_amount=10,
            processed_order_remaining_amount=0,limit_order_ask_side=0,effective_fee_rate=200000000)
        args=dict(amount_in=6,swap_x_for_y=True,bins=[first,order],total_fee_rate=0,
            limit_order_support=True,model_limit_orders=True,protocol_share=1000)
        with self.assertRaisesRegex(ValueError,"fee-only"):
            quote_bins(**args)
        with sdk_zero_net_order_fee_scope():
            r=quote_bins(**args)
            self.assertEqual(r["amount_out"],4)
            self.assertEqual(r["fee_input_base_units"],2)
            self.assertEqual(sum(b["gross_input_base_units"] for b in r["bins_traversed"]),6)
            self.assertEqual(r["bins_traversed"][-1]["output_base_units"],0)
            with self.assertRaisesRegex(ValueError,"bounded exact input/output"):
                quote_bins(**{**args,"amount_in":1,"bins":[order]})


if __name__=="__main__":
    unittest.main()
