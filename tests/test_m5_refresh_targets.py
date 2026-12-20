"""Target selection and capture scheduling tests use synthetic topology only."""
from copy import deepcopy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from arb.m5_economic_campaign import (
    SAFE,REFRESH_TARGET_POLICY,candidate_manifest,refresh_target_manifest,
    validate_refresh_targets,validate_candidate_manifest,rotate_shadow_candidates,prepare,
)
from arb.m5_economic_continuation import validate_route_pool_topology
from arb.m5_seven_venue_route_scan import ORDER
from arb import m5_refresh_epoch as epoch
import arb.m5_four_to_six_source_capture


def targets():
    return [{"id":f"EC-{index+1069:05d}","hops":2,"start_mint":"A","legs":[
        {"venue":"raydium_cpmm","pool":f"p{index}","input":"A","output":"B"},
        {"venue":"orca","pool":f"q{index}","input":"B","output":"A"}],**SAFE}
        for index in range(3)]


def source(plan,offset):
    rows,rotation=rotate_shadow_candidates(plan["candidate_routes"],offset)
    rows,checksum=candidate_manifest(rows)
    return {"candidate_routes":rows,"candidate_count":len(rows),"candidate_inventory_sha256":checksum,
        "refresh_targets":plan,"routes":[],"search":{
            "capture_order":REFRESH_TARGET_POLICY,"primary_routes_excluded":0,
            "shadow_capture_rotation":rotation,
            "per_length":{str(h):{"routes":sum(r["hops"]==h for r in rows)} for h in range(2,7)}},**SAFE}


