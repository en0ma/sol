import json
import tempfile
import unittest
from pathlib import Path
from hashlib import sha256

from arb.m5_full_sizing_replay import pinned, population_spec, safe, PARTITIONS, INITIAL_DIGESTS

SAFE = dict(actionable=False, broadcast=False, live_execution_approved=False, net_profit_verified=False)


class FullSizingReplayTests(unittest.TestCase):
    def test_pinned_bytes_and_safety(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"evidence.json"
            p.write_text(json.dumps(SAFE))
            digest = sha256(p.read_bytes()).hexdigest()
            self.assertEqual(pinned(p,digest),SAFE)
            p.write_text(json.dumps({**SAFE,"broadcast":True}))
            with self.assertRaises(ValueError):
                pinned(p,digest)
            with self.assertRaises(ValueError):
                pinned(p,sha256(p.read_bytes()).hexdigest())

    def test_source_inventory_without_profit_flag(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"source.json"
            data = {k:v for k,v in SAFE.items() if k!="net_profit_verified"}
            p.write_text(json.dumps(data))
            digest = sha256(p.read_bytes()).hexdigest()
            self.assertEqual(pinned(p,digest,source=True),data)
            with self.assertRaises(ValueError):
                pinned(p,digest)

    def test_unknown_safety_fails_closed(self):
        for k in SAFE:
            with self.subTest(k=k), self.assertRaises(ValueError):
                safe({x:v for x,v in SAFE.items() if x!=k})

    def test_partition_offsets_and_separate_replacement_namespace(self):
        primary = {"parent_source_inventory_sha256":"initial","windows":[
            {"window":n,"planned_start":342+(n-1)*900,"actual_stop":342+n*900,
             "source_inventory_sha256":"s"+str(n),"offline_report_sha256":"r"+str(n),
             "independent_audit_sha256":"a"+str(n)} for n in range(1,5)]}
        replacement = {"source_sha256":"RS","report_sha256":"RR","audit_sha256":"RA"}
        self.assertEqual(population_spec("0",primary,replacement),
                         (("initial",*INITIAL_DIGESTS.values()),0,342))
        self.assertEqual(population_spec("1",primary,replacement),(("s1","r1","a1"),342,1242))
        self.assertEqual(population_spec("replacement",primary,replacement),(("RS","RR","RA"),0,656))
        self.assertEqual(len(PARTITIONS),6)
        with self.assertRaises(ValueError):
            population_spec("5",primary,replacement)
        primary["windows"][0]["window"]=2
        with self.assertRaises(ValueError):
            population_spec("1",primary,replacement)
