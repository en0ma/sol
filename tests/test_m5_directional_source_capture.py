"""Signed route source fixture must request only authenticated required accounts."""
import base64
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from arb.m5_four_to_six_source_capture import capture
from arb.next_ten_pair_fixture_export import venue_accounts


class DirectionalOrcaCaptureTests(unittest.TestCase):
    def test_only_required_direction_arrays_in_multihop_fixture(self):
        pool, mint_a, mint_b = "pool", "A", "B"
        state = {"token_mint_a": mint_a, "token_mint_b": mint_b,
                 "tick_spacing": 64, "fee_tier_index_seed": 64,
                 "tick_current_index": 100,
                 "token_vault_a": "vaultA", "token_vault_b": "vaultB"}
        snapshot = {"mints": [mint_a, mint_b]}
        paths = []

        def arrays(pool_address, tick, spacing, forward):
            paths.append(forward)
            return ["forward1", "forward2", "forward3"] if forward else [
                "backward1", "backward2", "backward3"]

        with patch("arb.next_ten_fork_pool_probe.snapshot",
                   return_value=snapshot), patch(
                   "arb.next_ten_pair_fixture_export._fetch",
                   return_value={pool: {"data": [base64.b64encode(b"state").decode()]}}), patch(
                   "arb.orca_whirlpool.fetch_pool", return_value=state), patch(
                   "arb.whirlpool_swap.select_tick_arrays", side_effect=arrays), patch(
                   "arb.whirlpool_preflight.verify_oracle", return_value="oracle"), patch(
                   "arb.next_ten_pair_fixture_export.call",
                   return_value={"value": None}):
            forward, forward_proof = venue_accounts(
                "http://127.0.0.1:8899", "orca", pool, [mint_a, mint_b],
                directional_only=True)
            reverse, reverse_proof = venue_accounts(
                "http://127.0.0.1:8899", "orca", pool, [mint_b, mint_a],
                directional_only=True)
            legacy, legacy_proof = venue_accounts(
                "http://127.0.0.1:8899", "orca", pool, [mint_a, mint_b])

        self.assertEqual(paths, [True, False, True, False])
        self.assertEqual(set(forward_proof["tick_arrays"]),
                         {"forward1", "forward2", "forward3"})
        self.assertEqual(set(reverse_proof["tick_arrays"]),
                         {"backward1", "backward2", "backward3"})
        self.assertEqual(set(legacy_proof["tick_arrays"]),
                         {"forward1", "forward2", "forward3",
                          "backward1", "backward2", "backward3"})
        self.assertNotIn("backward1", forward)
        self.assertNotIn("forward1", reverse)
        self.assertIn("backward1", legacy)
        self.assertNotIn("oracle", forward)

    def test_clock_recapture_never_combines_snapshots_or_relaxes_tolerance(self):
        from arb.m5_four_to_six_source_capture import read_pricing_context
        from arb.next_ten_fork_pool_probe import CLOCK_SYSVAR
        keys=["p",CLOCK_SYSVAR]
        def response(slot,delta,value):
            raw=bytearray(40);raw[:8]=(slot+delta).to_bytes(8,"little")
            raw[32:40]=(100).to_bytes(8,"little",signed=True)
            return {"context":{"slot":slot},"value":[value,{"owner":"Sysvar1111111111111111111111111111111111111",
                "executable":False,"data":[base64.b64encode(raw).decode(),"base64"]}]}
        first=response(42,2,{"first":True})
        second=response(43,1,{"second":True})
        for next_value,expected,selected in ((second,second,True),
                (response(43,2,{"new":True}),first,False),
                (response(41,0,{"older":True}),first,False),
                (response(43,1,None),first,False),
                (RuntimeError("blocked"),first,False)):
            with patch("arb.m5_four_to_six_source_capture.call",side_effect=[first,next_value]) as read:
                k,result,fee,evidence=read_pricing_context(keys,None,required_addresses={"p"},
                    read_accounts=lambda keys:read(keys))
                self.assertEqual(result,expected)
                self.assertEqual(evidence["recapture_selected"],selected)
                self.assertFalse(evidence["mixed_context_bytes"])
                self.assertEqual(read.call_count,2)
        with patch("arb.m5_four_to_six_source_capture.call",return_value=second) as read:
            self.assertEqual(read_pricing_context(keys,None,required_addresses={"p"},
                read_accounts=lambda keys:read(keys))[1],second)
            read.assert_called_once()

    def test_multiple_clock_recaptures_keep_only_complete_snapshot(self):
        from arb.m5_four_to_six_source_capture import read_pricing_context
        from arb.next_ten_fork_pool_probe import CLOCK_SYSVAR
        keys=["p",CLOCK_SYSVAR]
        def response(slot,delta):
            raw=bytearray(40);raw[:8]=(slot+delta).to_bytes(8,"little")
            raw[32:40]=(100).to_bytes(8,"little",signed=True)
            return {"context":{"slot":slot},"value":[{"slot":slot},{
                "owner":"Sysvar1111111111111111111111111111111111111","executable":False,
                "data":[base64.b64encode(raw).decode(),"base64"]}]}
        first=response(42,2);second=response(43,2);third=response(44,2);fourth=response(45,1)
        with patch("arb.m5_four_to_six_source_capture.call",side_effect=[first,second,third,fourth]) as read:
            _,selected,_,evidence=read_pricing_context(keys,None,required_addresses={"p"},
                max_recaptures=3,read_accounts=lambda keys:read(keys))
            self.assertEqual(selected,fourth)
            self.assertEqual(read.call_count,4)
            self.assertEqual([r["clock_slot_delta"] for r in evidence["recapture_observations"]],[2,2,1])
            self.assertFalse(evidence["mixed_context_bytes"])
        with patch("arb.m5_four_to_six_source_capture.call",side_effect=[first,second,third,response(45,2)]) as read:
            _,selected,_,evidence=read_pricing_context(keys,None,required_addresses={"p"},
                max_recaptures=3,read_accounts=lambda keys:read(keys))
            self.assertEqual(selected,first)
            self.assertFalse(evidence["recapture_selected"])
            self.assertEqual(read.call_count,4)

    def test_single_fresh_header_drives_companion_authentication_and_direction(self):
        from arb.next_ten_pair_fixture_export import authenticate_preliminary_header
        from arb.next_ten_fork_pool_probe import DECODERS,SAFETY
        header={"data":[base64.b64encode(b"native").decode(),"base64"]}
        state={"token_mint_a":"A","token_mint_b":"B"}
        proof={"venue":"orca","pool":"p","mints":["A","B"],"authenticated":True,"slot":42,**SAFETY}
        with patch("arb.next_ten_pair_fixture_export._fetch",return_value={"p":header}) as read,patch(
                "arb.next_ten_fork_pool_probe._snapshot_account",return_value=proof) as authenticate,patch.dict(
                DECODERS,{"orca":lambda raw:state}):
            self.assertEqual(authenticate_preliminary_header("http://127.0.0.1:8899","orca","p",["A","B"]),
                (proof,b"native",state))
            read.assert_called_once_with("http://127.0.0.1:8899",["p"])
            authenticate.assert_called_once_with("http://127.0.0.1:8899","p","orca",header)
            authenticate.return_value={**proof,"pool":"q"}
            with self.assertRaises(ValueError):
                authenticate_preliminary_header("http://127.0.0.1:8899","orca","p",["A","B"])

    def test_preflight_reuses_only_exact_fresh_exporter_proof(self):
        from arb.m5_four_to_six_source_capture import source_leg_preflight,SAFE
        leg={"venue":"orca","pool":"p","input":"A","output":"B"}
        proof={"venue":"orca","pool":"p","mints":["A","B"],"slot":42,
               "authenticated":True,**SAFE}
        aux={"preliminary_pool_authentication":proof,"tick_arrays":["tick"]}
        with patch("arb.m5_four_to_six_source_capture.venue_accounts",return_value=(["p","A","B","tick"],aux)),patch(
            "arb.m5_four_to_six_source_capture.snapshot") as duplicate:
            got,extras,extra=source_leg_preflight("http://127.0.0.1:8899",{},leg)
            self.assertEqual(got,proof)
            self.assertEqual(extras,("p","A","B","tick"))
            self.assertEqual(extra,{"tick_arrays":["tick"]})
            duplicate.assert_not_called()
            self.assertIn("preliminary_pool_authentication",aux)
        for field,value in (("pool","q"),("venue","meteora_dlmm"),("mints",["A","C"]),("broadcast",True),("slot",True)):
            with patch("arb.m5_four_to_six_source_capture.venue_accounts",return_value=(["p","A","B"],
                {"preliminary_pool_authentication":{**proof,field:value}})),patch(
                "arb.m5_four_to_six_source_capture.snapshot") as duplicate:
                with self.assertRaises(ValueError):source_leg_preflight("http://127.0.0.1:8899",{},leg)
                duplicate.assert_not_called()

    def test_two_hop_source_capture_and_native_decoder_share_manifest(self):
        import json
        from arb.next_ten_fork_pool_probe import PROGRAMS, DECODERS
        from arb.fixture_quote_execution_pipeline import extract_pool_states
        from arb.source_snapshot_manifest import verify
        from arb.m5_four_to_six_source_capture import SAFE
        legs=[dict(venue="orca",pool="p1",input="A",output="B"),
              dict(venue="orca",pool="p2",input="B",output="A")]
        graph={"status":"SOURCE_AUTHENTICATED_ROUTE_DISCOVERY_ONLY",
               "routes":[{"start_mint":"A","hops":2,"legs":legs}],**SAFE}
        pool_state={"token_mint_a":"A","token_mint_b":"B"}
        def rpc_read(rpc,method,params):
            self.assertEqual(method,"getMultipleAccounts")
            return {"context":{"slot":42},"value":[
                {"owner":PROGRAMS["orca"],"executable":False,
                 "data":[base64.b64encode(b"test-only").decode(),"base64"]}
                for _ in params[0]]}
        with tempfile.TemporaryDirectory() as directory:
            output=Path(directory)/"fixture.json"
            with patch("arb.m5_four_to_six_source_capture.snapshot",
                       return_value={"authenticated":True,"mints":["A","B"],"slot":42}),patch(
                       "arb.m5_four_to_six_source_capture.venue_accounts",
                       side_effect=lambda rpc,venue,pool,mints,**kw:([pool,*mints],{})),patch(
                       "arb.m5_four_to_six_source_capture.call",side_effect=rpc_read),patch(
                       "arb.m5_four_to_six_source_capture.program_data_accounts",return_value={}),patch.dict(
                       DECODERS,{"orca":lambda raw:pool_state}):
                result=capture("http://127.0.0.1:8899",graph,0,output)
                fixture=json.loads(output.read_text())
                self.assertTrue(verify(fixture))
                self.assertEqual(result["hops"],2)
                self.assertEqual(fixture["route_mints"],["A","B","A"])
                self.assertEqual([r["address"] for r in extract_pool_states(fixture)],["p1","p2"])
                self.assertFalse(fixture["signed_atomic_simulation_verified"])
                self.assertFalse(fixture["broadcast"])
                bad={**graph,"routes":[{"start_mint":"A","hops":2,
                     "legs":[legs[0],{**legs[1],"pool":"p1"}]}]}
                with self.assertRaisesRegex(ValueError,"distinct pools"):
                    capture("http://127.0.0.1:8899",bad,0,output)

    def test_missing_required_source_account_fails_with_identity_and_role(self):
        graph = {"status": "SOURCE_AUTHENTICATED_ROUTE_DISCOVERY_ONLY",
                 "actionable": False, "live_execution_approved": False,
                 "broadcast": False, "routes": [{
                     "hops": 3, "start_mint": "A",
                     "legs": [
                         {"venue": "orca", "pool": "pool1",
                          "input": "A", "output": "B"},
                         {"venue": "orca", "pool": "pool2",
                          "input": "B", "output": "C"},
                         {"venue": "orca", "pool": "pool3",
                          "input": "C", "output": "A"}]}]}

        def source_proof(rpc, pool, venue):
            pool_mints = {"pool1": ["A", "B"],
                          "pool2": ["B", "C"], "pool3": ["C", "A"]}
            return {"authenticated": True, "slot": 123,
                    "mints": pool_mints[pool]}

        def extras(rpc, venue, pool, mints, *, directional_only=False):
            self.assertTrue(directional_only)
            return [pool, *mints, "missing-array"], {
                "tick_arrays": ["missing-array"]}

        def contextual(rpc, method, params):
            self.assertEqual(method, "getMultipleAccounts")
            values = [{"owner": "any", "executable": False}
                      if address != "missing-array" else None
                      for address in params[0]]
            return {"context": {"slot": 123}, "value": values}

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "fixture.json"
            with patch("arb.m5_four_to_six_source_capture.snapshot",
                       side_effect=source_proof), patch(
                       "arb.m5_four_to_six_source_capture.venue_accounts",
                       side_effect=extras), patch(
                       "arb.m5_four_to_six_source_capture.program_data_accounts",return_value={}),patch(
                       "arb.m5_four_to_six_source_capture.call",
                       side_effect=contextual):
                with self.assertRaisesRegex(ValueError, "missing-array") as failure:
                    capture("http://127.0.0.1:8899", graph, 0, output)
            self.assertIn("tick_arrays", str(failure.exception))
            self.assertFalse(output.exists())


