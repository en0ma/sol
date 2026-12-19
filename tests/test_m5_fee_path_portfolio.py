import unittest
from unittest.mock import patch
from arb.m5_fee_path_portfolio import prepare_portfolio,bind_portfolio,verify_portfolio,isolated_parent,POLICY
from arb.m5_fee_conversion_paths import WSOL,SAFE

def plan():
    return {"status":"FEE_CONVERSION_TOPOLOGY_ONLY","start_mint":"a","conversion_quoted":False,
        "paths":[{"legs":[{"venue":"orca","pool":"p"+str(i),"input":WSOL,"output":"a"}]}
                 for i in range(3)],**SAFE}

def loader(leg):
    p=leg["pool"]
    return [p,WSOL,"a","aux"+p],{"pool":p,"venue":leg["venue"],"auxiliary":{}}

class PortfolioTests(unittest.TestCase):
    def test_union_budget_preserves_candidates(self):
        r=prepare_portfolio(plan(),"a",["route","a"],load_leg=loader,
            optional_addresses=lambda leg:[],max_accounts=7)
        self.assertEqual(r["portfolio_policy"],POLICY)
        self.assertEqual([p["candidate_index"] for p in r["portfolio_paths"]],[0,1])
        self.assertEqual(len(r["combined_addresses"]),7)
        self.assertEqual([p["status"] for p in r["portfolio_preflight"]],
            ["ADMITTED","ADMITTED","PREFLIGHT_BLOCKED"])
        self.assertTrue(all(p["combined_addresses"]==r["combined_addresses"] for p in r["portfolio_paths"]))
    def test_contextual_failure_does_not_hide_later_path(self):
        r=prepare_portfolio(plan(),"a",["route","a"],load_leg=loader,optional_addresses=lambda leg:[])
        parent={"state_account_manifest_sha256":"m","state_accounts_observed_slot":7}
        def bind(parent,p,accounts,validate_fixture):
            if p["candidate_index"]==0:
                raise ValueError("missing account")
            return {"candidate_index":p["candidate_index"],"fixture":{"state_account_manifest_sha256":str(p["candidate_index"])},**SAFE}
        with patch("arb.m5_fee_path_portfolio.bind_fee_capture",side_effect=bind):
            selected,portfolio=bind_portfolio(parent,r,{},validate_fixture=lambda f:None)
        self.assertEqual(selected["candidate_index"],1)
        self.assertEqual(len(portfolio["captured"]),2)
        self.assertEqual(portfolio["contextual_outcomes"][0]["status"],"FEE_ONLY_CONTEXTUAL_SOURCE_BLOCKED")
    def test_isolated_parent_cannot_recurse(self):
        p={"fee_conversion_portfolio":{},"fee_conversion_source":{"old":1},"accounts":{}}
        q=isolated_parent(p,{"new":2})
        self.assertNotIn("fee_conversion_portfolio",q)
        self.assertEqual(q["fee_conversion_source"],{"new":2})
        self.assertIn("fee_conversion_portfolio",p)
    def test_malformed_topology_rejected_before_preflight(self):
        p=plan();p["paths"][1]["legs"][0]["input"]="wrong"
        with self.assertRaises(ValueError):
            prepare_portfolio(p,"a",["route"],load_leg=loader,optional_addresses=lambda leg:[])


class FeeBatchRotationTests(unittest.TestCase):
    def test_six_rotations_reach_all_sixteen_paths_without_exceeding_three(self):
        paths=[{"legs":[{"venue":"orca","pool":f"pool{i}","input":WSOL,"output":"A"}]}
               for i in range(16)]
        plan=dict(status="FEE_CONVERSION_TOPOLOGY_ONLY",start_mint="A", paths=paths,
                  conversion_quoted=False, **SAFE)
        def loader(leg):
            return [leg["pool"],WSOL,"A"], {"pool":leg["pool"],"venue":"orca","auxiliary":{}}
        seen=set()
        for offset in range(0,18,3):
            prepared=prepare_portfolio(plan,"A",["route"],load_leg=loader,
                                      optional_addresses=lambda leg:[],batch_offset=offset)
            captured=[p["candidate_index"] for p in prepared["portfolio_paths"]]
            self.assertEqual(captured,[(offset+i)%16 for i in range(3)])
            self.assertLessEqual(len(prepared["combined_addresses"]),100)
            self.assertEqual(len(prepared["portfolio_preflight"]),16)
            seen.update(captured)
        self.assertEqual(seen,set(range(16)))
        for invalid in (True,-1,1.5):
            with self.assertRaises(ValueError):
                prepare_portfolio(plan,"A",["route"],load_leg=loader,
                    optional_addresses=lambda leg:[],batch_offset=invalid)


