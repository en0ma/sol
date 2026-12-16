import unittest
from arb.meteora_dlmm_bin_quote import (
    Q, MAX_U64, active_sdk_order_fee_policy, sdk_order_fee_scope,
    sdk_zero_output_step_scope, sdk_order_fee_partition, quote_bins, quote_order_layers,
)


class SDKOrderFeeTests(unittest.TestCase):
    def bin(self, **changes):
        return {"bin_id":5,"price_q64":Q,"amount_x":0,"amount_y":0,
                "open_order_amount":50,"processed_order_remaining_amount":0,
                "limit_order_ask_side":0,**changes}

    def layer(self, b, amount, rate=100000000, direction=True):
        return quote_order_layers(amount_in=amount,bin_record=b,swap_x_for_y=direction,
                                  rate=rate,fee_on_input=True,protocol_share=1000)

    def quote(self,bins,amount,direction=True):
        return quote_bins(amount_in=amount,swap_x_for_y=direction,bins=bins,
                          total_fee_rate=100000000,limit_order_support=True,
                          model_limit_orders=True,protocol_share=1000)

    def test_fee_only_input_sdk_split(self):
        b=self.bin()
        with self.assertRaisesRegex(ValueError,"fee-only"):
            self.layer(b,1)
        with sdk_order_fee_scope():
            step=self.layer(b,1)
        self.assertEqual(step["gross_input_base_units"],1)
        self.assertEqual(step["fee_input_base_units"],1)
        self.assertEqual(step["output_base_units"],0)
        self.assertEqual(step["liquidity_layers"],[])
        self.assertFalse(step["order_liquidity_consumed"])
        self.assertEqual(step["fee_split"]["protocol_fee"],0)
        self.assertEqual(step["fee_split"]["user_fee"],0)
        self.assertEqual(step["fee_split"]["unallocated_trading_fee"],1)

    def test_terminal_dust_preserves_prior_positive_output_both_directions(self):
        for direction in (True,False):
            first=self.bin(bin_id=5,amount_y=9 if direction else 0,
                           amount_x=0 if direction else 9,open_order_amount=0)
            last=self.bin(bin_id=4 if direction else 6,
                          limit_order_ask_side=0 if direction else 1)
            with sdk_zero_output_step_scope():
                with self.assertRaisesRegex(ValueError,"fee-only"):
                    self.quote([first,last],11,direction)
                with sdk_order_fee_scope():
                    result=self.quote([first,last],11,direction)
            self.assertEqual(result["amount_out"],9)
            self.assertEqual(result["fee_input_base_units"],2)
            self.assertEqual(sum(s["gross_input_base_units"] for s in result["bins_traversed"]),11)
            self.assertEqual(result["bins_traversed"][-1]["fee_split"]["unallocated_trading_fee"],1)
            self.assertFalse(result["protocol_exact_verified"])
            self.assertFalse(result["broadcast"])

    def test_all_zero_output_remains_rejected(self):
        with sdk_order_fee_scope(),sdk_zero_output_step_scope():
            with self.assertRaisesRegex(ValueError,"bounded exact"):
                self.quote([self.bin()],1)

    def test_aggregate_saturation_does_not_fabricate_actual_output(self):
        b=self.bin(open_order_amount=MAX_U64,processed_order_remaining_amount=MAX_U64)
        with self.assertRaisesRegex(ValueError,"combined liquidity"):
            self.layer(b,10,rate=0)
        with sdk_order_fee_scope():
            r=self.layer(b,10,rate=0)
        self.assertEqual(r["output_base_units"],10)
        self.assertEqual(r["liquidity_layers"][0]["layer"],"PROCESSED_LIMIT_ORDER")
        self.assertEqual(r["liquidity_layers"][0]["remaining_capacity_base_units"],MAX_U64-10)

    def test_actual_output_overflow_still_rejected(self):
        b=self.bin(price_q64=2*Q,amount_y=MAX_U64,open_order_amount=MAX_U64)
        with sdk_order_fee_scope():
            with self.assertRaisesRegex(ValueError,"actual order-layer output"):
                self.layer(b,MAX_U64,rate=0)

    def test_partition_rounding_matches_reference(self):
        for fee in range(20):
            for total in range(1,10):
                for mm in range(total+1):
                    p=sdk_order_fee_partition(fee,mm,total,1000)
                    expected=(fee*mm+total-1)//total
                    self.assertEqual(p["market_maker_trading_fee"],expected)
                    self.assertEqual(p["limit_order_trading_fee"],fee-expected)
                    self.assertEqual(p["user_fee"]+p["protocol_fee"],fee)

    def test_scope_restores_and_rejects_invalid(self):
        self.assertIsNone(active_sdk_order_fee_policy())
        with sdk_order_fee_scope():
            self.assertIsNotNone(active_sdk_order_fee_policy())
            with sdk_order_fee_scope(False):
                self.assertIsNone(active_sdk_order_fee_policy())
        self.assertIsNone(active_sdk_order_fee_policy())
        with self.assertRaises(ValueError):
            with sdk_order_fee_scope(1):
                pass
