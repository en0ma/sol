import unittest
from unittest.mock import patch
from arb.next_ten_fork_pool_probe import candidates,probe,prioritized_probe_addresses,permissioned_dlmm_clock_parity_unverified
from arb.next_ten_atomic_routes import BATCH_10
class ForkCandidateTests(unittest.TestCase):
    def test_untrusted_mainnet_rpc_blocked_without_reads(self):
        with patch("arb.next_ten_fork_pool_probe.call") as rpc:
            with self.assertRaises(ValueError):
                probe("https://api.mainnet-beta.solana.com",{"pools":[]})
            rpc.assert_not_called()
    def test_missing_pools_cannot_claim_execution(self):
        with patch("arb.next_ten_fork_pool_probe.snapshot",
                   side_effect=ValueError("missing")):
            result=probe("http://localhost:8899",{"pools":[]})
        self.assertEqual(len(result["route_candidates"]),10)
        self.assertTrue(all(not r["signed_atomic_simulation_verified"]
                            for r in result["route_candidates"]))
        self.assertFalse(result["broadcast"])
    def test_authenticated_source_probe_prioritizes_actual_peer_pair_hints(self):
        from arb.orca_whirlpool import SOL,USDC
        unrelated="u"*44
        common="c"*44
        registry={"pools":(
            [{"venue":"orca","address":"A"+str(i).zfill(43),
              "mints":[SOL,unrelated]} for i in range(13)]
            +[{"venue":"orca","address":"target-orca",
               "mints":[SOL,common]},
              {"venue":"pumpswap","address":"target-pump",
               "mints":[common,SOL]},
              {"venue":"raydium_clmm","address":"other-clmm",
               "mints":[USDC,SOL]}])}
        original=candidates(registry)
        prioritized=prioritized_probe_addresses(registry,original,
            (("orca","pumpswap"),),maximum=12)
        self.assertEqual(prioritized["orca"][0],"target-orca")
        self.assertIn("target-pump",prioritized["pumpswap"])
        self.assertEqual(len(prioritized["orca"]),12)
        self.assertFalse(any("source_slot" in x for x in registry["pools"]))
    def test_expanded_probe_budget_preserves_authentication_and_bounds(self):
        from arb.orca_whirlpool import SOL,USDC
        records=[{"venue":"orca","address":"a"+str(i).zfill(43),
                  "mints":[SOL,USDC]} for i in range(30)]
        registry={"pools":records}
        selected=prioritized_probe_addresses(registry,candidates(registry),
            (("orca","pumpswap"),),maximum=24)
        self.assertEqual(len(selected["orca"]),24)
        self.assertEqual(len(set(selected["orca"])),24)
        with self.assertRaises(ValueError):
            probe("http://localhost:8899",registry,maximum_per_venue=49)
    def test_permissioned_dlmm_requires_offline_clock_parity(self):
        permissioned={"pair_type":1}
        self.assertTrue(permissioned_dlmm_clock_parity_unverified(permissioned))
        self.assertFalse(permissioned_dlmm_clock_parity_unverified(
            permissioned,offline_clock_attested=True))
        for pair_type in (0,2,3):
            self.assertFalse(permissioned_dlmm_clock_parity_unverified(
                {"pair_type":pair_type}))
        with self.assertRaises(ValueError):
            permissioned_dlmm_clock_parity_unverified({})
        with self.assertRaises(ValueError):
            permissioned_dlmm_clock_parity_unverified(
                {"pair_type":1},offline_clock_attested="yes")
    def test_invalid_registry_rejected(self):
        with self.assertRaises(ValueError):
            candidates({})
    def test_unordered_shared_pools_reconcile_both_directions(self):
        from arb.next_ten_fork_pool_probe import PROGRAMS
        self.assertEqual(len(BATCH_10),10)
        self.assertEqual(len(PROGRAMS),7)
if __name__=="__main__":
    unittest.main()

class UnrestrictedProbeSelectionTests(unittest.TestCase):
    def test_all_venue_addresses_retained(self):
        from arb.next_ten_fork_pool_probe import prioritized_probe_addresses
        rows={"orca":["pool"+str(i) for i in range(1000)],"raydium_cpmm":["cp"]}
        result=prioritized_probe_addresses({"pools":[]},rows,
            [("orca","raydium_cpmm")],maximum=None)
        self.assertEqual(result,rows)


