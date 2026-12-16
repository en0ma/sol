import unittest
from arb.orca_multitick_quote import quote_multitick,zero_liquidity_scope,Q

class OrcaZeroLiquidityTests(unittest.TestCase):
    def test_empty_interval_then_funded_tick(self):
        for down in (True,False):
            state={"token_mint_a":"A","token_mint_b":"B","sqrt_price_x64":Q,
                "liquidity":0,"fee_rate_hundredths_bps":3000,"tick_current_index":0}
            tick={"tick_index":-1 if down else 1,"sqrt_price_x64":Q*99//100 if down else Q*101//100,
                  "liquidity_net":-1000000 if down else 1000000}
            boundary={"tick_index":-2 if down else 2,"sqrt_price_x64":Q*98//100 if down else Q*102//100}
            mint="A" if down else "B"
            with self.assertRaises(ValueError):
                quote_multitick(state,mint,100,[tick],terminal_boundary=boundary)
            with zero_liquidity_scope():
                result=quote_multitick(state,mint,100,[tick],terminal_boundary=boundary)
                self.assertEqual(result["steps"][0]["input"],0)
                self.assertEqual(result["steps"][0]["output"],0)
                self.assertTrue(result["steps"][0]["zero_liquidity_interval"])
                self.assertGreater(result["estimated_output_base_units"],0)
                with self.assertRaises(ValueError):
                    quote_multitick(state,mint,100,[],terminal_boundary=boundary)
                with self.assertRaises(ValueError):
                    quote_multitick(state,mint,100,[{**tick,"liquidity_net":-tick["liquidity_net"]}],terminal_boundary=boundary)
                with self.assertRaises(ValueError):
                    quote_multitick(state,mint,100,[tick],terminal_boundary=boundary,max_crossings=0)

    def test_cross_out_and_back_into_liquidity(self):
        state={"token_mint_a":"A","token_mint_b":"B","sqrt_price_x64":Q,
            "liquidity":10000,"fee_rate_hundredths_bps":0,"tick_current_index":0}
        ticks=[{"tick_index":1,"sqrt_price_x64":Q*101//100,"liquidity_net":-10000},
               {"tick_index":2,"sqrt_price_x64":Q*102//100,"liquidity_net":10000}]
        boundary={"tick_index":3,"sqrt_price_x64":Q*103//100}
        with zero_liquidity_scope():
            result=quote_multitick(state,"B",150,ticks,terminal_boundary=boundary)
            self.assertEqual(result["ticks_crossed"],2)
            self.assertEqual(result["steps"][1]["input"],0)
            self.assertGreater(result["estimated_output_base_units"],0)
