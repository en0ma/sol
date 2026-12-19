"""Batched preliminary reads never replace the final current state response."""
from copy import deepcopy
import unittest
from unittest.mock import patch

from arb import rpc


CONFIG={"encoding":"base64","commitment":"confirmed"}


class PreliminaryBatchTests(unittest.TestCase):
    gateway="http://127.0.0.1:8899"

    def setUp(self):
        patch.dict(rpc.os.environ,{"SURFPOOL_DATASOURCE_RPC_URL":"https://rpc.example.invalid/read",
            "SURFPOOL_EXPLICITLY_OFFLINE":"0"}).start()
        self.transport=patch.object(rpc,"_transport_call",side_effect=self.remote).start()
        self.slot=100;self.values={"a":{"n":1},"b":{"n":2},"missing":None}
        self.addCleanup(patch.stopall)

    def remote(self,url,method,params,*args):
        if method=="getSlot":return self.slot
        keys=[params[0]] if method=="getAccountInfo" else params[0]
        values=[deepcopy(self.values.get(k)) for k in keys]
        return dict(context={"slot":self.slot,"apiVersion":"test"},
            value=values[0] if method=="getAccountInfo" else values)

    def many(self,keys,config=None):
        return rpc.call(self.gateway,"getMultipleAccounts",[keys,config or CONFIG])

    def test_subset_reorders_and_preserves_nulls_from_one_response(self):
        with rpc.source_read_scope(self.gateway,batch_preflight=True) as proof:
            with rpc.preliminary_account_reads(self.gateway):
                self.many(["a","b","missing"])
                result=self.many(["b","missing","a","a"])
                self.assertEqual(result["value"],[{"n":2},None,{"n":1},{"n":1}])
                single=rpc.call(self.gateway,"getAccountInfo",["a",CONFIG])
                self.assertEqual(single["value"],{"n":1})
                single["value"]["n"]=999
                self.assertEqual(self.many(["a"])["value"],[{"n":1}])
            rpc.call(self.gateway,"getSlot")
        rpc.validate_source_read_proof(proof,captured=0,final_slot=100,source_slots=[])
        self.assertEqual(self.transport.call_count,2)
        self.assertEqual(len(proof["preflight_batches"][0]["served"]),3)

    def test_never_stitches_separate_responses_even_at_equal_slots(self):
        with rpc.source_read_scope(self.gateway,batch_preflight=True) as proof:
            with rpc.preliminary_account_reads(self.gateway):
                self.many(["a"]);self.many(["b"]);self.many(["a","b"])
        self.assertEqual(self.transport.call_count,3)
        self.assertEqual(proof["preflight_batches"][0]["served"],[])

    def test_final_context_and_next_route_always_fetch_new_upstream_bytes(self):
        with rpc.source_read_scope(self.gateway,batch_preflight=True) as proof:
            with rpc.preliminary_account_reads(self.gateway):
                self.many(["a","b"])
                self.assertEqual(self.many(["a"])["value"][0]["n"],1)
            self.values["a"]["n"]=7;self.slot=101
            final=self.many(["a","b"])
            self.assertEqual((final["context"]["slot"],final["value"][0]["n"]),(101,7))
            with rpc.preliminary_account_reads(self.gateway):self.many(["a","b"])
            rpc.call(self.gateway,"getSlot")
        self.assertEqual(self.transport.call_count,4)
        rpc.validate_source_read_proof(proof,captured=1,final_slot=101,source_slots=[101])

    def test_commitment_slices_and_minimum_slot_are_preserved(self):
        with rpc.source_read_scope(self.gateway,batch_preflight=True):
            with rpc.preliminary_account_reads(self.gateway):
                self.many(["a"])
                for config in ({"encoding":"base64","commitment":"finalized"},
                        {**CONFIG,"dataSlice":{"offset":0,"length":1}},
                        {"encoding":"base64"}):self.many(["a"],config)
                self.slot=101
                self.many(["a"],{**CONFIG,"minContextSlot":101})
        self.assertEqual(self.transport.call_count,5)

    def test_bad_transport_response_does_not_enter_reuse_inventory(self):
        for result in ({"context":{"slot":100},"value":[]},
                {"context":{"slot":False},"value":[{}]},
                {"context":{"slot":100},"value":["broken"]}):
            with self.subTest(result=result),rpc.source_read_scope(self.gateway,batch_preflight=True) as proof:
                self.transport.side_effect=None;self.transport.return_value=result
                with self.assertRaises(rpc.RPCError):
                    with rpc.preliminary_account_reads(self.gateway):self.many(["a"])
                self.assertFalse(proof["preflight_batches"][0]["completed"])
                self.assertEqual(proof["preflight_batches"][0]["reads"],[])

    def test_failed_phase_resets_context_without_cache_fallback(self):
        with rpc.source_read_scope(self.gateway,batch_preflight=True) as proof:
            with self.assertRaisesRegex(RuntimeError,"blocked"):
                with rpc.preliminary_account_reads(self.gateway):
                    self.many(["a"]);raise RuntimeError("blocked")
            self.values["a"]["n"]=9
            self.assertEqual(self.many(["a"])["value"][0]["n"],9)
            rpc.call(self.gateway,"getSlot")
        rpc.validate_source_read_proof(proof,captured=0,final_slot=100,source_slots=[])
        self.assertEqual(self.transport.call_count,3)

    def test_disabled_and_nested_scopes_rejected(self):
        with self.assertRaises(ValueError):
            with rpc.preliminary_account_reads(self.gateway):pass
        with rpc.source_read_scope(self.gateway):
            with self.assertRaises(ValueError):
                with rpc.preliminary_account_reads(self.gateway):pass
            with self.assertRaises(ValueError):
                with rpc.source_read_scope(self.gateway):pass
        with rpc.source_read_scope(self.gateway,batch_preflight=True):
            with rpc.preliminary_account_reads(self.gateway):
                with self.assertRaises(ValueError):
                    with rpc.preliminary_account_reads(self.gateway):pass

    def test_tampering_cannot_claim_mixed_response_reuse_or_final_state_reuse(self):
        with rpc.source_read_scope(self.gateway,batch_preflight=True) as proof:
            with rpc.preliminary_account_reads(self.gateway):self.many(["a"]);self.many(["a"])
            rpc.call(self.gateway,"getSlot")
        for mutate in (lambda b:b.update(final_context_bytes_reused=True),
                lambda b:b["reads"][0].update(slot=99),
                lambda b:b["served"][0].update(response_index=7),
                lambda b:b["served"][0].update(addresses=["unknown"]),
                lambda b:b["reads"][0].update(method="sendTransaction")):
            bad=deepcopy(proof);mutate(bad["preflight_batches"][0])
            with self.assertRaises(ValueError):
                rpc.validate_source_read_proof(bad,captured=1,final_slot=100,source_slots=[100])


if __name__=="__main__":unittest.main()
