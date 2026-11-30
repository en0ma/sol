"""Authenticated permissioned DLMM offline Clock gate regressions."""
import base64
import unittest
from unittest.mock import patch
from arb.dlmm_offline_clock import permissioned_dlmm_slot_requirement, align_permissioned_dlmm_clock
from arb.meteora_dlmm import DISC,SIZE,PROGRAM

POOL="3msVd34R5KxonDzyNSV5nT19UtUeJ2RF1NaQhvVPNLxL"

def fixture(*,pair_type=1,activation_type=0,activation_point=100,source_slot=200):
    raw=bytearray(SIZE)
    raw[:8]=DISC
    for i,offset in enumerate((88,120,152,184),1):
        raw[offset:offset+32]=bytes([i])*32
    raw[75]=pair_type
    raw[86]=activation_type
    raw[80:82]=(25).to_bytes(2,"little")
    raw[816:824]=activation_point.to_bytes(8,"little")
    return {"source":"READ_ONLY_MAINNET_BACKED_SURFPOOL",
            "fixture_kind":"AUTHENTICATED_FOUR_TO_SIX_HOP_SOURCE_ROUTE",
            "route_venues":["meteora_dlmm","orca","raydium_cpmm"],
            "route_pool_addresses":[POOL,"orca-pool","cpmm-pool"],
            "accounts":{POOL:{"owner":PROGRAM,"data":[base64.b64encode(raw).decode(),"base64"]}},
            "state_accounts_observed_slot":source_slot,
            "actionable":False,"live_execution_approved":False,"broadcast":False}

class OfflineClockTests(unittest.TestCase):
    def test_rejects_future_or_non_slot_permissioned_pool(self):
        with self.assertRaisesRegex(ValueError,"predates"):
            permissioned_dlmm_slot_requirement(fixture(source_slot=99))
        with self.assertRaisesRegex(ValueError,"non-slot"):
            permissioned_dlmm_slot_requirement(fixture(activation_type=1))
    def test_customizable_permissionless_source_activation(self):
        # Source artifact 15263237974, pool 3msAL8G7Kq4C9GGASVjp5F5QjpvJuBZyyXNV2nsegQUD,
        # 3H-35 / 3H-124, program error 6042. Pair type 2, activation type 0.
        source=fixture(pair_type=2,activation_point=425552357,source_slot=474950167)
        self.assertEqual(permissioned_dlmm_slot_requirement(source),
            (474950167,[{"pool":POOL,"activation_point":425552357}]))
        with self.assertRaisesRegex(ValueError,"predates"):
            permissioned_dlmm_slot_requirement(fixture(pair_type=2,
                activation_point=425552357,source_slot=425552356))
        with self.assertRaisesRegex(ValueError,"non-slot"):
            permissioned_dlmm_slot_requirement(fixture(pair_type=2,activation_type=1))

    @patch("arb.source_snapshot_manifest.verify",return_value=True)
    @patch("arb.dlmm_offline_clock.source_clock",side_effect=[
        {"slot":35,"unix_timestamp":1795867000},
        {"slot":474950167,"unix_timestamp":1912089841}])
    @patch("arb.dlmm_offline_clock.call")
    def test_customizable_slot_alignment_is_forward_only(self,rpc,clock,verify):
        source=fixture(pair_type=2,activation_point=425552357,source_slot=474950167)
        result=align_permissioned_dlmm_clock("http://127.0.0.1:8899",source)
        rpc.assert_called_once_with("http://127.0.0.1:8899","surfnet_timeTravel",
                                    [{"absoluteSlot":474950167}])
        self.assertEqual(result["offline_after"]["slot"],474950167)
        self.assertFalse(result["source_clock_timestamp_parity_claimed"])

    def test_nonpermissioned_does_not_need_alignment(self):
        self.assertEqual(permissioned_dlmm_slot_requirement(fixture(pair_type=0)),(200,[]))
    @patch("arb.source_snapshot_manifest.verify",return_value=True)
    @patch("arb.next_ten_fork_pool_probe.source_clock")
    @patch("arb.dlmm_offline_clock.call")
    def test_forward_only_and_readback(self,rpc,read_clock,verify):
        read_clock.side_effect=[{"slot":2,"unix_timestamp":1},
                                {"slot":200,"unix_timestamp":2}]
        with patch("arb.dlmm_offline_clock.source_clock",side_effect=read_clock.side_effect):
            evidence=align_permissioned_dlmm_clock("http://127.0.0.1:8899",fixture())
        rpc.assert_called_once_with("http://127.0.0.1:8899",
                                    "surfnet_timeTravel",[{"absoluteSlot":200}])
        self.assertEqual(evidence["status"],"PERMISSIONED_DLMM_SOURCE_SLOT_ALIGNMENT_VERIFIED")
        self.assertFalse(evidence["source_clock_timestamp_parity_claimed"])
    @patch("arb.source_snapshot_manifest.verify",return_value=True)
    @patch("arb.dlmm_offline_clock.source_clock",
           side_effect=[{"slot":2,"unix_timestamp":1},{"slot":3,"unix_timestamp":2}])
    @patch("arb.dlmm_offline_clock.call")
    def test_rejects_failed_clock_warp(self,rpc,read_clock,verify):
        with self.assertRaisesRegex(ValueError,"alignment failed"):
            align_permissioned_dlmm_clock("http://127.0.0.1:8899",fixture())

