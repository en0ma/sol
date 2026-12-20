"""Loop/queue faults use mocked capture; Actions separately verifies real sources."""
from copy import deepcopy
from contextlib import contextmanager
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from arb import m5_refresh_epoch as epoch
from arb.m5_costed_watchlist import build
from arb.m5_fee_conversion_paths import SAFE
from arb.m5_seven_venue_route_scan import ORDER
from arb.continuous_source_scanner import shadow_freshness,VALIDATED_NATIVE_POLICY
from arb.rpc import SOURCE_READ_POLICY


def inputs(count=3):
    rows=[];records={v:[] for v in ORDER}
    for i in range(count):
        row=dict(id=f"EC-{i:05d}",hops=2,start_mint="A",legs=[
            dict(venue="orca",pool=f"p{i}",input="A",output="B"),
            dict(venue="raydium_cpmm",pool=f"q{i}",input="B",output="A")],**SAFE)
        proof=dict(campaign="MOCKED",candidate_id=row["id"],source_slot=1,costed_model=True,
            evidence_sha256="a"*64,fixture_sha256="b"*64,manifest_sha256="c"*64)
        rows.append((row,proof))
        for l in row["legs"]:
            records[l["venue"]].append(dict(venue=l["venue"],pool=l["pool"],mints=[l["input"],l["output"]],
                slot=1,authenticated=True,**SAFE))
    return build(rows),dict(source="READ_ONLY_MAINNET_BACKED_SURFPOOL",source_pool_count_limit=None,
        source_pool_per_venue_limit=None,authenticated_pools=records,**SAFE)


class CostedWatchLoopTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)/"watch"
        self.catalog,self.hints=inputs()
        self.slot=102;self.calls=0;self.positive=False;self.uncosted=False;self.fail=False
        self.clock=patch.object(epoch.time,"time",return_value=1000).start()
        self.capture=patch.object(epoch,"shadow_economic_scan",side_effect=self.source).start()
        patch.object(epoch,"audit_shadow_scan",return_value={"status":"MOCKED",**SAFE}).start()
        patch.object(epoch,"audit_series",side_effect=self.series).start()
        patch("arb.continuous_source_scanner.observed_source_slot",side_effect=lambda rpc:self.slot).start()
        patch("arb.rpc.source_read_scope",side_effect=self.read_scope).start()
        self.addCleanup(patch.stopall)

    @contextmanager
    def read_scope(self,rpc,**options):
        self.read_proof=dict(policy=SOURCE_READ_POLICY,methods={},context_slots=[],slot_observations=[],
            local_account_cache_used=False,cryptographic_source_attestation=False)
        yield self.read_proof

    def source(self,rpc,readiness,directory,**options):
        self.calls+=1
        if self.fail:raise RuntimeError("MOCKED missing RPC")
        root=Path(directory);root.mkdir()
        targets=options["refresh_targets"]
        selected=targets["candidate_routes"][options["rotation_offset"]%len(targets["candidate_routes"])]
        row=deepcopy(selected);row.update(id="EC-00000",status="SOURCE_CAPTURED",source_slot=100+self.calls*10,
            fixture_sha256="b"*64,manifest_sha256="c"*64)
        self.slot=row["source_slot"]+2
        self.read_proof.update(methods={"getMultipleAccounts":1,"getSlot":3},
            context_slots=[row["source_slot"]],slot_observations=[self.slot])
        sample=dict(status="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY",amount=100,output=110 if self.positive else 90,
            gross=10 if self.positive else -10,estimated_message_fee=None if self.uncosted else 5,
            estimated_net=None if self.uncosted else 5 if self.positive else -15,**SAFE)
        priced={**row,"size_plan":{"samples":[sample]}}
        candidate=dict(id=row["id"],source_slot=row["source_slot"],start_mint="A",modeled_net=5,**SAFE)
        result=dict(native_quote_policy=VALIDATED_NATIVE_POLICY,refresh_targets=targets,
            fee_portfolio_batch_offset=options["fee_batch_offset"],capture_rotation={"requested_offset":options["rotation_offset"]},
            capture_limit=options["capture_limit"],capture_seconds=options["capture_seconds"],
            pricing_seconds=options["pricing_seconds"],maximum_slot_lag=options["max_slot_lag"],
            final_observed_slot=self.slot,source_captured=1,capture_attempts=1,candidate_count=len(targets["candidate_routes"]),
            priced_candidates=1,costed_candidates=int(not self.uncosted),complete_model_samples=1,
            costed_model_samples=int(not self.uncosted),positive_model_count=int(self.positive and not self.uncosted),
            source_unattempted_candidates=len(targets["candidate_routes"])-1,unattempted_pricing_candidates=0,
            ranked_positive_message_fee_model=[candidate] if self.positive and not self.uncosted else [],
            pricing_rows=[priced],slot_observations=[dict(id=row["id"],freshness=shadow_freshness(
                row["source_slot"],row["source_slot"]+1,self.slot,options["max_slot_lag"]),**SAFE)],**SAFE)
        epoch.save(root/"shadow-economic-report.json",result)
        epoch.save(root/"economic-source-inventory.json",dict(routes=[row],refresh_targets=targets,**SAFE))
        return result

    def series(self,directory):
        session=epoch.load(Path(directory)/"session.json")[0];n=len(session["epoch_folders"])
        return {"totals":dict(capture_attempts=n,source_captured=n,captured_fee_paths=0,
            complete_model_samples=n,costed_model_samples=n,positive_model_count=n if self.positive else 0)}

    def run_watch(self,**kwargs):
        return epoch.watch("http://127.0.0.1:8899",self.root,self.catalog,self.hints,**kwargs)

    def test_resume_advances_without_discarding_negative_or_uncosted_routes(self):
        first=self.run_watch(max_epochs=1)
        self.assertEqual(first["distinct_attempted_variants"],1)
        self.assertEqual(first["unattempted_watchlist_variants"],2)
        self.uncosted=True
        second=self.run_watch(max_epochs=2)
        self.assertEqual(second["distinct_attempted_variants"],3)
        self.assertEqual(second["historical_start_variants"],3)
        self.assertEqual(second["latest_costed_model_variants"],1)
        self.assertEqual(second["completed_attempt_passes"],1)
        self.assertEqual([c.kwargs["rotation_offset"] for c in self.capture.call_args_list],[0,1,2])
        third=self.run_watch(max_epochs=1)
        self.assertEqual(third["distinct_attempted_variants"],3)
        self.assertEqual(third["totals"]["capture_attempts"],4)

    def test_failed_source_does_not_skip_cursor_and_failure_limit_stops_loop(self):
        self.run_watch()
        self.fail=True
        with self.assertRaisesRegex(RuntimeError,"consecutive"):
            self.run_watch(max_epochs=10,failure_limit=2)
        self.assertEqual(epoch.load(self.root/"session.json")[0]["route_offset"],1)
        self.fail=False
        result=self.run_watch()
        self.assertEqual(result["distinct_attempted_variants"],2)
        self.assertEqual(result["source_failures"],2)

    def test_changed_catalog_and_concurrent_watch_are_rejected_before_source(self):
        self.run_watch()
        before=self.calls
        changed=deepcopy(self.catalog);changed["cycles"][0]["start_variants"][0]["evidence"][0]["source_slot"]+=1
        with self.assertRaisesRegex(ValueError,"inputs changed"):
            epoch.watch("http://127.0.0.1:8899",self.root,changed,self.hints)
        with epoch.operation(self.root/"watch-control"):
            with self.assertRaisesRegex(RuntimeError,"another epoch"):
                self.run_watch()
        self.assertEqual(before,self.calls)

    def test_capture_batch_contract_cannot_change_within_a_session(self):
        self.run_watch(capture_limit=2)
        before=self.calls
        with self.assertRaisesRegex(ValueError,"refresh configuration changed"):
            self.run_watch(capture_limit=1)
        self.assertEqual(before,self.calls)
        summary=epoch.audit_watch(self.root)
        self.assertEqual(summary["refresh_config"]["capture_limit"],2)

    def test_audit_rejects_epoch_with_a_different_batch_contract(self):
        self.run_watch(capture_limit=2)
        folder=self.root/epoch.load(self.root/"session.json")[0]["latest_epoch"]
        state=epoch.load(folder/"epoch.json")[0]
        state["config"]["capture_limit"]=1
        epoch.save(folder/"epoch.json",state)
        with self.assertRaisesRegex(ValueError,"refresh configuration differs"):
            epoch.audit_watch(self.root)

    def test_interrupted_uncommitted_capture_is_retained_and_cursor_retried(self):
        self.run_watch()
        orphan=self.root/("epoch-"+"a"*32);orphan.mkdir()
        epoch.save(orphan/"epoch.json",dict(policy=epoch.POLICY,status="CAPTURING",epoch_id="a"*32,**SAFE))
        (orphan/"partial-source.json").write_text('{"incomplete":true}')
        result=self.run_watch()
        self.assertEqual(result["recovered_interrupted_epochs"],1)
        self.assertEqual(epoch.load(orphan/"epoch.json")[0]["status"],"CAPTURE_FAILED")
        self.assertTrue((orphan/"partial-source.json").exists())
        self.assertEqual(self.capture.call_args.kwargs["rotation_offset"],1)

    def test_only_fresh_audited_positive_creates_queue_and_tampering_fails(self):
        self.positive=True
        result=self.run_watch()
        self.assertEqual(result["unconsumed_handoff_epochs"],1)
        path=next((self.root/"handoffs").glob("*.json"))
        request=epoch.verify_handoff(self.root,path)
        self.assertFalse(request["actionable"])
        request["candidates"][0]["model"]["modeled_net"]+=1
        epoch.save(path,request)
        with self.assertRaisesRegex(ValueError,"binding changed"):
            epoch.verify_handoff(self.root,path)

    def test_stale_positive_does_not_create_handoff(self):
        self.positive=True
        with patch("arb.continuous_source_scanner.observed_source_slot",side_effect=lambda rpc:self.slot+100):
            self.run_watch()
        self.assertEqual(list((self.root/"handoffs").glob("*.json")),[])

    def test_missing_or_mutated_upstream_provenance_blocks_watch_audit(self):
        self.run_watch()
        folder=self.root/epoch.load(self.root/"session.json")[0]["latest_epoch"]
        proof=epoch.load(folder/"source-read-proof.json")[0]
        proof["local_account_cache_used"]=True;epoch.save(folder/"source-read-proof.json",proof)
        with self.assertRaisesRegex(ValueError,"provenance changed"):
            epoch.report(folder)
        state=epoch.load(folder/"epoch.json")[0];state.pop("source_read_proof_sha256")
        epoch.save(folder/"epoch.json",state)
        with self.assertRaisesRegex(ValueError,"lacks upstream"):
            epoch.audit_watch(self.root)

    def test_consumer_is_offline_idempotent_and_reopens_acknowledgement(self):
        self.positive=True;self.run_watch()
        proof=dict(status="MOCKED",signed_attempts=0,independently_accepted=0,**SAFE)
        with patch.dict(epoch.os.environ,{"SURFPOOL_EXPLICITLY_OFFLINE":"1","SURFPOOL_DATASOURCE_RPC_URL":""}),patch.object(
                epoch,"simulate",return_value=proof) as simulate,patch.object(epoch,"audit_simulation",return_value=proof):
            first=epoch.simulate_handoffs("http://127.0.0.1:8899",self.root)
            second=epoch.simulate_handoffs("http://127.0.0.1:8899",self.root)
            self.assertEqual(first,second);self.assertEqual(first["consumed_epochs"],1)
            simulate.assert_called_once()
            ack=next((self.root/"handoff-results").glob("*.json"))
            value=epoch.load(ack)[0];value["independently_accepted"]=1;epoch.save(ack,value)
            with self.assertRaisesRegex(ValueError,"receipt"):
                epoch.audit_handoff_result(self.root,self.root/"handoffs"/ack.name)
        with patch.dict(epoch.os.environ,{"SURFPOOL_EXPLICITLY_OFFLINE":"0"}):
            with self.assertRaisesRegex(ValueError,"isolated"):
                epoch.simulate_handoffs("http://127.0.0.1:8899",self.root)


if __name__=="__main__":unittest.main()
