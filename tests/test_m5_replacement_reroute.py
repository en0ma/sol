import unittest
from collections import Counter
from arb.opportunity_graph import cycles
from arb.m5_replacement_reroute import reroute,graph_key

def p(venue,address,a,b):
    return {"venue":venue,"address":address,"mints":[a,b],"verified":True}

class RerouteTests(unittest.TestCase):
    def setUp(self):
        self.pools=[p("meteora_dlmm","p","a","b"),p("orca","q","b","c"),
            p("raydium_cpmm","r","c","a"),p("orca","s","a","d"),
            p("raydium_cpmm","t","d","c")]
        self.old=(("meteora_dlmm","p","a","b"),("orca","q","b","c"),("raydium_cpmm","r","c","a"))
    def test_old_cycle_not_consuming_result_budget(self):
        baseline=cycles(self.pools,anchors=["a"],min_hops=3,max_hops=3,max_cycles=1,
            truncate=True,maximum_pools=None)
        key=tuple((e["venue"],e["pool"],e["input"]) for e in baseline[0]["legs"])
        stats={}
        new=cycles(self.pools,anchors=["a"],min_hops=3,max_hops=3,max_cycles=1,
            truncate=True,maximum_pools=None,excluded_cycle_identities={key},search_stats=stats)
        self.assertEqual(len(new),1)
        self.assertEqual(stats["previously_sampled_cycles_skipped"],1)
    def test_changed_mint_path_and_direction(self):
        parent={"retry_id":"A","hops":3,"start_mint":"a","legs":self.old,
            "blocked_legs":[0],"empty_legs":[0]}
        chosen,attempts,searches=reroute(self.pools,[parent],{self.old},
            Counter({self.old[0]:1}),Counter({self.old[0]:1}),Counter())
        self.assertEqual(len(chosen),1)
        self.assertTrue(attempts[0]["changed_intermediate_mint_path"])
        self.assertEqual(attempts[0]["replaced_empty_legs"],1)
        self.assertEqual(len(searches),1)
    def test_no_candidate_retained_as_attempt(self):
        parent={"retry_id":"A","hops":3,"start_mint":"x","legs":self.old,
            "blocked_legs":[0],"empty_legs":[0]}
        chosen,attempts,_=reroute(self.pools,[parent],set(),Counter(),Counter(),Counter())
        self.assertFalse(chosen)
        self.assertEqual(len(attempts),1)
        self.assertEqual(attempts[0]["status"],"NO_NOVEL_GRAPH_ALTERNATIVE_IN_INDEX")
    def test_priority_does_not_remove_historical_direction(self):
        rows=cycles(self.pools[:3],anchors=["a"],min_hops=3,max_hops=3,max_cycles=10,
            truncate=True,maximum_pools=None,direction_priority={self.old[0]:(1,1,1)})
        self.assertIn(graph_key(self.old),[tuple((e["venue"],e["pool"],e["input"]) for e in r["legs"]) for r in rows])
