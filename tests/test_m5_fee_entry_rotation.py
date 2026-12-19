"""Synthetic rotation faults and retained inventory identities; no mock profits."""
from copy import deepcopy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from arb.m5_fee_conversion_paths import (
    FeeConversionIndex,WSOL,SAFE,ENTRY_ROTATION_POLICY,balanced_entries,
    terminal_page_size,validate_entry_rotation,
)
from arb.m5_economic_campaign import audit_economic_fee_topology
from arb import m5_refresh_epoch as epoch
from arb.continuous_source_scanner import VALIDATED_NATIVE_POLICY


def pool(key,a,b,venue="orca"):
    return dict(address=key,mints=[a,b],venue=venue,verified=True)


def terminal_keys(plan):
    return [tuple(p["legs"][-1][k] for k in ("venue","pool","input","output")) for p in plan["paths"]]


class EntryRotationTests(unittest.TestCase):
    def setUp(self):
        self.pools=[pool(f"entry{i}",WSOL,"H","meteora_dlmm") for i in range(20)]
        self.pools.extend([pool("orca",WSOL,"H"),pool("cpmm",WSOL,"H","raydium_cpmm")])
        self.pools.extend(pool(f"end{i}","H","A","meteora_dlmm") for i in range(25))
        self.index=FeeConversionIndex(self.pools)

    def plan(self,rotation=0,page=1,limit=16):
        return self.index.candidates("A",[],limit=limit,diverse=True,terminal_diverse=True,
            terminal_page=page,entry_rotation=rotation)

    def test_rotation_preserves_terminal_page_and_full_candidate_count(self):
        old=self.index.candidates("A",[],limit=16,diverse=True,terminal_diverse=True,terminal_page=1)
        zero=self.plan()
        self.assertEqual(old["paths"],zero["paths"])
        changed=self.plan(1)
        self.assertEqual(terminal_keys(old),terminal_keys(changed))
        self.assertNotEqual(old["paths"],changed["paths"])
        self.assertEqual(changed["candidate_count"],550)
        self.assertEqual(changed["sample_policy"],ENTRY_ROTATION_POLICY)
        self.assertEqual(terminal_page_size(changed),9)
        validate_entry_rotation(changed)
        self.assertTrue(all(p["legs"][0]["venue"]=="orca" for p in changed["paths"]))
        wrapped=self.index.candidates("A",[],limit=16,diverse=True,
            terminal_diverse=True,terminal_page=1,entry_rotation=23)
        self.assertEqual(changed["paths"],wrapped["paths"])
        self.assertEqual(changed["entry_rotation_hubs"],wrapped["entry_rotation_hubs"])

    def test_full_cycle_reaches_every_entry_without_materializing_all_paths(self):
        seen=set()
        for rotation in range(22):
            p=self.plan(rotation)
            seen.update(path["legs"][0]["pool"] for path in p["paths"])
            self.assertEqual(len(p["paths"]),9)
            self.assertFalse(p["conversion_quoted"])
        self.assertEqual(seen,{p["address"] for p in self.pools[:22]})

    def test_small_terminal_set_does_not_collapse_duplicate_endings(self):
        self.index=FeeConversionIndex(self.pools[:22]+self.pools[22:24])
        for rotation in (0,1,2,21,22):
            p=self.plan(rotation,page=0)
            keys=[tuple(tuple(l[k] for k in ("venue","pool","input","output"))
                        for l in path["legs"]) for path in p["paths"]]
            self.assertEqual(len(keys),16)
            self.assertEqual(len(set(keys)),16)

    def test_balanced_entries_are_stable_and_reuse_does_not_exclude_pools(self):
        edges=self.index._pairs[(WSOL,"H")]
        reused={edges[-1]}
        ordered=balanced_entries(edges,reused)
        self.assertEqual(ordered,balanced_entries(edges[::-1],reused))
        self.assertEqual(set(ordered),set(edges))
        self.assertEqual(len({e[0] for e in ordered[:3]}),3)
        reverse=FeeConversionIndex(self.pools[::-1])
        self.assertEqual(self.plan(2),reverse.candidates("A",[],limit=16,diverse=True,
            terminal_diverse=True,terminal_page=1,entry_rotation=2))

    def test_direct_and_native_start_paths_are_preserved(self):
        i=FeeConversionIndex([pool("direct",WSOL,"A")])
        p=i.candidates("A",[],diverse=True,terminal_diverse=True,terminal_page=0,entry_rotation=100)
        self.assertEqual(p["paths"][0]["legs"][0]["pool"],"direct")
        self.assertEqual(p["entry_rotation_hubs"],[])
        validate_entry_rotation(p)
        p=i.candidates(WSOL,[],diverse=True,terminal_diverse=True,terminal_page=0,entry_rotation=100)
        self.assertEqual(p["paths"],[])
        validate_entry_rotation(p)

    def test_invalid_offsets_and_corrupt_metadata_fail_closed(self):
        for value in (True,-1,"2",1.5):
            with self.assertRaises(ValueError):self.plan(value)
        with self.assertRaises(ValueError):self.index.candidates("A",[],entry_rotation=0)
        for key,value in (("rotation_offset",999),("entry_direction_count",True),
                ("entry_venue_count",8),("ordered_entry_inventory_sha256","bad")):
            bad=self.plan(2);bad["entry_rotation_hubs"][0][key]=value
            with self.assertRaises(ValueError):validate_entry_rotation(bad)
        bad=self.plan(2);bad["entry_rotation_hubs"]*=2
        with self.assertRaises(ValueError):validate_entry_rotation(bad)

    def test_economic_audit_accepts_rotated_page_and_rejects_unknown_policy(self):
        p=self.plan(2)
        row=dict(fee_conversion_path_candidates=p,fixture_sha256="a"*64,start_mint="A",source_slot=100)
        expected=dict(start_mint="A",source_slot=100)
        with patch("arb.next_ten_fork_pool_probe.contextual_pricing_clock",return_value={}),patch(
                "arb.m5_fee_conversion_audit.audit_fee_source",return_value=expected):
            self.assertEqual(audit_economic_fee_topology(row,{}),expected)
            row["fee_conversion_path_candidates"]["entry_rotation_hubs"][0]["rotation_offset"]+=1
            with self.assertRaises(ValueError):audit_economic_fee_topology(row,{})

    def test_epoch_rebuilds_rotated_entry_after_hash_rebinding(self):
        plan=self.plan(2)
        config=dict(capture_limit=3,capture_seconds=120,pricing_seconds=120,max_slot_lag=16,
            max_age_seconds=60,route_offset=0,fee_batch_offset=0,fee_terminal_page=1,fee_entry_rotation=2)
        report=dict(native_quote_policy=VALIDATED_NATIVE_POLICY,fee_terminal_page=1,fee_entry_rotation=2,
            fee_portfolio_batch_offset=0,capture_rotation={"requested_offset":0},capture_limit=3,
            maximum_slot_lag=16,capture_seconds=120,pricing_seconds=120)
        readiness={"authenticated_pools":{}}
        for p in self.pools:
            readiness["authenticated_pools"].setdefault(p["venue"],[]).append(dict(pool=p["address"],mints=p["mints"]))
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);(root/"source").mkdir()
            epoch.save(root/"readiness.json",readiness)
            epoch.save(root/"source/shadow-economic-report.json",report)
            path=root/"source/economic-source-inventory.json"
            source=dict(routes=[dict(start_mint="A",legs=[],fee_conversion_path_candidates=plan)])
            epoch.save(path,source)
            state=dict(policy=epoch.POLICY,config=config,net_profit_verified=False,
                readiness_sha256=epoch.load(root/"readiness.json")[1],source_artifacts=epoch.artifacts(root/"source"),**SAFE)
            self.assertEqual(epoch.evidence(root,state),report)
            source["routes"][0]["fee_conversion_path_candidates"]=self.plan(1)
            epoch.save(path,source);state["source_artifacts"]=epoch.artifacts(root/"source")
            with self.assertRaisesRegex(ValueError,"does not reproduce"):epoch.evidence(root,state)


