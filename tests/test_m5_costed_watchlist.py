"""Uniqueness/capability controls; historical source replay is selected explicitly."""
from copy import deepcopy
import os
from pathlib import Path
import unittest

from arb.m5_costed_watchlist import build,validate,topology_keys,campaign_records,epoch_records,recovery_targets
from arb.m5_economic_campaign import SAFE,refresh_target_manifest
from arb.m5_refresh_epoch import load


def route():
    return {"id":"EC-00000","hops":3,"start_mint":"A","legs":[
        dict(venue="orca",pool="p",input="A",output="B"),
        dict(venue="raydium_cpmm",pool="q",input="B",output="C"),
        dict(venue="meteora_dlmm",pool="r",input="C",output="A")],**SAFE}


def proof(**extra):
    return {**dict(campaign="test",candidate_id="EC-00000",source_slot=1,costed_model=True,
        evidence_sha256="a"*64,fixture_sha256="b"*64,manifest_sha256="c"*64),**extra}


class CostedWatchlistTests(unittest.TestCase):
    def test_ids_sizes_profit_and_epochs_do_not_create_routes(self):
        a=route();b=deepcopy(a);b.update(id="EC-99999",amount=100,estimated_net=-5000)
        self.assertEqual(topology_keys(a),topology_keys(b))
        first=build([(a,proof())]);second=build([(a,proof()),(b,proof(campaign="refresh",source_slot=2))])
        self.assertEqual(second["unique_directed_cycles"],1)
        self.assertEqual(second["costed_start_variants"],1)
        self.assertEqual(first["candidate_routes"],second["candidate_routes"])
        self.assertEqual(build([(a,proof()),(a,proof())]),first)
        self.assertFalse(second["current_cost_verified"])

    def test_start_rotation_is_grouped_but_economics_is_preserved(self):
        a=route();b=deepcopy(a);b["legs"]=b["legs"][1:]+b["legs"][:1];b["start_mint"]="B"
        self.assertNotEqual(topology_keys(a)[0],topology_keys(b)[0])
        self.assertEqual(topology_keys(a)[1],topology_keys(b)[1])
        watch=build([(a,proof()),(b,proof())])
        self.assertEqual(watch["unique_directed_cycles"],1)
        self.assertEqual(watch["costed_start_variants"],2)
        self.assertEqual(len(refresh_target_manifest(validate(watch))["candidate_routes"]),2)
        self.assertEqual(watch,build([(b,proof()),(a,proof())]))

    def test_reverse_direction_and_different_pool_are_distinct(self):
        a=route();b=deepcopy(a)
        b["legs"]=[dict(l,input=l["output"],output=l["input"]) for l in reversed(b["legs"])]
        c=deepcopy(a);c["legs"][1]["pool"]="different"
        self.assertEqual(build([(r,proof()) for r in (a,b,c)])["unique_directed_cycles"],3)

    def test_unproven_costs_do_not_enter_watchlist_or_inflate_growth(self):
        p=proof();p["costed_model"]=False
        with self.assertRaises(ValueError):build([(route(),p)])
        watch=build([(route(),proof())])
        other=route();other["legs"][0]["pool"]="new"
        recovery=recovery_targets([(other,p),(other,p)],watch)
        self.assertEqual(recovery["unique_directed_cycles"],1)
        self.assertEqual(recovery["start_variants"],1)
        self.assertFalse(recovery["costed_routes_admitted"])

    def test_mutated_counts_partition_and_evidence_are_rejected(self):
        for mutate in (
            lambda w:w.update(unique_directed_cycles=2),
            lambda w:w.update(costed_start_variants=True),
            lambda w:w["cycles"].append(deepcopy(w["cycles"][0])),
            lambda w:w["cycles"][0]["start_variants"][0].update(candidate_id="EC-12345"),
            lambda w:w["cycles"][0]["start_variants"][0]["evidence"][0].update(costed_model=False),
            lambda w:w.update(current_cost_verified=True),
        ):
            watch=build([(route(),proof())]);mutate(watch)
            with self.assertRaises(ValueError):validate(watch)


@unittest.skipUnless(os.environ.get("M5_COSTED_REPLACEMENT"),"audited campaign artifacts not selected")
class RetainedCostedWatchlistTests(unittest.TestCase):
    def test_merged_discovery_hints_cover_the_complete_watchlist(self):
        from arb.m5_replacement_refresh import merge_topology
        from arb.m5_replacement_topology import pool_index
        from arb.m5_economic_continuation import validate_route_pool_topology
        old=load(Path(os.environ["M5_COSTED_BOUND"])/"latest/full-authenticated-pool-inventory.json")[0]
        current=load(Path(os.environ["M5_FEE_PAGE_HINTS"])/"full-authenticated-pool-inventory.json")[0]
        readiness,counts=merge_topology(old,current)
        self.assertEqual(counts["combined_pool_count"],2321)
        self.assertFalse(readiness["single_context_snapshot"])
        self.assertTrue(readiness["fresh_direction_reauthentication_required"])
        plan=load(Path(os.environ["M5_COSTED_BOUND"])/"combined-plan.json")[0]
        base=load(Path(os.environ["M5_FEE_PAGE_HINTS"])/"economic-source-inventory.json")[0]
        _,pools=pool_index(readiness)
        validate_route_pool_topology(base["candidate_routes"],pools,[])
        validate_route_pool_topology(plan["window"]["candidate_routes"],pools,[])

    def test_campaign_deduplication_and_genuine_costed_variant_promotion(self):
        inventory,ih=load(Path(os.environ["M5_FEE_PAGE_HINTS"])/"economic-source-inventory.json")
        progress,ph=load(os.environ["M5_STANDING_ROUTE_PROGRESS"])
        plan,bh=load(Path(os.environ["M5_COSTED_BOUND"])/"combined-plan.json")
        terminal,th=load(Path(os.environ["M5_COSTED_REPLACEMENT"])/"replacement-terminal.json")
        replacement=dict(candidate_routes=plan["window"]["candidate_routes"],
            candidate_inventory_sha256=plan["window"]["window_candidate_inventory_sha256"])
        options=[("primary",inventory,progress,ih,ph),("replacement",replacement,terminal,bh,th)]
        records=[];native=[]
        for name,source,proofdoc,sh,eh in options:
            records+=campaign_records(name,source,proofdoc,inventory_sha256=sh,evidence_sha256=eh)
            native+=campaign_records(name,source,proofdoc,inventory_sha256=sh,evidence_sha256=eh,require_costed=False)
        self.assertEqual(len(records),2572)
        baseline=build(records)
        self.assertEqual(baseline["costed_start_variants"],2570)
        self.assertEqual(baseline["unique_directed_cycles"],2450)
        self.assertEqual(recovery_targets(native,baseline)["unique_directed_cycles"],171)
        extra=[]
        for root in sorted(Path(os.environ["M5_COSTED_EPOCHS"]).glob("epoch-*")):
            extra+=epoch_records(root)
        expanded=build(records+extra)
        self.assertEqual(len(extra),9)
        self.assertEqual(expanded["costed_start_variants"],2572)
        self.assertEqual(expanded["unique_directed_cycles"],2450)
        self.assertFalse(expanded["current_cost_verified"])
        self.assertEqual(len(validate(expanded)),2572)


if __name__=="__main__":unittest.main()
