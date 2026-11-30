import unittest
from arb.meteora_dlmm_bin_quote import quote_bins,Q
class Tests(unittest.TestCase):
 def test_crosses_directional_bins_with_full_input_accounting(self):
  bins=[{"bin_id":10,"price_q64":Q,"amount_x":1000,"amount_y":100},
        {"bin_id":9,"price_q64":Q,"amount_x":1000,"amount_y":500}]
  r=quote_bins(amount_in=250,swap_x_for_y=True,bins=bins,total_fee_rate=0)
  self.assertEqual(r["amount_out"],250)
  self.assertEqual(sum(b["gross_input_base_units"] for b in r["bins_traversed"]),250)
  self.assertEqual(len(r["bins_traversed"]),2)
 def test_insufficient_bins_cannot_partially_fill(self):
  with self.assertRaises(ValueError):
   quote_bins(amount_in=100,swap_x_for_y=True,total_fee_rate=0,
      bins=[{"bin_id":5,"price_q64":Q,"amount_x":1000,"amount_y":50}])
 def test_wrong_direction_rejected(self):
  with self.assertRaises(ValueError):
   quote_bins(amount_in=150,swap_x_for_y=True,total_fee_rate=0,
      bins=[{"bin_id":5,"price_q64":Q,"amount_x":1000,"amount_y":100},
            {"bin_id":6,"price_q64":Q,"amount_x":1000,"amount_y":100}])
 def test_rejects_output_overflow_even_when_bin_has_capacity(self):
  # Q64 price can yield more than u64 tokens from a valid u64 input.
  with self.assertRaises(ValueError):
   quote_bins(amount_in=2**63,swap_x_for_y=True,total_fee_rate=0,
      bins=[{"bin_id":7,"price_q64":Q*4,"amount_x":2**63,
             "amount_y":2**65}])
class LimitOrderTests(unittest.TestCase):
 def bin(self,**kw):
  return {"bin_id":5,"price_q64":3*Q,"amount_x":0,"amount_y":5,
          "open_order_amount":7,"processed_order_remaining_amount":4,
          "limit_order_ask_side":0,**kw}
 def quote(self,bins,amount,fee=0,fee_on_input=True,direction=True):
  return quote_bins(amount_in=amount,swap_x_for_y=direction,bins=bins,
      total_fee_rate=fee,fee_on_input=fee_on_input,limit_order_support=True,
      model_limit_orders=True,protocol_share=1000)
 def test_rounding_is_per_layer_not_aggregate(self):
  r=self.quote([self.bin()],5)
  self.assertEqual(r["amount_out"],12)
  s=r["bins_traversed"][0]
  self.assertEqual([(x["layer"],x["net_input_base_units"],x["gross_output_base_units"])
      for x in s["liquidity_layers"]],
      [("MARKET_MAKER",2,5),("PROCESSED_LIMIT_ORDER",2,4),("OPEN_LIMIT_ORDER",1,3)])
  self.assertTrue(r["limit_order_liquidity_modeled"])
  self.assertFalse(r["protocol_exact_verified"])
 def test_output_fee_once_and_fee_split(self):
  r=self.quote([self.bin()],5,100000000,False)
  self.assertEqual(r["amount_out"],10)
  self.assertEqual(r["fee_output_base_units"],2)
  s=r["bins_traversed"][0]["fee_split"]
  self.assertEqual((s["market_maker_trading_fee"],s["limit_order_trading_fee"],s["protocol_fee"]),(1,1,1))
 def test_exhausted_bin_recomputes_input_fee_before_next_bin(self):
  r=self.quote([self.bin(),self.bin(bin_id=4,price_q64=Q,amount_y=100,
      open_order_amount=0,processed_order_remaining_amount=0)],10,100000000)
  self.assertEqual(r["bins_traversed"][0]["gross_input_base_units"],8)
  self.assertEqual(r["bins_traversed"][0]["output_base_units"],16)
  self.assertEqual(r["amount_out"],17)
  self.assertEqual(r["fee_input_base_units"],2)
 def test_reverse_side_and_reject_wrong_side_or_zero_price(self):
  b=self.bin(price_q64=Q,amount_y=0,amount_x=0,limit_order_ask_side=1)
  self.assertEqual(self.quote([b],3,direction=False)["amount_out"],3)
  for invalid in ({**b,"limit_order_ask_side":0},{**b,"price_q64":0},
                  {**b,"open_order_amount":2**64}):
   with self.assertRaises(ValueError):self.quote([invalid],3,direction=False)
 def test_zero_stored_order_price_requires_source_step_and_range(self):
  from arb.meteora_dlmm_bin_quote import source_bin_price_from_id
  maximum=(1<<128)-1
  base=Q+Q//100
  reciprocal=maximum//base
  self.assertEqual(source_bin_price_from_id(0,100),Q)
  self.assertEqual(source_bin_price_from_id(-1,100),reciprocal)
  self.assertEqual(source_bin_price_from_id(1,100),maximum//reciprocal)
  b=self.bin(bin_id=0,price_q64=0,amount_y=0)
  args=dict(amount_in=3,swap_x_for_y=True,bins=[b],total_fee_rate=0,
      limit_order_support=True,model_limit_orders=True,protocol_share=1000)
  with self.assertRaisesRegex(ValueError,"order price"):
   quote_bins(**args)
  r=quote_bins(**args,source_bin_step=100,source_bin_range=(-10,10))
  self.assertEqual(r["amount_out"],3)
  self.assertEqual(r["bins_traversed"][0]["derived_price_q64"],Q)
  with self.assertRaisesRegex(ValueError,"range"):
   quote_bins(**args,source_bin_step=100,source_bin_range=(1,10))

 def test_legacy_default_never_implicitly_models_orders(self):
  with self.assertRaisesRegex(ValueError,"separate native model"):
   quote_bins(amount_in=5,swap_x_for_y=True,bins=[self.bin()],total_fee_rate=0,limit_order_support=True)

if __name__=="__main__":unittest.main()
