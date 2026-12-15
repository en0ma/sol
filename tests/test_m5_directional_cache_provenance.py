"""Reverse-direction source cache cannot borrow Orca's forward tick arrays."""
import base64
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from arb.m5_four_to_six_source_capture import capture
from arb.orca_whirlpool import PROGRAM as ORCA


class OrderedPoolDirectionCacheTests(unittest.TestCase):
    def test_reversed_mint_route_has_independent_authenticated_evidence(self):
        # Both paths traverse the same three pools in opposite directions.
        # Sorted mint-pair cache keys incorrectly reuse forward arrays.
        rows = [
            [("A", "B", "poolAB"), ("B", "C", "poolBC"), ("C", "A", "poolCA")],
            [("B", "A", "poolAB"), ("A", "C", "poolCA"), ("C", "B", "poolBC")],
        ]
        graph = {
            "status": "SOURCE_AUTHENTICATED_ROUTE_DISCOVERY_ONLY",
            "actionable": False, "live_execution_approved": False,
            "broadcast": False,
            "routes": [
                {"hops": 3, "start_mint": legs[0][0],
                 "legs": [{"venue": "orca", "pool": pool,
                           "input": mint_in, "output": mint_out}
                          for mint_in, mint_out, pool in legs]}
                for legs in rows
            ],
        }
        pair_by_pool = {
            "poolAB": ["A", "B"], "poolBC": ["B", "C"],
            "poolCA": ["C", "A"],
        }
        requested_directions = []

        def authenticated_snapshot(rpc, pool, venue):
            self.assertEqual(venue, "orca")
            return {"authenticated": True, "slot": 17,
                    "mints": pair_by_pool[pool]}

        def directional_accounts(rpc, venue, pool, mints, *,
                                 directional_only=False):
            self.assertTrue(directional_only)
            requested_directions.append((pool, tuple(mints)))
            array = f"tick-{pool}-{mints[0]}"
            return [pool, *mints, array], {"tick_arrays": [array]}

        def contextual_accounts(rpc, method, params):
            self.assertEqual(method, "getMultipleAccounts")
            data = []
            for address in params[0]:
                is_pool = address in pair_by_pool
                data.append({
                    "owner": ORCA if is_pool else "source-owner",
                    "executable": False,
                    "lamports": 1,
                    "data": [base64.b64encode(address.encode()).decode(),
                             "base64"],
                })
            return {"context": {"slot": 17}, "value": data}

        def decoded_pool(raw):
            return {
                "token_mint_a": pair_by_pool[raw.decode()][0],
                "token_mint_b": pair_by_pool[raw.decode()][1],
            }

        cache = {}
        with tempfile.TemporaryDirectory() as directory:
            with patch("arb.m5_four_to_six_source_capture.snapshot",
                       side_effect=authenticated_snapshot), patch(
                       "arb.m5_four_to_six_source_capture.venue_accounts",
                       side_effect=directional_accounts), patch(
                       "arb.m5_four_to_six_source_capture.call",
                       side_effect=contextual_accounts), patch(
                       "arb.m5_four_to_six_source_capture.program_data_accounts",
                       return_value={}), patch.dict(
                       "arb.m5_four_to_six_source_capture.DECODERS",
                       {"orca": decoded_pool}):
                capture("http://127.0.0.1:8899", graph, 0,
                        Path(directory) / "forward.json", venue_cache=cache)
                capture("http://127.0.0.1:8899", graph, 1,
                        Path(directory) / "reverse.json", venue_cache=cache)
            import json
            first = json.loads((Path(directory) / "forward.json").read_text())
            second = json.loads((Path(directory) / "reverse.json").read_text())
        self.assertEqual(len(cache), 6)
        self.assertEqual(len(requested_directions), 6)
        self.assertEqual(first["leg_evidence_by_index"][0]["auxiliary"]
                         ["tick_arrays"], ["tick-poolAB-A"])
        self.assertEqual(second["leg_evidence_by_index"][0]["auxiliary"]
                         ["tick_arrays"], ["tick-poolAB-B"])
        self.assertIn("tick-poolAB-B", second["accounts"])
        self.assertNotIn("tick-poolAB-A", second["accounts"])
        self.assertFalse(second["signed_atomic_simulation_verified"])
        self.assertFalse(second["broadcast"])


