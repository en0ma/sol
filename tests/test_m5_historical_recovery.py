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

    def test_recent_baseline_requires_117_acceptances_and_disjoint_rejected_packets(self):
        from arb.m5_historical_recovery import RECENT_BASELINE_RUN
        original,metrics=self.baseline()
        for shard in range(6):
            m=metrics[shard];r=m["failures"].pop(0);rid=r["id"]
            m["verified"]+=1;m["independently_audited"]+=1
            m["verified_route_ids"].append(rid)
            m["distinct_packet_signatures"].extend((rid+"a",rid+"b"))
            m["audited_source_bindings"].append({"id":rid,"fixture_sha256":"a"*64,
                "pools":["p","q","r"],"start_mint":"A"})
        metrics[0]["distinct_rejected_retry_packet_signatures"]=["old-rejected"]
        metrics[1]["distinct_rejected_prefix_packet_signatures"]=["old-prefix"]
        rejected,failures,signatures=validate_baseline(original,metrics,baseline_run=RECENT_BASELINE_RUN)
        self.assertEqual(len(rejected),23)
        self.assertEqual(len(signatures),236)
        self.assertEqual([len(rejected[i::3]) for i in range(3)],[8,8,7])
        with self.assertRaises(ValueError):validate_baseline(original,metrics)
        metrics[9]["distinct_packet_signatures"][0]="old-prefix"
        with self.assertRaises(ValueError):validate_baseline(original,metrics,baseline_run=RECENT_BASELINE_RUN)

    def test_recent_baseline_artifact_digests_are_pinned(self):
        import tempfile
        from pathlib import Path
        from arb.m5_historical_recovery import baseline_artifacts,RECENT_BASELINE_RUN
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);p=root/"original.json";p.write_text("{}")
            with self.assertRaisesRegex(ValueError,"pinned recent"):
                baseline_artifacts(p,root,RECENT_BASELINE_RUN)
            with self.assertRaises(ValueError):baseline_artifacts(p,root,1)

    def test_primary_325_baseline_pins_eight_rejections_and_all_packet_partitions(self):
        from arb.m5_historical_recovery import PRIMARY_325_RUN,baseline_artifacts
        import tempfile
        from pathlib import Path
        original,metrics=self.baseline()
        for i,m in enumerate(metrics):
            desired=14 if i<2 else 13
            while m["verified"]<desired:
                rid=m["failures"].pop(0)["id"]
                m["verified"]+=1;m["independently_audited"]+=1
                m["verified_route_ids"].append(rid)
                m["distinct_packet_signatures"].extend((rid+"a",rid+"b"))
                m["audited_source_bindings"].append({"id":rid,"fixture_sha256":"a"*64,
                    "pools":["p","q","r"],"start_mint":"A"})
        metrics[0]["distinct_rejected_prefix_packet_signatures"]=["prior-prefix"]
        metrics[1]["distinct_final_rejected_packet_signatures"]=["prior-terminal"]
        metrics[2]["distinct_rejected_retry_packet_signatures"]=["prior-retry"]
        rejected,failures,signatures=validate_baseline(original,metrics,baseline_run=PRIMARY_325_RUN)
        self.assertEqual(len(rejected),8)
        self.assertEqual(len(signatures),267)
        self.assertEqual([len(rejected[i::3]) for i in range(3)],[3,3,2])
        metrics[9]["distinct_packet_signatures"][0]="prior-prefix"
        with self.assertRaises(ValueError):
            validate_baseline(original,metrics,baseline_run=PRIMARY_325_RUN)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);p=root/"original.json";p.write_text("{}")
            with self.assertRaisesRegex(ValueError,"pinned primary 325"):
                baseline_artifacts(p,root,PRIMARY_325_RUN)

    def test_forged_source_and_replay_rejected(self):
        original,metrics=self.baseline()
        for mutation in ("assignment","signature","source","failure"):
            bad=deepcopy(metrics)
            if mutation=="assignment":bad[0]["route_ids"].reverse()
            if mutation=="signature":bad[1]["distinct_packet_signatures"][0]=bad[0]["distinct_packet_signatures"][0]
            if mutation=="source":bad[0]["audited_source_bindings"][0]["fixture_sha256"]="bad"
            if mutation=="failure":bad[0]["failures"].pop()
            with self.assertRaises(ValueError):validate_baseline(original,bad)

    def test_historical_comparison_requires_same_source_and_reports_losses(self):
        from arb.m5_historical_recovery import compare_historical_replays,BASELINE_RUN,BASELINE_SHA
        original,metrics=self.baseline()
        rejected,failures,_=validate_baseline(original,metrics)
        rows=[dict(id=r["id"],source_slot=42,fixture_sha256=r["source_fixture_sha256"],
                   prior_failure=failures[r["id"]],recovered=i<2) for i,r in enumerate(rejected)]
        report=dict(status="HISTORICAL_REPLAY_ARTIFACT_PARTITIONS_RECONCILED",
            baseline_run=BASELINE_RUN,baseline_sha=BASELINE_SHA,attempted=29,
            independently_recovered=2,accepted_ids=sorted(r["id"] for r in rows if r["recovered"]),
            rows=rows,original_sha256="a",metrics_sha256={"test":"b"},source_slot_range=[42,42],
            excluded_from_primary_inventory=True,fresh_source_capture=False,net_profit_verified=False,**SAFE)
        changed=deepcopy(report);changed["rows"][0]["recovered"]=False;changed["rows"][2]["recovered"]=True
        changed["accepted_ids"]=sorted(r["id"] for r in changed["rows"] if r["recovered"])
        result=compare_historical_replays(report,changed)
        self.assertEqual(result["newly_recovered_ids"],[rows[2]["id"]])
        self.assertEqual(result["no_longer_recovered_ids"],[rows[0]["id"]])
        changed["rows"][2]["fixture_sha256"]="bad"
        with self.assertRaisesRegex(ValueError,"source identity"):compare_historical_replays(report,changed)

    def test_terminal_rejection_source_and_packet_binding(self):
        import hashlib,json,tempfile
        from pathlib import Path
        from unittest.mock import patch
        from arb.m5_three_hop_atomic_inventory import audit_final_rejected_receipts
        original,_=self.baseline()
        row=original["routes"][0].copy()
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            fixture={"state_accounts_observed_slot":42}
            raw=json.dumps(fixture).encode()
            (root/row["fixture"]).write_bytes(raw)
            row.update(source_fixture_sha256=hashlib.sha256(raw).hexdigest(),
                atomic_build_status="SIGNED_ATOMIC_PACKET_BUILT",
                simulation_status="SIGNED_SIMULATION_NOT_VERIFIED",
                signed_transaction_signature="terminal-test",signed_exact_input_base_units=100,
                venues=["orca","raydium_cpmm","meteora_damm_v2"],
                signed_exact_input_attempts=[{"amount_base_units":100,"status":"RECEIPT_RETURNED"}])
            receipt={"recorded_rejected_positive_response":{"test":True},"signed_transaction_signature":"terminal-test"}
            path=root/("receipt-"+row["id"]+".json");path.write_text(json.dumps(receipt))
            with patch("arb.m5_three_hop_atomic_inventory.recorded_positive_failure",
                    return_value=ValueError("signed atomic simulation failed: {'InstructionError': [2, {'Custom': 6002}]}")):
                result=audit_final_rejected_receipts(root,{"routes":[row]})
                self.assertEqual(result[0]["signature"],"terminal-test")
                self.assertEqual(result[0]["source_slot"],42)
                self.assertFalse(result[0]["broadcast"])
                with self.assertRaises(ValueError):
                    audit_final_rejected_receipts(root,{"routes":[row,{**row,"source_fixture_sha256":"bad"}]})
                with self.assertRaisesRegex(ValueError,"duplicate"):
                    audit_final_rejected_receipts(root,{"routes":[row,row]})

if __name__=="__main__":unittest.main()