class ExplicitContextualClockReplayTests(unittest.TestCase):
    def test_contextual_clock_replay_binds_exact_slot_and_millisecond_request(self):
        from arb.dlmm_offline_clock import align_contextual_replay_clock,audit_contextual_replay_clock
        safe={"actionable":False,"broadcast":False,"live_execution_approved":False}
        f=fixture(source_slot=200)
        f["state_account_manifest_sha256"]="a"*64
        clock={"slot":201,"unix_timestamp":1796024292}
        pricing={"clock":clock,"source_slot":200,"same_slot_attested":False,**safe}
        with patch.dict("os.environ",{"SURFPOOL_EXPLICITLY_OFFLINE":"1","SURFPOOL_DATASOURCE_RPC_URL":""}),patch(
                "arb.dlmm_offline_clock.contextual_replay_target",return_value=pricing),patch(
                "arb.dlmm_offline_clock.source_clock",side_effect=[
                    {"slot":2,"unix_timestamp":1796026200},clock]),patch(
                "arb.dlmm_offline_clock.call") as rpc:
            claim=align_contextual_replay_clock("http://127.0.0.1:8899",f)
            rpc.assert_called_once_with("http://127.0.0.1:8899","surfnet_timeTravel",
                [{"absoluteSlotAt":{"slot":201,"timestamp":1796024292000}}])
            receipt={"contextual_clock_replay":claim,"recorded_n_leg_audit_evidence":{
                "positive_execution_clock_before":clock,"positive_execution_clock_after":clock}}
            audit=audit_contextual_replay_clock(f,receipt)
            self.assertFalse(audit["source_bank_reproduced"])
            receipt["recorded_n_leg_audit_evidence"]["positive_execution_clock_after"]={**clock,"slot":202}
            with self.assertRaisesRegex(ValueError,"not stable"):
                audit_contextual_replay_clock(f,receipt)
    def test_contextual_clock_replay_blocks_rewind_and_failed_readback(self):
        from arb.dlmm_offline_clock import align_contextual_replay_clock
        f=fixture(source_slot=200)
        f["state_account_manifest_sha256"]="a"*64
        clock={"slot":201,"unix_timestamp":100}
        with patch.dict("os.environ",{"SURFPOOL_EXPLICITLY_OFFLINE":"1","SURFPOOL_DATASOURCE_RPC_URL":""}),patch(
                "arb.dlmm_offline_clock.contextual_replay_target",return_value={"clock":clock}),patch(
                "arb.dlmm_offline_clock.source_clock",return_value={"slot":202,"unix_timestamp":100}),patch(
                "arb.dlmm_offline_clock.call") as rpc:
            with self.assertRaisesRegex(ValueError,"rewind"):
                align_contextual_replay_clock("http://127.0.0.1:8899",f)
            rpc.assert_not_called()
        with patch.dict("os.environ",{"SURFPOOL_EXPLICITLY_OFFLINE":"1","SURFPOOL_DATASOURCE_RPC_URL":"remote"}):
            with self.assertRaisesRegex(ValueError,"source-disconnected"):
                align_contextual_replay_clock("http://127.0.0.1:8899",f)

