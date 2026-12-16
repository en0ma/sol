import base64,hashlib,unittest
from copy import deepcopy
from unittest.mock import patch
from solders.keypair import Keypair
from solders.pubkey import Pubkey
from solders.hash import Hash
from solders.instruction import Instruction,AccountMeta
from solders.transaction import Transaction
from arb.m5_signed_prefix_failure import SAFE,audit_prefix_failure

class PrefixFailureTests(unittest.TestCase):
    def test_actual_signed_legacy_wire_and_source_binding(self):
        from arb.next_ten_fork_pool_probe import PROGRAMS
        signer=Keypair()
        owner=str(signer.pubkey())
        p,q,u,v,w=[Pubkey.new_unique() for _ in range(5)]
        program=Pubkey.from_string(PROGRAMS["raydium_cpmm"])
        payload=hashlib.sha256(b"global:swap_base_input").digest()[:8]+(100).to_bytes(8,"little")+(1).to_bytes(8,"little")
        ix=Instruction(program,payload,[AccountMeta(p,False,True),AccountMeta(u,False,True),AccountMeta(v,False,True)])
        tx=Transaction.new_signed_with_payer([ix],signer.pubkey(),[signer],Hash.default())
        raw=bytes(tx)
        f={"route_venues":["raydium_cpmm","orca"],"route_pool_addresses":[str(p),str(q)],
            "route_mints":["A","B","A"],"state_accounts_observed_slot":42,
            "state_account_manifest_sha256":"x"*64,"leg_evidence_by_index":[{"auxiliary":{}},{"auxiliary":{}}],**SAFE}
        error={"InstructionError":[0,{"Custom":2505}]}
        logs=["Program "+str(program)+" invoke [1]","Program "+str(program)+" failed: custom program error: 0x9c9"]
        diagnostic="signed prefix simulation failed: "+str(error)+"; program_log_tail="+repr(logs)
        packet={**f,"status":"SIGNED_PREFIX_REJECTED_NOT_ATOMIC_ACCEPTANCE",
            "execution_environment":"ISOLATED_SURFPOOL_OFFLINE","prefix_length":1,"planned_inputs":[100],
            "ephemeral_authority":owner,"ephemeral_token_accounts":[str(u),str(v),str(w)],
            "persistent_before":[100,0,0],"persistent_after_rejected":[100,0,0],
            "signed_transaction_wire_base64":base64.b64encode(raw).decode(),
            "signed_transaction_sha256":hashlib.sha256(raw).hexdigest(),"signed_transaction_signature":str(tx.signatures[0]),
            "signed_packet_bytes":len(raw),"isolated_lookup_account":None,
            "response":{"err":error,"logs":logs},"diagnostic":diagnostic,
            "signed_atomic_simulation_verified":False,"rollback_failure_case_verified":False}
        rows=[{"venue":"raydium_cpmm","address":str(p),"decoded_pool_state":{}},
              {"venue":"orca","address":str(q),"decoded_pool_state":{}}]
        with patch("arb.source_snapshot_manifest.verify"),patch(
                "arb.fixture_quote_execution_pipeline.extract_pool_states",return_value=rows):
            result=audit_prefix_failure(packet,f,100)
            self.assertEqual(result["program_error_code"],2505)
            self.assertFalse(result["rollback_failure_case_verified"])
            for k,value in (("signed_transaction_sha256","bad"),("persistent_after_rejected",[0,0,0]),
                            ("prefix_length",2),("route_pool_addresses",[str(q),str(p)]),
                            ("planned_inputs",[99]),("broadcast",True)):
                with self.assertRaises(ValueError):
                    audit_prefix_failure({**packet,k:value},f,100)
            bad=deepcopy(packet);bad["response"]["logs"]=[]
            with self.assertRaises(ValueError):audit_prefix_failure(bad,f,100)

if __name__=="__main__":unittest.main()
