import random
import unittest
from arb.m5_connectivity_discovery import topology, summarize, target_order, campaign


def p(k,a,b):
    return dict(address=str(k),venue='orca',mints=[a,b])


class ConnectivityTests(unittest.TestCase):
    def test_cycle_lengths_against_exhaustive_search(self):
        rng=random.Random(29)
        for _ in range(500):
            nodes=list('ABCDEFGH'); pools=[]
            for i,a in enumerate(nodes):
                for b in nodes[i+1:]:
                    for _ in range(rng.choices([0,1,2],[7,3,1])[0]):
                        pools.append(p(len(pools),a,b))
            adj,degree,actual=topology(pools)
            expected={}
            for start in adj:
                def dfs(current,used,visited):
                    for pool in pools:
                        if pool['address'] in used or current not in pool['mints']:continue
                        dest=next(m for m in pool['mints'] if m!=current)
                        length=len(used)+1
                        if dest==start:
                            if length>=2:expected[start]=min(expected.get(start,7),length)
                        elif dest not in visited and length<6:
                            dfs(dest,used|{pool['address']},visited|{dest})
                dfs(start,set(),{start})
            self.assertEqual(actual,expected)

    def test_leaf_priority_and_duplicate(self):
        pools=[p(1,'A','H'),p(2,'H','X'),p(3,'X','Y'),p(4,'Y','H'),p(5,'Z','Q')]
        self.assertEqual(target_order(pools)[0],'A')
        self.assertEqual(summarize(pools+[pools[0]])['single_pool_mints'],3)
        with self.assertRaises(ValueError):topology(pools+[p(1,'C','H')])

    def test_all_verified_hints_admitted_no_count_cap(self):
        pools=[p(0,'A','H'),p(1,'H','X')]
        def auth(a):return {**p(a,'A','X' if a=='2' else 'NEW'+a),'verified':True,'slot':42}
        report=campaign(pools,deadline=1,now=lambda:0,
            query=lambda m,k:[{'address':str(i)} for i in range(1600)],authenticate=auth)
        self.assertEqual(len(report['source_verified_new_pools']),1598)
        self.assertEqual(report['additional_hint_cycle_starts'],['A','H','X'])
        self.assertIsNone(report['pool_count_limit'])

    def test_deadline_retains_unattempted(self):
        ticks=iter([0,0,2]);pools=[p(1,'A','H')]
        r=campaign(pools,deadline=1,now=lambda:next(ticks),query=lambda *a:[{'address':'2'},{'address':'3'}],
            authenticate=lambda a:{**p(a,'A','H'),'verified':True,'slot':1})
        self.assertEqual(r['stop_reason'],'TIME_BUDGET_REACHED')
        self.assertEqual(r['indexed_addresses_not_attempted'],['3'])
        self.assertEqual(len(r['unqueried_mints']),1)

    def test_unverified_result_and_rate_limit(self):
        def auth(a):
            if a=='3':raise RuntimeError('rate limit')
            return {**p(a,'A','H'),'verified':False,'slot':1}
        r=campaign([p(1,'A','H')],deadline=1,now=lambda:0,
            query=lambda *a:[{'address':a} for a in ('2','3','4')],authenticate=auth)
        self.assertEqual(r['stop_reason'],'SOURCE_RATE_LIMITED')
        self.assertEqual(r['indexed_addresses_not_attempted'],['4'])
        self.assertEqual(len(r['errors']),2)
        self.assertFalse(r['source_verified_new_pools'])

if __name__=='__main__':unittest.main()
