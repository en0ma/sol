import unittest
from unittest.mock import patch
from arb.meteora_dlmm_source_bin_decoder import (
    decode_bin_array,directional_bins,EXPECTED_SIZE,BIN_START,BIN_SIZE
)
from arb.meteora_dlmm_bin_preflight import BIN_ARRAY_DISC

POOL="11111111111111111111111111111111"
SAFE={"actionable":False,"live_execution_approved":False,"broadcast":False}
class SourceBinDecoderTests(unittest.TestCase):
    def account(self,index=0):
        raw=bytearray(EXPECTED_SIZE)
        raw[:8]=BIN_ARRAY_DISC
        raw[8:16]=index.to_bytes(8,"little",signed=True)
        raw[16]=1
        raw[24:56]=bytes(32)
        off=BIN_START+15*BIN_SIZE
        raw[off:off+8]=(123).to_bytes(8,"little")
        raw[off+8:off+16]=(456).to_bytes(8,"little")
        raw[off+16:off+32]=(1<<64).to_bytes(16,"little")
        raw[off+32:off+48]=(789).to_bytes(16,"little")
        return raw
    def test_real_borsh_bin_layout_yields_liquidity(self):
        result=decode_bin_array(bytes(self.account()),pool=POOL,index=0)
        self.assertEqual(result["bin_count"],70)
        bin15=result["bins"][15]
        self.assertEqual(bin15["bin_id"],15)
        self.assertEqual(bin15["amount_x"],123)
        self.assertEqual(bin15["amount_y"],456)
        self.assertEqual(bin15["price_q64"],1<<64)
        self.assertEqual(bin15["liquidity_supply"],789)
        self.assertFalse(result["protocol_exact_verified"])
    def test_negative_array_index_preserves_bin_ids(self):
        result=decode_bin_array(bytes(self.account(-1)),pool=POOL,index=-1)
        self.assertEqual(result["bins"][0]["bin_id"],-70)
        self.assertEqual(result["bins"][69]["bin_id"],-1)
    def test_wrong_length_disc_pool_or_index_fail_closed(self):
        raw=self.account()
        variants=[bytes(raw[:-1]),b"x"*EXPECTED_SIZE,bytes(raw)]
        for data in variants[:2]:
            with self.assertRaises(ValueError):
                decode_bin_array(data,pool=POOL,index=0)
        with self.assertRaisesRegex(ValueError,"index"):
            decode_bin_array(bytes(raw),pool=POOL,index=1)
        with self.assertRaisesRegex(ValueError,"parent"):
            decode_bin_array(bytes(raw),pool="So11111111111111111111111111111111111111112",index=0)
    def test_funded_bin_without_price_or_supply_refused(self):
        raw=self.account()
        off=BIN_START+15*BIN_SIZE
        raw[off+16:off+32]=bytes(16)
        with self.assertRaisesRegex(ValueError,"zero price"):
            decode_bin_array(bytes(raw),pool=POOL,index=0)
    def test_source_array_bin_walk_does_not_invent_fees(self):
        decoded=decode_bin_array(bytes(self.account()),pool=POOL,index=0)
        b={"bins":decoded["bins"],"source_account_verified":True,**SAFE}
        walk=directional_bins([b],active_id=15,x_to_y=True)
        self.assertEqual(walk["bins"][0]["amount_y"],456)
        self.assertFalse(walk["dynamic_fee_verified"])
        self.assertFalse(walk["protocol_exact_verified"])
    def test_rejects_unauthenticated_array_walk(self):
        decoded=decode_bin_array(bytes(self.account()),pool=POOL,index=0)
        with self.assertRaisesRegex(ValueError,"source-authenticated"):
            directional_bins([decoded],active_id=15,x_to_y=False)

    def test_actual_source_internal_bitmap_and_extension_boundaries(self):
        from arb.meteora_dlmm_source_bin_decoder import bitmap_initialized
        from arb.meteora_dlmm import DISC,SIZE
        from arb.meteora_dlmm_bin_preflight import BITMAP_EXTENSION_DISC,BITMAP_EXTENSION_SIZE
        raw=bytearray(SIZE);raw[:8]=DISC
        # Actual source artifact 15263237974 / source-170.json, slot 474953745.
        initialized=(-8,-7,-6,-5,-4,0)
        raw[584:712]=sum(1<<(i+512) for i in initialized).to_bytes(128,"little")
        self.assertEqual([i for i in range(-8,2) if bitmap_initialized(bytes(raw),i)],list(initialized))
        self.assertIsNone(bitmap_initialized(bytes(raw),512))
        ext=bytearray(BITMAP_EXTENSION_SIZE);ext[:8]=BITMAP_EXTENSION_DISC
        ext[40]=1;ext[808]=2
        self.assertTrue(bitmap_initialized(bytes(raw),512,extension_raw=bytes(ext)))
        self.assertTrue(bitmap_initialized(bytes(raw),-514,extension_raw=bytes(ext)))
        self.assertFalse(bitmap_initialized(bytes(raw),-513,extension_raw=bytes(ext)))
        self.assertIsNone(bitmap_initialized(bytes(raw),6656,extension_raw=bytes(ext)))

    def test_fee_schedule_allows_only_whole_verified_empty_array_gaps(self):
        from arb.meteora_dlmm_source_fee_decoder import dynamic_fee_rate_by_bin
        from arb.meteora_dlmm import DISC,SIZE
        raw=bytearray(SIZE);raw[:8]=DISC
        kwargs=dict(bin_step=25,observed_unix=123,active_bin_id=-211,
                    visited_bin_ids=[-211,0],swap_x_for_y=False)
        with self.assertRaisesRegex(ValueError,"contiguous"):
            dynamic_fee_rate_by_bin(bytes(raw),**kwargs)
        with self.assertRaisesRegex(ValueError,"contiguous"):
            dynamic_fee_rate_by_bin(bytes(raw),verified_empty_arrays=[-3,-1],**kwargs)
        result=dynamic_fee_rate_by_bin(bytes(raw),verified_empty_arrays=[-3,-2,-1],**kwargs)
        self.assertEqual([x["bin_id"] for x in result["rates"]],[-211,0])
        self.assertFalse(result["protocol_exact_verified"])
    def test_initial_and_long_bitmap_gaps_reauthenticate_actual_mask(self):
        from arb.meteora_dlmm_source_fee_decoder import dynamic_fee_rate_by_bin
        from arb.meteora_dlmm import DISC,SIZE
        raw=bytearray(SIZE);raw[:8]=DISC
        active=-5*70+12
        raw[76:80]=active.to_bytes(4,"little",signed=True)
        raw[584:712]=sum(1<<(i+512) for i in (-20,-50)).to_bytes(128,"little")
        ids=list(range(-20*70+69,-20*70-1,-1))+[-50*70+69]
        gaps=list(range(-5,-20,-1))+list(range(-21,-50,-1))
        kw=dict(bin_step=25,observed_unix=123,active_bin_id=active,
            visited_bin_ids=ids,swap_x_for_y=True,verified_empty_arrays=gaps,
            authenticate_bitmap_gaps=True)
        result=dynamic_fee_rate_by_bin(bytes(raw),**kw)
        self.assertEqual(result["reference_bin_id"],active)
        self.assertEqual(result["rates"][0]["bin_id"],ids[0])
        self.assertTrue(result["authenticated_bitmap_gap_walk"]["initial_shift"])
        self.assertFalse(result["protocol_exact_verified"])
        for change in ({"verified_empty_arrays":gaps[:-1]},
                       {"visited_bin_ids":[ids[0]-1,*ids[2:]]},
                       {"active_bin_id":active+1}):
            with self.assertRaises(ValueError):
                dynamic_fee_rate_by_bin(bytes(raw),**{**kw,**change})
        raw[584:712]=sum(1<<(i+512) for i in (-10,-20,-50)).to_bytes(128,"little")
        with self.assertRaisesRegex(ValueError,"initialized or unknown"):
            dynamic_fee_rate_by_bin(bytes(raw),**kw)

