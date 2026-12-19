"""Epoch lifecycle faults use mocked capture; pricing parity uses real artifacts in CI."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from arb import m5_refresh_epoch as epoch
from arb.continuous_source_scanner import shadow_freshness, shadow_native_scope, VALIDATED_NATIVE_POLICY
from arb.m5_fee_conversion_paths import SAFE


def mocked_capture(rpc, readiness, directory, **options):
    root = Path(directory)
    root.mkdir()
    candidate = {"id":"EC-00000", "source_slot":100, "start_mint":"A", **SAFE}
    result = dict(native_quote_policy=VALIDATED_NATIVE_POLICY,
        fee_portfolio_batch_offset=options["fee_batch_offset"],
        capture_rotation={"requested_offset":options["rotation_offset"]},
        capture_limit=options["capture_limit"], capture_seconds=options["capture_seconds"],
        pricing_seconds=options["pricing_seconds"], maximum_slot_lag=options["max_slot_lag"],
        final_observed_slot=102, source_captured=1, capture_attempts=2,
        candidate_count=9, priced_candidates=1, costed_candidates=1,
        complete_model_samples=2, costed_model_samples=2, positive_model_count=1,
        source_unattempted_candidates=7, unattempted_pricing_candidates=0,
        ranked_positive_message_fee_model=[candidate],
        slot_observations=[dict(id=candidate["id"],
            freshness=shadow_freshness(100,101,102,options["max_slot_lag"]), **SAFE)], **SAFE)
    epoch.save(root/"shadow-economic-report.json", result)
    if options.get("refresh_targets") is not None:
        result["refresh_targets"]=options["refresh_targets"]
        epoch.save(root/"shadow-economic-report.json",result)
    epoch.save(root/"economic-source-inventory.json", {"routes":[], **SAFE})
    return result


class RefreshEpochTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)/"epoch"
        self.capture = patch.object(epoch,"shadow_economic_scan",side_effect=mocked_capture).start()
        self.audit = patch.object(epoch,"audit_shadow_scan",return_value={"status":"MOCKED", **SAFE}).start()
        self.clock = patch.object(epoch.time,"time",return_value=1000).start()
        self.addCleanup(patch.stopall)

    def begin(self):
        epoch.capture("http://127.0.0.1:8899", self.root, {"hint":"MOCKED"})

    def test_epoch_does_not_publish_positive_before_independent_audit(self):
        self.begin()
        result = epoch.report(self.root,current_slot=103,now_unix=1001)
        self.assertEqual(result["current_model_candidates"], [])
        epoch.audit(self.root)
        result = epoch.report(self.root,current_slot=103,now_unix=1001)
        self.assertEqual(result["current_model_count"],1)
        self.assertFalse(result["actionable"])

    def test_current_models_require_both_slot_and_wall_time_freshness(self):
        self.begin()
        epoch.audit(self.root)
        self.assertEqual(epoch.report(self.root,now_unix=1001)["current_model_count"],0)
        self.assertEqual(epoch.report(self.root,current_slot=117,now_unix=1001)["current_model_count"],0)
        self.assertTrue(epoch.report(self.root,current_slot=103,now_unix=1060)["expired"])
        with self.assertRaises(ValueError):
            epoch.report(self.root,current_slot=101,now_unix=1001)
        with self.assertRaises(ValueError):
            epoch.report(self.root,current_slot=True,now_unix=1001)

    def test_changed_bytes_and_extra_source_artifacts_fail_closed(self):
        self.begin()
        path = self.root/"source/economic-source-inventory.json"
        original = path.read_bytes()
        path.write_bytes(original+b" ")
        with self.assertRaisesRegex(ValueError,"artifacts changed"):
            epoch.audit(self.root)
        path.write_bytes(original)
        (self.root/"source/untracked.json").write_text("{}")
        with self.assertRaisesRegex(ValueError,"artifacts changed"):
            epoch.report(self.root,now_unix=1001)

    def test_existing_epoch_is_never_overwritten_and_concurrent_writer_is_rejected(self):
        self.begin()
        with self.assertRaises(FileExistsError):
            self.begin()
        with epoch.operation(self.root):
            with self.assertRaisesRegex(RuntimeError,"another epoch"):
                epoch.audit(self.root)

    def test_failed_refresh_replaces_latest_and_preserves_committed_cursors(self):
        session = Path(self.temp.name)/"session"
        first = epoch.refresh("http://127.0.0.1:8899",session,{"hint":"MOCKED"})
        self.assertEqual(first["next_route_offset"],2)
        self.assertEqual(first["next_fee_batch_offset"],3)
        self.capture.side_effect=RuntimeError("RPC unavailable")
        with self.assertRaises(RuntimeError):
            epoch.refresh("http://127.0.0.1:8899",session,{"hint":"MOCKED"})
        self.assertEqual(epoch.load(session/"latest.json")[0]["status"],"REFRESH_FAILED")
        self.capture.side_effect=mocked_capture
        second=epoch.refresh("http://127.0.0.1:8899",session,{"hint":"MOCKED"})
        self.assertEqual(second["next_route_offset"],4)
        self.assertEqual(second["next_fee_batch_offset"],6)

    def test_unknown_native_policy_never_enters_pricing_scope(self):
        from arb.meteora_dlmm_bin_quote import active_dlmm_bin_policy
        from arb.whirlpool_ticks import active_sparse_zero_range_policy
        with self.assertRaises(ValueError):
            with shadow_native_scope("UNVERIFIED"):
                self.fail("unknown policy admitted")
        with shadow_native_scope(VALIDATED_NATIVE_POLICY):
            self.assertIsNotNone(active_dlmm_bin_policy())
            self.assertIsNotNone(active_sparse_zero_range_policy())
        self.assertIsNone(active_dlmm_bin_policy())
        self.assertIsNone(active_sparse_zero_range_policy())

    def test_selected_targets_are_bound_to_the_epoch_and_retained_across_restart(self):
        from test_m5_refresh_targets import targets
        from arb.m5_economic_campaign import refresh_target_manifest
        epoch.capture("http://127.0.0.1:8899",self.root,{},target_routes=targets())
        self.assertEqual(self.capture.call_args.kwargs["refresh_targets"],refresh_target_manifest(targets()))
        epoch.audit(self.root)
        self.assertEqual(epoch.report(self.root,now_unix=1001)["target_candidate_ids"],
                         ["EC-01069","EC-01070","EC-01071"])
        (self.root/"targets.json").write_text("{}")
        with self.assertRaisesRegex(ValueError,"selected targets changed"):
            epoch.report(self.root,now_unix=1001)

    def test_simulation_failure_preserves_source_and_retries_in_a_new_attempt(self):
        self.begin()
        epoch.audit(self.root)
        with patch("arb.m5_economic_campaign.offline", side_effect=RuntimeError("simulator unavailable")):
            with self.assertRaises(RuntimeError):
                epoch.simulate("http://127.0.0.1:8899", self.root)
        state=epoch.load(self.root/"epoch.json")[0]
        self.assertEqual(state["status"],"SIMULATION_FAILED")
        original=state["source_artifacts"]
        def completed(rpc, path, **options):
            epoch.save(Path(path)/"economic-offline-report.json", {"attempts":[]})
            return {"attempts":[],"unattempted_pricing_candidates":0,"unattempted_positive_candidates":0}
        def independently_checked(path, **options):
            proof={"independently_accepted":0, **SAFE}
            epoch.save(Path(path)/"economic-independent-audit.json", proof)
            return proof
        with patch("arb.m5_economic_campaign.offline",side_effect=completed),patch(
                "arb.m5_economic_campaign.audit_economic_campaign",side_effect=independently_checked):
            epoch.simulate("http://127.0.0.1:8899", self.root)
            epoch.audit_simulation(self.root)
        state=epoch.load(self.root/"epoch.json")[0]
        self.assertEqual(state["simulation_attempts"],2)
        self.assertEqual(state["source_artifacts"],original)
        self.assertTrue((self.root/"simulations/attempt-00001").is_dir())
        self.assertTrue((self.root/"simulations/attempt-00002").is_dir())
        (self.root/"simulations/attempt-00002/economic-offline-report.json").write_text("{}")
        with self.assertRaisesRegex(ValueError,"simulation artifacts changed"):
            epoch.report(self.root,now_unix=1001)



if __name__=="__main__":
    unittest.main()
