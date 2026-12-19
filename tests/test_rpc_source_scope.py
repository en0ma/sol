"""Read-only refresh routing and fail-closed provenance; transport is mocked."""
from copy import deepcopy
import unittest
from unittest.mock import patch

from arb import rpc


class SourceReadScopeTests(unittest.TestCase):
    gateway="http://127.0.0.1:8899"
    upstream="https://rpc.example.invalid/v2/test-key"

    def setUp(self):
        patch.dict(rpc.os.environ,{"SURFPOOL_DATASOURCE_RPC_URL":self.upstream,
            "SURFPOOL_EXPLICITLY_OFFLINE":"0"}).start()
        self.transport=patch.object(rpc,"_transport_call").start()
        self.addCleanup(patch.stopall)

    def test_repeated_reads_use_upstream_and_scope_restores_local_transport(self):
        self.transport.side_effect=[{"context":{"slot":101},"value":[1]},
            {"context":{"slot":102},"value":[2]},103,{}]
        with rpc.source_read_scope(self.gateway) as proof:
            self.assertEqual(rpc.call(self.gateway,"getMultipleAccounts",[["a"]])["value"],[1])
            self.assertEqual(rpc.call(self.gateway,"getMultipleAccounts",[["a"]])["value"],[2])
            self.assertEqual(rpc.call(self.gateway,"getSlot"),103)
        rpc.validate_source_read_proof(proof,captured=2,final_slot=103,source_slots=[101,102])
        self.assertEqual(proof["methods"],{"getMultipleAccounts":2,"getSlot":1})
        self.assertNotIn(self.upstream,str(proof))
        rpc.call(self.gateway,"simulateTransaction",["offline-only"])
        self.assertEqual([c.args[0] for c in self.transport.call_args_list],
            [self.upstream,self.upstream,self.upstream,self.gateway])

    def test_writes_and_alternate_targets_rejected_before_transport(self):
        with rpc.source_read_scope(self.gateway):
            for method in ("sendTransaction","simulateTransaction","requestAirdrop","surfnet_setAccount","unknown"):
                with self.subTest(method=method),self.assertRaises(rpc.RPCError):
                    rpc.call(self.gateway,method)
            with self.assertRaises(rpc.RPCError):
                rpc.call(self.upstream,"getSlot")
        self.transport.assert_not_called()

    def test_failed_upstream_never_falls_back_and_context_is_reset(self):
        self.transport.side_effect=rpc.RPCError("upstream unavailable")
        with self.assertRaises(rpc.RPCError):
            with rpc.source_read_scope(self.gateway):rpc.call(self.gateway,"getAccountInfo",["a"])
        self.transport.assert_called_once()
        self.assertEqual(self.transport.call_args.args[0],self.upstream)
        self.transport.side_effect=None
        rpc.call(self.gateway,"getSlot")
        self.assertEqual(self.transport.call_args.args[0],self.gateway)

    def test_source_configuration_is_explicit_https_and_offline_is_rejected(self):
        for endpoint in ("","http://rpc.example.invalid","https://localhost", "https://127.0.0.1",
                "https://user:password@rpc.example.invalid","https://rpc.example.invalid/#secret"):
            with self.subTest(endpoint=endpoint),patch.dict(rpc.os.environ,{"SURFPOOL_DATASOURCE_RPC_URL":endpoint}):
                with self.assertRaises(ValueError):
                    with rpc.source_read_scope(self.gateway):pass
        with patch.dict(rpc.os.environ,{"SURFPOOL_EXPLICITLY_OFFLINE":"1"}),self.assertRaises(ValueError):
            with rpc.source_read_scope(self.gateway):pass
        with self.assertRaises(ValueError):
            with rpc.source_read_scope("https://rpc.example.invalid"):pass
        self.transport.assert_not_called()

    def test_proof_requires_contextual_capture_and_final_slot(self):
        good=dict(policy=rpc.SOURCE_READ_POLICY,methods={"getMultipleAccounts":1,"getSlot":1},
            context_slots=[100],slot_observations=[102],local_account_cache_used=False,
            cryptographic_source_attestation=False)
        rpc.validate_source_read_proof(good,captured=1,final_slot=102,source_slots=[100])
        for change in ({"methods":{"sendTransaction":1}}, {"methods":{"getSlot":1}},
                {"local_account_cache_used":True}, {"context_slots":[]},
                {"context_slots":[100,100]}, {"slot_observations":[101]},
                {"cryptographic_source_attestation":True}):
            bad=deepcopy(good);bad.update(change)
            with self.subTest(change=change),self.assertRaises(ValueError):
                rpc.validate_source_read_proof(bad,captured=1,final_slot=102,source_slots=[100])


if __name__=="__main__":unittest.main()