class SigningClockSelectionTests(unittest.TestCase):
    def test_late_retry_clock_is_explicit_non_aligned_scenario(self):
        from arb.dlmm_offline_clock import select_contextual_signing_clock
        from arb.m5_economic_campaign import economic_clock_selection
        f=fixture()
        pricing={"clock":{"slot":201,"unix_timestamp":100}}
        attempt={}
        after_hydration={"slot":202,"unix_timestamp":101}
        with patch.dict("os.environ",{"SURFPOOL_EXPLICITLY_OFFLINE":"1","SURFPOOL_DATASOURCE_RPC_URL":""}),patch(
                "arb.dlmm_offline_clock.contextual_replay_target",return_value=pricing),patch(
                "arb.dlmm_offline_clock.source_clock",return_value=after_hydration),patch(
                "arb.dlmm_offline_clock.align_permissioned_dlmm_clock",return_value={"status":"aligned"}) as align:
            self.assertFalse(select_contextual_signing_clock("http://127.0.0.1:8899",f,attempt,economic_clock_selection))
            self.assertEqual(attempt["clock_selection"]["offline_before_selection"],after_hydration)
            self.assertEqual(attempt["clock_selection"]["reason"],"OFFLINE_SLOT_ALREADY_AHEAD")
            align.assert_called_once_with("http://127.0.0.1:8899",f)
            with self.assertRaisesRegex(ValueError,"repeated"):
                select_contextual_signing_clock("http://127.0.0.1:8899",f,attempt,economic_clock_selection)

    def test_reachable_signing_clock_keeps_strict_replay_and_no_fallback(self):
        from arb.dlmm_offline_clock import select_contextual_signing_clock
        from arb.m5_economic_campaign import economic_clock_selection
        f=fixture()
        pricing={"clock":{"slot":201,"unix_timestamp":100}}
        attempt={}
        with patch.dict("os.environ",{"SURFPOOL_EXPLICITLY_OFFLINE":"1","SURFPOOL_DATASOURCE_RPC_URL":""}),patch(
                "arb.dlmm_offline_clock.contextual_replay_target",return_value=pricing),patch(
                "arb.dlmm_offline_clock.source_clock",return_value={"slot":200,"unix_timestamp":100}),patch(
                "arb.dlmm_offline_clock.align_permissioned_dlmm_clock") as align:
            self.assertTrue(select_contextual_signing_clock("http://127.0.0.1:8899",f,attempt,economic_clock_selection))
            self.assertEqual(attempt["clock_selection"]["reason"],"FORWARD_REACHABLE")
            align.assert_not_called()


class TimestampActivationReplayTests(unittest.TestCase):
    def test_timestamp_pool_requires_source_and_actual_clock(self):
        from arb.dlmm_offline_clock import contextual_replay_target,contextual_dlmm_activation_requirements,verify_dlmm_activation_readback
        f=fixture(pair_type=2,activation_type=1,activation_point=1787586095,source_slot=475915367)
        pricing={"clock":{"slot":475915368,"unix_timestamp":1796075519}}
        with patch("arb.source_snapshot_manifest.verify"),patch(
                "arb.next_ten_fork_pool_probe.contextual_pricing_clock",return_value=pricing):
            self.assertEqual(contextual_replay_target(f),pricing)
            req=contextual_dlmm_activation_requirements(f,pricing)
            self.assertEqual(req,[{"pool":POOL,"activation_type":1,"activation_point":1787586095}])
            self.assertTrue(verify_dlmm_activation_readback(req,pricing["clock"]))
            with self.assertRaisesRegex(ValueError,"predates activation"):
                verify_dlmm_activation_readback(req,{"slot":475915369,"unix_timestamp":1787586094})
        with patch("arb.source_snapshot_manifest.verify"),patch(
                "arb.next_ten_fork_pool_probe.contextual_pricing_clock",
                return_value={"clock":{"slot":475915368,"unix_timestamp":1787586094}}):
            with self.assertRaisesRegex(ValueError,"predates"):
                contextual_replay_target(f)
    def test_timestamp_activation_does_not_bypass_disabled_status(self):
        from arb.dlmm_offline_clock import contextual_dlmm_activation_requirements
        f=fixture(pair_type=2,activation_type=1,activation_point=100)
        raw=bytearray(base64.b64decode(f["accounts"][POOL]["data"][0]))
        raw[82]=1
        f["accounts"][POOL]["data"][0]=base64.b64encode(raw).decode()
        with self.assertRaisesRegex(ValueError,"disabled"):
            contextual_dlmm_activation_requirements(f,{"clock":{"slot":201,"unix_timestamp":200}})

if __name__=="__main__":
    unittest.main()
