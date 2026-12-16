import unittest
from arb.orca_native_step_math import Q,exact_input_step,native_step_scope,active_native_step_policy,checked_output
from arb.orca_multitick_quote import quote_multitick
from arb.m5_dlmm_blocker_details import summarize,describe


class NativeStepTests(unittest.TestCase):
    def test_fee_only_step(self):
        for down in (True,False):
            s=exact_input_step(1,3000,1000,Q,Q-100 if down else Q+100,down)
            self.assertEqual((s["net_input"],s["fee"],s["output"],s["next_price"]),(0,1,0,Q))
            self.assertFalse(s["reached"])

    def test_dust_cross_then_positive_output(self):
        for mint,sign in (("a",-1),("b",1)):
            state={"token_mint_a":"a","token_mint_b":"b","sqrt_price_x64":str(Q),
                "liquidity":"1000","fee_rate_hundredths_bps":0,"tick_current_index":0}
            ticks=[{"tick_index":sign,"sqrt_price_x64":Q+sign,"liquidity_net":0},
                   {"tick_index":2*sign,"sqrt_price_x64":Q+sign*(Q//2),"liquidity_net":0}]
            with self.assertRaisesRegex(ValueError,"dust at tick crossing"):
                quote_multitick(state,mint,100,ticks)
            with native_step_scope():
                r=quote_multitick(state,mint,100,ticks)
            self.assertEqual(r["steps"][0]["output"],0)
            self.assertEqual(sum(x["input"] for x in r["steps"]),100)
            self.assertGreater(r["estimated_output_base_units"],0)

    def test_full_zero_output_still_rejected(self):
        state={"token_mint_a":"a","token_mint_b":"b","sqrt_price_x64":str(Q),
                "liquidity":"1000","fee_rate_hundredths_bps":3000,"tick_current_index":0}
        with native_step_scope():
            with self.assertRaisesRegex(ValueError,"no positive"):
                quote_multitick(state,"b",1,[{"tick_index":1,"sqrt_price_x64":2*Q,"liquidity_net":0}])

    def test_conservation_both_directions(self):
        for down in (True,False):
            for fee in (0,1,3000,100000):
                for n in (1,2,10,100,1000,10000):
                    r=exact_input_step(n,fee,10000,Q,Q-Q//10 if down else Q+Q//10,down)
                    self.assertEqual(r["gross_input"],r["net_input"]+r["fee"])
                    self.assertLessEqual(r["gross_input"],n)
                    if not r["reached"]:
                        self.assertEqual(r["gross_input"],n)
    def test_bounds_and_scope(self):
        with self.assertRaises(ValueError):
            checked_output((1<<64)-1,1)
        with self.assertRaises(ValueError):
            exact_input_step(10,3000,0,Q,Q+1,False)
        with native_step_scope():
            self.assertIsNotNone(active_native_step_policy())
        self.assertIsNone(active_native_step_policy())

    def test_blocker_counts_distinguish_routes_and_samples(self):
        d={"pool":"p","input_mint":"x","dynamic_reason":"capacity"}
        rows=[{"id":"A","dlmm_blocker_details":[d,d]},
              {"id":"B","dlmm_blocker_details":[d,{**d,"input_mint":"y"}]}]
        self.assertEqual(summarize(rows),[{"reason":"capacity","size_samples":4,
            "distinct_routes":2,"distinct_pool_directions":2}])

    def test_unsafe_blocker_rejected(self):
        with self.assertRaises(ValueError):
            describe({"actionable":True})
