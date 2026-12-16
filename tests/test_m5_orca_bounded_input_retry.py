"""Never count a reduced-input retry without a genuinely verified receipt."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from arb.m5_three_hop_atomic_inventory import (
    offline_simulate, orca_tick_array_input_retries,
)

ORCA_6038 = ("signed prefix simulation failed: "
             "{'InstructionError': [0, {'Custom': 6038}]}")
RAYDIUM_2505 = ("signed prefix simulation failed: "
                "{'InstructionError': [0, {'Custom': 2505}]}")


class BoundedOfflineOrcaInputTests(unittest.TestCase):
    def report(self, folder):
        root = Path(folder)
        (root / "source-00.json").write_text(json.dumps({"fixture_kind": "test"}))
        (root / "three-hop-inventory.json").write_text(json.dumps({
            "status": "SOURCE_THREE_HOP_INVENTORY",
            "routes": [{
                "id": "3H-01",
                "fixture": "source-00.json",
                "source_status": "CAPTURED",
                "venues": ["orca", "raydium_cpmm", "meteora_damm_v2"],
                "pools": ["p1", "p2", "p3"],
                "atomic_build_status": "NOT_ATTEMPTED",
                "simulation_status": "NOT_ATTEMPTED",
                "actionable": False,
                "live_execution_approved": False,
                "broadcast": False,
            }],
            "actionable": False,
            "live_execution_approved": False,
            "broadcast": False,
        }))
        return root

    def signed_receipt(self):
        return {
            "status": "SIGNED_N_LEG_ATOMIC_AND_ROLLBACK_VERIFIED",
            "signed_packet_crypto_bound": True,
            "signed_transaction_signature": "test-cryptographic-evidence-placeholder",
            "signed_atomic_simulation_verified": True,
            "rollback_failure_case_verified": True,
            "positive_error": None,
        }

    def simulate_mocked_route(self, fail, receipt):
        with tempfile.TemporaryDirectory() as directory:
            root = self.report(directory)
            with patch.dict(os.environ, {
                "SURFPOOL_EXPLICITLY_OFFLINE": "1",
                "SURFPOOL_DATASOURCE_RPC_URL": "",
            }), patch("arb.pumpswap_local_simulation.local_rpc_only"), patch(
                "arb.dlmm_offline_clock.align_permissioned_dlmm_clock",
                return_value={"status": "ALIGNED"}), patch(
                "arb.next_ten_signed_atomic_offline.run_four_to_six_venue",
                side_effect=[ValueError(fail), receipt]) as simulator:
                result = offline_simulate("http://127.0.0.1:8899",
                                          root, amount=100000)
            return result, simulator.call_args_list

    def test_only_isolated_orca_6038_receives_smaller_candidates(self):
        self.assertEqual(
            orca_tick_array_input_retries(
                ValueError(ORCA_6038), ["orca", "raydium_cpmm"], 100000),
            [10000, 1000])
        self.assertEqual(
            orca_tick_array_input_retries(
                ValueError(RAYDIUM_2505), ["raydium_cpmm", "orca"], 100000),
            [])
        self.assertEqual(
            orca_tick_array_input_retries(
                ValueError(ORCA_6038), ["raydium_cpmm", "orca"], 100000),
            [])
        self.assertEqual(
            orca_tick_array_input_retries(
                ValueError("unauthenticated Orca tick array"),
                ["orca"], 100000),
            [])
        self.assertEqual(
            orca_tick_array_input_retries(
                ValueError(ORCA_6038), ["orca"], 1),
            [])

    def test_reduced_signed_receipt_is_auditable(self):
        result, calls = self.simulate_mocked_route(ORCA_6038, self.signed_receipt())
        row = result["routes"][0]
        self.assertEqual([c.kwargs["amount_in"] for c in calls], [100000, 10000])
        self.assertEqual(row["signed_exact_input_base_units"], 10000)
        self.assertEqual([x["amount_base_units"] for x in row["signed_exact_input_attempts"]],
                         [100000, 10000])
        self.assertIn("6038", row["signed_exact_input_attempts"][0]["diagnostic"])
        self.assertEqual(row["simulation_status"],
                         "SIGNED_SIMULATION_AND_ROLLBACK_VERIFIED")
        self.assertFalse(row["broadcast"])

    def test_unverified_retry_receipt_not_accepted(self):
        receipt = self.signed_receipt()
        receipt["rollback_failure_case_verified"] = False
        result, _ = self.simulate_mocked_route(ORCA_6038, receipt)
        self.assertEqual(result["simulations_verified"], 0)
        self.assertEqual(result["routes"][0]["simulation_status"],
                         "SIGNED_SIMULATION_NOT_VERIFIED")

    def test_zero_output_large_input_retry_is_venue_and_code_bound(self):
        from arb.m5_three_hop_atomic_inventory import zero_output_input_retries
        orca = ("signed prefix simulation failed: "
                "{'InstructionError': [0, {'Custom': 6036}]}")
        cpmm = ("signed prefix simulation failed: "
                "{'InstructionError': [0, {'Custom': 2505}]}; "
                "program_log_tail=['Left: 0','Right: 0']")
        self.assertEqual(zero_output_input_retries(
            ValueError(orca), ["orca"], 100000), [1000000, 10000000])
        self.assertEqual(zero_output_input_retries(
            ValueError(cpmm), ["raydium_cpmm"], 100000), [1000000, 10000000])
        self.assertEqual(zero_output_input_retries(
            ValueError(cpmm), ["orca"], 100000), [])
        self.assertEqual(zero_output_input_retries(
            ValueError(cpmm.replace("Left: 0", "Left: 1")),
            ["raydium_cpmm"], 100000), [])
        self.assertEqual(zero_output_input_retries(
            ValueError(ORCA_6038), ["orca"], 100000), [])
        self.assertEqual(zero_output_input_retries(
            ValueError(orca), ["orca"], 2**63), [])

    def test_recovered_zero_output_still_requires_signed_rollback(self):
        orca = ("signed prefix simulation failed: "
                "{'InstructionError': [0, {'Custom': 6036}]}")
        result,calls=self.simulate_mocked_route(orca,self.signed_receipt())
        self.assertEqual([c.kwargs["amount_in"] for c in calls],
                         [100000, 1000000])
        row=result["routes"][0]
        self.assertEqual(row["signed_exact_input_base_units"],1000000)
        self.assertEqual(row["simulation_status"],
                         "SIGNED_SIMULATION_AND_ROLLBACK_VERIFIED")
        self.assertFalse(row["broadcast"])
        result,_=self.simulate_mocked_route(
            orca,dict(self.signed_receipt(),rollback_failure_case_verified=False))
        self.assertEqual(result["simulations_verified"],0)

    def test_liquidity_cliff_diagnostic_never_upgrades_6038(self):
        with tempfile.TemporaryDirectory() as directory:
            root=self.report(directory)
            observed={"status":"SOURCE_AUTHENTICATED_FIRST_DOWNWARD_TICK_DEPLETES_LIQUIDITY",
                      "causes_6038_proven":False,"actionable":False,
                      "broadcast":False}
            with patch.dict(os.environ, {
                "SURFPOOL_EXPLICITLY_OFFLINE":"1",
                "SURFPOOL_DATASOURCE_RPC_URL":"",
            }), patch("arb.pumpswap_local_simulation.local_rpc_only"), patch(
                "arb.dlmm_offline_clock.align_permissioned_dlmm_clock",
                return_value={}), patch(
                "arb.next_ten_signed_atomic_offline.run_four_to_six_venue",
                side_effect=ValueError(ORCA_6038)) as sign, patch(
                "arb.whirlpool_ticks.authenticated_downward_liquidity_cliff",
                return_value=observed) as audit:
                result=offline_simulate(
                    "http://127.0.0.1:8899",root,amount=100000)
        row=result["routes"][0]
        self.assertEqual(sign.call_count,3)
        audit.assert_called_once()
        self.assertEqual(row["orca_source_liquidity_cliff"],observed)
        self.assertEqual(result["simulations_verified"],0)
        self.assertEqual(row["simulation_status"],
                         "NOT_ATTEMPTED_OR_ABORTED_DURING_PREPARATION")
        self.assertFalse(row["broadcast"])

    def test_dlmm_3005_retry_requires_exact_bin_array_anchor_log(self):
        from arb.m5_three_hop_atomic_inventory import dlmm_bin_array_input_retries
        observed=("signed prefix simulation failed: "
                  "{'InstructionError': [1, {'Custom': 3005}]}; "
                  "program_log_tail=['AnchorError caused by account: bin_array. "
                  "Error Code: AccountNotEnoughKeys. Error Number: 3005']")
        self.assertEqual(
            dlmm_bin_array_input_retries(
                ValueError(observed), ["orca", "meteora_dlmm"], 100000),
            [10000,1000])
        self.assertEqual(dlmm_bin_array_input_retries(
            ValueError(observed),["meteora_dlmm","orca"],100000),[])
        self.assertEqual(dlmm_bin_array_input_retries(
            ValueError(observed.replace("bin_array","oracle")),
            ["orca","meteora_dlmm"],100000),[])
        self.assertEqual(dlmm_bin_array_input_retries(
            ValueError(observed.replace("AccountNotEnoughKeys","ConstraintSeeds")),
            ["orca","meteora_dlmm"],100000),[])
        self.assertEqual(dlmm_bin_array_input_retries(
            ValueError(observed.replace("signed prefix simulation failed",
                                       "unsourced claim")),
            ["orca","meteora_dlmm"],100000),[])
        self.assertEqual(dlmm_bin_array_input_retries(
            ValueError(observed),["orca","meteora_dlmm"],1),[])

    def test_dlmm_retry_still_requires_signed_and_rollback_verified(self):
        observed=("signed prefix simulation failed: "
                  "{'InstructionError': [1, {'Custom': 3005}]}; "
                  "program_log_tail=['AnchorError caused by account: bin_array. "
                  "Error Code: AccountNotEnoughKeys. Error Number: 3005']")
        with tempfile.TemporaryDirectory() as directory:
            root=self.report(directory)
            report=json.loads((root/"three-hop-inventory.json").read_text())
            report["routes"][0]["venues"]=["orca","meteora_dlmm","meteora_dlmm"]
            (root/"three-hop-inventory.json").write_text(json.dumps(report))
            with patch.dict(os.environ,{
                "SURFPOOL_EXPLICITLY_OFFLINE":"1",
                "SURFPOOL_DATASOURCE_RPC_URL":"",
            }), patch("arb.pumpswap_local_simulation.local_rpc_only"), patch(
                "arb.dlmm_offline_clock.align_permissioned_dlmm_clock",
                return_value={}), patch(
                "arb.next_ten_signed_atomic_offline.run_four_to_six_venue",
                side_effect=[ValueError(observed),self.signed_receipt()]) as run:
                output=offline_simulate("http://127.0.0.1:8899",
                                        root,amount=100000)
            self.assertEqual([c.kwargs["amount_in"] for c in run.call_args_list],
                             [100000,10000])
            self.assertEqual(output["simulations_verified"],1)
            self.assertEqual(output["routes"][0]["signed_exact_input_base_units"],
                             10000)
            self.assertFalse(output["routes"][0]["broadcast"])

        with tempfile.TemporaryDirectory() as directory:
            root=self.report(directory)
            report=json.loads((root/"three-hop-inventory.json").read_text())
            report["routes"][0]["venues"]=["orca","meteora_dlmm","meteora_dlmm"]
            (root/"three-hop-inventory.json").write_text(json.dumps(report))
            incomplete=dict(self.signed_receipt(),
                            rollback_failure_case_verified=False)
            with patch.dict(os.environ,{
                "SURFPOOL_EXPLICITLY_OFFLINE":"1",
                "SURFPOOL_DATASOURCE_RPC_URL":"",
            }), patch("arb.pumpswap_local_simulation.local_rpc_only"), patch(
                "arb.dlmm_offline_clock.align_permissioned_dlmm_clock",
                return_value={}), patch(
                "arb.next_ten_signed_atomic_offline.run_four_to_six_venue",
                side_effect=[ValueError(observed),incomplete]):
                output=offline_simulate("http://127.0.0.1:8899",
                                        root,amount=100000)
            self.assertEqual(output["simulations_verified"],0)
            self.assertEqual(output["routes"][0]["simulation_status"],
                             "SIGNED_SIMULATION_NOT_VERIFIED")

    def test_amm_v4_slippage_retry_needs_exact_signed_program_log(self):
        from arb.m5_three_hop_atomic_inventory import (
            raydium_amm_v4_slippage_input_retries)
        observed=("signed prefix simulation failed: "
                  "{'InstructionError': [1, {'Custom': 30}]}; "
                  "program_log_tail=['AMM error: Exceeded desired slippage limit.']")
        self.assertEqual(raydium_amm_v4_slippage_input_retries(
            ValueError(observed),["orca","raydium_amm_v4"],100000),
            [1000000,10000000])
        self.assertEqual(raydium_amm_v4_slippage_input_retries(
            ValueError(observed),["raydium_amm_v4","orca"],100000),[])
        self.assertEqual(raydium_amm_v4_slippage_input_retries(
            ValueError(observed.replace("Exceeded desired slippage limit.",
                                        "invalid account")),
            ["orca","raydium_amm_v4"],100000),[])
        self.assertEqual(raydium_amm_v4_slippage_input_retries(
            ValueError(observed.replace("signed prefix simulation failed",
                                        "untrusted program error")),
            ["orca","raydium_amm_v4"],100000),[])
        self.assertEqual(raydium_amm_v4_slippage_input_retries(
            ValueError(observed),["orca","raydium_amm_v4"],2**63),[])

    def test_amm_v4_signed_recovery_still_requires_rollback(self):
        observed=("signed prefix simulation failed: "
                  "{'InstructionError': [1, {'Custom': 30}]}; "
                  "program_log_tail=['AMM error: Exceeded desired slippage limit.']")
        with tempfile.TemporaryDirectory() as directory:
            root=self.report(directory)
            report=json.loads((root/"three-hop-inventory.json").read_text())
            report["routes"][0]["venues"]=["orca","raydium_amm_v4","meteora_damm_v2"]
            (root/"three-hop-inventory.json").write_text(json.dumps(report))
            with patch.dict(os.environ,{"SURFPOOL_EXPLICITLY_OFFLINE":"1",
                                        "SURFPOOL_DATASOURCE_RPC_URL":""}),patch(
                "arb.pumpswap_local_simulation.local_rpc_only"),patch(
                "arb.dlmm_offline_clock.align_permissioned_dlmm_clock",
                return_value={}),patch(
                "arb.next_ten_signed_atomic_offline.run_four_to_six_venue",
                side_effect=[ValueError(observed),self.signed_receipt()]) as sign:
                output=offline_simulate("http://127.0.0.1:8899",
                                        root,amount=100000)
            self.assertEqual([c.kwargs["amount_in"] for c in sign.call_args_list],
                             [100000,1000000])
            self.assertEqual(output["simulations_verified"],1)
            self.assertEqual(output["routes"][0]["signed_exact_input_base_units"],
                             1000000)
        with tempfile.TemporaryDirectory() as directory:
            root=self.report(directory)
            report=json.loads((root/"three-hop-inventory.json").read_text())
            report["routes"][0]["venues"]=["orca","raydium_amm_v4","meteora_damm_v2"]
            (root/"three-hop-inventory.json").write_text(json.dumps(report))
            incomplete=dict(self.signed_receipt(),
                            rollback_failure_case_verified=False)
            with patch.dict(os.environ,{"SURFPOOL_EXPLICITLY_OFFLINE":"1",
                                        "SURFPOOL_DATASOURCE_RPC_URL":""}),patch(
                "arb.pumpswap_local_simulation.local_rpc_only"),patch(
                "arb.dlmm_offline_clock.align_permissioned_dlmm_clock",
                return_value={}),patch(
                "arb.next_ten_signed_atomic_offline.run_four_to_six_venue",
                side_effect=[ValueError(observed),incomplete]):
                output=offline_simulate("http://127.0.0.1:8899",
                                        root,amount=100000)
            self.assertEqual(output["simulations_verified"],0)
            self.assertEqual(output["routes"][0]["simulation_status"],
                             "SIGNED_SIMULATION_NOT_VERIFIED")

    def test_damm_v2_slippage_retry_is_venue_bound_and_bounded(self):
        from arb.m5_three_hop_atomic_inventory import damm_v2_slippage_input_retries
        error=ValueError("signed prefix simulation failed: "
                         "{'InstructionError': [2, {'Custom': 6002}]}")
        self.assertEqual(damm_v2_slippage_input_retries(error,
            ["orca","raydium_cpmm","meteora_damm_v2"],100000),[1000000,10000])
        self.assertEqual(damm_v2_slippage_input_retries(error,
            ["orca","raydium_cpmm","meteora_dlmm"],100000),[])
        self.assertEqual(damm_v2_slippage_input_retries(error,
            ["orca","raydium_cpmm","meteora_damm_v2"],2**63),[(2**63)//10])
        self.assertEqual(damm_v2_slippage_input_retries(ValueError(str(error).replace(
            "signed prefix simulation failed","untrusted error")),
            ["orca","raydium_cpmm","meteora_damm_v2"],100000),[])

    def test_damm_v2_retry_does_not_relax_rollback_acceptance(self):
        error="signed prefix simulation failed: {'InstructionError': [2, {'Custom': 6002}]}"
        result,calls=self.simulate_mocked_route(error,self.signed_receipt())
        self.assertEqual([c.kwargs["amount_in"] for c in calls],[100000,1000000])
        self.assertEqual(result["simulations_verified"],1)
        self.assertFalse(result["routes"][0]["broadcast"])
        incomplete=dict(self.signed_receipt(),rollback_failure_case_verified=False)
        result,_=self.simulate_mocked_route(error,incomplete)
        self.assertEqual(result["simulations_verified"],0)

    def test_primary_audit_rejects_missing_raw_receipt(self):
        import hashlib
        from arb.m5_three_hop_atomic_inventory import audit_primary_shard,SAFE
        from arb.source_snapshot_manifest import digest
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            routes=[]
            # Synthetic unit-test fixture bytes only; no native quote, signature,
            # or source-chain authentication is claimed by this test.
            for i in range(14):
                rid=f"3H-{i+1:02d}"
                name=f"source-{i:02d}.json"
                mints=["A","B","C","A"]
                venues=["orca","raydium_cpmm","meteora_damm_v2"]
                pools=[f"p{i}-{j}" for j in range(3)]
                accounts={p:{"test":p} for p in pools}
                fixture={"route_mints":mints,"route_venues":venues,
                    "route_pool_addresses":pools,"state_accounts_observed_slot":42,
                    "state_account_count":len(pools),"state_account_addresses":pools,
                    "state_account_manifest_sha256":digest(accounts,pools,42),
                    "accounts":accounts,**SAFE}
                raw=json.dumps(fixture).encode()
                (root/name).write_bytes(raw)
                routes.append({"id":rid,"fixture":name,"mints":mints,"venues":venues,
                    "pools":pools,"source_fixture_sha256":hashlib.sha256(raw).hexdigest(),
                    "source_status":"CAPTURED","atomic_build_status":"SIGNED_ATOMIC_PACKET_BUILT",
                    "simulation_status":"SIGNED_SIMULATION_AND_ROLLBACK_VERIFIED",
                    "signed_exact_input_base_units":100000,**SAFE})
            report={"status":"OFFLINE_THREE_HOP_ATOMIC_BUILD_AND_SIMULATION_INVENTORY",
                "routes":routes,"shard_index":0,"simulations_verified":14,
                "requested_exact_input_base_units":100000,**SAFE}
            path=root/"three-hop-inventory.json"
            path.write_text(json.dumps(report))
            with self.assertRaises(FileNotFoundError) as failure:
                audit_primary_shard(root)
            self.assertEqual(Path(failure.exception.filename),root/"receipt-3H-01.json")
            # The previous failing prerequisite remains an independent gate.
            path.write_text(json.dumps({**report,"requested_exact_input_base_units":True}))
            with self.assertRaisesRegex(ValueError,"invalid primary requested size inventory"):
                audit_primary_shard(root)
            path.write_text(json.dumps(report))
            (root/"source-00.json").write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError,"source digest mismatch"):
                audit_primary_shard(root)

    def test_clmm_dust_retry_requires_observed_exact_error(self):
        from arb.m5_three_hop_atomic_inventory import clmm_small_output_input_retries
        observed=("signed prefix simulation failed: "
                  "{'InstructionError': [0, {'Custom': 6022}]}; "
                  "Error Code: TooSmallInputOrOutputAmount. Error Number: 6022.")
        self.assertEqual(clmm_small_output_input_retries(ValueError(observed),
            ["raydium_clmm"],100000),[1000000,10000000,100000000])
        self.assertEqual(clmm_small_output_input_retries(ValueError(observed),["orca"],100000),[])
        self.assertEqual(clmm_small_output_input_retries(ValueError(observed),["raydium_clmm"],True),[])
        self.assertEqual(clmm_small_output_input_retries(ValueError(observed),["raydium_clmm"],2**63),[])
        self.assertEqual(clmm_small_output_input_retries(ValueError(observed.replace("Error Code: TooSmallInputOrOutputAmount.","unknown")),
            ["raydium_clmm"],100000),[])

    def test_rejected_positive_packet_redecodes_signed_route_and_failure(self):
        import base64,hashlib
        from solders.pubkey import Pubkey
        from solders.keypair import Keypair
        from solders.hash import Hash
        from solders.instruction import Instruction,AccountMeta
        from solders.transaction import Transaction
        from arb.next_ten_fork_pool_probe import PROGRAMS
        from arb.m5_three_hop_atomic_inventory import recorded_positive_failure,SAFE
        from arb.source_snapshot_manifest import digest
        from copy import deepcopy
        signer=Keypair()
        venues=["orca","raydium_cpmm","meteora_damm_v2"]
        pools=[str(Pubkey.new_unique()) for _ in venues]
        tokens=[str(Pubkey.new_unique()) for _ in range(4)]
        mints=["A","B","C","A"]
        accounts={p:{"synthetic_test_only":p} for p in pools}
        fixture={"route_venues":venues,"route_pool_addresses":pools,"route_mints":mints,
                 "state_accounts_observed_slot":42,"state_account_count":3,
                 "state_account_addresses":pools,"accounts":accounts,
                 "state_account_manifest_sha256":digest(accounts,pools,42),**SAFE}
        programs=[PROGRAMS[v] for v in venues]
        from arb.whirlpool_swap import MIN_SQRT
        fixture["leg_evidence_by_index"]=[{"auxiliary":{}} for _ in venues]
        source_rows=[{"venue":v,"address":p,"decoded_pool_state":state}
            for v,p,state in zip(venues,pools,[{"token_mint_a":"A","token_mint_b":"B"},{},{}])]
        def payload(name,amount,suffix=b""):
            return (hashlib.sha256(("global:"+name).encode()).digest()[:8]
                +amount.to_bytes(8,"little")+(1).to_bytes(8,"little")+suffix)
        payloads=[payload("swap",100,MIN_SQRT.to_bytes(16,"little")+b"\x01\x01"),
                  payload("swap_base_input",99),payload("swap2",98,b"\x00")]
        instructions=[Instruction(Pubkey.from_string(programs[i]),payloads[i],
            [AccountMeta(Pubkey.from_string(k),False,True)
             for k in (pools[i],tokens[i],tokens[i+1])]) for i in range(3)]
        tx=Transaction.new_signed_with_payer(instructions,signer.pubkey(),[signer],Hash.new_unique())
        raw=bytes(tx)
        err={"InstructionError":[2,{"Custom":6002}]}
        logs=[line for p in programs[:-1] for line in
              ("Program "+p+" invoke [1]","Program "+p+" success")]
        logs.extend(("Program "+programs[-1]+" invoke [1]",
                     "Program "+programs[-1]+" failed: custom program error: 0x1772"))
        receipt={"status":"UNVERIFIED","execution_environment":"ISOLATED_SURFPOOL_OFFLINE",
            "signed_packet_crypto_bound":True,"signed_atomic_simulation_verified":False,
            "rollback_failure_case_verified":False,"signed_cpi_per_leg_verified":False,
            "positive_error":str(err),"route_venues":venues,"route_pool_addresses":pools,
            "route_mints":mints,"state_accounts_observed_slot":42,
            "state_account_manifest_sha256":fixture["state_account_manifest_sha256"],
            "initial_balances_base_units":[100,0,0,0],"planned_inputs":[100,99,98],
            "resolved_account_key_count":len(tx.message.account_keys),
            "static_account_key_count":len(tx.message.account_keys),"lookup_account_key_count":0,
            "signed_transaction_wire_base64":base64.b64encode(raw).decode(),
            "signed_transaction_sha256":hashlib.sha256(raw).hexdigest(),
            "signed_transaction_signature":str(tx.signatures[0]),
            "recorded_rejected_positive_response":{"err":err,"logs":logs},
            "recorded_rejected_packet_evidence":{"ephemeral_authority":str(signer.pubkey()),
                "ephemeral_token_accounts":tokens,"isolated_lookup_account":None,
                "persistent_before":[100,0,0,0],"persistent_after_rejected":[100,0,0,0]},**SAFE}
        # Synthetic source layout stand-ins, real signed packet and native ABI
        # checks. This test does not claim source or SVM execution evidence.
        with patch("arb.fixture_quote_execution_pipeline.extract_pool_states",return_value=source_rows):
            self.assertIn("signed atomic simulation failed",str(recorded_positive_failure(receipt,fixture,100)))
            for key,value in (("state_accounts_observed_slot",43),("signed_transaction_sha256","bad"),
                              ("broadcast",True),("planned_inputs",[100,True,98]),
                              ("planned_inputs",[100,99,97]),("resolved_account_key_count",1)):
                with self.assertRaises(ValueError):
                    recorded_positive_failure({**receipt,key:value},fixture,100)
            bad=deepcopy(receipt);bad["recorded_rejected_packet_evidence"]["persistent_after_rejected"][0]=99
            with self.assertRaisesRegex(ValueError,"persistent balances"):
                recorded_positive_failure(bad,fixture,100)
            bad=deepcopy(receipt);bad["recorded_rejected_positive_response"]["logs"].pop()
            with self.assertRaisesRegex(ValueError,"program trace"):
                recorded_positive_failure(bad,fixture,100)
            # Even a genuinely re-signed packet with a changed minimum must
            # not qualify as the original positive exact-input failure.
            modified=list(instructions)
            modified[2]=Instruction(Pubkey.from_string(programs[2]),
                payloads[2][:16]+(2).to_bytes(8,"little")+payloads[2][24:],
                list(instructions[2].accounts))
            altered=Transaction.new_signed_with_payer(modified,signer.pubkey(),[signer],Hash.new_unique())
            wire=bytes(altered)
            bad={**receipt,"signed_transaction_wire_base64":base64.b64encode(wire).decode(),
                 "signed_transaction_sha256":hashlib.sha256(wire).hexdigest(),
                 "signed_transaction_signature":str(altered.signatures[0])}
            with self.assertRaisesRegex(ValueError,"positive minimum"):
                recorded_positive_failure(bad,fixture,100)

    def test_returned_positive_rejection_is_retained_and_retried(self):
        from arb.m5_three_hop_atomic_inventory import SAFE
        import hashlib
        error=ValueError("signed atomic simulation failed: {'InstructionError': [2, {'Custom': 6002}]}")
        rejected={"status":"UNVERIFIED","signed_packet_crypto_bound":True,
                  "signed_transaction_signature":"rejected-test-only",**SAFE}
        for rollback in (True,False):
            with self.subTest(rollback=rollback),tempfile.TemporaryDirectory() as directory:
                root=self.report(directory)
                decisions=iter((error,None))
                with patch.dict(os.environ,{"SURFPOOL_EXPLICITLY_OFFLINE":"1",
                                            "SURFPOOL_DATASOURCE_RPC_URL":""}),patch(
                    "arb.pumpswap_local_simulation.local_rpc_only"),patch(
                    "arb.dlmm_offline_clock.align_permissioned_dlmm_clock",return_value={}),patch(
                    "arb.m5_three_hop_atomic_inventory.recorded_positive_failure",
                    side_effect=lambda *args:next(decisions)),patch(
                    "arb.next_ten_signed_atomic_offline.run_four_to_six_venue",
                    side_effect=[rejected,dict(self.signed_receipt(),rollback_failure_case_verified=rollback)]) as sign:
                    result=offline_simulate("http://127.0.0.1:8899",root,amount=100000)
                row=result["routes"][0]
                self.assertEqual([c.kwargs["amount_in"] for c in sign.call_args_list],[100000,1000000])
                self.assertEqual(result["simulations_verified"],int(rollback))
                first=row["signed_exact_input_attempts"][0]
                self.assertEqual(first["status"],"RECEIPT_REJECTED_RETRY")
                self.assertEqual(first["rejected_receipt"],"rejected-retry-3H-01-01.json")
                raw=(root/first["rejected_receipt"]).read_bytes()
                self.assertEqual(hashlib.sha256(raw).hexdigest(),first["rejected_receipt_sha256"])
                self.assertEqual(json.loads(raw),rejected)
                self.assertFalse(row["broadcast"])

    def test_other_venue_failure_does_not_trigger_retry(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.report(directory)
            with patch.dict(os.environ, {"SURFPOOL_EXPLICITLY_OFFLINE": "1",
                                         "SURFPOOL_DATASOURCE_RPC_URL": ""}), patch(
                "arb.pumpswap_local_simulation.local_rpc_only"), patch(
                "arb.dlmm_offline_clock.align_permissioned_dlmm_clock",
                return_value={}), patch(
                "arb.next_ten_signed_atomic_offline.run_four_to_six_venue",
                side_effect=ValueError(RAYDIUM_2505)) as simulator:
                result = offline_simulate("http://127.0.0.1:8899",
                                          root, amount=100000)
        self.assertEqual(simulator.call_count, 1)
        self.assertEqual(result["simulations_verified"], 0)
        self.assertEqual(result["routes"][0]["simulation_status"],
                         "NOT_ATTEMPTED_OR_ABORTED_DURING_PREPARATION")

    def test_damm_price_range_recovery_only_native_complete_smaller_sizes(self):
        from arb.meteora_damm_v2_native_quote import source_range_size_plan
        from arb.m5_three_hop_atomic_inventory import first_leg_source_size_plan,SAFE
        fixture={"route_venues":["meteora_damm_v2","orca","raydium_cpmm"],
                 "route_pool_addresses":["p","q","r"],"route_mints":["A","B","C","A"],
                 "accounts":{"p":{}},"state_account_manifest_sha256":"x"*64,**SAFE}
        rows=[{"venue":"meteora_damm_v2","address":"p","mints":["A","B"],"snapshot_slot":42}]
        clock={"clock":{"unix_timestamp":100,"slot":42}}
        error=ValueError("signed prefix simulation failed: {'InstructionError': [0, {'Custom': 6015}]}; Error Code: PriceRangeViolation. Error Number: 6015.")
        def quote(account,*,amount_in,**kw):
            if amount_in>=1000:
                raise ValueError("PriceRangeViolation 6015")
            return {"amount_in":amount_in,"amount_out":amount_in*2}
        with patch("arb.fixture_quote_execution_pipeline.extract_pool_states",return_value=rows),patch(
            "arb.next_ten_fork_pool_probe.contextual_pricing_clock",return_value=clock),patch(
            "arb.meteora_damm_v2_native_quote.quote_pool_account",side_effect=quote) as sdk:
            plan=first_leg_source_size_plan(fixture,error,100000)
            self.assertEqual(plan["candidate_amounts"],[100,10])
            self.assertEqual([s["amount"] for s in plan["samples"]],[10000,1000,100,10])
            self.assertFalse(plan["protocol_exact_verified"])
            self.assertEqual(sdk.call_count,4)
            self.assertIsNone(first_leg_source_size_plan(fixture,ValueError(str(error).replace("PriceRangeViolation","other")),100000))
        with patch("arb.fixture_quote_execution_pipeline.extract_pool_states",return_value=rows),patch(
            "arb.next_ten_fork_pool_probe.contextual_pricing_clock",return_value=clock),patch(
            "arb.meteora_damm_v2_native_quote.quote_pool_account",side_effect=ValueError("PriceRangeViolation 6015")):
            self.assertEqual(source_range_size_plan(fixture,amount_in=100000)["candidate_amounts"],[])

    def test_later_damm_range_recovery_requires_complete_source_chain(self):
        from arb.m5_three_hop_atomic_inventory import first_leg_source_size_plan,SAFE
        from arb.source_snapshot_manifest import digest
        venues=["orca","meteora_damm_v2","raydium_cpmm"]
        pools=["p","q","r"]; accounts={p:{"test":p} for p in pools}
        fixture={"route_venues":venues,"route_pool_addresses":pools,"route_mints":["A","B","C","A"],
                 "state_account_addresses":pools,"state_account_count":3,"state_accounts_observed_slot":42,
                 "accounts":accounts,"state_account_manifest_sha256":digest(accounts,pools,42),**SAFE}
        error=ValueError("signed prefix simulation failed: {'InstructionError': [1, {'Custom': 6015}]}; Error Code: PriceRangeViolation. Error Number: 6015.")
        def chain(f,*,amount_in,**kw):
            if amount_in>=1000:
                return {"status":"NATIVE_ROUTE_INDICATIVE_BLOCKED","blocked_leg_index":1,"blocked_venue":venues[1],**SAFE}
            trace=[dict(index=i,venue=v,pool=p,source_slot=42,input_base_units=amount_in+i,
                        output_base_units=amount_in+i+1) for i,(v,p) in enumerate(zip(venues,pools))]
            return {"status":"SOURCE_BOUND_INDICATIVE_CHAIN_NOT_EXECUTION_VERIFIED",
                "input_base_units":amount_in,"output_base_units":amount_in+3,
                "gross_delta_start_mint_base_units":3,"quoted_legs":trace,
                "signed_simulation_verified":False,"net_profit_verified":False,**SAFE}
        with patch("arb.next_ten_fork_pool_probe.contextual_pricing_clock",return_value={"clock":{"unix_timestamp":100}}),patch(
            "arb.m5_source_indicative_route_chain.research_chain",side_effect=chain):
            plan=first_leg_source_size_plan(fixture,error,100000)
            self.assertEqual(plan["candidate_amounts"],[100,10])
            self.assertEqual(plan["samples"][2]["failed_leg_input"],101)
            self.assertFalse(plan["net_profit_verified"])
        def bad(f,**kw):
            result=chain(f,**kw)
            if "quoted_legs" in result:result["quoted_legs"][1]["input_base_units"]+=1
            return result
        with patch("arb.next_ten_fork_pool_probe.contextual_pricing_clock",return_value={"clock":{"unix_timestamp":100}}),patch(
            "arb.m5_source_indicative_route_chain.research_chain",side_effect=bad):
            with self.assertRaisesRegex(ValueError,"continuity"):
                first_leg_source_size_plan(fixture,error,100000)

    def test_source_dust_route_grid_requires_complete_chain(self):
        from arb.m5_source_indicative_route_chain import source_dust_route_size_plan
        from arb.m5_three_hop_atomic_inventory import dust_route_retry_plan,SAFE
        from arb.source_snapshot_manifest import digest
        venues=["orca","meteora_damm_v2","raydium_cpmm"]
        pools=["p","q","r"];accounts={p:{"test":p} for p in pools}
        fixture={"route_venues":venues,"route_pool_addresses":pools,"route_mints":["A","B","C","A"],
            "state_account_addresses":pools,"state_account_count":3,"state_accounts_observed_slot":42,
            "accounts":accounts,"state_account_manifest_sha256":digest(accounts,pools,42),
            "contextual_source_clock":{"test_only":True},**SAFE}
        clock={"clock":{"unix_timestamp":100}}
        sizing={"input_vault_base_units":1000000000000,"amounts":[100000,300000,1000000,10000000,1000000000]}
        error=ValueError("signed prefix simulation failed: {'InstructionError': [1, {'Custom': 6002}]}; Error Code: ExceededSlippage.")
        def model(f,*,amount_in):
            trace=[dict(index=i,venue=v,pool=p,source_slot=42,input_base_units=amount_in+i,
                output_base_units=amount_in+i+1) for i,(v,p) in enumerate(zip(venues,pools))]
            return {"status":"PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY","input_base_units":amount_in,
                "output_base_units":amount_in+3,"gross_delta":3,"pricing_clock":clock,
                "source_slot":42,"manifest_sha256":f["state_account_manifest_sha256"],
                "native_chain":{"quoted_legs":trace},"net_profit_verified":False,**SAFE}
        with patch("arb.next_ten_fork_pool_probe.contextual_pricing_clock",return_value=clock),patch(
            "arb.m5_economic_campaign.source_size_grid",return_value=sizing),patch(
            "arb.m5_source_indicative_route_chain.contextual_economic_model",side_effect=model):
            p=dust_route_retry_plan(fixture,error,venues,100000,[100000,1000000,10000])
            self.assertEqual(p["candidate_amounts"],[300000,10000000,30000000])
            self.assertEqual(p["additional_input_bound_base_units"],100000000)
            self.assertFalse(p["net_profit_verified"])
            self.assertIsNone(dust_route_retry_plan(fixture,ValueError(str(error).replace("ExceededSlippage","other")),venues,100000,[100000]))
        def bad(f,**kw):
            r=model(f,**kw);r["native_chain"]["quoted_legs"][1]["input_base_units"]+=1;return r
        with patch("arb.next_ten_fork_pool_probe.contextual_pricing_clock",return_value=clock),patch(
            "arb.m5_economic_campaign.source_size_grid",return_value=sizing),patch(
            "arb.m5_source_indicative_route_chain.contextual_economic_model",side_effect=bad):
            with self.assertRaisesRegex(ValueError,"continuity"):
                source_dust_route_size_plan(fixture,amount_in=100000,failed_leg=1,excluded=[100000])

    def test_prefix_retry_schedule_recomputed_even_without_native_size_plan(self):
        from arb.m5_three_hop_atomic_inventory import record_retry_schedule,audit_retry_schedule
        row={"venues":["orca","raydium_cpmm","meteora_damm_v2"]}
        error=ValueError(ORCA_6038)
        fixture={}
        planned=record_retry_schedule(row,fixture,error,100000,100000)
        self.assertEqual(planned,[100000,10000,1000])
        row["signed_exact_input_attempts"]=[
            {"amount_base_units":100000,"status":"PREFIX_OR_PREPARATION_REJECTED","diagnostic":str(error)},
            {"amount_base_units":10000,"status":"RECEIPT_RETURNED"}]
        audit=audit_retry_schedule(row,fixture,100000)
        self.assertFalse(audit["prefix_exception_cryptographically_attested"])
        self.assertEqual(audit["attempted_amounts"],[100000,10000])
        with self.assertRaises(ValueError):record_retry_schedule(row,fixture,error,100000,100000)
        bad={**row,"signed_exact_input_attempts":[*row["signed_exact_input_attempts"],
            {"amount_base_units":1000,"status":"RECEIPT_RETURNED"}]}
        with self.assertRaisesRegex(ValueError,"after returned"):audit_retry_schedule(bad,fixture,100000)
        bad={**row,"signed_retry_schedule":{**row["signed_retry_schedule"],"planned_amounts":[100000,10000]}}
        with self.assertRaisesRegex(ValueError,"amounts differ"):audit_retry_schedule(bad,fixture,100000)
        bad={k:v for k,v in row.items() if k!="signed_retry_schedule"}
        with self.assertRaisesRegex(ValueError,"without original"):audit_retry_schedule(bad,fixture,100000)

    def test_pump_zero_output_dust_requires_native_model_and_exact_log(self):
        from arb.m5_three_hop_atomic_inventory import dust_route_retry_plan
        msg=("signed prefix simulation failed: {'InstructionError': [1, {'Custom': 6004}]}; "
             "Error Code: ExceededSlippage. Error Number: 6004. Left: 0 Right: 1")
        fixture={"contextual_source_clock":{"test":True}}
        venues=["orca","pumpswap","raydium_cpmm"]
        with patch("arb.m5_source_indicative_route_chain.source_dust_route_size_plan",
                   return_value={"candidate_amounts":[300000]}) as model:
            self.assertEqual(dust_route_retry_plan(fixture,ValueError(msg),venues,100000,[100000]),
                             {"candidate_amounts":[300000]})
            model.assert_called_once()
            self.assertIsNone(dust_route_retry_plan(fixture,ValueError(msg.replace("Left: 0","Left: 2")),venues,100000,[100000]))
            self.assertIsNone(dust_route_retry_plan(fixture,ValueError(msg),["orca","raydium_cpmm","pumpswap"],100000,[100000]))

    def test_source_damm_dust_sizes_use_real_price_and_bounded_reserve(self):
        from arb.meteora_damm_v2_native_quote import bounded_dust_input_candidates
        # Primary #310 source-05, slot 474981954, C2C8RFRL pool.
        price=12181181513744145
        sizes=bounded_dust_input_candidates(sqrt_price=price,input_is_a=True,
            amount_in=100000,input_vault_balance=14893286255086409)
        self.assertEqual(len(sizes),2)
        self.assertEqual([s*price*price//2**128 for s in sizes],[16,32])
        self.assertTrue(all(100000<s<=100000000 for s in sizes))
        self.assertEqual(bounded_dust_input_candidates(sqrt_price=price,input_is_a=True,
            amount_in=100000,input_vault_balance=100000000),[])
        self.assertEqual(bounded_dust_input_candidates(sqrt_price=price,input_is_a=False,
            amount_in=100000,input_vault_balance=14893286255086409),[])

    def test_dlmm_single_output_boundary_requires_exact_source_fee(self):
        from arb.meteora_dlmm_source_bin_decoder import single_output_boundary_input
        # Historical #318 3H-29 captured gross directional output capacity=1,
        # zero-fee input capacity=3786. This is a test vector matching that
        # capacity; the chosen fee rate is synthetic, not observed parity.
        b={"bin_id":-828,"price_q64":((1<<64)+3785)//3786,
            "amount_x":1000000,"amount_y":1,"open_order_amount":0,
            "processed_order_remaining_amount":0,"limit_order_ask_side":0}
        rates=[{"bin_id":-828,"effective_fee_rate":10000000}]
        kw=dict(amount_in=100000,x_to_y=True,fee_on_input=True,limit_order_support=True)
        model=single_output_boundary_input([b],rates,**kw)
        self.assertEqual(model["net_input"],3786)
        self.assertEqual(model["amount"],3825)
        self.assertEqual(model["output"],1)
        self.assertTrue(model["entire_retained_output_consumed"])
        self.assertFalse(model["protocol_exact_verified"])
        self.assertIsNone(single_output_boundary_input([b],rates,**{**kw,"amount_in":3825}))
        self.assertIsNone(single_output_boundary_input([b],rates,**{**kw,"fee_on_input":False}))
        self.assertIsNone(single_output_boundary_input([{**b,"open_order_amount":1}],rates,**kw))
        with self.assertRaises(ValueError):single_output_boundary_input([b],[{"bin_id":-829,"effective_fee_rate":1}],**kw)

    def test_dlmm_single_net_input_high_price_boundary(self):
        from arb.meteora_dlmm_source_bin_decoder import single_output_boundary_input
        # Historical 3H-88, source slot 475297516: 1939 Y units and
        # source price 74961779143331913205393 Q64 imply one net X unit.
        # The rate below is a synthetic nonzero fee, not empirical parity.
        b={"bin_id":8314,"price_q64":74961779143331913205393,
           "amount_x":681,"amount_y":1939,"open_order_amount":0,
           "processed_order_remaining_amount":0,"limit_order_ask_side":1}
        rates=[{"bin_id":8314,"effective_fee_rate":2500000}]
        kw=dict(amount_in=100000,x_to_y=True,fee_on_input=True,limit_order_support=True)
        result=single_output_boundary_input([b],rates,**kw)
        self.assertEqual((result["amount"],result["net_input"],result["fee_input"],result["output"]),
                         (2,1,1,1939))
        self.assertFalse(result["protocol_exact_verified"])
        self.assertIsNone(single_output_boundary_input([b],rates,**{**kw,"amount_in":2}))
        self.assertIsNone(single_output_boundary_input([{**b,"amount_y":10000}],rates,**kw))

    def test_dlmm_single_net_input_output_fee_mode(self):
        from arb.meteora_dlmm_source_bin_decoder import single_output_boundary_input
        b={"bin_id":8314,"price_q64":74961779143331913205393,
           "amount_x":681,"amount_y":1939,"open_order_amount":0,
           "processed_order_remaining_amount":0,"limit_order_ask_side":1}
        rates=[{"bin_id":8314,"effective_fee_rate":2500000}]
        kw=dict(amount_in=100000,x_to_y=True,fee_on_input=False,limit_order_support=True)
        result=single_output_boundary_input([b],rates,**kw)
        self.assertEqual((result["amount"],result["fee_input"],result["gross_output"],
                          result["fee_output"],result["output"]),(1,0,1939,5,1934))
        self.assertFalse(result["fee_on_input"])
        self.assertFalse(result["protocol_exact_verified"])
        self.assertIsNone(single_output_boundary_input([{**b,"amount_y":1}],rates,**kw))

    def test_contextual_dlmm_prefix_boundaries_reprice_fee_modes(self):
        from arb.meteora_dlmm_source_bin_decoder import contextual_mm_prefix_candidates
        bins=[dict(bin_id=i,price_q64=1<<64,amount_x=100,amount_y=capacity,
                   open_order_amount=0,processed_order_remaining_amount=0,
                   limit_order_ask_side=1) for i,capacity in ((10,3),(9,5),(8,10))]
        rates=[dict(bin_id=i,effective_fee_rate=10000000) for i in (10,9,8)]
        kw=dict(amount_in=100,x_to_y=True,limit_order_support=True)
        inp=contextual_mm_prefix_candidates(bins,rates,fee_on_input=True,**kw)
        self.assertEqual([(r["amount"],r["output"],r["fee_input"]) for r in inp],
                         [(21,18,3),(10,8,2),(4,3,1)])
        out=contextual_mm_prefix_candidates(bins,rates,fee_on_input=False,**kw)
        self.assertEqual([(r["amount"],r["output"],r["fee_output"]) for r in out],
                         [(18,15,3),(8,6,2),(3,2,1)])
        self.assertEqual(contextual_mm_prefix_candidates(bins,rates,fee_on_input=True,
                         **{**kw,"amount_in":4}),[])
        with self.assertRaises(ValueError):
            contextual_mm_prefix_candidates(bins,rates[::-1],fee_on_input=True,**kw)

    def test_later_dlmm_capacity_sizing_reprices_complete_route(self):
        from arb.m5_source_indicative_route_chain import source_range_route_size_plan
        safe={"actionable":False,"broadcast":False,"live_execution_approved":False}
        f={"route_venues":["orca","meteora_dlmm","raydium_cpmm"],
           "route_pool_addresses":["p","q","r"],"route_mints":["A","B","C","A"],
           "state_accounts_observed_slot":42,"state_account_manifest_sha256":"x"*64,**safe}
        cap={"pool":"q","source_slot":42,"manifest_sha256":"x"*64,"input_mint":"B",
             "funded_bins":1,"matching_orders_blocked":False,**safe}
        clock={"clock":{"unix_timestamp":100}}
        def chain(fixture,*,amount_in,**kw):
            if amount_in>40000:
                return {"status":"NATIVE_ROUTE_INDICATIVE_BLOCKED","blocked_leg_index":1,
                        "blocked_venue":"meteora_dlmm",**safe}
            amounts=[amount_in,amount_in*2,amount_in//2,amount_in-1]
            return {"status":"SOURCE_BOUND_MODELED_CHAIN_NOT_EXECUTION_VERIFIED",
                "input_base_units":amount_in,"output_base_units":amounts[-1],
                "gross_delta_start_mint_base_units":-1,"signed_simulation_verified":False,
                "net_profit_verified":False,"quoted_legs":[dict(index=i,venue=v,pool=p,
                source_slot=42,input_base_units=amounts[i],output_base_units=amounts[i+1])
                for i,(v,p) in enumerate(zip(f["route_venues"],f["route_pool_addresses"]))],**safe}
        kw=dict(amount_in=100000,failed_leg=1,failed_venue="meteora_dlmm")
        with patch("arb.source_snapshot_manifest.verify"),patch(
                "arb.next_ten_fork_pool_probe.contextual_pricing_clock",return_value=clock),patch(
                "arb.meteora_dlmm_source_bin_decoder.source_directional_mm_coverage",return_value=(cap,[])) as depth,patch(
                "arb.m5_source_indicative_route_chain.research_chain",side_effect=chain) as quote:
            result=source_range_route_size_plan(f,**kw)
            self.assertEqual(result["candidate_amounts"],[33333,20000,10000])
            self.assertEqual(result["samples"][1]["failed_leg_input"],66666)
            self.assertFalse(result["protocol_exact_verified"])
            depth.return_value=({**cap,"funded_bins":0},[])
            quote.reset_mock()
            self.assertEqual(source_range_route_size_plan(f,**kw)["candidate_amounts"],[])
            quote.assert_not_called()
            depth.return_value=({**cap,"pool":"bad"},[])
            with self.assertRaises(ValueError):source_range_route_size_plan(f,**kw)

    def test_singleton_later_leg_uses_microgrid_only_with_funded_depth(self):
        from arb.m5_source_indicative_route_chain import source_range_route_size_plan
        safe={"actionable":False,"broadcast":False,"live_execution_approved":False}
        f={"route_venues":["orca","meteora_dlmm","raydium_cpmm"],
            "route_pool_addresses":["p","q","r"],"route_mints":["A","B","C","A"],
            "state_accounts_observed_slot":42,"state_account_manifest_sha256":"x"*64,**safe}
        cap={"pool":"q","source_slot":42,"manifest_sha256":"x"*64,"input_mint":"B",
            "funded_bins":1,"matching_orders_blocked":False,"zero_fee_input_capacity":"1",
            "gross_output_capacity":"1939",**safe}
        def chain(fixture,*,amount_in,**kw):
            if amount_in!=3:
                return {"status":"NATIVE_ROUTE_INDICATIVE_BLOCKED","blocked_leg_index":1,
                        "blocked_venue":"meteora_dlmm",**safe}
            amounts=[3,2,1939,1]
            return {"status":"SOURCE_BOUND_MODELED_CHAIN_NOT_EXECUTION_VERIFIED",
                "input_base_units":3,"output_base_units":1,"gross_delta_start_mint_base_units":-2,
                "signed_simulation_verified":False,"net_profit_verified":False,
                "quoted_legs":[dict(index=i,venue=v,pool=p,source_slot=42,
                    input_base_units=amounts[i],output_base_units=amounts[i+1])
                    for i,(v,p) in enumerate(zip(f["route_venues"],f["route_pool_addresses"]))],**safe}
        with patch("arb.source_snapshot_manifest.verify"),patch(
                "arb.next_ten_fork_pool_probe.contextual_pricing_clock",return_value={"clock":{"unix_timestamp":100}}),patch(
                "arb.meteora_dlmm_source_bin_decoder.source_directional_mm_coverage",return_value=(cap,[])) as depth,patch(
                "arb.m5_source_indicative_route_chain.research_chain",side_effect=chain):
            kw=dict(amount_in=100000,failed_leg=1,failed_venue="meteora_dlmm")
            result=source_range_route_size_plan(f,**kw)
            self.assertEqual(result["candidate_amounts"],[3])
            self.assertIn(3,result["singleton_micro_input_grid"])
            self.assertFalse(result["protocol_exact_verified"])
            depth.return_value=({**cap,"matching_orders_blocked":True},[])
            result=source_range_route_size_plan(f,**kw)
            self.assertEqual(result["candidate_amounts"],[])
            self.assertEqual(result["singleton_micro_input_grid"],[])

    def test_dlmm_later_leg_control_can_reprice_prefix_without_claiming_full_economics(self):
        from arb.m5_source_indicative_route_chain import source_range_route_size_plan
        safe={"actionable":False,"broadcast":False,"live_execution_approved":False}
        f={"route_venues":["orca","meteora_dlmm","raydium_cpmm"],
            "route_pool_addresses":["p","q","r"],"route_mints":["A","B","C","A"],
            "state_accounts_observed_slot":42,"state_account_manifest_sha256":"x"*64,**safe}
        cap={"pool":"q","source_slot":42,"manifest_sha256":"x"*64,"input_mint":"B",
            "funded_bins":1,"matching_orders_blocked":False,"zero_fee_input_capacity":"1",
            "gross_output_capacity":"1939",**safe}
        def chain(fixture,*,amount_in,**kw):
            if amount_in!=3:
                return {"status":"NATIVE_ROUTE_INDICATIVE_BLOCKED","blocked_leg_index":1,
                        "blocked_venue":"meteora_dlmm",**safe}
            return {"status":"NATIVE_ROUTE_INDICATIVE_BLOCKED","blocked_leg_index":2,
                "blocked_venue":"raydium_cpmm","full_route_quoted":False,
                "signed_simulation_verified":False,"net_profit_verified":False,
                "quoted_legs":[dict(index=0,venue="orca",pool="p",source_slot=42,
                    input_base_units=3,output_base_units=2),
                    dict(index=1,venue="meteora_dlmm",pool="q",source_slot=42,
                    input_base_units=2,output_base_units=1939)],**safe}
        kw=dict(amount_in=100000,failed_leg=1,failed_venue="meteora_dlmm")
        with patch("arb.source_snapshot_manifest.verify"),patch(
                "arb.next_ten_fork_pool_probe.contextual_pricing_clock",return_value={"clock":{"unix_timestamp":100}}),patch(
                "arb.meteora_dlmm_source_bin_decoder.source_directional_mm_coverage",return_value=(cap,[])),patch(
                "arb.m5_source_indicative_route_chain.research_chain",side_effect=chain) as quote:
            result=source_range_route_size_plan(f,**kw)
            self.assertEqual(result["candidate_amounts"],[3])
            prefix=result["signed_control_prefix_candidates"][0]
            self.assertEqual(prefix["failed_leg_output"],1939)
            self.assertFalse(prefix["eligible_for_economic_signing"])
            self.assertFalse(prefix["full_route_quoted"])
            def forged(fixture,*,amount_in,**kw):
                result=chain(fixture,amount_in=amount_in,**kw)
                if amount_in==3:result["quoted_legs"][1]["input_base_units"]=4
                return result
            quote.side_effect=forged
            with self.assertRaisesRegex(ValueError,"continuity"):
                source_range_route_size_plan(f,**kw)

    def test_source_dlmm_active_capacity_sizing(self):
        from arb.meteora_dlmm_source_bin_decoder import bounded_active_bin_input_candidates
        # Primary #310 source-35, active -904: five output units, no orders.
        b={"bin_id":-904,"price_q64":2287693419720123,
            "amount_x":17671375563766,"amount_y":5,"open_order_amount":0,
            "processed_order_remaining_amount":0,"limit_order_ask_side":0}
        kw=dict(amount_in=100000,x_to_y=True,fee_on_input=True,limit_order_support=False)
        sizes=bounded_active_bin_input_candidates(b,**kw)
        self.assertTrue(sizes)
        self.assertTrue(all(0<s<100000 for s in sizes))
        self.assertEqual(bounded_active_bin_input_candidates({**b,"amount_y":0},**kw),[])
        self.assertEqual(bounded_active_bin_input_candidates(
            {**b,"open_order_amount":1},**{**kw,"limit_order_support":True}),[])


if __name__ == "__main__":
    unittest.main()

class DlmmInsufficientOutputRetryTests(unittest.TestCase):
    report=BoundedOfflineOrcaInputTests.report
    signed_receipt=BoundedOfflineOrcaInputTests.signed_receipt

    def test_dlmm_6039_requires_exact_venue_log_and_u64(self):
        from arb.m5_three_hop_atomic_inventory import dlmm_insufficient_output_input_retries as retry
        msg=("signed prefix simulation failed: "
             "{'InstructionError': [1, {'Custom': 6039}]}; "
             "program_log_tail=['Error Code: InsufficientOutAmount. Error Number: 6039.']")
        venues=["orca","meteora_dlmm","raydium_cpmm"]
        self.assertEqual(retry(ValueError(msg),venues,100000),[1000000,10000])
        self.assertEqual(retry(ValueError(msg),venues,2**63),[(2**63)//10])
        self.assertEqual(retry(ValueError(msg),venues,1),[10])
        for bad in (msg.replace("InsufficientOutAmount","PoolDisabled"),
                    msg.replace("6039","6037"),
                    msg.replace("signed prefix simulation failed","untrusted report")):
            self.assertEqual(retry(ValueError(bad),venues,100000),[])
        self.assertEqual(retry(ValueError(msg),["meteora_dlmm","orca"],100000),[])
        self.assertEqual(retry(RuntimeError(msg),venues,100000),[])
        self.assertEqual(retry(ValueError(msg),venues,True),[])

    def test_dlmm_6039_retry_preserves_acceptance_gate(self):
        msg=("signed prefix simulation failed: "
             "{'InstructionError': [1, {'Custom': 6039}]}; "
             "program_log_tail=['Error Code: InsufficientOutAmount. Error Number: 6039.']")
        for rollback in (True,False):
            with self.subTest(rollback=rollback),tempfile.TemporaryDirectory() as directory:
                root=self.report(directory)
                path=root/"three-hop-inventory.json"
                report=json.loads(path.read_text())
                report["routes"][0]["venues"]=["orca","meteora_dlmm","raydium_cpmm"]
                path.write_text(json.dumps(report))
                receipt=dict(self.signed_receipt(),rollback_failure_case_verified=rollback)
                with patch.dict(os.environ,{"SURFPOOL_EXPLICITLY_OFFLINE":"1",
                                            "SURFPOOL_DATASOURCE_RPC_URL":""}),patch(
                    "arb.pumpswap_local_simulation.local_rpc_only"),patch(
                    "arb.dlmm_offline_clock.align_permissioned_dlmm_clock",
                    return_value={}),patch(
                    "arb.next_ten_signed_atomic_offline.run_four_to_six_venue",
                    side_effect=[ValueError(msg),receipt]) as signer:
                    output=offline_simulate("http://127.0.0.1:8899",root,amount=100000)
                self.assertEqual([c.kwargs["amount_in"] for c in signer.call_args_list],
                                 [100000,1000000])
                self.assertEqual(output["simulations_verified"],int(rollback))
                self.assertFalse(output["routes"][0]["broadcast"])
