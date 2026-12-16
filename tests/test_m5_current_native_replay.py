import unittest
from arb.m5_current_native_replay import select_controls

class CurrentReplayTests(unittest.TestCase):
    def row(self):
        return {"id":"EC-00001","baseline":{"complete":False},"candidate":{"complete":True},
            "new_complete_samples":[{"amount":100000,"estimated_net":None},{"amount":200000,"estimated_net":-1}]}
    def test_choose_costed_recovery(self):
        self.assertEqual(select_controls([self.row()],[],[])[0]["sample"]["amount"],200000)
    def test_positive_rank_binds_same_integer(self):
        r=self.row();r["new_complete_samples"][1]["estimated_net"]=2
        self.assertEqual(select_controls([r],[],[{"id":r["id"],"amount":200000,"modeled_net":2}])[0]["sample"]["amount"],200000)
        with self.assertRaises(ValueError):
            select_controls([r],[],[{"id":r["id"],"amount":200000,"modeled_net":3}])
    def test_no_repeat_old_positive(self):
        r=self.row();r["baseline"]["complete"]=True
        rank=[{"id":r["id"],"amount":200000,"modeled_net":2}]
        self.assertEqual(select_controls([r],rank,rank),[])
