"""Paging topology is synthetic; the optional hint regression uses retained artifacts."""
from copy import deepcopy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from arb.m5_fee_conversion_paths import (
    FeeConversionIndex,WSOL,TERMINAL_PAGE_POLICY,terminal_page_size,
)
from arb.m5_fee_path_portfolio import prepare_portfolio,path_coverage
from arb.m5_economic_campaign import audit_economic_fee_topology
from arb import m5_refresh_epoch as epoch


def pool(key,a,b,venue="orca"):
    return dict(venue=venue,address=key,mints=[a,b],verified=True)


def terminals(plan):
    return {tuple(p["legs"][-1][k] for k in ("venue","pool","input","output"))
            for p in plan["paths"]}


def pages(index,mint="A",limit=16):
    first=index.candidates(mint,[],limit=limit,diverse=True,terminal_diverse=True,terminal_page=0)
    return [index.candidates(mint,[],limit=limit,diverse=True,terminal_diverse=True,terminal_page=i)
            for i in range(first["terminal_page_count"])]


class FeeTerminalPageTests(unittest.TestCase):
    def setUp(self):
        self.pools=[pool(f"entry{i}",WSOL,"H") for i in range(24)]
        self.pools.extend(pool(f"exit{i}","H","A","meteora_dlmm") for i in range(25))
        self.index=FeeConversionIndex(self.pools)

    def test_pages_preserve_old_first_sample_and_cover_each_terminal(self):
        first,last=pages(self.index)
        old=self.index.candidates("A",[],limit=16,diverse=True,terminal_diverse=True)
        self.assertEqual(first["paths"],old["paths"])
        self.assertEqual([len(p["paths"]) for p in (first,last)],[16,9])
        self.assertFalse(terminals(first)&terminals(last))
        self.assertEqual(len(terminals(first)|terminals(last)),25)
        for plan in (first,last):
            self.assertEqual(plan["candidate_count"],600)
            self.assertEqual(plan["terminal_schedule_path_count"],25)
            self.assertEqual(terminal_page_size(plan),len(plan["paths"]))
            self.assertEqual(plan["sample_policy"],TERMINAL_PAGE_POLICY)
            self.assertTrue(plan["candidate_sample_truncated"])
            self.assertFalse(plan["conversion_quoted"])
        wrapped=self.index.candidates("A",[],limit=16,diverse=True,terminal_diverse=True,terminal_page=2)
        self.assertEqual(wrapped["paths"],first["paths"])
        self.assertEqual(pages(FeeConversionIndex(self.pools[::-1])),[first,last])

    def test_small_pages_and_terminal_count_below_limit(self):
        for limit in (1,3,7,16):
            plans=pages(self.index,limit=limit)
            self.assertEqual(sum(len(p["paths"]) for p in plans),25)
            self.assertEqual(len(set.union(*(terminals(p) for p in plans))),25)
            self.assertTrue(all(terminal_page_size(p)<=limit for p in plans))
        small=FeeConversionIndex(self.pools[:24]+self.pools[24:26])
        plan=pages(small)[0]
        self.assertEqual(plan["candidate_terminal_direction_count"],2)
        self.assertEqual(plan["terminal_schedule_path_count"],16)
        self.assertEqual(len(plan["paths"]),16)
        self.assertEqual(plan["candidate_count"],48)
        direct=pages(FeeConversionIndex([pool("only",WSOL,"A")]))[0]
        self.assertEqual(terminal_page_size(direct),1)

    def test_empty_and_native_start_pages_do_not_claim_paths(self):
        for mint in (WSOL,"unreachable"):
            plan=pages(self.index,mint)[0]
            self.assertEqual(plan["terminal_page_count"],1)
            self.assertEqual(terminal_page_size(plan),0)
            self.assertEqual(plan["paths"],[])

    def test_invalid_requests_and_tampered_coverage_are_rejected(self):
        for value in (True,-1,0.5,"1"):
            with self.assertRaises(ValueError):
                self.index.candidates("A",[],diverse=True,terminal_diverse=True,terminal_page=value)
        with self.assertRaises(ValueError):
            self.index.candidates("A",[],diverse=True,terminal_page=0)
        valid=pages(self.index)[1]
        for key in ("terminal_page_index","terminal_page_count","terminal_schedule_path_count",
                    "terminal_page_start","terminal_page_stop","candidate_terminal_direction_count"):
            bad=deepcopy(valid);bad[key]+=1
            with self.assertRaises(ValueError):terminal_page_size(bad)
        bad=deepcopy(valid);bad["terminal_page_requested"]=True
        with self.assertRaises(ValueError):terminal_page_size(bad)

    def test_page_keeps_portfolio_bound_and_reaches_remaining_nine(self):
        plan=pages(self.index)[1]
        def loader(leg):
            return [leg["pool"],leg["input"],leg["output"]],{
                "pool":leg["pool"],"venue":leg["venue"],"auxiliary":{}}
        seen=set()
        for offset in (0,3,6):
            prepared=prepare_portfolio(plan,"A",["route"],load_leg=loader,
                optional_addresses=lambda leg:[],batch_offset=offset)
            paths=prepared["portfolio_paths"]
            self.assertEqual(len(paths),3)
            self.assertLessEqual(len(prepared["combined_addresses"]),100)
            seen.update(p["candidate_index"] for p in paths)
        self.assertEqual(seen,set(range(9)))

    def test_short_final_page_is_accepted_by_economic_auditor(self):
        plan=pages(self.index)[1]
        row=dict(fee_conversion_path_candidates=plan,fixture_sha256="a"*64,
                 start_mint="A",source_slot=100)
        expected=dict(start_mint="A",source_slot=100)
        with patch("arb.next_ten_fork_pool_probe.contextual_pricing_clock",return_value={}),patch(
                "arb.m5_fee_conversion_audit.audit_fee_source",return_value=expected) as audit:
            self.assertEqual(audit_economic_fee_topology(row,{}),expected)
            audit.assert_called_once()
            row["fee_conversion_path_candidates"]=deepcopy(plan)
            row["fee_conversion_path_candidates"]["terminal_page_stop"]+=1
            with self.assertRaises(ValueError):audit_economic_fee_topology(row,{})

    def test_epoch_rebuilds_selection_even_if_artifact_hashes_are_rebound(self):
        from arb.continuous_source_scanner import VALIDATED_NATIVE_POLICY
        from arb.m5_fee_conversion_paths import SAFE
        plan=pages(self.index)[1]
        config=dict(capture_limit=3,capture_seconds=120,pricing_seconds=120,
            max_slot_lag=16,max_age_seconds=60,route_offset=0,fee_batch_offset=0,fee_terminal_page=1)
        report=dict(native_quote_policy=VALIDATED_NATIVE_POLICY,fee_terminal_page=1,
            fee_portfolio_batch_offset=0,capture_rotation={"requested_offset":0},
            capture_limit=3,maximum_slot_lag=16,capture_seconds=120,pricing_seconds=120)
        readiness={"authenticated_pools":{"orca":[],"meteora_dlmm":[]}}
        for p in self.pools:
            readiness["authenticated_pools"][p["venue"]].append(dict(pool=p["address"],mints=p["mints"]))
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            (root/"source").mkdir()
            epoch.save(root/"readiness.json",readiness)
            epoch.save(root/"source/shadow-economic-report.json",report)
            source=dict(routes=[dict(start_mint="A",legs=[],fee_conversion_path_candidates=plan)])
            path=root/"source/economic-source-inventory.json"
            epoch.save(path,source)
            state=dict(policy=epoch.POLICY,config=config,net_profit_verified=False,
                readiness_sha256=epoch.load(root/"readiness.json")[1],
                source_artifacts=epoch.artifacts(root/"source"),**SAFE)
            self.assertEqual(epoch.evidence(root,state),report)
            source["routes"][0]["fee_conversion_path_candidates"]["paths"][0]["legs"][0]["pool"]="substituted"
            epoch.save(path,source)
            state["source_artifacts"]=epoch.artifacts(root/"source")
            with self.assertRaisesRegex(ValueError,"does not reproduce"):
                epoch.evidence(root,state)