class RefreshTargetTests(unittest.TestCase):
    def test_large_watchlist_retains_negative_routes_and_keeps_capture_batch_bounded(self):
        watch=[]
        for i in range(2501):
            row=targets()[0]
            row.update(id=f"EC-{i:05d}",gross=-i,estimated_net=-i-5000)
            row["legs"][0]["pool"]=f"p{i}"
            row["legs"][1]["pool"]=f"q{i}"
            watch.append(row)
        plan=refresh_target_manifest(watch)
        self.assertEqual(len(validate_refresh_targets(plan)),2501)
        observed=set()
        for offset in range(0,2501,200):
            batch,_=rotate_shadow_candidates(plan["candidate_routes"],offset)
            admitted=batch[:200]
            self.assertLessEqual(len(admitted),200)
            observed.update(r["legs"][0]["pool"] for r in admitted)
        self.assertEqual(observed,{f"p{i}" for i in range(2501)})
        for row in watch:row.update(gross=1,estimated_net=1)
        self.assertEqual(plan,refresh_target_manifest(watch))
        with tempfile.TemporaryDirectory() as td,patch.object(epoch,"shadow_economic_scan") as scanner:
            with self.assertRaises(ValueError):
                epoch.capture("http://127.0.0.1:8899",Path(td)/"epoch",{},capture_limit=201)
            scanner.assert_not_called()

    @unittest.skipUnless(os.environ.get("M5_STANDING_ROUTE_PROGRESS"),"cumulative route evidence not selected")
    def test_full_primary_modeled_population_is_admitted_without_profit_filter(self):
        progress=json.loads(Path(os.environ["M5_STANDING_ROUTE_PROGRESS"]).read_bytes())
        source=json.loads((Path(os.environ["M5_FEE_PAGE_HINTS"])/"economic-source-inventory.json").read_bytes())
        self.assertEqual(source["candidate_inventory_sha256"],progress["parent_candidate_inventory_sha256"])
        complete={r["id"] for r in progress["attempts"] if r["complete_model"] is True}
        watch=[r for r in source["candidate_routes"] if r["id"] in complete]
        self.assertEqual(len(watch),2255)
        plan=refresh_target_manifest(watch)
        self.assertEqual(len(validate_refresh_targets(plan)),2255)
        self.assertEqual(set(plan["source_candidate_ids"]),complete)
        negative={r["id"] for r in progress["attempts"] if r["costed_model"] is True and r["positive_model"] is False}
        self.assertEqual(len(negative),2086)
        self.assertTrue(negative<=set(plan["source_candidate_ids"]))

    def test_manifest_preserves_source_ids_and_rejects_empty_or_duplicated_targets(self):
        selected=refresh_target_manifest(targets())
        self.assertEqual(selected["source_candidate_ids"],["EC-01069","EC-01070","EC-01071"])
        self.assertEqual([r["id"] for r in validate_refresh_targets(selected)],
                         ["EC-00000","EC-00001","EC-00002"])
        for bad in ([],[targets()[0],targets()[0]]):
            with self.assertRaises(ValueError):refresh_target_manifest(bad)
        changed=deepcopy(selected);changed["source_candidate_ids"][1]=changed["source_candidate_ids"][0]
        with self.assertRaises(ValueError):validate_refresh_targets(changed)

    def test_rotated_source_must_match_the_selected_pool_directions(self):
        selected=refresh_target_manifest(targets())
        for offset in (0,1,3,6):
            inventory=source(selected,offset)
            validate_candidate_manifest(inventory,[])
            changed=deepcopy(inventory)
            changed["refresh_targets"]["candidate_routes"][0]["legs"][0]["pool"]="substituted"
            with self.assertRaises(ValueError):validate_candidate_manifest(changed,[])
        inventory=source(selected,1)
        inventory["search"]["shadow_capture_rotation"]["requested_offset"]=0
        with self.assertRaises(ValueError):validate_candidate_manifest(inventory,[])

    def test_selected_route_uses_existing_pool_topology_guard(self):
        rows=refresh_target_manifest(targets())["candidate_routes"]
        pools=[dict(venue=l["venue"],address=l["pool"],mints=[l["input"],l["output"]])
               for r in rows for l in r["legs"]]
        admitted=validate_route_pool_topology(rows,pools,[])
        self.assertEqual(admitted,rows)
        admitted[0]["legs"][0]["pool"]="mutated"
        self.assertNotEqual(admitted,rows)
        pools[0]["mints"]=["A","C"]
        with self.assertRaises(ValueError):validate_route_pool_topology(rows,pools,[])

    def test_prepare_refreshes_selected_targets_without_graph_resampling(self):
        selected=refresh_target_manifest(targets())
        records={v:[] for v in ORDER}
        for route in targets():
            for leg in route["legs"]:
                records[leg["venue"]].append(dict(venue=leg["venue"],pool=leg["pool"],
                    mints=[leg["input"],leg["output"]],authenticated=True,slot=100,**SAFE))
        readiness=dict(source="READ_ONLY_MAINNET_BACKED_SURFPOOL",source_pool_count_limit=None,
                       authenticated_pools=records,**SAFE)
        captured=[]
        def mocked_capture(fn,rpc,graph,index,path,**options):
            Path(path).write_text(json.dumps({"state_account_manifest_sha256":"a"*64,
                "programdata_fresh_read_evidence":{"policy":"FRESH_ELF_SIZE_HINT_BATCH_V1"}}))
            return {"source_slot":200+index}
        with tempfile.TemporaryDirectory() as td,patch("arb.opportunity_graph.cycles",
                side_effect=AssertionError("selected targets must not be resampled")),patch(
                "arb.m5_four_to_six_source_capture.capture_with_context_refresh",side_effect=mocked_capture):
            result=prepare("http://127.0.0.1:8899",td,readiness,[],workers=1,
                seconds=60,capture_limit=3,on_captured=captured.append,shadow_rotation_offset=3,
                refresh_targets=selected)
            self.assertEqual(result["source_captured"],3)
            self.assertEqual(result["refresh_targets"],selected)
            self.assertEqual([r["legs"] for r in captured],[r["legs"] for r in selected["candidate_routes"]])
            validate_candidate_manifest(result,[])

    def test_changed_target_session_is_rejected_before_capture(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            epoch.save(root/"session.json",dict(policy=epoch.POLICY,target_selection_sha256="old",
                route_offset=0,fee_batch_offset=0,**SAFE))
            with patch.object(epoch,"capture") as capture:
                with self.assertRaisesRegex(ValueError,"target set changed"):
                    epoch.refresh("http://127.0.0.1:8899",root,{},target_routes=targets())
                capture.assert_not_called()

    def test_series_requires_newer_source_slots_for_repeated_targets(self):
        selected=refresh_target_manifest(targets())
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            for index,slot in enumerate((100,110)):
                folder=root/f"epoch-{index}"; (folder/"source").mkdir(parents=True)
                row={**selected["candidate_routes"][0],"status":"SOURCE_CAPTURED","source_slot":slot}
                epoch.save(folder/"source/economic-source-inventory.json",{
                    "refresh_targets":selected,"routes":[row],"candidate_count":3,"unattempted_candidates":2})
                epoch.save(folder/"epoch.json",dict(policy=epoch.POLICY,status="AUDITED",
                    started_unix=1000+index,epoch_id=str(index),config={"fee_batch_offset":3*index},**SAFE))
            epoch.save(root/"session.json",dict(policy=epoch.POLICY,latest_epoch="epoch-1",
                epoch_folders=["epoch-0","epoch-1"],
                target_selection_sha256=epoch.digest(json.dumps(selected,sort_keys=True).encode()),**SAFE))
            summary=dict(costed_candidates=1,complete_model_samples=2,costed_model_samples=2,positive_model_count=0)
            with patch.object(epoch,"audit"),patch.object(epoch,"report",return_value=summary),patch(
                    "arb.m5_economic_campaign.validate_source_inventory",side_effect=lambda s:s["routes"]),patch(
                    "arb.m5_economic_campaign._fixture",return_value={}):
                proof=epoch.audit_series(root)
                self.assertEqual(proof["audited_epochs"],2)
                self.assertEqual(proof["totals"]["capture_attempts"],2)
                path=root/"epoch-1/source/economic-source-inventory.json"
                stale=epoch.load(path)[0];stale["routes"][0]["source_slot"]=100
                epoch.save(path,stale)
                with self.assertRaisesRegex(ValueError,"did not advance"):
                    epoch.audit_series(root)

    def test_failed_route_capture_leaves_planned_fee_paths_unattempted(self):
        selected=refresh_target_manifest(targets())
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);folder=root/"epoch-0";(folder/"source").mkdir(parents=True)
            row={**selected["candidate_routes"][0],"status":"CAPTURE_BLOCKED",
                "fee_conversion_path_candidates":{"paths":[{"legs":[{
                    "venue":"orca","pool":"fee","input":"WSOL","output":"A"}]}]}}
            epoch.save(folder/"source/economic-source-inventory.json",dict(
                refresh_targets=selected,routes=[row],candidate_count=3,unattempted_candidates=2))
            epoch.save(folder/"epoch.json",dict(policy=epoch.POLICY,status="AUDITED",
                epoch_id="0",config={"fee_batch_offset":0},**SAFE))
            epoch.save(root/"session.json",dict(policy=epoch.POLICY,latest_epoch="epoch-0",
                epoch_folders=["epoch-0"],target_selection_sha256=epoch.digest(
                    json.dumps(selected,sort_keys=True).encode()),**SAFE))
            summary=dict(costed_candidates=0,complete_model_samples=0,costed_model_samples=0,positive_model_count=0)
            with patch.object(epoch,"audit"),patch.object(epoch,"report",return_value=summary),patch(
                    "arb.m5_economic_campaign.validate_source_inventory",return_value=[]),patch(
                    "arb.m5_economic_campaign._fixture") as fixture:
                result=epoch.audit_series(root)
                target=result["targets"][0]
                self.assertEqual(target["sampled_fee_paths"],1)
                self.assertEqual(target["distinct_captured_fee_paths"],0)
                self.assertEqual(target["unattempted_fee_paths"],1)
                self.assertEqual(target["fee_capture_coverage_status"],"PARTIAL_SAMPLED_SOURCE_CAPTURE")
                fixture.assert_not_called()


if __name__=="__main__":
    unittest.main()
