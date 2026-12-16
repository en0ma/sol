import unittest
from arb.m5_combined_replacement import combine
from arb.m5_economic_campaign import SAFE,candidate_manifest
from arb.m5_economic_continuation import CONTINUATION_ORDER,canonical_digest

def stage(routes,parents):
    rows,d=candidate_manifest(routes)
    w={"policy":CONTINUATION_ORDER,"parent_source_inventory_sha256":"a"*64,
        "parent_candidate_inventory_sha256":d,"previous_progress_sha256":canonical_digest(parents),
        "parent_candidate_count":len(rows),"start_offset":0,"stop_offset":len(rows),
        "global_candidate_ids":[r["id"] for r in rows],"candidate_routes":rows,
        "window_candidate_inventory_sha256":d,**SAFE}
    return {"window":w,"attempts":parents,"fresh_source_capture":False,
        "original_queue_coverage_modified":False,**SAFE}

def route(pool):
    return {"hops":2,"start_mint":"a","legs":[
        {"venue":"orca","pool":pool,"input":"a","output":"b"},
        {"venue":"raydium_cpmm","pool":"common","input":"b","output":"a"}],**SAFE}

def parent(rid,selected):
    return {"retry_id":rid,"original_id":"old-"+rid,"source_slot":10,
        "fixture_sha256":"f"*64,"manifest_sha256":"a"*64,"hops":2,
        "start_mint":"a","blocked_legs":[0],"empty_legs":[0],"status":"selected" if selected else "unresolved",
        "replacement_id":"EC-00000" if selected else None,**SAFE}

class CombinedTests(unittest.TestCase):
    def plans(self):
        a=stage([route("p")],[parent("1",True),parent("2",False),parent("3",False)])
        b=stage([route("q")],[{**parent("2",True),"first_stage_status":"unresolved"},
                             {**parent("3",False),"first_stage_status":"unresolved"}])
        return a,b
    def test_global_identity_and_stage_local_identity(self):
        a,b=self.plans()
        w,m,u=combine(a,b)
        self.assertEqual(w["global_candidate_ids"],["EC-00000","EC-00001"])
        self.assertEqual([r["stage_local_id"] for r in m],["EC-00000","EC-00000"])
        self.assertEqual([r["retry_id"] for r in m],["1","2"])
        self.assertEqual([r["retry_id"] for r in u],["3"])
    def test_duplicate_route_rejected(self):
        a,b=self.plans()
        b=stage([route("p")],b["attempts"])
        with self.assertRaisesRegex(ValueError,"duplicate route"):
            combine(a,b)
    def test_parent_source_tamper_rejected(self):
        a,b=self.plans()
        b["attempts"][0]["source_slot"]=11
        with self.assertRaisesRegex(ValueError,"parent identity"):
            combine(a,b)
    def test_missing_parent_rejected(self):
        a,b=self.plans()
        b["attempts"].pop()
        with self.assertRaisesRegex(ValueError,"exactly unresolved"):
            combine(a,b)
