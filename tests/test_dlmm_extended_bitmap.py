import unittest
from arb.meteora_dlmm_bitmap_path import select_initialized_indexes,EXTENDED_BITMAP_ARRAY_BUDGET
from arb.meteora_dlmm_bin_quote import quote_bins,Q

class ExtendedDlmmBitmapTests(unittest.TestCase):
    def test_exact_initialized_prefix_and_reverse(self):
        bits=sum(1<<(512+i) for i in range(-15,16))
        for direction in (True,False):
            step=-1 if direction else 1
            ordinary,_,stop=select_initialized_indexes(bits,None,None,active_index=0,input_is_x=direction)
            extended,_,stop12=select_initialized_indexes(bits,None,None,active_index=0,input_is_x=direction,max_arrays=EXTENDED_BITMAP_ARRAY_BUDGET)
            self.assertEqual(ordinary,[step*i for i in range(8)])
            self.assertEqual(extended,[step*i for i in range(12)])
            self.assertEqual(stop,stop12)
        with self.assertRaises(ValueError):
            select_initialized_indexes(bits,None,None,active_index=0,input_is_x=True,max_arrays=13)

    def test_funded_bin_beyond_eight_arrays(self):
        bins=[{"bin_id":-i,"price_q64":Q,"amount_x":0,"amount_y":0} for i in range(840)]
        bins[600]["amount_y"]=100
        with self.assertRaises(ValueError):
            quote_bins(amount_in=10,swap_x_for_y=True,bins=bins[:560],total_fee_rate=0,max_bins=560)
        quote=quote_bins(amount_in=10,swap_x_for_y=True,bins=bins,total_fee_rate=0,max_bins=840)
        self.assertEqual(quote["amount_out"],10)
        self.assertEqual(quote["bins_traversed"][0]["bin_id"],-600)
        with self.assertRaises(ValueError):
            quote_bins(amount_in=101,swap_x_for_y=True,bins=bins,total_fee_rate=0,max_bins=840)