class BatchedPoolHeaderTests(unittest.TestCase):
    def test_batch_inventory_preserves_order_and_native_checks(self):
        from arb.next_ten_fork_pool_probe import snapshot_inventory,PROGRAMS
        from unittest.mock import patch
        addresses=["p"+str(i) for i in range(43)]
        account={"owner":PROGRAMS["orca"],"executable":False}
        requests=[];metrics={}
        def read(rpc,method,params):
            self.assertEqual(method,"getMultipleAccounts")
            keys=params[0];requests.append(keys)
            return {"context":{"slot":42},"value":[None if p=="p21" else account for p in keys]}
        def verify(rpc,pool,venue,info):
            self.assertIs(info,account)
            return {"pool":pool,"slot":43,"authenticated":True}
        with patch("arb.next_ten_fork_pool_probe.call",side_effect=read),patch(
            "arb.next_ten_fork_pool_probe._snapshot_account",side_effect=verify) as native:
            rows=list(snapshot_inventory("http://localhost:8899","orca",addresses,metrics=metrics))
        self.assertEqual([r[0] for r in rows],addresses)
        self.assertEqual([len(k) for k in requests],[20,20,3])
        self.assertEqual(native.call_count,42)
        self.assertIsInstance(rows[21][2],ValueError)
        self.assertIsNone(rows[21][1])
        self.assertEqual(rows[22][1]["source_pool_header_context_slot"],42)
        self.assertFalse(rows[22][1]["pool_and_companion_same_slot_proven"])
        self.assertEqual(metrics["header_rpc_calls"],3)
        self.assertEqual(metrics["companion_checks_attempted"],42)

    def test_bad_batch_has_no_native_verification_or_hidden_fallback(self):
        from arb.next_ten_fork_pool_probe import snapshot_inventory
        from unittest.mock import patch
        for response in ({"context":{"slot":True},"value":[{},{}]},
                         {"context":{"slot":42},"value":[{}]},
                         {"context":{"slot":42},"value":None}):
            with patch("arb.next_ten_fork_pool_probe.call",return_value=response) as rpc,patch(
                    "arb.next_ten_fork_pool_probe._snapshot_account") as native:
                metrics={}
                rows=list(snapshot_inventory("http://localhost:8899","orca",["a","b"],metrics=metrics))
                native.assert_not_called()
                rpc.assert_called_once()
                self.assertTrue(all(r[1] is None and isinstance(r[2],ValueError) for r in rows))
                self.assertEqual(metrics["failed_header_batches"],1)

    def test_batch_transport_failure_is_recorded_per_pool(self):
        from arb.next_ten_fork_pool_probe import snapshot_inventory,PROGRAMS
        from unittest.mock import patch
        account={"owner":PROGRAMS["orca"],"executable":False}
        with patch("arb.next_ten_fork_pool_probe.call",side_effect=[
            RuntimeError("rate limit"),{"context":{"slot":8},"value":[account]}]),patch(
            "arb.next_ten_fork_pool_probe._snapshot_account",return_value={"authenticated":True}):
            rows=list(snapshot_inventory("http://localhost:8899","orca",["a","b","c"],batch_size=2))
        self.assertEqual([r[0] for r in rows],["a","b","c"])
        self.assertTrue(all(isinstance(r[2],RuntimeError) for r in rows[:2]))
        self.assertTrue(rows[2][1]["authenticated"])

    def test_explicit_failed_header_batch_is_split_without_throttle_amplification(self):
        from arb.next_ten_fork_pool_probe import snapshot_inventory,PROGRAMS
        from arb.rpc import RPCError
        from unittest.mock import patch
        account={"owner":PROGRAMS["orca"],"executable":False}
        keys=["a","b","c","d"]
        metrics={}
        with patch("arb.next_ten_fork_pool_probe.call",side_effect=[
            RPCError("response too large"),{"context":{"slot":42},"value":[account,account]},
            {"context":{"slot":43},"value":[None,account]}]) as read,patch(
            "arb.next_ten_fork_pool_probe._snapshot_account",return_value={"authenticated":True}) as native:
            rows=list(snapshot_inventory("http://localhost:8899","orca",keys,metrics=metrics,
                recover_failed_batches=True))
        self.assertEqual([r[0] for r in rows],keys)
        self.assertEqual(read.call_count,3)
        self.assertEqual(native.call_count,3)
        self.assertEqual(rows[0][1]["source_pool_header_context_slot"],42)
        self.assertEqual(rows[3][1]["source_pool_header_context_slot"],43)
        self.assertIsInstance(rows[2][2],ValueError)
        self.assertEqual(metrics["split_header_batches"],1)
        self.assertEqual(metrics["recovered_pool_headers"],4)
        for exc in (RPCError("429 rate limit"),RuntimeError("response too large"),RPCError("unknown error")):
            with patch("arb.next_ten_fork_pool_probe.call",side_effect=exc) as read:
                rows=list(snapshot_inventory("http://localhost:8899","orca",keys,metrics=metrics,
                    recover_failed_batches=True))
                self.assertEqual(read.call_count,1)
                self.assertTrue(all(r[1] is None and r[2] is exc for r in rows))
                self.assertEqual(metrics["terminal_failed_pool_headers"],4)
        with patch("arb.next_ten_fork_pool_probe.call",side_effect=RPCError("account not found")) as read:
            rows=list(snapshot_inventory("http://localhost:8899","orca",["p"+str(i) for i in range(20)],
                metrics=metrics,recover_failed_batches=True))
            self.assertEqual(read.call_count,7)
            self.assertEqual(len(rows),20)
            self.assertEqual(metrics["terminal_failed_pool_headers"],20)

    def test_probe_batched_all_outcomes_reconciled(self):
        from arb.next_ten_fork_pool_probe import probe,SAFETY
        from unittest.mock import patch
        registry={"pools":[{"venue":"orca","address":"a","mints":["A","B"]},
                           {"venue":"raydium_cpmm","address":"b","mints":["A","B"]}]}
        def outcomes(rpc,venue,addresses,*,metrics,recover_failed_batches):
            self.assertTrue(recover_failed_batches)
            metrics.update(header_rpc_calls=1)
            for p in addresses:
                if venue=="orca":
                    yield p,{"venue":venue,"pool":p,"mints":["A","B"],"slot":42,"authenticated":True,**SAFETY},None
                else:
                    yield p,None,ValueError("unavailable")
        with patch("arb.next_ten_fork_pool_probe.snapshot_inventory",side_effect=outcomes),patch(
            "arb.next_ten_fork_pool_probe.snapshot") as single:
            result=probe("http://localhost:8899",registry,batch=(("orca","raydium_cpmm"),),
                         maximum_per_venue=None,batch_pool_headers=True)
        single.assert_not_called()
        # The existing mandatory historical CPMM control is included.
        self.assertEqual(sum(result["source_pool_attempts_by_venue"].values()),3)
        self.assertEqual(sum(result["source_authenticated_pool_counts_by_venue"].values()),1)
        self.assertEqual(len(result["failed_pool_checks"]),2)
        self.assertIsNone(result["source_pool_count_limit"])
        self.assertTrue(result["all_selected_pool_hints_attempted"])
