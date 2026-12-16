import unittest
from arb.meteora_dlmm_bin_quote import Q,quote_bins,IncompleteBinFill,sdk_zero_output_step_scope
from arb.meteora_dlmm_consumed_input_targets import (
    native_target_candidates,consumed_input_scope,active_consumed_input_policy,classify,combine_targets)


def bin_row(**kw):
    return {"bin_id":0,"price_q64":Q,"amount_x":0,"amount_y":10,
            "open_order_amount":0,"processed_order_remaining_amount":0,
            "limit_order_ask_side":0,**kw}


class ConsumedInputTests(unittest.TestCase):
    def quote(self,b,n,**kw):
        return quote_bins(amount_in=n,swap_x_for_y=True,bins=[b],total_fee_rate=100000000,**kw)

    def test_legacy_error_unchanged_and_trace_conserved(self):
        with self.assertRaises(ValueError) as old:
            self.quote(bin_row(),100)
        self.assertNotIsInstance(old.exception,IncompleteBinFill)
        with self.assertRaises(IncompleteBinFill) as raised:
            self.quote(bin_row(),100,retain_incomplete=True)
        e=raised.exception.evidence
        self.assertEqual(e["consumed_input"]+e["remaining_input"],100)
        self.assertEqual(e["partial_output"],10)
        self.assertFalse(e["exact_input_filled"])
        self.assertEqual(classify(e),"RETAINED_INVENTORY_EXHAUSTED")
        self.assertEqual(self.quote(bin_row(),e["consumed_input"])["amount_out"],10)

    def test_zero_output_distinct_from_no_consumption(self):
        with sdk_zero_output_step_scope():
            with self.assertRaises(IncompleteBinFill) as raised:
                self.quote(bin_row(),1,retain_incomplete=True)
        self.assertEqual(classify(raised.exception.evidence),"FULL_INPUT_ZERO_OUTPUT")
        with self.assertRaises(IncompleteBinFill) as raised:
            self.quote(bin_row(amount_y=0),100,retain_incomplete=True)
        self.assertEqual(classify(raised.exception.evidence),"NO_DIRECTIONAL_INPUT_CONSUMED")

    def test_native_trace_targets_reprice(self):
        r=native_target_candidates(bins=[bin_row()],rates=[{"bin_id":0,"effective_fee_rate":100000000}],
            x_to_y=True,fee_on_input=True,limit_order_support=False,bin_step=1,bin_range=(-100,100),
            protocol_share=0,observed_inputs=[100,200,300])
        self.assertEqual(r["anchor_attempts"],3)
        self.assertTrue(r["targets"])
        for t in r["targets"]:
            self.assertEqual(self.quote(bin_row(),t["input"])["amount_out"],t["output"])
        self.assertFalse(r["protocol_exact_verified"])

    def test_duplicate_targets_and_scope(self):
        a=[{"input":1},{"input":2}]
        self.assertEqual(combine_targets(a,[{"input":2},{"input":3}]),[{"input":2},{"input":3},{"input":1}])
        self.assertIsNone(active_consumed_input_policy())
        with consumed_input_scope():
            self.assertIsNotNone(active_consumed_input_policy())
        self.assertIsNone(active_consumed_input_policy())
