import unittest
from unittest.mock import patch
from arb.m5_offline_candidate_fork import POLICY,SAFE,audit_fork_attempt,fresh_candidate_fork


class OfflineCandidateForkTests(unittest.TestCase):
    def test_unsafe_environment_and_occupied_port_block_before_launch(self):
        with patch.dict("os.environ",{"SURFPOOL_EXPLICITLY_OFFLINE":"1","SURFPOOL_DATASOURCE_RPC_URL":"secret"}):
            with self.assertRaises(ValueError):
                with fresh_candidate_fork("http://127.0.0.1:8899","EC-00001","unused"):pass
        with patch.dict("os.environ",{"SURFPOOL_EXPLICITLY_OFFLINE":"1","SURFPOOL_DATASOURCE_RPC_URL":""}),patch(
                "arb.m5_offline_candidate_fork.port_open",return_value=True):
            with self.assertRaisesRegex(RuntimeError,"occupied"):
                with fresh_candidate_fork("http://127.0.0.1:8899","EC-00001","unused"):pass

    def test_audit_disallows_reused_container_and_nonaligned_acceptance(self):
        from arb.m5_economic_campaign import ECONOMIC_CLOCK_POLICY
        target={"clock":{"slot":100,"unix_timestamp":500}}
        before={"slot":10,"unix_timestamp":490}
        attempt={"id":"EC-00001","status":"INDEPENDENT_SIGNED_ROLLBACK_ACCEPTED",
            "isolated_signing_fork":{"policy":POLICY,"candidate_id":"EC-00001",
                "container_id":"a"*64,"initial_clock":before,"source_rpc_configured":False,
                "independent_svm_replay":False,**SAFE},
            "clock_selection":{"policy":ECONOMIC_CLOCK_POLICY,"source_pricing_clock":target,
                "offline_before_selection":before,"use_contextual_replay":True,
                "reason":"FORWARD_REACHABLE","source_bank_reproduced":False,**SAFE}}
        with patch("arb.dlmm_offline_clock.contextual_replay_target",return_value=target):
            seen=set();audit_fork_attempt(attempt,{},seen)
            self.assertEqual(seen,{"a"*64})
            with self.assertRaises(ValueError):audit_fork_attempt(attempt,{},seen)
            attempt["clock_selection"]["use_contextual_replay"]=False
            with self.assertRaises(ValueError):audit_fork_attempt(attempt,{},set())
