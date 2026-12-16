import unittest
from unittest.mock import patch
from arb.m5_replacement_refresh import merge_topology,SAFE

def inv(rows):
    return {"source":"READ_ONLY_MAINNET_BACKED_SURFPOOL","authenticated_pools":{"orca":rows},**SAFE}
def pool(p,slot,mints=("a","b")):
    return {"pool":p,"venue":"orca","slot":slot,"mints":list(mints),**SAFE}
def index(r):
    return {},[p for rows in r["authenticated_pools"].values() for p in rows]

class RefreshTests(unittest.TestCase):
    @patch("arb.m5_replacement_refresh.pool_index",side_effect=index)
    def test_union_never_drops_historical_only(self,_):
        r,c=merge_topology(inv([pool("old",1),pool("same",1)]),inv([pool("new",3),pool("same",2)]))
        self.assertEqual(c["combined_pool_count"],3)
        self.assertEqual({p["pool"]:p["slot"] for p in r["authenticated_pools"]["orca"]},
            {"new":3,"old":1,"same":2})
        self.assertFalse(r["single_context_snapshot"])
    @patch("arb.m5_replacement_refresh.pool_index",side_effect=index)
    def test_conflicting_identity_fails_closed(self,_):
        with self.assertRaises(ValueError):
            merge_topology(inv([pool("p",1)]),inv([pool("p",2,("a","c"))]))
    @patch("arb.m5_replacement_refresh.pool_index",side_effect=index)
    def test_regressing_slot_fails_closed(self,_):
        with self.assertRaises(ValueError):
            merge_topology(inv([pool("p",2)]),inv([pool("p",1)]))
