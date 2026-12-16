import unittest
from arb.orca_multitick_quote import quote_multitick,orca_zero_step_scope,Q,active_orca_step_policy


class OrcaZeroStepTests(unittest.TestCase):
    def test_crossing_dust_then_funded_range(self):
        state={"token_mint_a":"A","token_mint_b":"B","sqrt_price_x64":Q,
            "liquidity":1,"fee_rate_hundredths_bps":0,"tick_current_index":0}
        ticks=[{"tick_index":-1,"sqrt_price_x64":Q-1,"liquidity_net":-999},
            {"tick_index":-2,"sqrt_price_x64":Q//2,"liquidity_net":0}]
        with self.assertRaisesRegex(ValueError,"dust at tick crossing"):
            quote_multitick(state,"A",11,ticks)
        with orca_zero_step_scope():
            r=quote_multitick(state,"A",11,ticks)
            self.assertEqual(r["steps"][0]["output"],0)
            self.assertEqual(r["steps"][0]["input"],1)
            self.assertGreater(r["estimated_output_base_units"],0)
            self.assertEqual(sum(x["input"] for x in r["steps"]),11)
            with self.assertRaisesRegex(ValueError,"no positive"):
                quote_multitick(state,"A",1,ticks)
        self.assertIsNone(active_orca_step_policy())

    def test_terminal_dust_after_output(self):
        state={"token_mint_a":"A","token_mint_b":"B","sqrt_price_x64":Q,
            "liquidity":100,"fee_rate_hundredths_bps":10000,"tick_current_index":0}
        ticks=[{"tick_index":-1,"sqrt_price_x64":Q//2,"liquidity_net":0},
            {"tick_index":-2,"sqrt_price_x64":Q//4,"liquidity_net":0}]
        with self.assertRaisesRegex(ValueError,"input consumed by fees"):
            quote_multitick(state,"A",103,ticks)
        with orca_zero_step_scope():
            r=quote_multitick(state,"A",103,ticks)
            self.assertEqual(r["estimated_output_base_units"],50)
            self.assertEqual(r["steps"][-1]["output"],0)
            self.assertEqual(sum(x["input"] for x in r["steps"]),103)
            with self.assertRaises(ValueError):
                quote_multitick(state,"A",1000,ticks,max_crossings=1)


if __name__=="__main__":
    unittest.main()
