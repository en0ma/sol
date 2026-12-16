"""Contiguous economic queue continuation without real RPC or signatures."""
import hashlib
import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from arb.m5_economic_campaign import SAFE,candidate_manifest,pricing_coverage
from arb.m5_economic_continuation import (
    initial_progress,advance_progress,plan_window,validate_progress,validate_window_pool_topology,
    window_search_metadata,raw_digest,resolve_previous_progress)


def route(index):
    return {"hops":2,"start_mint":"A","legs":[
        {"venue":"raydium_cpmm","pool":"p%d"%index,"input":"A","output":"B"},
        {"venue":"orca","pool":"q%d"%index,"input":"B","output":"A"}],**SAFE}


def source(routes,attempted,*,window=None):
    rows,digest=candidate_manifest(routes)
    attempts=[]
    for i,row in enumerate(rows[:attempted]):
        attempts.append({**row,"status":"SOURCE_CAPTURED" if i%2==0 else "SOURCE_CAPTURE_BLOCKED",
            **({"source_slot":42+i,"fixture_sha256":"a"*64,"manifest_sha256":"b"*64} if i%2==0 else {})})
    return {"status":"ECONOMIC_SOURCE_RESEARCH_ONLY","excluded_from_primary_inventory":True,
        "candidate_count":len(rows),"candidate_routes":rows,"candidate_inventory_sha256":digest,
        "search":window_search_metadata(window,[]) if window else {
            "per_length":{str(h):{"routes":sum(r["hops"]==h for r in rows)} for h in range(2,7)},
            "primary_routes_excluded":0},
        "routes":attempts,"unattempted_candidates":len(rows)-len(attempts),
        "source_captured":sum(r["status"]=="SOURCE_CAPTURED" for r in attempts),
        "stop_reason":"CANDIDATES_EXHAUSTED" if len(rows)==len(attempts) else "TIME_BUDGET_REACHED",
        **({"continuation_window":window} if window else {}),**SAFE}


def artifact_set(root,inventory,*,price_all=True):
    root.mkdir()
    src=root/"economic-source-inventory.json";src.write_text(json.dumps(inventory))
    captured=[r for r in inventory["routes"] if r["status"]=="SOURCE_CAPTURED"]
    priced=[{**r,"size_plan":None,"pricing_error_class":"RuntimeError","net_profit_verified":False}
        for r in captured] if price_all else []
    report={"status":"ECONOMIC_CAMPAIGN_OFFLINE_RESEARCH_ONLY","source_inventory_sha256":raw_digest(src),
        "candidate_inventory_sha256":inventory["candidate_inventory_sha256"],"primary_exclusion_rechecked":True,
        "pricing_rows":priced,"ranked_positive":[],"attempts":[],"positive_modeled_candidates":0,
        "unattempted_positive_candidates":0,"independently_accepted":0,
        "packet_signatures":[],"rejected_packet_signatures":[],"rejected_prefix_packet_signatures":[],
        "net_profit_verified":False,**pricing_coverage(captured,priced),**SAFE}
    rp=root/"economic-offline-report.json";rp.write_text(json.dumps(report))
    audit={"status":"ECONOMIC_CAMPAIGN_ARTIFACTS_INDEPENDENTLY_RECHECKED",
        "source_inventory_sha256":raw_digest(src),"offline_report_sha256":raw_digest(rp),
        "candidate_inventory_sha256":inventory["candidate_inventory_sha256"],
        "captured_fixtures_rechecked":len(captured),"positive_modeled_candidates":0,
        "signed_attempts":0,"independently_accepted":0,"accepted":[],
        "packet_signatures":[],"rejected_packet_signatures":[],"rejected_prefix_packet_signatures":[],
        "independent_svm_replay":False,"net_profit_verified":False,**SAFE}
    ap=root/"economic-independent-audit.json";ap.write_text(json.dumps(audit))
    return src,rp,ap