class DirectionalCapacitySizingTests(unittest.TestCase):
    @staticmethod
    def bin(idx,x,y,price=1<<64,opened=0,side=1):
        return dict(bin_id=idx,amount_x=x,amount_y=y,price_q64=price,
                    open_order_amount=opened,processed_order_remaining_amount=0,
                    limit_order_ask_side=side)

    def test_empty_active_and_funded_later_bins(self):
        from arb.meteora_dlmm_source_bin_decoder import directional_mm_capacity,directional_mm_input_candidates
        bins=[self.bin(8,10,0),self.bin(7,0,100),self.bin(6,0,200)]
        cap=directional_mm_capacity(bins,x_to_y=True,limit_order_support=False)
        self.assertEqual((cap["zero_fee_input_capacity"],cap["gross_output_capacity"],cap["funded_bins"]),(300,300,2))
        candidates=directional_mm_input_candidates(bins,amount_in=1000,x_to_y=True,
                    fee_on_input=True,limit_order_support=False)
        self.assertTrue(candidates)
        self.assertTrue(all(0<c["amount"]<300 and 0<c["maximum_fee_output"]<=c["zero_fee_output"]<300 for c in candidates))
        self.assertEqual(directional_mm_input_candidates(bins,amount_in=100,x_to_y=True,
            fee_on_input=True,limit_order_support=False),[])

    def test_no_directional_output_and_matching_order_stop(self):
        from arb.meteora_dlmm_source_bin_decoder import directional_mm_capacity,directional_mm_input_candidates
        empty=[self.bin(8,100,0),self.bin(7,50,0)]
        self.assertEqual(directional_mm_input_candidates(empty,amount_in=1000,x_to_y=True,
            fee_on_input=True,limit_order_support=False),[])
        ordered=[self.bin(8,0,10),self.bin(7,0,500,opened=1,side=0),self.bin(6,0,500)]
        cap=directional_mm_capacity(ordered,x_to_y=True,limit_order_support=True)
        self.assertTrue(cap["matching_orders_blocked"])
        self.assertEqual(cap["gross_output_capacity"],10)
        self.assertEqual(len(cap["bins"]),1)

    def test_reverse_and_output_fee_use_native_integer_bounds(self):
        from arb.meteora_dlmm_source_bin_decoder import directional_mm_capacity,directional_mm_input_candidates
        bins=[self.bin(2,100,0,price=2<<64),self.bin(3,100,0,price=3<<64)]
        self.assertEqual(directional_mm_capacity(bins,x_to_y=False,limit_order_support=False)["zero_fee_input_capacity"],500)
        candidates=directional_mm_input_candidates(bins,amount_in=1000,x_to_y=False,
            fee_on_input=False,limit_order_support=False)
        self.assertTrue(candidates)
        self.assertTrue(all(0<c["maximum_fee_output"]<=c["zero_fee_output"]<200 for c in candidates))
        with self.assertRaises(ValueError):
            directional_mm_capacity(bins[::-1],x_to_y=False,limit_order_support=False)
        with self.assertRaises(ValueError):
            directional_mm_capacity([{**bins[0],"amount_x":True}],x_to_y=False,limit_order_support=False)

