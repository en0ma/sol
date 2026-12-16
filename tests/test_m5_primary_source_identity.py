import unittest
from arb.m5_primary_source_identity import source_identity, SAFE


def row(n=0):
    return {"id": "3H-%02d" % (n+1), "fixture": "source-%02d.json" % n,
            "source_status": "CAPTURED", **SAFE}


class PrimaryIdentityTests(unittest.TestCase):
    def test_canonical_source_names(self):
        for n in range(10000):
            r = row(n)
            self.assertEqual(source_identity(r), (r["id"], r["fixture"]))

    def test_invalid_identity_or_path(self):
        for name in ("source-00\\.json", "../source-00.json", "source-00Xjson",
                     "source-00.json/", "source-000.json", "source-01.json", None):
            with self.subTest(name=name), self.assertRaises(ValueError):
                source_identity({**row(), "fixture": name})
        for rid in ("3H-00", "3H-001", "3H-02", "3H-01\n", None):
            with self.subTest(rid=rid), self.assertRaises(ValueError):
                source_identity({**row(), "id": rid})

    def test_capture_and_safety_required(self):
        for patch in ({"source_status":"CAPTURE_BLOCKED"}, {"broadcast":True},
                      {"actionable":None}, {"live_execution_approved":True}):
            with self.assertRaises(ValueError):
                source_identity({**row(), **patch})

    def test_signed_build_separate(self):
        with self.assertRaises(ValueError):
            source_identity(row(), require_signed_build=True)
        r = {**row(), "atomic_build_status":"SIGNED_ATOMIC_PACKET_BUILT"}
        self.assertEqual(source_identity(r, require_signed_build=True), (r["id"],r["fixture"]))