class ContextRefreshTests(unittest.TestCase):
    def setUp(self):
        from arb.m5_four_to_six_source_capture import source_direction_cache_key
        self.leg={"venue":"meteora_dlmm","pool":"p","input":"A","output":"B"}
        self.graph={"routes":[{"legs":[self.leg]}],"full_pool_discovery":{"pool_count_limit":None}}
        self.key=source_direction_cache_key(self.graph,self.leg)
        self.reverse=source_direction_cache_key(self.graph,{**self.leg,"input":"B","output":"A"})
        self.cache={self.key:"old",self.reverse:"reverse"}
        self.evidence={}

    def run_capture(self,fn):
        from arb.m5_four_to_six_source_capture import capture_with_context_refresh
        return capture_with_context_refresh(fn,"http://127.0.0.1:8899",
            self.graph,0,"output.json",venue_cache=self.cache,
            refresh_evidence=self.evidence)

    def test_one_refresh_reuses_no_stale_direction(self):
        calls=[]
        def capture(rpc,graph,index,output,*,venue_cache):
            calls.append(dict(venue_cache))
            if len(calls)==1:
                raise ValueError("DLMM initialized bitmap path changed across source snapshot")
            self.assertNotIn(self.key,venue_cache)
            self.assertEqual(venue_cache[self.reverse],"reverse")
            venue_cache[self.key]="fresh"
            return "captured"
        self.assertEqual(self.run_capture(capture),"captured")
        self.assertEqual(len(calls),2)
        self.assertEqual(self.cache[self.key],"fresh")
        self.assertTrue(self.evidence["fresh_capture_succeeded"])
        self.assertFalse(self.evidence["broadcast"])

    def test_repeated_drift_fails_closed_and_clears_route(self):
        calls=[]
        def capture(rpc,graph,index,output,*,venue_cache):
            calls.append(index)
            venue_cache[self.key]="rejected"
            raise ValueError("DLMM active bin shifted across source snapshot")
        with self.assertRaisesRegex(ValueError,"active bin shifted"):
            self.run_capture(capture)
        self.assertEqual(len(calls),2)
        self.assertNotIn(self.key,self.cache)
        self.assertIn(self.reverse,self.cache)
        self.assertEqual(self.evidence["status"],"FRESH_CONTEXT_CAPTURE_BLOCKED")

    def test_wrong_owner_does_not_trigger_refresh(self):
        calls=[]
        def capture(*args,**kwargs):
            calls.append(1)
            raise ValueError("DLMM initialized bin array owner/executable mismatch")
        with self.assertRaisesRegex(ValueError,"owner"):
            self.run_capture(capture)
        self.assertEqual(len(calls),1)
        self.assertFalse(self.evidence["fresh_capture_attempted"])

    def test_no_cached_direction_no_refresh(self):
        self.cache.pop(self.key)
        calls=[]
        def capture(*args,**kwargs):
            calls.append(1)
            raise ValueError("DLMM active bin shifted across source snapshot")
        with self.assertRaises(ValueError):
            self.run_capture(capture)
        self.assertEqual(len(calls),1)

    def test_mode_specific_cache_key(self):
        from arb.m5_four_to_six_source_capture import source_direction_cache_key
        legacy=source_direction_cache_key({},self.leg)
        self.assertEqual(legacy,self.key[:4])
        self.assertNotEqual(legacy,self.key)


if __name__ == "__main__":
    unittest.main()


