import unittest
from collections import Counter
from copy import deepcopy
from arb.m5_capture_blocked_reroute import failed_direction, choose_routes, BLOCKER
from arb.m5_economic_campaign import SAFE, identity

def leg(v,p,a,b):
    return dict(venue=v,pool=p,input=a,output=b)

class CaptureBlockedRerouteTests(unittest.TestCase):
    def setUp(self):
        self.legs=[leg("meteora_dlmm","empty","A","B"),leg("raydium_cpmm","return","B","A")]
        self.row={"id":"EC-00000","status":"SOURCE_CAPTURE_BLOCKED","diagnostic":BLOCKER,
                  "error_class":"ValueError","legs":self.legs,
                  "shared_direction_preflight_evidence":{"blocked_loads":1,"events":[{
                     "outcome":"PRELIMINARY_LOAD_BLOCKED","direction":["meteora_dlmm","empty","A","B","initialized_bitmap_path"],
                     "error_class":"ValueError"}],**SAFE},**SAFE}
    def test_exact_direction(self):
        key,index,_=failed_direction(self.row)
        self.assertEqual((key,index),(identity(self.legs)[0],0))
    def test_ambiguous_direction_fails(self):
        row=deepcopy(self.row)
        row["shared_direction_preflight_evidence"]["events"]*=2
        with self.assertRaises(ValueError):failed_direction(row)
    def test_mismatching_direction_fails(self):
        row=deepcopy(self.row)
        row["shared_direction_preflight_evidence"]["events"][0]["direction"][1]="different-pool"
        with self.assertRaises(ValueError):failed_direction(row)
    def test_prior_route_and_blocked_direction_not_selected(self):
        key,_,_=failed_direction(self.row)
        path=identity(self.legs)
        alt=("orca","alt","A","B")
        pools=[dict(venue=e[0],address=e[1],mints=list(e[2:])) for e in (*path,alt)]
        pairs={("A","B"):[path[0],alt],("B","A"):[path[1]]}
        parent=dict(retry_id="EC-00000",original_id="EC-00000",legs=path,hops=2,start_mint="A",
                    failed_direction=list(key),blocked_legs=[0],empty_legs=[0])
        rows,_,attempts,_=choose_routes([parent],pairs,pools,{path},Counter({key:1}),Counter())
        self.assertEqual(len(rows),1)
        self.assertEqual(identity(rows[0]["legs"]),(alt,path[1]))
        self.assertEqual(attempts[0]["remaining_historical_empty_directions"],0)
