import unittest
from collections import Counter
from arb.m5_replacement_topology import alternatives

A=("meteora_dlmm","p","a","b")
B=("raydium_cpmm","q","b","a")
C=("orca","r","a","b")
D=("raydium_amm_v4","s","b","a")


class ReplacementTests(unittest.TestCase):
    def parent(self):
        return {"legs":(A,B),"blocked_legs":[0],"empty_legs":[0]}

    def test_substitute_failed_direction_keep_mint_path(self):
        path,status,_,_,_=alternatives(self.parent(),{("a","b"):[A,C],("b","a"):[B,D]},
            {(A,B)},Counter(),Counter({A:2}),Counter({A:2}),Counter())
        self.assertEqual(path,(C,B))
        self.assertEqual(status,"ALTERNATIVE_SELECTED")

    def test_no_duplicate_or_repeat_pool(self):
        path,status,_,_,_=alternatives(self.parent(),{("a","b"):[A,C],("b","a"):[B]},
            {(A,B),(C,B)},Counter(),Counter(),Counter(),Counter())
        self.assertIsNone(path)
        self.assertIn("NO_NOVEL",status)

    def test_missing_pair_preserves_parent_disposition(self):
        path,status,_,_,_=alternatives(self.parent(),{("a","b"):[A,C]},
            set(),Counter(),Counter(),Counter(),Counter())
        self.assertIsNone(path)
        self.assertEqual(status,"NO_HISTORICAL_PAIR_IN_LATEST_TOPOLOGY")

    def test_no_blocker_not_invented(self):
        parent={**self.parent(),"blocked_legs":[],"empty_legs":[]}
        path,status,_,_,_=alternatives(parent,{("a","b"):[A,C],("b","a"):[B]},
            set(),Counter(),Counter(),Counter(),Counter())
        self.assertIsNone(path)
        self.assertIn("NO_NOVEL",status)