class SparseTickSourceTests(unittest.TestCase):
    def test_observed_absence_not_synthetic_account(self):
        from arb.whirlpool_ticks import contextual_sparse_tick_proof,verify_sparse_tick_offline
        state={"token_mint_a":"A","token_mint_b":"B","tick_current_index":100,"tick_spacing":64}
        aux={"tick_arrays":["x","y","z"]}
        with patch("arb.whirlpool_swap.select_tick_arrays",return_value=["x","y","z"]):
            proof=contextual_sparse_tick_proof("pool",state,"A",aux,{},123)
            self.assertEqual(proof["absent_arrays"],["x","y","z"])
            self.assertFalse(proof["protocol_exact_verified"])
            with self.assertRaisesRegex(ValueError,"owner mismatch"):
                contextual_sparse_tick_proof("pool",state,"A",aux,{"x":{"owner":"wrong"}},123)
        with patch("arb.whirlpool_ticks.verify_sparse_tick_fixture",return_value=["x"]),patch(
                "arb.whirlpool_ticks.call",return_value={"context":{"slot":1},"value":[{}]}):
            with self.assertRaisesRegex(ValueError,"readback mismatch"):
                verify_sparse_tick_offline("http://127.0.0.1:8899",{})


class ContextClockTests(unittest.TestCase):
    def test_canonical_orca_shift_and_short_boundary_sequences(self):
        from arb.whirlpool_ticks import (canonical_swap_array_starts,
            canonical_instruction_tick_arrays,CANONICAL_SWAP_ARRAY_POLICY,
            contextual_sparse_tick_proof)
        from unittest.mock import patch
        vectors=[(86,1,False,[0,88,176]),(87,1,False,[88,176,264]),
            (-1,1,True,[-88,-176,-264]),(-443608,1,True,[-443608,-443696]),
            (-443635,1,True,[-443696]),(443600,1,False,[443520,443608]),
            (443608,1,False,[443608]),(5567,64,False,[0,5632,11264]),
            (5568,64,False,[5632,11264,16896])]
        for tick,spacing,down,expected in vectors:
            self.assertEqual(canonical_swap_array_starts(tick,spacing,down),expected)
        with self.assertRaises(ValueError):canonical_swap_array_starts(0,True,True)
        with patch("arb.whirlpool_ticks.addresses",side_effect=lambda pool,starts:[str(s) for s in starts]):
            self.assertEqual(canonical_instruction_tick_arrays("pool",-443635,1,True),
                ["-443696"]*3)
            state={"token_mint_a":"A","token_mint_b":"B","tick_current_index":87,"tick_spacing":1}
            aux={"tick_arrays":["88","176","264"],"orca_tick_array_policy":CANONICAL_SWAP_ARRAY_POLICY}
            proof=contextual_sparse_tick_proof("pool",state,"B",aux,{},123)
            self.assertEqual(proof["ordered_array_starts"],[88,176,264])
            self.assertEqual(proof["absent_arrays"],aux["tick_arrays"])
            with self.assertRaisesRegex(ValueError,"sequence changed"):
                contextual_sparse_tick_proof("pool",{**state,"tick_current_index":86},"B",aux,{},123)

    def test_canonical_whirlpool_signed_binding_requires_order_and_padded_positions(self):
        from arb.whirlpool_ticks import audit_canonical_whirlpool_instruction,CANONICAL_SWAP_ARRAY_POLICY
        from unittest.mock import patch
        from arb.token_vaults import TOKEN_PROGRAM
        fixture={"state_accounts_observed_slot":42,"state_account_manifest_sha256":"a"*64,
            "state_account_addresses":["pool","A","B","vaultA","vaultB"],
            "route_mints":["A","B"],"leg_evidence_by_index":[{"pool":"pool","auxiliary":{
                "orca_tick_array_policy":CANONICAL_SWAP_ARRAY_POLICY,"oracle":"oracle",
                "sparse_tick_source":{"ordered_arrays":["x","y"],"input_mint":"A","a_to_b":True}}}]}
        rows=[{"venue":"orca","address":"pool","decoded_pool_state":{
            "token_mint_a":"A","token_mint_b":"B","token_vault_a":"vaultA",
            "token_vault_b":"vaultB","tick_spacing":1,"fee_tier_index_seed":1}}]
        metas=[TOKEN_PROGRAM,"authority","pool","userA","vaultA","userB","vaultB","x","y","y","oracle"]
        args=dict(authority="authority",user_input="userA",user_output="userB")
        with patch("arb.whirlpool_ticks.verify_sparse_tick_fixture",return_value=["x"]),patch(
                "arb.fixture_quote_execution_pipeline.extract_pool_states",return_value=rows),patch(
                "arb.whirlpool_preflight.oracle_address",return_value="oracle"):
            self.assertEqual(audit_canonical_whirlpool_instruction(fixture,0,metas,**args)["ordered_tick_arrays"],["x","y","y"])
            for wrong in ([*metas[:7],"y","x","y","oracle"],[*metas[:7],"x","y","z","oracle"],metas[:-1],
                    [*metas[:3],"userB","vaultA","userA",*metas[6:]],
                    [*metas[:4],"vaultB",metas[5],"vaultA",*metas[7:]]):
                with self.assertRaisesRegex(ValueError,"order differs"):
                    audit_canonical_whirlpool_instruction(fixture,0,wrong,**args)

    def test_context_clock_is_exact_or_explicitly_unavailable(self):
        from arb.next_ten_fork_pool_probe import contextual_route_clock,CLOCK_SYSVAR,SAFETY
        raw=bytearray(40);raw[:8]=(123).to_bytes(8,"little")
        raw[32:40]=(456).to_bytes(8,"little",signed=True)
        account={"owner":"Sysvar1111111111111111111111111111111111111",
            "executable":False,"data":[base64.b64encode(raw).decode(),"base64"]}
        proof={"address":CLOCK_SYSVAR,"context_slot":123,"account":account,
            "status":"SOURCE_CONTEXT_CLOCK_MATCHED",
            "decoded":{"slot":123,"unix_timestamp":456},**SAFETY}
        fixture={"state_accounts_observed_slot":123,"accounts":{},
            "state_account_addresses":[],"contextual_source_clock":proof}
        self.assertEqual(contextual_route_clock(fixture),proof["decoded"])
        with self.assertRaisesRegex(ValueError,"must not be hydrated"):
            contextual_route_clock({**fixture,"accounts":{CLOCK_SYSVAR:account}})
        with self.assertRaisesRegex(ValueError,"differs"):
            contextual_route_clock({**fixture,"contextual_source_clock":{
                **proof,"decoded":{"slot":123,"unix_timestamp":457}}})
        self.assertIsNone(contextual_route_clock({**fixture,"contextual_source_clock":{
            **proof,"status":"SOURCE_CONTEXT_CLOCK_UNAVAILABLE","account":None}}))

    def test_one_slot_ahead_never_promoted_to_exact_context(self):
        from arb.next_ten_fork_pool_probe import contextual_route_clock,contextual_pricing_clock,CLOCK_SYSVAR,SAFETY
        raw=bytearray(40);raw[:8]=(124).to_bytes(8,"little")
        raw[32:40]=(456).to_bytes(8,"little",signed=True)
        acct={"owner":"Sysvar1111111111111111111111111111111111111",
            "executable":False,"data":[base64.b64encode(raw).decode(),"base64"]}
        proof={"address":CLOCK_SYSVAR,"context_slot":123,"account":acct,
            "status":"SOURCE_CONTEXT_CLOCK_SLOT_DIVERGED","decoded":{"slot":124,"unix_timestamp":456},**SAFETY}
        fixture={"state_accounts_observed_slot":123,"accounts":{},
            "state_account_addresses":[],"contextual_source_clock":proof}
        self.assertIsNone(contextual_route_clock(fixture))
        model=contextual_pricing_clock(fixture)
        self.assertEqual(model["clock_slot_delta"],1)
        self.assertFalse(model["same_slot_attested"])
        self.assertEqual(model["provenance"],"CONTEXTUAL_SOURCE_CLOCK_ONE_SLOT_AHEAD_MODEL")
        fixture["state_accounts_observed_slot"]=122;proof["context_slot"]=122
        self.assertIsNone(contextual_pricing_clock(fixture))

    def test_contextual_economics_blocked_without_clock_and_non_sol_cost_unconverted(self):
        from arb.m5_source_indicative_route_chain import contextual_economic_model
        safe={"actionable":False,"live_execution_approved":False,"broadcast":False}
        fixture={"route_mints":["A","B","A"],"state_accounts_observed_slot":123,
            "state_account_manifest_sha256":"test",**safe}
        with patch("arb.source_snapshot_manifest.verify"),patch(
                "arb.next_ten_fork_pool_probe.contextual_pricing_clock",return_value=None):
            self.assertEqual(contextual_economic_model(fixture,amount_in=100)["reason"],
                             "CONTEXTUAL_CLOCK_MODEL_UNAVAILABLE")
        clock={"clock":{"slot":124,"unix_timestamp":456},"same_slot_attested":False}
        chain={"status":"SOURCE_BOUND_INDICATIVE_CHAIN_NOT_EXECUTION_VERIFIED",
            "input_base_units":100,"output_base_units":101,"gross_delta_start_mint_base_units":1,
            "signed_simulation_verified":False,"net_profit_verified":False,**safe}
        with patch("arb.source_snapshot_manifest.verify"),patch(
                "arb.next_ten_fork_pool_probe.contextual_pricing_clock",return_value=clock),patch(
                "arb.m5_source_indicative_route_chain.research_chain",return_value=chain):
            model=contextual_economic_model(fixture,amount_in=100)
            self.assertEqual(model["gross_delta"],1)
            self.assertIsNone(model["estimated_net_delta"])
            self.assertFalse(model["net_profit_verified"])

    def test_contextual_economics_uses_explicit_forward_source_fee_model(self):
        from arb.m5_source_indicative_route_chain import contextual_economic_model
        from arb.m5_signed_start_mint_economics import WSOL
        safe={"actionable":False,"broadcast":False,"live_execution_approved":False}
        fixture={"route_mints":["A",WSOL,"A"],"state_accounts_observed_slot":123,
            "state_account_manifest_sha256":"test",**safe}
        clock={"clock":{"slot":124,"unix_timestamp":456},"same_slot_attested":False}
        chain={"status":"SOURCE_BOUND_INDICATIVE_CHAIN_NOT_EXECUTION_VERIFIED",
            "input_base_units":100,"output_base_units":110,"gross_delta_start_mint_base_units":10,
            "signed_simulation_verified":False,"net_profit_verified":False,**safe}
        with patch("arb.source_snapshot_manifest.verify"),patch(
                "arb.next_ten_fork_pool_probe.contextual_pricing_clock",return_value=clock),patch(
                "arb.m5_source_indicative_route_chain.research_chain",return_value=chain),patch(
                "arb.m5_signed_start_mint_economics.source_native_fee_conversion",
                return_value=(7,{"model":True},"test")):
            result=contextual_economic_model(fixture,amount_in=100)
            self.assertEqual(result["estimated_net_delta"],3)
            self.assertEqual(result["estimated_message_fee_base_units"],7)
            self.assertFalse(result["net_profit_verified"])


if __name__ == "__main__":
    unittest.main()
