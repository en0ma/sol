"""Fail-closed source capture prioritizes real starting mint coverage."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from arb.m5_three_hop_atomic_inventory import (
    capture_attempt_order, capture_priority_indices, source_capture,
)


def route(mint, pool):
    return {"start_mint": mint, "hops": 3, "legs": [
        {"venue": "orca", "pool": pool, "input": mint, "output": "X"},
        {"venue": "raydium_cpmm", "pool": "cp-" + pool, "input": "X", "output": "Y"},
        {"venue": "meteora_damm_v2", "pool": "damm-" + pool, "input": "Y", "output": mint},
    ]}


class ThreeHopSourceCoverageTests(unittest.TestCase):
    def test_historical_signed_hint_preserves_first_pass_for_other_mints(self):
        from arb.m5_historical_capture_priority import fingerprint
        def complete(mint,pool):
            return {"start_mint":mint,"hops":3,"legs":[
                {"venue":"orca","pool":pool,"input":mint,"output":"X"},
                {"venue":"raydium_cpmm","pool":"cp-"+pool,"input":"X","output":"Y"},
                {"venue":"meteora_damm_v2","pool":"damm-"+pool,
                 "input":"Y","output":mint}]}
        routes=[complete("A","unproven"),
                complete("B","unproven-b"),
                complete("A","historically-signed")]
        historically_verified=fingerprint(routes[2])
        with patch("arb.m5_historical_capture_priority.PRIORITY_ROUTE_HASHES",
                   frozenset({historically_verified})):
            by_start,starts=capture_priority_indices(routes)
            self.assertEqual(starts,["A","B"])
            self.assertEqual(by_start["A"],[2,0])
            self.assertEqual(capture_attempt_order(
                routes,by_start,starts,set(),set()),2)
            self.assertEqual(capture_attempt_order(
                routes,by_start,starts,set(),{2}),1)
            self.assertEqual(capture_attempt_order(
                routes,by_start,starts,{"A","B"},{1,2}),0)
            # Even one changed leg direction cannot reuse a historical hint.
            changed=complete("A","historically-signed")
            changed["legs"][0]["input"]="OTHER"
            self.assertNotEqual(fingerprint(changed),historically_verified)
            # Receipt fingerprints are only sorting hints, not new evidence.
            graph={"status":"SOURCE_AUTHENTICATED_ROUTE_DISCOVERY_ONLY",
                   "routes":routes,
                   "cycle_coverage_by_hops":{"3":{"truncated":False}}}
            with tempfile.TemporaryDirectory() as directory:
                with patch("arb.m5_four_to_six_source_capture.capture",
                           side_effect=ValueError("current source missing")):
                    with self.assertRaisesRegex(RuntimeError,"only 0/1"):
                        source_capture("http://127.0.0.1:8899",graph,
                                       directory,target=1)
                report=json.loads((Path(directory)/
                                   "three-hop-inventory.json").read_text())
                self.assertEqual(report["source_captured_start_mints"],0)
                self.assertEqual(report["historically_signed_route_hints_matched"],1)
                self.assertTrue(report["historical_hint_not_current_verification"])

    def test_first_mint_pass_precedes_second_attempt(self):
        routes = [route("A", "a1"), route("A", "a2"),
                  route("B", "b1"), route("C", "c1")]
        by_start, starts = capture_priority_indices(routes)
        tried = set()
        captured = set()
        sequence = []
        for _ in range(4):
            index = capture_attempt_order(routes, by_start, starts, captured, tried)
            sequence.append(index)
            tried.add(index)
        self.assertEqual(sequence, [0, 2, 3, 1])

    def test_failed_first_route_retries_same_mint_before_filling(self):
        routes = [route("A", "a1"), route("A", "a2"),
                  route("B", "b1"), route("B", "b2"),
                  route("C", "c1"), route("C", "c2")]
        graph = {"status": "SOURCE_AUTHENTICATED_ROUTE_DISCOVERY_ONLY",
                 "routes": routes,
                 "cycle_coverage_by_hops": {"3": {"truncated": False}}}
        attempts = []

        def fake_capture(rpc, graph, index, fixture, *, venue_cache):
            attempts.append(index)
            if index == 0:
                raise ValueError("source account not executable")
            Path(fixture).write_text("{}")

        with tempfile.TemporaryDirectory() as directory:
            with patch("arb.m5_four_to_six_source_capture.capture",
                       side_effect=fake_capture):
                accepted = source_capture("http://127.0.0.1:8899", graph,
                                          directory, target=4)
            report = json.loads((Path(directory) /
                                 "three-hop-inventory.json").read_text())
        # A's first route failed, but A is retried after B and C's
        # first attempts instead of filling the 4-route quota with B/C.
        self.assertEqual(attempts[:4], [0, 2, 4, 1])
        self.assertEqual(len(accepted), 4)
        self.assertEqual(report["selected_graph_start_mints"], 3)
        self.assertEqual(report["source_captured_start_mints"], 3)
        self.assertEqual(report["uncaptured_graph_start_mints"], [])
        self.assertEqual(len(report["blocked_source_routes"]), 1)
        self.assertEqual(report["blocked_source_routes"][0]["source_status"],
                         "CAPTURE_BLOCKED")
        self.assertTrue(all(not r["actionable"] and not r["broadcast"]
                            for r in accepted))

    def test_reverse_orca_cycle_precedes_redundant_forward_captures(self):
        # Pool-identical reverse cycles were near the end of the 200-route
        # candidate graph. They should receive a source-capture attempt
        # before another same-direction route spends the 140-route budget.
        def cycle(first,last,tag):
            return {"start_mint":"A","hops":3,"legs":[
                {"venue":first,"pool":"first-"+tag,"output":"B"},
                {"venue":"raydium_cpmm","pool":"middle-"+tag,"output":"C"},
                {"venue":last,"pool":"last-"+tag,"output":"A"}]}
        routes=[
            cycle("orca","raydium_amm_v4","forward1"),
            cycle("orca","raydium_amm_v4","forward2"),
            cycle("orca","raydium_amm_v4","forward3"),
            cycle("raydium_amm_v4","orca","reverse"),
            route("B","pool-b"),
        ]
        by_start,starts=capture_priority_indices(routes)
        index=capture_attempt_order(routes,by_start,starts,
                                    {"A","B"},{0,4})
        self.assertEqual(index,3)
        self.assertEqual(routes[index]["legs"][-1]["venue"],"orca")
        # Once the reversed direction has been attempted, normal fill may
        # select the remaining forward route. No successful claim is made.
        followup=capture_attempt_order(routes,by_start,starts,
                                       {"A","B"},{0,3,4})
        self.assertEqual(followup,1)

    def test_unseen_reverse_route_does_not_skip_unserved_mint(self):
        def cycle(first,last,tag):
            return {"start_mint":"A","hops":3,"legs":[
                {"venue":first,"pool":tag,"output":"B"},
                {"venue":"raydium_cpmm","pool":tag+"middle","output":"C"},
                {"venue":last,"pool":tag+"last","output":"A"}]}
        rows=[cycle("orca","raydium_amm_v4","forward"),
              cycle("raydium_amm_v4","orca","reverse"),
              route("B","b")]
        by_start,starts=capture_priority_indices(rows)
        self.assertEqual(capture_attempt_order(
            rows,by_start,starts,{"A"},{0}),2)

    def test_second_retry_prefers_later_independent_pool_direction(self):
        # Graph order puts two permutations of the same failing pools ahead
        # of a genuinely distinct source-account hypothesis for mint A.
        def candidate(mint, pool, *, direction="A"):
            return {"start_mint":mint,"hops":3,"legs":[
                {"venue":"orca","pool":pool,"input":direction,
                 "output":"intermediate"},
                {"venue":"raydium_cpmm","pool":"cp-shared",
                 "input":"intermediate","output":"last"},
                {"venue":"meteora_damm_v2","pool":"damm-shared",
                 "input":"last","output":mint}]}
        rows=[candidate("A","blocked"),candidate("B","b1"),
              candidate("A","blocked"),candidate("B","b2"),
              candidate("A","blocked"),candidate("A","independent")]
        by_start,starts=capture_priority_indices(rows)
        self.assertEqual(capture_attempt_order(
            rows,by_start,starts,set(),{0,1}),5)
        self.assertEqual(capture_attempt_order(
            rows,by_start,starts,set(),{0,1,5}),3)
        # A's third retry now tests the next available source candidate;
        # no claimed source capture is inferred from this ordering.
        self.assertEqual(capture_attempt_order(
            rows,by_start,starts,set(),{0,1,3,5}),2)

    def test_reversed_pool_direction_is_independent_retry(self):
        def candidate(direction):
            return {"start_mint":"A","hops":3,"legs":[
                {"venue":"orca","pool":"same","input":direction[0],
                 "output":direction[1]},
                {"venue":"raydium_cpmm","pool":"cp","input":"X","output":"Y"},
                {"venue":"meteora_damm_v2","pool":"damm","input":"Y","output":"A"}]}
        rows=[candidate(("A","B")),candidate(("A","B")),
              candidate(("B","A"))]
        by_start,starts=capture_priority_indices(rows)
        self.assertEqual(capture_attempt_order(
            rows,by_start,starts,set(),{0}),2)
        self.assertEqual(capture_attempt_order(
            rows,by_start,starts,set(),{0,2}),1)

    def test_fourth_pool_novel_candidate_precedes_served_mint_fill(self):
        # Three failed same-pool hypotheses for A must not prevent a
        # genuine fourth candidate from being attempted before spare
        # capacity is spent on starts B/C that already captured.
        def triangle(mint, label, *, fresh=False):
            return {"start_mint":mint,"hops":3,"legs":[
                {"venue":"orca","pool":"shared" if not fresh else "independent",
                 "output":"Y"},
                {"venue":"raydium_cpmm","pool":"cp-1","output":"Z"},
                {"venue":"meteora_damm_v2","pool":"damm-1","output":mint}]}
        rows=[triangle("A",k) for k in ("first","second","third")]
        rows.extend([route("B","b1"),route("C","c1")])
        rows.append(triangle("A","fourth",fresh=True))
        rows.append(route("B","b2"))
        by_start,starts=capture_priority_indices(rows)
        self.assertEqual(capture_attempt_order(
            rows,by_start,starts,{"B","C"},{0,1,2,3,4}),5)
        self.assertEqual(capture_attempt_order(
            rows,by_start,starts,{"A","B","C"},{0,1,2,3,4,5}),6)

    def test_same_pool_rotation_is_not_a_new_pool_identity(self):
        def triangle(mint,keys):
            return {"start_mint":mint,"hops":3,"legs":[
                {"venue":"meteora_dlmm","pool":key,"output":mint}
                for key in keys]}
        rows=[triangle("A",["p1","p2","p3"]),
              triangle("A",["p3","p2","p1"]),
              route("B","b1"),route("B","b2")]
        by_start,starts=capture_priority_indices(rows)
        self.assertEqual(capture_attempt_order(
            rows,by_start,starts,{"B"},{0,1,2}),3)

    def test_unserved_pool_novelty_priority_is_deterministic(self):
        # Two equally needy mints with fourth attempts preserve first
        # graph appearance order. No source success is inferred.
        rows=[]
        for i in range(3):
            rows.extend([route("A","a"+str(i)),route("B","b"+str(i))])
        rows.extend([route("A","a-new"),route("B","b-new")])
        by_start,starts=capture_priority_indices(rows)
        tried=set(range(6))
        self.assertEqual(capture_attempt_order(
            rows,by_start,starts,set(),tried),6)
        tried.add(6)
        self.assertEqual(capture_attempt_order(
            rows,by_start,starts,set(),tried),7)

    def test_source_target_fails_if_no_authenticated_capture(self):
        graph = {"status": "SOURCE_AUTHENTICATED_ROUTE_DISCOVERY_ONLY",
                 "routes": [route("A", "a1"), route("B", "b1")]}
        with tempfile.TemporaryDirectory() as directory:
            with patch("arb.m5_four_to_six_source_capture.capture",
                       side_effect=ValueError("unauthenticated")):
                with self.assertRaisesRegex(RuntimeError, "only 0/2"):
                    source_capture("http://127.0.0.1:8899", graph,
                                   directory, target=2)

    def test_redundant_cliff_capture_preserves_first_start_and_target(self):
        import tempfile,json
        from pathlib import Path
        from unittest.mock import patch
        from arb.m5_three_hop_atomic_inventory import source_capture
        graph={"status":"SOURCE_AUTHENTICATED_ROUTE_DISCOVERY_ONLY",
               "routes":[route("A","a1"),route("A","a2"),route("B","b1"),
                         route("B","b2"),route("C","c1")]}
        seen=[]
        def fake_capture(rpc,g,index,path,**kwargs):
            seen.append(index)
            Path(path).write_text(json.dumps({"index":index}))
        def hints(fixture):
            return ([{"status":"synthetic-cliff"}],[]) if fixture["index"] in (0,1) else ([],[])
        with tempfile.TemporaryDirectory() as directory:
            with patch("arb.m5_four_to_six_source_capture.capture",side_effect=fake_capture), \
                 patch("arb.m5_three_hop_atomic_inventory.source_cliff_hints",side_effect=hints):
                accepted=source_capture("http://127.0.0.1:8899",graph,directory,target=4)
            report=json.loads((Path(directory)/"three-hop-inventory.json").read_text())
        self.assertEqual(len(accepted),4)
        self.assertEqual({r["mints"][0] for r in accepted},{"A","B","C"})
        self.assertIn(0,[r["graph_route_index"] for r in accepted])
        self.assertNotIn(1,[r["graph_route_index"] for r in accepted])
        self.assertEqual(report["captured_but_not_selected_count"],1)
        self.assertEqual(report["attempted_source_captures"],5)
    def test_empty_dlmm_direction_defers_only_for_independent_alternative(self):
        graph={"status":"SOURCE_AUTHENTICATED_ROUTE_DISCOVERY_ONLY",
               "routes":[route("A","a1"),route("A","a2"),route("B","b1")]}
        graph["routes"][0]["legs"][0]["venue"]="meteora_dlmm"
        seen=[]
        def fake_capture(rpc,g,index,path,**kwargs):
            seen.append(index);Path(path).write_text(json.dumps({"index":index}))
        def hints(fixture):
            return ([{"status":"SOURCE_CAPTURED_DLMM_DIRECTION_HAS_NO_MM_OUTPUT",
                      "pool":"a1","input_mint":"A"}],[]) if fixture["index"]==0 else ([],[])
        with tempfile.TemporaryDirectory() as directory:
            with patch("arb.m5_four_to_six_source_capture.capture",side_effect=fake_capture),patch(
                    "arb.m5_three_hop_atomic_inventory.source_cliff_hints",side_effect=hints):
                accepted=source_capture("http://127.0.0.1:8899",graph,directory,target=2)
            report=json.loads((Path(directory)/"three-hop-inventory.json").read_text())
        self.assertEqual(seen,[0,2,1])
        self.assertEqual([r["graph_route_index"] for r in accepted],[2,1])
        self.assertEqual(report["captured_but_not_selected_count"],1)
        self.assertEqual(report["source_captured_start_mints"],2)

    def test_empty_dlmm_hint_requires_actual_walk_not_unknown_coverage(self):
        from arb.m5_three_hop_atomic_inventory import source_cliff_hints,SAFE
        obs={"status":"SOURCE_DLMM_DIRECTIONAL_MM_CAPACITY_ONLY","funded_bins":0,
             "gross_output_capacity":"0","matching_orders_blocked":False,"walked_bins":70,
             "bitmap_path_stop_reason":"BITMAP_COVERAGE_END",
             "coverage_status":"CAPTURED_DIRECTIONAL_WINDOW_LIMIT",**SAFE}
        fixture={"route_venues":["meteora_dlmm"]}
        with patch("arb.meteora_dlmm_source_bin_decoder.source_directional_mm_coverage",return_value=(obs,[])):
            hints,errors=source_cliff_hints(fixture)
            self.assertEqual(len(hints),1)
            self.assertFalse(hints[0]["total_protocol_liquidity_absent_proven"])
            self.assertEqual(errors,[])
        for field,value in (("walked_bins",0),("matching_orders_blocked",True),
                ("coverage_status","UNAVAILABLE_BITMAP_COVERAGE"),("funded_bins",1)):
            with patch("arb.meteora_dlmm_source_bin_decoder.source_directional_mm_coverage",
                       return_value=({**obs,field:value},[])):
                self.assertEqual(source_cliff_hints(fixture),([],[]))

    def test_singleton_intermediate_output_is_fragility_not_absence(self):
        from arb.m5_three_hop_atomic_inventory import source_cliff_hints,SAFE
        obs={"status":"SOURCE_DLMM_DIRECTIONAL_MM_CAPACITY_ONLY","funded_bins":1,
             "gross_output_capacity":"1","matching_orders_blocked":False,"walked_bins":10,
             "bitmap_path_stop_reason":"BITMAP_COVERAGE_END",
             "coverage_status":"CAPTURED_DIRECTIONAL_WINDOW_LIMIT",**SAFE}
        with patch("arb.meteora_dlmm_source_bin_decoder.source_directional_mm_coverage",return_value=(obs,[])):
            hints,errors=source_cliff_hints({"route_venues":["meteora_dlmm","raydium_cpmm"]})
            self.assertEqual(errors,[])
            self.assertEqual(hints[0]["status"],"SOURCE_CAPTURED_DLMM_DIRECTION_HAS_SINGLE_MM_OUTPUT")
            self.assertFalse(hints[0]["total_protocol_liquidity_absent_proven"])
            self.assertEqual(source_cliff_hints({"route_venues":["raydium_cpmm","meteora_dlmm"]}),([],[]))
        with patch("arb.meteora_dlmm_source_bin_decoder.source_directional_mm_coverage",
                   return_value=({**obs,"matching_orders_blocked":True},[])):
            self.assertEqual(source_cliff_hints({"route_venues":["meteora_dlmm","raydium_cpmm"]}),([],[]))

    def test_cliff_fallback_cannot_invent_capture_or_change_identity(self):
        from arb.m5_three_hop_atomic_inventory import capture_selection
        a={"id":"3H-01","source_status":"CAPTURED"}
        b={"id":"3H-02","source_status":"CAPTURED"}
        rows,left=capture_selection([a],[b],target=2)
        self.assertEqual([r["id"] for r in rows],["3H-01","3H-02"])
        self.assertEqual(left,[])
        self.assertEqual(b["source_selection"],"CAPTURED_CLIFF_FALLBACK_FOR_FIXED_TARGET")
        with self.assertRaises(ValueError):
            capture_selection([a],[a],target=2)


class PrimaryClockScheduleTests(unittest.TestCase):
    def test_source_slot_order_preserves_original_shard_and_detects_changed_fixture(self):
        import hashlib,json,tempfile
        from pathlib import Path
        from unittest.mock import patch
        from arb.m5_three_hop_atomic_inventory import primary_clock_execution_order
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            rows=[]
            for i,slot in enumerate((30,10,20,10)):
                raw=json.dumps({"state_accounts_observed_slot":slot}).encode()
                name=str(i)+".json"
                (root/name).write_bytes(raw)
                rows.append({"id":str(i),"fixture":name,"source_status":"CAPTURED",
                    "source_fixture_sha256":hashlib.sha256(raw).hexdigest()})
            with patch("arb.next_ten_fork_pool_probe.contextual_pricing_clock",
                       side_effect=lambda f:{"clock":{"slot":f["state_accounts_observed_slot"]+1}}):
                self.assertEqual([r["id"] for r in primary_clock_execution_order(root,rows)],
                    ["1","3","2","0"])
                self.assertEqual([r["id"] for r in rows],["0","1","2","3"])
                (root/"1.json").write_text("{}")
                with self.assertRaisesRegex(ValueError,"digest differs"):
                    primary_clock_execution_order(root,rows)


if __name__ == "__main__":
    unittest.main()


class HistoricalRecoveryOrientationTests(unittest.TestCase):
    def test_reverse_candidate_prioritized_even_beyond_novelty_window(self):
        from arb.m5_historical_capture_priority import reverse_triangle,RECOVERY_FAILURES,RECOVERY_OUTPUT_MINT
        from arb.m5_three_hop_atomic_inventory import choose_pool_diverse_candidate
        mint,venue,pool,_=RECOVERY_FAILURES[0]
        f={"start_mint":mint,"hops":3,"legs":[
            {"venue":venue,"pool":pool,"input":mint,"output":RECOVERY_OUTPUT_MINT},
            {"venue":"orca","pool":"p1","input":RECOVERY_OUTPUT_MINT,"output":"Y"},
            {"venue":"raydium_cpmm","pool":"p2","input":"Y","output":mint}]}
        r=reverse_triangle(f)
        self.assertEqual(reverse_triangle(r),f)
        self.assertEqual(r["legs"][-1]["pool"],pool)
        q=[(str(i),f) for i in range(300)]+[("reverse",r)]
        self.assertEqual(choose_pool_diverse_candidate(q,set(),set(),recovery_ordering=True)[0],"reverse")
        by_start,_=capture_priority_indices([f,r])
        self.assertEqual(by_start[mint],[1,0])
        q=[("fallback",f)]
        self.assertEqual(choose_pool_diverse_candidate(q,set(),set(),recovery_ordering=True)[0],"fallback")


class DammConcentratedCapacityTests(unittest.TestCase):
    def pool_bytes(self,mode=0):
        from arb.meteora_damm_v2 import DISC,SIZE
        raw=bytearray(SIZE)
        raw[:8]=DISC
        for i,offset in enumerate((168,200,232,264),1):
            raw[offset:offset+32]=bytes([i])*32
        for offset,value in ((360,126765775511834709735001984100743),
                (424,4880549731789001291),(440,12236185739241331242),
                (456,4880549731789027308)):
            raw[offset:offset+16]=value.to_bytes(16,"little")
        raw[484]=mode
        return bytes(raw)

    def test_retained_curve_values_zero_forward_not_reverse(self):
        from arb.meteora_damm_v2 import concentrated_range_capacity,decode
        raw=self.pool_bytes();state=decode(raw)
        a=concentrated_range_capacity(raw,input_mint=state["token_a_mint"])
        b=concentrated_range_capacity(raw,input_mint=state["token_b_mint"])
        self.assertEqual(a["gross_output_capacity"],"0")
        self.assertEqual(a["fee_excluded_boundary_input_rounded_up"],"1")
        self.assertEqual(b["gross_output_capacity"],"15613758022196")
        self.assertFalse(a["protocol_exact_verified"])
        self.assertFalse(b["actionable"])
        with self.assertRaises(ValueError):
            concentrated_range_capacity(raw,input_mint="unrelated")

    def test_compounding_not_range_and_invalid_bounds_fail_closed(self):
        from arb.meteora_damm_v2 import concentrated_range_capacity,decode
        raw=self.pool_bytes(2)
        self.assertIsNone(concentrated_range_capacity(raw,input_mint=decode(raw)["token_a_mint"]))
        raw=bytearray(self.pool_bytes())
        raw[424:440]=(int.from_bytes(raw[456:472],"little")+1).to_bytes(16,"little")
        with self.assertRaises(ValueError):
            concentrated_range_capacity(bytes(raw),input_mint=decode(raw)["token_a_mint"])

    def test_manifest_and_mint_direction_are_required(self):
        import base64
        from arb.meteora_damm_v2 import PROGRAM,decode,source_directional_range_capacity
        from arb.source_snapshot_manifest import digest
        raw=self.pool_bytes();state=decode(raw)
        a,b=state["token_a_mint"],state["token_b_mint"]
        accounts={"damm":{"owner":PROGRAM,"executable":False,
            "data":[base64.b64encode(raw).decode(),"base64"]}}
        fixture={"source":"READ_ONLY_MAINNET_BACKED_SURFPOOL",
            "route_venues":["meteora_damm_v2","orca"],"route_pool_addresses":["damm","other"],
            "route_mints":[a,b,a],"state_accounts_observed_slot":42,
            "state_account_addresses":["damm"],"state_account_count":1,"accounts":accounts,
            "state_account_manifest_sha256":digest(accounts,["damm"],42),
            "actionable":False,"broadcast":False,"live_execution_approved":False}
        cap=source_directional_range_capacity(fixture,0)
        self.assertEqual(cap["gross_output_capacity"],"0")
        self.assertEqual(cap["source_slot"],42)
        self.assertEqual(cap["manifest_sha256"],fixture["state_account_manifest_sha256"])
        with self.assertRaises(ValueError):
            source_directional_range_capacity({**fixture,"route_mints":[a,a,a]},0)
        with self.assertRaises(ValueError):
            source_directional_range_capacity({**fixture,"state_accounts_observed_slot":43},0)


class DammDirectionSelectionTests(unittest.TestCase):
    def test_zero_range_direction_defers_for_independent_alternative(self):
        graph={"status":"SOURCE_AUTHENTICATED_ROUTE_DISCOVERY_ONLY",
               "routes":[route("A","a1"),route("A","a2"),route("B","b1")]}
        seen=[]
        def fake_capture(rpc,g,index,path,**kwargs):
            seen.append(index)
            Path(path).write_text(json.dumps({"index":index}))
        def hints(fixture):
            return ([{"status":"SOURCE_CAPTURED_DAMM_DIRECTION_HAS_ZERO_RANGE_OUTPUT",
                      "pool":"damm-a1","input_mint":"Y"}],[]) if fixture["index"]==0 else ([],[])
        with tempfile.TemporaryDirectory() as directory:
            with patch("arb.m5_four_to_six_source_capture.capture",side_effect=fake_capture),patch(
                    "arb.m5_three_hop_atomic_inventory.source_cliff_hints",side_effect=hints):
                accepted=source_capture("http://127.0.0.1:8899",graph,directory,target=2)
            report=json.loads((Path(directory)/"three-hop-inventory.json").read_text())
        self.assertEqual(seen,[0,2,1])
        self.assertEqual([r["graph_route_index"] for r in accepted],[2,1])
        self.assertEqual(report["captured_but_not_selected_count"],1)
        self.assertEqual(report["captured_but_not_selected_routes"][0]["source_selection"],
                         "CAPTURED_DAMM_ZERO_RANGE_DIRECTION_ALTERNATIVE_DEFERRED")


class DammZeroRangeSignedRetryTests(unittest.TestCase):
    def test_actual_error_must_match_bound_zero_range_leg(self):
        from arb.m5_three_hop_atomic_inventory import (SAFE,DAMM_RANGE_HINT_POLICY,DAMM_ZERO_RANGE_HINT,
            DAMM_ZERO_RANGE_RETRY_POLICY,audit_source_damm_range_hints,record_retry_schedule,
            source_zero_range_retry_evidence,audit_retry_schedule)
        import base64
        from arb.meteora_damm_v2 import PROGRAM,decode,source_directional_range_capacity
        from arb.source_snapshot_manifest import digest
        raw=DammConcentratedCapacityTests().pool_bytes();state=decode(raw)
        a,b=state["token_a_mint"],state["token_b_mint"]
        accounts={"damm":{"owner":PROGRAM,"executable":False,
            "data":[base64.b64encode(raw).decode(),"base64"]}}
        fixture={"source":"READ_ONLY_MAINNET_BACKED_SURFPOOL",
            "route_venues":["meteora_damm_v2","orca"],"route_pool_addresses":["damm","other"],
            "route_mints":[a,b,a],"state_accounts_observed_slot":42,
            "state_account_addresses":["damm"],"state_account_count":1,"accounts":accounts,
            "state_account_manifest_sha256":digest(accounts,["damm"],42),**SAFE}
        cap=source_directional_range_capacity(fixture,0)
        row={"venues":fixture["route_venues"],"pools":fixture["route_pool_addresses"],
             "mints":fixture["route_mints"],"source_damm_range_policy":DAMM_RANGE_HINT_POLICY,
             "source_cliff_hints":[{**cap,"status":DAMM_ZERO_RANGE_HINT}],"source_cliff_hint_errors":[]}
        with patch("arb.m5_three_hop_atomic_inventory.signed_swap_failure",return_value=True):
            error=ValueError('InstructionError: [0, {"Custom": 6015}]')
            self.assertIsNotNone(source_zero_range_retry_evidence(row,fixture,error))
            self.assertIsNone(source_zero_range_retry_evidence(row,fixture,
                ValueError('InstructionError: [1, {"Custom": 6015}]')))
            self.assertEqual(record_retry_schedule(row,fixture,error,100000,100000),[100000])
            self.assertEqual(row["signed_retry_schedule"]["policy"],DAMM_ZERO_RANGE_RETRY_POLICY)
            row["signed_exact_input_attempts"]=[{"amount_base_units":100000,
                "status":"PREFIX_OR_PREPARATION_REJECTED","diagnostic":str(error)}]
            result=audit_retry_schedule(row,fixture,100000)
            self.assertFalse(result["source_range_evidence"]["signed_simulation_verified"])
            row["source_cliff_hints"][0]["gross_output_capacity"]="1"
            with self.assertRaises(ValueError):
                audit_source_damm_range_hints(row,fixture)


class DlmmContextualDirectionSelectionTests(unittest.TestCase):
    def test_global_direction_preference_preserves_start_and_reverse(self):
        rows=[route("A","bad"),route("A","good"),route("B","b")]
        by_start={"A":[0,1],"B":[2]}
        self.assertEqual(capture_attempt_order(rows,by_start,["A","B"],set(),set(),
            observed_fragile={("bad","A")}),1)
        self.assertEqual(capture_attempt_order(rows,by_start,["A","B"],set(),{1},
            observed_fragile={("bad","A")}),2)
        self.assertEqual(capture_attempt_order(rows,by_start,["A","B"],set(),set(),
            observed_fragile={("bad","X")}),0)

    def test_contextual_fee_zero_hint_requires_native_ceiling(self):
        from arb.m5_three_hop_atomic_inventory import source_dlmm_direction_hint,DLMM_FEE_ZERO_HINT,SAFE
        obs={"status":"SOURCE_DLMM_DIRECTIONAL_MM_CAPACITY_ONLY","funded_bins":1,
             "gross_output_capacity":"1","matching_orders_blocked":False,"walked_bins":10,
             "fee_on_input":False,"bitmap_path_stop_reason":"BITMAP_COVERAGE_END",
             "coverage_status":"CAPTURED_DIRECTIONAL_WINDOW_LIMIT",**SAFE}
        fixture={"route_venues":["meteora_dlmm","orca"],"contextual_source_clock":{}}
        with patch("arb.meteora_dlmm_source_bin_decoder.source_directional_mm_coverage",
                   return_value=(obs,[])),patch(
                   "arb.meteora_dlmm_source_bin_decoder.source_contextual_mm_output_ceiling",
                   return_value={**obs,"net_output_ceiling":"0","total_protocol_liquidity_absent_proven":False}):
            self.assertEqual(source_dlmm_direction_hint(fixture,0)["status"],DLMM_FEE_ZERO_HINT)


class DlmmCapacitySignedRetryTests(unittest.TestCase):
    def test_retry_audit_reopens_exact_failed_direction(self):
        from arb.m5_three_hop_atomic_inventory import (SAFE,DLMM_CAPACITY_HINT_POLICY,DLMM_EMPTY_HINT,
            DLMM_CAPACITY_RETRY_POLICY,record_retry_schedule,audit_retry_schedule,
            source_zero_dlmm_retry_evidence)
        fixture={"route_venues":["meteora_dlmm","orca"],"state_accounts_observed_slot":42,
                 "state_account_manifest_sha256":"a"*64}
        hint={"status":DLMM_EMPTY_HINT,"leg_index":0,"pool":"p","input_mint":"A",
              "gross_output_capacity":"0",**SAFE}
        row={"venues":["meteora_dlmm","orca"],"pools":["p","q"],
             "source_dlmm_capacity_policy":DLMM_CAPACITY_HINT_POLICY,"source_cliff_hints":[hint]}
        error=ValueError('signed prefix simulation failed InstructionError: [0, {"Custom": 6036}]')
        with patch("arb.m5_three_hop_atomic_inventory.source_dlmm_direction_hint",return_value=dict(hint)):
            self.assertIsNone(source_zero_dlmm_retry_evidence(row,fixture,
                ValueError('signed prefix simulation failed InstructionError: [1, {"Custom": 6036}]')))
            self.assertEqual(record_retry_schedule(row,fixture,error,100000,100000),[100000])
            self.assertEqual(row["signed_retry_schedule"]["policy"],DLMM_CAPACITY_RETRY_POLICY)
            row["signed_exact_input_attempts"]=[{"amount_base_units":100000,
                "status":"PREFIX_OR_PREPARATION_REJECTED","diagnostic":str(error)}]
            result=audit_retry_schedule(row,fixture,100000)
            self.assertFalse(result["source_dlmm_capacity_evidence"]["signed_simulation_verified"])
            row["source_cliff_hints"][0]["gross_output_capacity"]="1"
            with self.assertRaises(ValueError):
                audit_retry_schedule(row,fixture,100000)

    def test_fee_zero_does_not_suppress_retry_at_unknown_clock(self):
        from arb.m5_three_hop_atomic_inventory import (SAFE,DLMM_CAPACITY_HINT_POLICY,DLMM_FEE_ZERO_HINT,
            source_zero_dlmm_retry_evidence)
        fixture={"route_venues":["meteora_dlmm","orca"],"state_accounts_observed_slot":42,
                 "state_account_manifest_sha256":"a"*64}
        hint={"status":DLMM_FEE_ZERO_HINT,"leg_index":0,"pool":"p","input_mint":"A",
              "net_output_ceiling":"0","pricing_clock":{"clock":{"slot":42}},**SAFE}
        row={"venues":["meteora_dlmm","orca"],"pools":["p","q"],
             "source_dlmm_capacity_policy":DLMM_CAPACITY_HINT_POLICY,"source_cliff_hints":[hint]}
        error=ValueError('signed prefix simulation failed InstructionError: [0, {"Custom": 6039}]')
        with patch("arb.m5_three_hop_atomic_inventory.source_dlmm_direction_hint",return_value=dict(hint)):
            self.assertIsNone(source_zero_dlmm_retry_evidence(row,fixture,error))
