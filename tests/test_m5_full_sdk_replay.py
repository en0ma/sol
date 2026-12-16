"""Same integer quote equality is distinct from adaptive sample selection."""
import unittest
from unittest.mock import patch
from arb.m5_full_sdk_replay import compare_complete_amounts
from arb.m5_retained_unpriced_recovery import COMPLETE
from arb.m5_economic_campaign import BASE,SAFE


class FullSDKReplayTests(unittest.TestCase):
    def test_omitted_complete_amount_must_be_repriced_not_assumed_lost(self):
        old_sample={"amount":4375,"status":COMPLETE,"output":3,"estimated_net":-4}
        base={"amount":BASE,"status":COMPLETE,"output":10,"estimated_net":-8}
        old={"samples":[old_sample,base]}
        fixed={"samples":[base],**SAFE}
        with patch("arb.m5_full_sdk_replay.primary_economic_size_plan",return_value={"samples":[old_sample,base],**SAFE}) as quote:
            self.assertEqual(compare_complete_amounts({},old,fixed,native_policy=None),([],[],[4375]))
            self.assertIn(4375,quote.call_args.kwargs["amounts"])
        with patch("arb.m5_full_sdk_replay.primary_economic_size_plan",return_value={"samples":[{**old_sample,"output":4},base],**SAFE}):
            lost,changed,omitted=compare_complete_amounts({},old,fixed,native_policy=None)
            self.assertEqual(lost,[])
            self.assertEqual(changed[0]["amount"],4375)
            self.assertEqual(omitted,[4375])
        with patch("arb.m5_full_sdk_replay.primary_economic_size_plan",return_value={"samples":[{**old_sample,"status":"BLOCKED"},base],**SAFE}):
            self.assertEqual(compare_complete_amounts({},old,fixed,native_policy=None),([4375],[],[4375]))


if __name__=="__main__":
    unittest.main()