if __name__=="__main__":unittest.main()


class OrderAwareCapacityTests(unittest.TestCase):
    def test_per_layer_integer_capacity_and_source_repricing(self):
        from arb.meteora_dlmm_source_bin_decoder import order_aware_size_candidates
        q=1<<64
        bins=[{"bin_id":0,"price_q64":3*q,"amount_x":0,"amount_y":5,
            "open_order_amount":7,"processed_order_remaining_amount":4,"limit_order_ask_side":0}]
        rates=[{"bin_id":0,"effective_fee_rate":100000000}]
        result=order_aware_size_candidates(bins,rates,amount_in=100,x_to_y=True,
            fee_on_input=True,bin_step=1,bin_range=(-10,10),protocol_share=1000)
        self.assertEqual([b["cumulative_input_capacity"] for b in result["boundaries"]],["3","5","8"])
        self.assertEqual(result["gross_input_capacity"],"8")
        self.assertEqual(result["candidate_amounts"][0],8)
        self.assertEqual(result["candidates"][0]["output"],16)
        self.assertTrue(result["candidates"][0]["matching_orders_consumed"])
        self.assertFalse(result["protocol_exact_verified"])
        self.assertEqual(order_aware_size_candidates(bins,rates,amount_in=8,x_to_y=True,
            fee_on_input=True,bin_step=1,bin_range=(-10,10),protocol_share=1000)["candidate_amounts"],[])
    def test_no_matching_direction_is_not_order_capacity(self):
        from arb.meteora_dlmm_source_bin_decoder import order_aware_capacity_boundaries
        bins=[{"bin_id":0,"price_q64":1<<64,"amount_x":0,"amount_y":0,
            "open_order_amount":7,"processed_order_remaining_amount":4,"limit_order_ask_side":1}]
        r=order_aware_capacity_boundaries(bins,[{"bin_id":0,"effective_fee_rate":0}],
            x_to_y=True,fee_on_input=True,bin_step=1,bin_range=(-10,10))
        self.assertEqual(r["gross_input_capacity"],"0")
        self.assertEqual(r["matching_order_bins"],0)


