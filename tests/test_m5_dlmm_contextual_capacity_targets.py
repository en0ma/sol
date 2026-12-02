import unittest
from arb.meteora_dlmm_source_bin_decoder import contextual_capacity_probe_targets

class ContextualCapacityTargetTests(unittest.TestCase):
    def quote(self,bins,fee_on_input=True,rate=10000000):
        rates=[{"bin_id":b["bin_id"],"effective_fee_rate":rate} for b in bins]
        return contextual_capacity_probe_targets(bins,rates,x_to_y=True,fee_on_input=fee_on_input,
            limit_order_support=False,bin_step=10,bin_range=(-100,100),protocol_share=0)

    def test_small_and_large_targets_are_actual_native_fills(self):
        bins=[{"bin_id":0,"amount_x":100,"amount_y":100,"price_q64":1<<64}]
        result=self.quote(bins)
        sizes=[r["input"] for r in result["targets"]]
        self.assertEqual(sizes[0],2)
        self.assertEqual(sizes[-1],102)
        self.assertFalse(result["protocol_exact_verified"])

    def test_output_fee_single_unit_is_not_promoted(self):
        bins=[{"bin_id":0,"amount_x":100,"amount_y":1,"price_q64":1<<64}]
        self.assertEqual(self.quote(bins,fee_on_input=False)["targets"],[])
        bins[0]["amount_y"]=2
        self.assertEqual(self.quote(bins,fee_on_input=False)["targets"][0]["input"],2)

    def test_unfunded_window_has_no_targets(self):
        bins=[{"bin_id":0,"amount_x":100,"amount_y":0,"price_q64":1<<64}]
        self.assertEqual(self.quote(bins)["targets"],[])
