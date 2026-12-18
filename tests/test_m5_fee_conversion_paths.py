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


class ExactFeeTopologySamplingTests(unittest.TestCase):
    def test_bounded_product_matches_exhaustive_reference(self):
        import random
        from itertools import product
        rng=random.Random(492)
        for _ in range(20):
            pools=[pool(f"d{i}",WSOL,"A",rng.choice(("orca","raydium_cpmm")))
                   for i in range(rng.randrange(8))]
            for hub in ("H","J","K"):
                pools.extend(pool(f"{hub}-left-{i}",WSOL,hub,
                    rng.choice(("orca","raydium_cpmm"))) for i in range(rng.randrange(1,10)))
                pools.extend(pool(f"{hub}-right-{i}",hub,"A",
                    rng.choice(("orca","meteora_dlmm"))) for i in range(rng.randrange(1,10)))
            index=FeeConversionIndex(pools)
            legs=[leg(p["address"],*p["mints"],p["venue"]) for p in rng.sample(pools,min(len(pools),6))]
            reused={tuple(l[k] for k in ("venue","pool","input","output")) for l in legs}
            route_pools={d[1] for d in reused}
            direct=[(edge,) for edge in index._pairs.get((WSOL,"A"),())]
            two=[(a,b) for h in ("H","J","K") for a,b in product(
                index._pairs.get((WSOL,h),()),index._pairs.get((h,"A"),()))]
            all_paths=direct+two
            rank=lambda p:(len(p),sum(e not in reused for e in p),p)
            ordered=sorted(all_paths,key=rank)
            external=next((p for p in ordered if any(e[1] not in route_pools for e in p)),None)
            two_leg=next((p for p in ordered if len(p)==2),None)
            for limit in (1,2,3,5,16):
                for diverse in (False,True):
                    expected=ordered[:limit]
                    if diverse and expected:
                        selected=[expected[0]]
                        for p in (external,two_leg,*expected):
                            if len(selected)==limit:break
                            if p is not None and p not in selected:selected.append(p)
                        expected=sorted(selected,key=rank)
                    actual=index.candidates("A",legs,limit=limit,diverse=diverse)
                    self.assertEqual(actual["direct_candidate_count"],len(direct))
                    self.assertEqual(actual["two_leg_candidate_count"],len(two))
                    got=[tuple(tuple(l[k] for k in ("venue","pool","input","output"))
                         for l in p["legs"]) for p in actual["paths"]]
                    self.assertEqual(got,expected)

    def test_large_cartesian_product_count_without_sampling_cap(self):
        pools=[pool(f"left{i}",WSOL,"H") for i in range(400)]
        pools.extend(pool(f"right{i}","H","A","meteora_dlmm") for i in range(500))
        result=FeeConversionIndex(pools).candidates("A",[],diverse=True)
        self.assertEqual(result["two_leg_candidate_count"],200000)
        self.assertEqual(result["candidate_count"],200000)
        self.assertEqual(len(result["paths"]),3)
        self.assertTrue(result["candidate_sample_truncated"])

    def test_terminal_diversity_survives_many_shared_prefixes(self):
        pools = [pool(f"entry{i}", WSOL, "H") for i in range(24)]
        pools.extend(pool(f"exit{i}", "H", "A", "meteora_dlmm") for i in range(4))
        options = dict(limit=3, diverse=True, terminal_diverse=True)
        result = FeeConversionIndex(pools).candidates("A", [], **options)
        self.assertEqual(result["candidate_count"], 96)
        self.assertEqual(result["candidate_terminal_direction_count"], 4)
        exits = {path["legs"][-1]["pool"] for path in result["paths"]}
        self.assertEqual(len(exits), 3)
        self.assertEqual(result, FeeConversionIndex(pools[::-1]).candidates("A", [], **options))