class RetainedOutputCeilingTests(unittest.TestCase):
    def test_per_bin_output_fee_rounding_not_aggregate(self):
        from arb.meteora_dlmm_source_bin_decoder import retained_mm_output_ceiling
        bins=[{"bin_id":i,"price_q64":1<<64,"amount_x":10,"amount_y":1} for i in (2,1)]
        rates=[{"bin_id":i,"effective_fee_rate":1} for i in (2,1)]
        result=retained_mm_output_ceiling(bins,rates,x_to_y=True,fee_on_input=False,
                                         limit_order_support=False)
        self.assertEqual(result["gross_output_capacity"],"2")
        self.assertEqual(result["net_output_ceiling"],"0")
        self.assertEqual(result["output_fee_at_gross_capacity"],"2")
        self.assertFalse(result["exact_input_fill_verified"])
        self.assertFalse(result["protocol_exact_verified"])
        result=retained_mm_output_ceiling(bins,rates,x_to_y=True,fee_on_input=True,
                                         limit_order_support=False)
        self.assertEqual(result["net_output_ceiling"],"2")

    def test_unknown_fee_trajectory_and_matching_orders_fail_closed(self):
        from arb.meteora_dlmm_source_bin_decoder import retained_mm_output_ceiling
        bins=[{"bin_id":0,"price_q64":1<<64,"amount_x":1,"amount_y":1,
               "open_order_amount":1,"processed_order_remaining_amount":0,"limit_order_ask_side":0}]
        rates=[{"bin_id":0,"effective_fee_rate":1}]
        self.assertIsNone(retained_mm_output_ceiling(bins,rates,x_to_y=True,
            fee_on_input=False,limit_order_support=True))
        with self.assertRaises(ValueError):
            retained_mm_output_ceiling(bins,[{"bin_id":1,"effective_fee_rate":1}],
                x_to_y=True,fee_on_input=False,limit_order_support=False)
        with self.assertRaises(ValueError):
            retained_mm_output_ceiling(bins,[{"bin_id":0,"effective_fee_rate":True}],
                x_to_y=True,fee_on_input=False,limit_order_support=False)

    def test_zero_fee_singleton_remains_possible(self):
        from arb.meteora_dlmm_source_bin_decoder import retained_mm_output_ceiling
        b=[{"bin_id":0,"price_q64":1<<64,"amount_x":0,"amount_y":1}]
        result=retained_mm_output_ceiling(b,[{"bin_id":0,"effective_fee_rate":0}],
            x_to_y=True,fee_on_input=False,limit_order_support=False)
        self.assertEqual(result["net_output_ceiling"],"1")


class ObservedDlmmBoundaryProbeTests(unittest.TestCase):
    def test_observed_target_seeds_are_bounded_and_include_nearby_edges(self):
        from arb.meteora_dlmm_source_bin_decoder import observed_capacity_probe_seeds
        rows=[{"cumulative_input_capacity":str(n)} for n in (100,200,300)]
        got=observed_capacity_probe_seeds(rows,[125,290,10000],total=300)
        self.assertIn(200,got)
        self.assertIn(290,got)
        self.assertTrue(all(0<n<=300 for n in got))
        self.assertEqual(len(set(got)),len(got))
        with self.assertRaises(ValueError):
            observed_capacity_probe_seeds(rows,[True],total=300)

    def test_observed_target_forward_quote(self):
        from arb.meteora_dlmm_source_bin_decoder import contextual_capacity_probe_targets
        from arb.meteora_dlmm_bin_quote import Q,quote_bins
        bins=[{"bin_id":-i,"price_q64":Q,"amount_x":0,"amount_y":1000,
               "processed_order_remaining_amount":0,"open_order_amount":0,
               "limit_order_ask_side":0} for i in range(4)]
        rates=[{"bin_id":b["bin_id"],"effective_fee_rate":100000} for b in bins]
        result=contextual_capacity_probe_targets(bins,rates,x_to_y=True,fee_on_input=True,
            limit_order_support=False,bin_step=1,bin_range=(-100,100),protocol_share=0,
            observed_inputs=[1700,2500,5000])
        self.assertLessEqual(len(result["targets"]),6)
        self.assertGreater(len(result["targets"]),3)
        for r in result["targets"]:
            q=quote_bins(amount_in=r["input"],swap_x_for_y=True,
                bins=[{**b,"effective_fee_rate":100000} for b in bins],
                total_fee_rate=0,max_bins=4,fee_on_input=True)
            self.assertEqual(q["amount_out"],r["output"])
