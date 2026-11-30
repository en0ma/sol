import base64,unittest
from unittest.mock import patch
from arb.hydrated_fork_state_audit import capture_post_simulation_source_state,audit_post_simulation_source_state,SAFE

class PersistentSourceStateTests(unittest.TestCase):
    def fixture(self):
        a={"owner":"TOKEN","executable":False,"lamports":100,
            "data":[base64.b64encode(b"source bytes").decode(),"base64"]}
        return {"state_accounts_observed_slot":42,"state_account_manifest_sha256":"a"*64,
            "state_account_addresses":["a","b"],"accounts":{"a":dict(a),"b":dict(a)},**SAFE}
    def receipt(self):
        return {"signed_atomic_simulation_verified":True,"rollback_failure_case_verified":True,
            "signed_transaction_signature":"p","negative_signed_transaction_signature":"n",
            "recorded_n_leg_audit_evidence":{"positive_execution_clock_after":{"slot":51}},**SAFE}
    def test_actual_readback_and_independent_mutation_detection(self):
        from copy import deepcopy
        f=self.fixture();r=self.receipt()
        with patch("arb.hydrated_fork_state_audit.persistent_source_addresses",return_value=["a","b"]),patch(
                "arb.hydrated_fork_state_audit.local_rpc_only"),patch.dict("os.environ",
                {"SURFPOOL_EXPLICITLY_OFFLINE":"1","SURFPOOL_DATASOURCE_RPC_URL":""}),patch(
                "arb.hydrated_fork_state_audit.call",return_value={"context":{"slot":52},
                "value":[f["accounts"]["a"],f["accounts"]["b"]]}) as call:
            r["post_simulation_source_state"]=capture_post_simulation_source_state("http://127.0.0.1:8899",f,r)
            self.assertEqual(call.call_count,1)
            audit=audit_post_simulation_source_state(f,r)
            self.assertTrue(audit["persistent_pool_and_vault_state_unchanged"])
            self.assertEqual(audit["accounts_checked"],2)
            self.assertFalse(audit["independent_svm_replay"])
            for key,value in (("lamports",99),("owner","other"),("data",["AA==","base64"]),("address","b")):
                bad=deepcopy(r)
                bad["post_simulation_source_state"]["accounts"][0][key]=value
                with self.assertRaises(ValueError):audit_post_simulation_source_state(f,bad)
            bad=deepcopy(r);bad["post_simulation_source_state"]["fork_readback_slot"]=50
            with self.assertRaisesRegex(ValueError,"precedes"):audit_post_simulation_source_state(f,bad)
    def test_blocked_readback_never_promoted(self):
        f=self.fixture();r=self.receipt()
        r["post_simulation_source_state"]={"status":"POST_SIMULATION_SOURCE_STATE_BLOCKED",**SAFE}
        with self.assertRaises(ValueError):audit_post_simulation_source_state(f,r)