class EconomicContinuationTests(unittest.TestCase):
    def test_partial_window_advances_actual_offset_not_planned_endpoint(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);original=source([route(i) for i in range(9)],3)
            baseline=artifact_set(root/"base",original)
            initial=initial_progress(*baseline,[])
            self.assertEqual(initial["next_candidate_offset"],3)
            window=plan_window(original,initial,base_sha256=raw_digest(baseline[0]),max_routes=4)
            self.assertEqual(window["global_candidate_ids"],["EC-00003","EC-00004","EC-00005","EC-00006"])
            self.assertEqual(window["candidate_routes"][0]["id"],"EC-00000")
            local=artifact_set(root/"part",source(window["candidate_routes"],2,window=window))
            next_progress=advance_progress(baseline[0],initial,*local,[],max_routes=4)
            self.assertEqual(next_progress["next_candidate_offset"],5)
            self.assertEqual(next_progress["unattempted_candidates"],4)
            self.assertEqual(next_progress["last_window"]["planned_stop"],7)
            self.assertEqual(next_progress["last_window"]["actual_stop"],5)
            self.assertEqual(next_progress["attempts"][3]["id"],"EC-00003")
            next_window=plan_window(original,next_progress,base_sha256=raw_digest(baseline[0]),max_routes=4)
            self.assertEqual(next_window["global_candidate_ids"],["EC-00005","EC-00006","EC-00007","EC-00008"])
            tail=artifact_set(root/"tail",source(next_window["candidate_routes"],4,window=next_window))
            finished=advance_progress(baseline[0],next_progress,*tail,[],max_routes=4)
            self.assertTrue(finished["all_sampled_candidates_attempted"])
            self.assertEqual(finished["unattempted_candidates"],0)
            self.assertIsNone(plan_window(original,finished,base_sha256=raw_digest(baseline[0])))
            changed=deepcopy(finished);changed["windows"][0]["actual_stop"]+=1
            with self.assertRaises(ValueError):validate_progress(original,changed,base_sha256=raw_digest(baseline[0]))
            changed=deepcopy(finished);changed["attempts"][3]["id"]="EC-00004"
            with self.assertRaises(ValueError):validate_progress(original,changed,base_sha256=raw_digest(baseline[0]))

    def test_incomplete_pricing_does_not_consume_source_queue(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);original=source([route(i) for i in range(5)],1)
            baseline=artifact_set(root/"base",original);initial=initial_progress(*baseline,[])
            window=plan_window(original,initial,base_sha256=raw_digest(baseline[0]),max_routes=4)
            incomplete=artifact_set(root/"partial",source(window["candidate_routes"],4,window=window),price_all=False)
            with self.assertRaisesRegex(RuntimeError,"offline workload incomplete"):
                advance_progress(baseline[0],initial,*incomplete,[],max_routes=4)
            self.assertEqual(initial["next_candidate_offset"],1)

    def test_plan_does_not_reuse_changed_pool_topology_or_primary_route(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);original=source([route(i) for i in range(4)],1)
            baseline=artifact_set(root/"base",original);initial=initial_progress(*baseline,[])
            window=plan_window(original,initial,base_sha256=raw_digest(baseline[0]),max_routes=2)
            pools=[{"venue":l["venue"],"address":l["pool"],"mints":[l["input"],l["output"]]}
                for r in window["candidate_routes"] for l in r["legs"]]
            rows=validate_window_pool_topology(window,pools,[])
            self.assertEqual(rows,window["candidate_routes"])
            rows[0]["legs"][0]["pool"]="tampered"
            self.assertNotEqual(rows,window["candidate_routes"])
            pools[0]["mints"]=["A","C"]
            with self.assertRaises(ValueError):validate_window_pool_topology(window,pools,[])
            with self.assertRaises(ValueError):
                resolve_previous_progress(*baseline,[],window_number=2)

    def test_original_audit_digest_mismatch_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);baseline=artifact_set(root/"base",source([route(i) for i in range(3)],1))
            baseline[1].write_text(baseline[1].read_text()+" ")
            with self.assertRaises(ValueError):initial_progress(*baseline,[])


