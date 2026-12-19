"""Real retained-source regression; downloads and SDK are supplied by Actions."""
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch


@unittest.skipUnless(os.environ.get("M5_REFRESH_SOURCE"), "retained source artifacts not selected")
class RetainedRefreshTests(unittest.TestCase):
    def test_source_native_and_independent_offline_replay_preserves_all_samples(self):
        from arb.m5_economic_campaign import (
            offline, audit_economic_campaign, primary_identity, UNPRICED_RECOVERY_POLICY,
        )
        from arb.m5_source_indicative_route_chain import FRESH_PUMP_FLAT_NATIVE_POLICY
        from arb.meteora_dlmm_bin_quote import SDK_ZERO_OUTPUT_STEP_POLICY
        from arb.whirlpool_ticks import SPARSE_ZERO_RANGE_POLICY
        bound=Path(os.environ["M5_REFRESH_BOUND"])
        expected=json.loads(Path(os.environ["M5_REFRESH_EXPECTED"]).read_bytes())
        controls=[r for folder in ("latest","current")
            for r in json.loads((bound/folder/"three-hop-inventory.json").read_bytes())["routes"]]
        controls=list({primary_identity(r):r for r in controls}.values())
        self.assertEqual(len(controls),218)
        with tempfile.TemporaryDirectory() as td,patch.dict(os.environ,{
                "SURFPOOL_EXPLICITLY_OFFLINE":"1","SURFPOOL_DATASOURCE_RPC_URL":""}):
            root=Path(td)/"source"
            shutil.copytree(os.environ["M5_REFRESH_SOURCE"],root)
            result=offline("http://127.0.0.1:8899",root,primary_rows=controls,isolated_signing=True,
                native_pricing_policy=FRESH_PUMP_FLAT_NATIVE_POLICY,
                capacity_refinement=UNPRICED_RECOVERY_POLICY,
                dlmm_bin_policy=SDK_ZERO_OUTPUT_STEP_POLICY,orca_sparse_policy=SPARSE_ZERO_RANGE_POLICY)
            audit=audit_economic_campaign(root,primary_rows=controls)
            self.assertEqual(result["source_captured"],3)
            self.assertEqual(result["complete_model_samples"],14)
            self.assertEqual(result["costed_model_samples"],0)
            self.assertEqual(result["positive_modeled_candidates"],0)
            self.assertEqual(audit["signed_attempts"],0)
            self.assertEqual(audit["captured_fixtures_rechecked"],3)
            fields=("amount","status","output","gross","estimated_message_fee","estimated_net")
            for old,new in zip(expected["pricing_rows"],result["pricing_rows"]):
                self.assertEqual(old["fixture_sha256"],new["fixture_sha256"])
                self.assertEqual(old["source_slot"],new["source_slot"])
                self.assertEqual([[s[k] for k in fields] for s in old["size_plan"]["samples"]],
                                 [[s[k] for k in fields] for s in new["size_plan"]["samples"]])


if __name__=="__main__":
    unittest.main()