@unittest.skipUnless(os.environ.get("M5_FEE_PAGE_HINTS"),"retained topology not selected")
class RetainedEntryTests(unittest.TestCase):
    def test_real_inventory_has_alternate_entry_venues_with_same_terminal_page(self):
        root=Path(os.environ["M5_FEE_PAGE_HINTS"])
        readiness=json.loads((root/"full-authenticated-pool-inventory.json").read_bytes())
        source=json.loads((root/"economic-source-inventory.json").read_bytes())
        route=next(r for r in source["candidate_routes"] if r["id"]=="EC-02711")
        pools=[pool(p["pool"],*p["mints"],v) for v,rows in readiness["authenticated_pools"].items() for p in rows]
        index=FeeConversionIndex(pools)
        plans=[index.candidates(route["start_mint"],route["legs"],limit=16,diverse=True,
            terminal_diverse=True,terminal_page=1,entry_rotation=r) for r in (0,2,4)]
        self.assertTrue(all(terminal_keys(p)==terminal_keys(plans[0]) for p in plans))
        self.assertTrue(all(p["candidate_count"]==491 for p in plans))
        self.assertEqual(len({p["legs"][0]["venue"] for plan in plans[1:] for p in plan["paths"]}),5)
        for plan in plans:validate_entry_rotation(plan)


if __name__=="__main__":unittest.main()
