import unittest
from arb.m5_replacement_preflight import add_disjoint,bind_active_terminal,INITIAL_COUNTS,CURRENT_SHA,CURRENT_QUEUE_SHA
from arb.m5_economic_continuation import FINAL_COVERAGE_POLICY
from arb.m5_economic_campaign import SAFE

class PreflightTests(unittest.TestCase):
    def initial(self):
        return {**INITIAL_COUNTS,"packet_signatures":["a","b"]}
    def terminal(self):
        return {**INITIAL_COUNTS,"policy":FINAL_COVERAGE_POLICY,"coverage_complete":True,
            "attempted_candidates":3305,"source_captured":3270,"source_capture_blocked":35,
            "pricing_attempted":3270,"unattempted_candidates":0,
            "parent_source_inventory_sha256":CURRENT_SHA["economic-source-inventory.json"],
            "parent_candidate_inventory_sha256":CURRENT_QUEUE_SHA,
            "packet_signatures":["a","b","c"],"distinct_audited_packets":3,
            "net_profit_verified":False,**SAFE}
    def test_active_terminal_extends_prefix(self):
        self.assertEqual(bind_active_terminal(self.terminal(),self.initial(),{"history"}),{"a","b","c","history"})
    def test_wrong_queue_missing_prefix_or_regression(self):
        for update in ({"parent_candidate_inventory_sha256":"wrong"},
            {"packet_signatures":["b","c"],"distinct_audited_packets":2},
            {"complete_model":232},{"unattempted_candidates":1},{"source_capture_blocked":36}):
            with self.assertRaises(ValueError):
                bind_active_terminal({**self.terminal(),**update},self.initial(),{"history"})
    def test_cross_campaign_collision(self):
        with self.assertRaises(ValueError):
            bind_active_terminal(self.terminal(),self.initial(),{"a"})
        with self.assertRaises(ValueError):
            add_disjoint(set(),["a","a"],label="duplicate")
