import unittest
from arb.m5_fee_conversion_paths import FeeConversionIndex, WSOL


def pool(key, a, b, venue="orca"):
    return {"venue": venue, "address": key, "mints": [a, b], "verified": True}


def leg(key, a, b, venue="orca"):
    return {"venue": venue, "pool": key, "input": a, "output": b}


class FeeConversionPathTests(unittest.TestCase):
    def test_direct_then_reused_forward_suffix(self):
        pools = [pool("direct", "A", WSOL), pool("hub", WSOL, "H"),
                 pool("suffix", "H", "A"), pool("other", "H", "A")]
        result = FeeConversionIndex(pools).candidates("A", [leg("suffix", "H", "A")])
        self.assertEqual(result["candidate_count"], 3)
        self.assertEqual(result["paths"][0]["legs"], [leg("direct", WSOL, "A")])
        self.assertEqual(result["paths"][1]["legs"][-1], leg("suffix", "H", "A"))
        self.assertEqual(result["paths"][1]["reused_route_directions"], 1)
        self.assertFalse(result["conversion_quoted"])
        self.assertFalse(result["net_profit_verified"])

    def test_reverse_is_topology_not_reused_direction(self):
        index = FeeConversionIndex([pool("p", "A", WSOL)])
        result = index.candidates("A", [leg("p", "A", WSOL)])
        self.assertEqual(result["paths"][0]["reused_route_directions"], 0)
        self.assertFalse(result["source_context_captured"])

    def test_large_inventory_counts_every_candidate_not_only_sample(self):
        pools = [pool("hub", WSOL, "H")] + [pool(str(i), "H", "A") for i in range(1500)]
        result = FeeConversionIndex(pools).candidates("A", [], limit=3)
        self.assertEqual(result["source_inventory_pool_count"], 1501)
        self.assertEqual(result["candidate_count"], 1500)
        self.assertEqual(len(result["paths"]), 3)
        self.assertTrue(result["candidate_sample_truncated"])

    def test_diverse_sample_retains_two_leg_alternative_among_parallel_direct_pools(self):
        pools=[pool("d"+str(i),WSOL,"A") for i in range(8)]
        pools += [pool("hub",WSOL,"H","raydium_cpmm"),pool("out","H","A","meteora_damm_v2")]
        index=FeeConversionIndex(pools)
        legs=[leg("d0",WSOL,"A")]
        old=index.candidates("A",legs)
        new=index.candidates("A",legs,diverse=True)
        self.assertEqual(old["candidate_count"],new["candidate_count"])
        self.assertEqual(new["candidate_count"],9)
        self.assertTrue(all(len(p["legs"])==1 for p in old["paths"]))
        self.assertEqual(len(new["paths"]),3)
        self.assertEqual(new["paths"][0]["legs"],legs)
        self.assertTrue(any(len(p["legs"])==2 for p in new["paths"]))
        self.assertTrue(any(p["legs"]==[leg("d1",WSOL,"A")] for p in new["paths"]))
        self.assertEqual(new["sample_policy"],"DIRECT_EXTERNAL_TWO_LEG_DIVERSITY_V1")
        self.assertEqual(new,FeeConversionIndex(pools[::-1]).candidates("A",legs,diverse=True))
        self.assertFalse(new["conversion_quoted"])

    def test_diverse_sample_small_limits_and_empty_candidates(self):
        index=FeeConversionIndex([pool("d",WSOL,"A"),pool("h",WSOL,"H"),pool("a","H","A")])
        for limit in (1,2,3,16):
            result=index.candidates("A",[],limit=limit,diverse=True)
            self.assertEqual(len(result["paths"]),min(limit,2))
            self.assertEqual(result["candidate_count"],2)
        self.assertEqual(index.candidates(WSOL,[],diverse=True)["paths"],[])
        with self.assertRaises(ValueError):index.candidates("A",[],diverse=1)

    def test_identity_conflicts_and_unverified_records_rejected(self):
        for pools in ([pool("p", "A", WSOL), pool("p", "B", WSOL)],
                      [{**pool("p", "A", WSOL), "verified": False}]):
            with self.assertRaises(ValueError):
                FeeConversionIndex(pools)
        with self.assertRaisesRegex(ValueError, "absent"):
            FeeConversionIndex([pool("p", "A", WSOL)]).candidates("A", [leg("x", "A", WSOL)])

    def test_no_conversion_needed_or_available(self):
        index = FeeConversionIndex([pool("p", "A", WSOL)])
        for mint in (WSOL, "B"):
            self.assertEqual(index.candidates(mint, [])["paths"], [])

    def test_input_order_and_duplicate_record_independent(self):
        pools = [pool("hub", WSOL, "H"), pool("a", "H", "A"), pool("b", "H", "A")]
        self.assertEqual(FeeConversionIndex(pools).candidates("A", []),
                         FeeConversionIndex(pools[::-1] + [pools[0]]).candidates("A", []))


if __name__ == "__main__":
    unittest.main()