@unittest.skipUnless(os.environ.get("M5_FEE_PAGE_HINTS"),"retained target hints not selected")
class RetainedTerminalPageTests(unittest.TestCase):
    def test_previous_six_epoch_sample_and_remaining_nine_are_disjoint(self):
        root=Path(os.environ["M5_FEE_PAGE_HINTS"])
        readiness=json.loads((root/"full-authenticated-pool-inventory.json").read_bytes())
        source=json.loads((root/"economic-source-inventory.json").read_bytes())
        route=next(r for r in source["candidate_routes"] if r["id"]=="EC-02711")
        pools=[pool(p["pool"],*p["mints"],v)
               for v,rows in readiness["authenticated_pools"].items() for p in rows]
        index=FeeConversionIndex(pools)
        options=dict(limit=16,diverse=True,terminal_diverse=True)
        old=index.candidates(route["start_mint"],route["legs"],**options)
        first=index.candidates(route["start_mint"],route["legs"],terminal_page=0,**options)
        last=index.candidates(route["start_mint"],route["legs"],terminal_page=1,**options)
        self.assertEqual(first["paths"],old["paths"])
        self.assertEqual(first["candidate_terminal_direction_count"],25)
        self.assertEqual(first["candidate_count"],491)
        self.assertEqual(len(last["paths"]),9)
        self.assertFalse(terminals(first)&terminals(last))
        self.assertEqual(len(terminals(first)|terminals(last)),25)


