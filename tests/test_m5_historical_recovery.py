import unittest
from copy import deepcopy
from arb.m5_historical_recovery import validate_baseline,SAFE

class HistoricalRecoveryTests(unittest.TestCase):
    def baseline(self):
        rows=[dict(id="3H-%02d"%(i+1),fixture="source-%02d.json"%i,
            source_status="CAPTURED",source_fixture_sha256="a"*64,
            mints=["A","B","C","A"],pools=["p","q","r"],**SAFE) for i in range(140)]
        reports=[]
        for i in range(10):
            assigned=rows[i::10]
            count=12 if i==0 else 11
            accepted=assigned[:count]
            reports.append(dict(shard=i,attempted=14,verified=count,independently_audited=count,
                route_ids=[r["id"] for r in assigned],verified_route_ids=[r["id"] for r in accepted],
                distinct_packet_signatures=[r["id"]+s for r in accepted for s in ("a","b")],
                audited_source_bindings=[dict(id=r["id"],fixture_sha256=r["source_fixture_sha256"],
                    pools=r["pools"],start_mint="A") for r in accepted],
                failures=[dict(id=r["id"],start_mint="A") for r in assigned[count:]]))
        return dict(status="SOURCE_THREE_HOP_INVENTORY",routes=rows,**SAFE),reports

    def test_complete_rejected_inventory_and_partition(self):
        original,metrics=self.baseline()
        rejected,failures,signatures=validate_baseline(original,metrics)
        self.assertEqual(len(rejected),29)
        self.assertEqual(len(failures),29)
        self.assertEqual(len(signatures),222)
        self.assertEqual([len(rejected[i::3]) for i in range(3)],[10,10,9])

    def test_forged_source_and_replay_rejected(self):
        original,metrics=self.baseline()
        for mutation in ("assignment","signature","source","failure"):
            bad=deepcopy(metrics)
            if mutation=="assignment":bad[0]["route_ids"].reverse()
            if mutation=="signature":bad[1]["distinct_packet_signatures"][0]=bad[0]["distinct_packet_signatures"][0]
            if mutation=="source":bad[0]["audited_source_bindings"][0]["fixture_sha256"]="bad"
            if mutation=="failure":bad[0]["failures"].pop()
            with self.assertRaises(ValueError):validate_baseline(original,bad)

if __name__=="__main__":unittest.main()