class HistoricalQueueArtifactTests(unittest.TestCase):
    def test_nested_recent_control_is_not_primary_inventory(self):
        from arb.m5_economic_continuation import reopen_historical_queue
        from arb.m5_seven_venue_route_scan import ORDER
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);src=root/"source";src.mkdir()
            top=root/"legacy"/"triangles";recent=top/"isolated-recent";recent.mkdir(parents=True)
            primary=root/"original.json";primary.write_text(json.dumps({"routes":[]}))
            (top/"three-hop-inventory.json").write_bytes(primary.read_bytes())
            (recent/"three-hop-inventory.json").write_text(json.dumps({"routes":[{"unrelated":True}]}))
            inventory=source([route(0),route(1)],1)
            inventory["source_pool_count"]=4
            (src/"economic-source-inventory.json").write_text(json.dumps(inventory))
            pools={v:[] for v in ORDER}
            for r in inventory["candidate_routes"]:
                for leg in r["legs"]:
                    pools[leg["venue"]].append({"venue":leg["venue"],"pool":leg["pool"],
                        "mints":[leg["input"],leg["output"]],"slot":42,"authenticated":True,**SAFE})
            readiness={"source":"READ_ONLY_MAINNET_BACKED_SURFPOOL","source_pool_count_limit":None,
                "authenticated_pools":pools,**SAFE}
            (top/"full-authenticated-pool-inventory.json").write_text(json.dumps(readiness))
            got=reopen_historical_queue(src,root/"legacy",primary,root/"queue")
            self.assertEqual(got["historical_layout"],"triangles")
            self.assertEqual((root/"queue/three-hop-inventory.json").read_bytes(),primary.read_bytes())
            self.assertEqual(got["source_pool_count"],4)
            primary.write_text(json.dumps({"routes":[]},indent=2))
            with self.assertRaisesRegex(ValueError,"independent original"):
                reopen_historical_queue(src,root/"legacy",primary,root/"bad")


class TerminalQueueCoverageTests(unittest.TestCase):
    def test_terminal_rebuild_reports_remaining_then_reconciles_full_queue(self):
        from arb.m5_economic_continuation import rebuild_terminal_queue_coverage
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);base=source([route(i) for i in range(5)],1)
            baseline=artifact_set(root/"base",base)
            progress=initial_progress(*baseline,[])
            windows=root/"windows";windows.mkdir()
            report=rebuild_terminal_queue_coverage(*baseline,[],windows)
            self.assertFalse(report["coverage_complete"])
            self.assertEqual(report["next_unattempted_candidate_id"],"EC-00001")
            self.assertEqual(report["unattempted_candidates"],4)
            for n in (1,2):
                window=plan_window(base,progress,base_sha256=raw_digest(baseline[0]),max_routes=2)
                part=windows/("m5-economic-continuation-evidence-%d"%n)
                local=artifact_set(part,source(window["candidate_routes"],2,window=window))
                progress=advance_progress(baseline[0],progress,*local,[],max_routes=2)
                (part/"progress.json").write_text(json.dumps(progress))
            report=rebuild_terminal_queue_coverage(*baseline,[],windows)
            self.assertTrue(report["coverage_complete"])
            self.assertEqual(report["attempted_candidates"],5)
            self.assertEqual(report["source_capture_blocked"],2)
            self.assertEqual(report["coverage_by_hops"]["2"]["unattempted"],0)
            self.assertIsNone(report["next_unattempted_candidate_id"])
            first=windows/"m5-economic-continuation-evidence-1"/"progress.json"
            forged=json.loads(first.read_bytes());forged["unattempted_candidates"]=0
            first.write_text(json.dumps(forged))
            with self.assertRaisesRegex(ValueError,"checkpoint differs"):
                rebuild_terminal_queue_coverage(*baseline,[],windows)