class FeeCoverageTests(unittest.TestCase):
    def setUp(self):
        self.plan=pages(FeeConversionIndex([pool(f"p{i}",WSOL,"A") for i in range(4)]))[0]
        self.parent=dict(route_mints=["A"],fee_conversion_portfolio={
            "preflight":[{"candidate_index":0,"status":"ADMITTED"},
                {"candidate_index":1,"status":"PREFLIGHT_BLOCKED","diagnostics":["no source array"]},
                {"candidate_index":2,"status":"ADMITTED"},
                {"candidate_index":3,"status":"PORTFOLIO_PATH_LIMIT"}],
            "contextual_outcomes":[{"candidate_index":0,"status":"FEE_ONLY_CONTEXTUAL_SOURCE_CAPTURED"},
                {"candidate_index":2,"status":"FEE_ONLY_CONTEXTUAL_SOURCE_BLOCKED","diagnostic":"absent account"}]})

    def test_capture_rejection_and_path_limit_are_separate(self):
        with patch("arb.m5_fee_path_portfolio.verify_portfolio",return_value=[{"candidate_index":0}]):
            rows=path_coverage(self.parent,self.plan)
        self.assertEqual([r["status"] for r in rows],
                         ["CAPTURED","PREFLIGHT_REJECTED","CONTEXTUAL_REJECTED","UNATTEMPTED"])
        self.assertEqual([r["source_context_verified"] for r in rows],[True,False,False,False])
        self.assertTrue(all(r["rejection_diagnostics_independently_source_verified"] is False for r in rows))

    def test_rejection_requires_diagnostic_and_disjoint_partition(self):
        with patch("arb.m5_fee_path_portfolio.verify_portfolio",return_value=[{"candidate_index":0}]):
            changed=deepcopy(self.parent)
            changed["fee_conversion_portfolio"]["preflight"][1]["diagnostics"]=[]
            with self.assertRaisesRegex(ValueError,"diagnostic"):
                path_coverage(changed,self.plan)
            changed=deepcopy(self.parent)
            changed["fee_conversion_portfolio"]["preflight"][1]["candidate_index"]=0
            with self.assertRaisesRegex(ValueError,"index"):
                path_coverage(changed,self.plan)

    def test_all_preflight_rejections_and_absent_evidence_do_not_create_captures(self):
        parent=dict(route_mints=["A"],fee_conversion_source=dict(status="FEE_ONLY_PATH_UNAVAILABLE",
            preflight_failures=[{"candidate_index":i,"diagnostic":"missing source array"} for i in range(4)]))
        rows=path_coverage(parent,self.plan)
        self.assertTrue(all(r["status"]=="PREFLIGHT_REJECTED" for r in rows))
        self.assertTrue(all(r["source_context_verified"] is False for r in rows))
        rows=path_coverage({"route_mints":["A"]},self.plan)
        self.assertTrue(all(r["status"]=="UNATTEMPTED" for r in rows))

    def test_duplicate_path_or_foreign_start_is_rejected(self):
        for plan in ({**self.plan,"paths":[self.plan["paths"][0]]*2},
                     {**self.plan,"start_mint":"foreign"}):
            with self.assertRaises(ValueError):path_coverage(self.parent,plan)


@unittest.skipUnless(os.environ.get("M5_FEE_PAGE_SOURCE"),"retained page captures not selected")
class RetainedFeeCoverageTests(unittest.TestCase):
    def test_eight_verified_paths_and_one_uncaptured_rejection(self):
        root=Path(os.environ["M5_FEE_PAGE_SOURCE"])
        captured=set();rejected=set();sampled=set();observations=0
        inventories=list(root.glob("epoch-*/source/economic-source-inventory.json"))
        self.assertEqual(len(inventories),3)
        for path in inventories:
            source=json.loads(path.read_bytes())
            row=source["routes"][0]
            fixture=json.loads((path.parent/row["fixture"]).read_bytes())
            self.assertEqual(source["fee_terminal_page"],1)
            for coverage in path_coverage(fixture,row["fee_conversion_path_candidates"]):
                key=tuple(tuple(l[k] for k in ("venue","pool","input","output")) for l in coverage["legs"])
                sampled.add(key)
                if coverage["status"]=="CAPTURED":
                    observations+=1;captured.add(key)
                elif coverage["status"]!="UNATTEMPTED":rejected.add(key)
        self.assertEqual(len(sampled),9)
        self.assertEqual(observations,9)
        self.assertEqual(len(captured),8)
        self.assertEqual(len(rejected-captured),1)
        self.assertEqual(sampled-captured-rejected,set())


if __name__=="__main__":unittest.main()
