import unittest
from arb.m5_replacement_capture import terminal_packets
from arb.m5_economic_continuation import FINAL_COVERAGE_POLICY
from arb.m5_economic_campaign import SAFE


class ReplacementCaptureTests(unittest.TestCase):
    def terminal(self):
        return {"policy":FINAL_COVERAGE_POLICY,"coverage_complete":True,
            "candidate_count":2,"attempted_candidates":2,"source_captured":1,
            "pricing_attempted":1,"positive_model":1,"signed_attempted":1,
            "unattempted_candidates":0,"unattempted_pricing_candidates":0,
            "unattempted_positive_candidates":0,"packet_signatures":["a","b"],
            "net_profit_verified":False,**SAFE}

    def test_completed_terminal(self):
        self.assertEqual(terminal_packets(self.terminal()),{"a","b"})

    def test_reject_partial_or_unpriced_attempts(self):
        for change in ({"coverage_complete":False},{"unattempted_candidates":1},
                       {"unattempted_pricing_candidates":1},{"signed_attempted":0},
                       {"broadcast":True},{"packet_signatures":["a","a"]}):
            with self.assertRaises(ValueError):
                terminal_packets({**self.terminal(),**change})
