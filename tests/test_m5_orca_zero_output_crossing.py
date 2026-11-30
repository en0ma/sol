import unittest
from arb.orca_multitick_quote import quote_multitick,Q

class OrcaRoundedCrossingTests(unittest.TestCase):
    def test_zero_output_crossing_still_changes_liquidity_and_fills_route(self):
        state={"token_mint_a":"A","token_mint_b":"B","sqrt_price_x64":Q,
            "liquidity":10,"fee_rate_hundredths_bps":0,"tick_current_index":1}
        ticks=[{"tick_index":0,"sqrt_price_x64":Q-1,"liquidity_net":-1000},
            {"tick_index":-1,"sqrt_price_x64":Q//2,"liquidity_net":0}]
        with self.assertRaisesRegex(ValueError,"dust at tick crossing"):
            quote_multitick(state,"A",20,ticks)
        result=quote_multitick(state,"A",20,ticks,allow_zero_output_crossings=True)
        self.assertEqual(result["experimental_zero_output_crossings"],[0])
        self.assertEqual(result["steps"][0]["input"],1)
        self.assertEqual(result["steps"][0]["output"],0)
        self.assertEqual(result["steps"][0]["liquidity_after"],"1010")
        self.assertGreater(result["estimated_output_base_units"],0)
        self.assertEqual(sum(step["input"] for step in result["steps"]),20)
        with self.assertRaisesRegex(ValueError,"no positive full fill"):
            quote_multitick(state,"A",1,ticks,allow_zero_output_crossings=True)

if __name__=="__main__": unittest.main()