class SharedDirectionPreflightTests(unittest.TestCase):
    def setUp(self):
        from arb.m5_shared_direction_preflight import SharedDirectionalPreflight
        self.shared=SharedDirectionalPreflight()
        self.key=("orca","p","A","B","canonical_orca_tick_arrays")

    def value(self,slot=42):
        return ({"authenticated":True,"slot":slot,"mints":["A","B"]},
            ("p","A","B","tick"),{"tick_arrays":["tick"]})

    def test_concurrent_same_direction_single_flight_and_isolated_copies(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event
        entered=Event();release=Event();calls=[]
        def load():
            calls.append(1);entered.set()
            if not release.wait(5):raise RuntimeError("test synchronization failed")
            return self.value()
        a,b=self.shared.session(),self.shared.session()
        with ThreadPoolExecutor(max_workers=2) as executor:
            first=executor.submit(a.acquire,self.key,load)
            self.assertTrue(entered.wait(5))
            second=executor.submit(b.acquire,self.key,load)
            release.set()
            x=first.result();y=second.result()
        self.assertEqual(calls,[1])
        x[2]["tick_arrays"].append("tampered")
        self.assertEqual(y[2]["tick_arrays"],["tick"])
        self.assertEqual(a.acquire(self.key,load)[2]["tick_arrays"],["tick"])
        self.assertEqual(a.evidence()["fresh_loads"],1)
        self.assertEqual(b.evidence()["shared_reuses"],1)
        self.assertEqual(a.evidence()["within_attempt_reuses"],1)
        self.assertFalse(b.evidence()["final_context_bytes_reused"])

    def test_stale_session_cannot_evict_newer_observation(self):
        a,b,c=self.shared.session(),self.shared.session(),self.shared.session()
        a.acquire(self.key,self.value)
        b.acquire(self.key,self.value)
        b.retry_fresh()
        self.assertEqual(b.acquire(self.key,lambda:self.value(43))[0]["slot"],43)
        self.assertEqual(a.discard_used(),0)
        self.assertEqual(c.acquire(self.key,lambda:self.fail("fresh read not needed"))[0]["slot"],43)
        reverse=("orca","p","B","A","canonical_orca_tick_arrays")
        self.assertFalse(c.available(reverse))

    def test_failed_load_is_not_cached_and_refresh_cannot_reuse_shared_entry(self):
        a,b=self.shared.session(),self.shared.session()
        def fail():raise RuntimeError("source unavailable")
        with self.assertRaises(RuntimeError):a.acquire(self.key,fail)
        self.assertFalse(b.available(self.key))
        b.acquire(self.key,self.value)
        a.acquire(self.key,self.value)
        a.retry_fresh()
        b2=self.shared.session();b2.acquire(self.key,lambda:self.value(43))
        self.assertEqual(a.acquire(self.key,lambda:self.value(44))[0]["slot"],44)
        self.assertEqual(a.evidence()["blocked_loads"],1)
        self.assertEqual(a.evidence()["refresh_count"],1)


    def test_journal_reuse_requires_fresh_origin_and_fixture_slot_matches(self):
        from arb.m5_shared_direction_preflight import audit_shared_preflight_rows,audit_fixture_preflight_binding
        a,b=self.shared.session(),self.shared.session()
        a.acquire(self.key,self.value);b.acquire(self.key,self.value)
        leg={"venue":"orca","pool":"p","input":"A","output":"B"}
        rows=[{"legs":[leg],"shared_direction_preflight_evidence":x.evidence(),
            "source_context_refresh":{"fresh_capture_succeeded":False}} for x in (a,b)]
        summary=audit_shared_preflight_rows(rows)
        self.assertEqual(summary["fresh_loads"],1)
        self.assertEqual(summary["shared_reuses"],1)
        self.assertTrue(audit_fixture_preflight_binding(rows[1],{"leg_evidence_by_index":[
            {"venue":"orca","pool":"p","source_slot":42}]}))
        with self.assertRaises(ValueError):
            audit_fixture_preflight_binding(rows[1],{"leg_evidence_by_index":[
                {"venue":"orca","pool":"p","source_slot":43}]})
        with self.assertRaisesRegex(ValueError,"fresh origin"):audit_shared_preflight_rows(rows[1:])
        rows[1]["shared_direction_preflight_evidence"]["shared_reuses"]=2
        with self.assertRaisesRegex(ValueError,"totals"):audit_shared_preflight_rows(rows)
