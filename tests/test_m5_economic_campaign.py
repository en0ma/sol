import unittest
from copy import deepcopy
from arb.m5_economic_campaign import candidate_routes, rank_positive, GRID, BASE, SAFE, WSOL


def route(mint, hops, label):
    mints = [mint] + [label+str(i) for i in range(hops-1)] + [mint]
    return {"start_mint":mint,"hops":hops,"legs":[
        dict(venue="orca",pool=label+"p"+str(i),input=mints[i],output=mints[i+1])
        for i in range(hops)],**SAFE}


def row(rid, mint, net, *, amount=BASE):
    samples=[]
    for a in GRID:
        n=net if a==amount else -1
        cost=2
        samples.append(dict(amount=a,status="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY",output=a+n+cost,
            gross=n+cost,estimated_message_fee=cost,estimated_net=n,net_profit_verified=False,**SAFE))
    return dict(id=rid,start_mint=mint,source_slot=42,manifest_sha256="x"*64,net_profit_verified=False,
        size_plan=dict(status="PRIMARY_CONTEXTUAL_SIZE_RESEARCH_ONLY",start_mint=mint,source_slot=42,
            manifest_sha256="x"*64,requested_input=BASE,grid=list(GRID),samples=samples,
            initial_signed_input=amount if net>0 else BASE,positive_estimated_net_samples=int(net>0),
            pricing_clock={"source_slot":42},signed_results_used=False,priority_cost_included=False,
            account_funding_included=False,net_profit_verified=False,**SAFE),**SAFE)


class EconomicCampaignTests(unittest.TestCase):
    def test_length_interleave_and_primary_exclusion(self):
        old=route("A",3,"old")
        primary=[dict(mints=["A"]+[l["output"] for l in old["legs"]],
            venues=[l["venue"] for l in old["legs"]],pools=[l["pool"] for l in old["legs"]])]
        def search(pools,**kw):
            self.assertIsNone(kw["maximum_pools"])
            self.assertTrue(kw["per_anchor"])
            h=kw["max_hops"]
            for m in ("A",WSOL):
                yield m,([old] if h==3 and m=="A" else [])+[route(m,h,str(h)+m)],{"stop_reason":None}
        selected,stats=candidate_routes([{}]*2200,primary,search=search,anchors=["A",WSOL],deadline=1,now=lambda:0)
        self.assertEqual([r["hops"] for r in selected],[2,3,4,5,6]*2)
        self.assertEqual([r["start_mint"] for r in selected],[WSOL]*5+["A"]*5)
        self.assertNotIn(old,selected)
        self.assertEqual(stats["per_length"]["2"]["routes"],2)
        self.assertEqual({r["legs"][0]["input"] for r in selected if r["hops"]==2},{"A",WSOL})
        self.assertEqual(stats["primary_routes_excluded"],1)

    def test_deadline_and_empty_anchors(self):
        calls=[]
        def search(*a,**k):
            calls.append(k); yield "A",[route("A",k["max_hops"],str(k["max_hops"]))],{"stop_reason":"CYCLE_LIMIT"}
        self.assertEqual(candidate_routes([],[],search=search,anchors=[],deadline=1,now=lambda:0)[0],[])
        self.assertEqual(candidate_routes([],[],search=search,anchors=["A"],deadline=0,now=lambda:0)[0],[])
        self.assertEqual(calls,[])

    def test_rank_only_positive_and_within_mint(self):
        rows=[row("a","A",1),row("b","A",10,amount=300000),row("c","B",1000000),row("d","B",0)]
        ranked=rank_positive(rows)
        self.assertEqual([r["id"] for r in ranked],["b","c","a"])
        self.assertEqual(ranked[0]["amount"],300000)

    def test_unknown_cost_never_positive(self):
        r=row("a","A",100)
        p=r["size_plan"]
        for s in p["samples"]:
            s.update(estimated_message_fee=None,estimated_net=None)
        p.update(positive_estimated_net_samples=0,initial_signed_input=BASE)
        self.assertEqual(rank_positive([r]),[])

    def test_tampering_rejected(self):
        original=row("a","A",10)
        for key,value in (("source_slot",43),("initial_signed_input",30000),
                          ("signed_results_used",True),("pricing_clock",None)):
            r=deepcopy(original);r["size_plan"][key]=value
            with self.assertRaises(ValueError):rank_positive([r])
        r=deepcopy(original);r["size_plan"]["samples"][0]["estimated_net"]=1
        with self.assertRaises(ValueError):rank_positive([r])
        with self.assertRaises(ValueError):rank_positive([original,original])

    def test_incomplete_source_inventory_rejected(self):
        from arb.m5_economic_campaign import validate_source_inventory
        r=dict(id="EC-00000",fixture="economic-source-00000.json",status="SOURCE_CAPTURED",
            source_slot=42,fixture_sha256="a"*64,manifest_sha256="b"*64,**SAFE)
        source=dict(status="ECONOMIC_SOURCE_RESEARCH_ONLY",candidate_count=2,routes=[r],
            source_captured=1,unattempted_candidates=1,stop_reason="TIME_BUDGET_REACHED",
            excluded_from_primary_inventory=True,**SAFE)
        self.assertEqual(validate_source_inventory(source),[r])
        for key,value in (("source_captured",0),("unattempted_candidates",0),
                          ("stop_reason",None),("excluded_from_primary_inventory",False)):
            with self.assertRaises(ValueError):validate_source_inventory({**source,key:value})
        with self.assertRaises(ValueError):validate_source_inventory({**source,"routes":[{**r,"id":"EC-00001"}]})

if __name__=="__main__":unittest.main()
