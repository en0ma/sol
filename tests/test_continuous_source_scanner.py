"""A continuous scanner cannot upgrade topology to profitability or execution."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from arb.continuous_source_scanner import scan_once,run,shadow_freshness,shadow_current_candidates
from arb.m5_seven_venue_route_scan import ORDER

SAFE={"actionable":False,"live_execution_approved":False,"broadcast":False}
RPC="http://127.0.0.1:8899"


def fixture():
    pools={
        "orca":[("p-ab","A","B"),("p-ca","C","A")],
        "raydium_cpmm":[("p-bc","B","C")],
    }
    source={venue:[] for venue in ORDER}
    for venue,rows in pools.items():
        source[venue]=[{"venue":venue,"pool":address,"mints":[a,b],
                        "authenticated":True,"slot":100,**SAFE}
                       for address,a,b in rows]
    return {"source":"READ_ONLY_MAINNET_BACKED_SURFPOOL",
            "authenticated_pools":source,**SAFE}


def graph(*starts):
    return {"status":"SOURCE_AUTHENTICATED_ROUTE_DISCOVERY_ONLY",
            "routes":[{"hops":3,"start_mint":mint} for mint in starts],
            "cycle_coverage_by_hops":{"3":{"truncated":False}},**SAFE}


class ContinuousReadOnlyScannerTests(unittest.TestCase):
    def test_topology_not_profitability_or_signed_execution(self):
        with patch("arb.continuous_source_scanner.local_rpc_only"):
            report=scan_once(RPC,{"pools":[]},
                source_probe=lambda *_args,**_kw:fixture(),
                route_builder=lambda *_args,**_kw:graph("A","B"),
                target_unique_starts=200)
        self.assertEqual(report["source_topology_unique_start_mints"],3)
        self.assertEqual(report["selected_graph_unique_start_mints"],2)
        self.assertFalse(report["target_met_on_topology"])
        self.assertIsNone(report["profitable_routes"])
        self.assertIsNone(report["signed_rollback_verified_start_mints"])
        self.assertEqual(report["quoted_routes"],0)
        self.assertFalse(report["actionable"])
        self.assertFalse(report["broadcast"])

    def test_unverified_pool_and_non_topology_graph_start_fail_closed(self):
        with patch("arb.continuous_source_scanner.local_rpc_only"):
            with self.assertRaisesRegex(ValueError,"graph start"):
                scan_once(RPC,{"pools":[]},
                    source_probe=lambda *_args,**_kw:fixture(),
                    route_builder=lambda *_args,**_kw:graph("Z"))
            malformed=fixture()
            malformed["authenticated_pools"]["orca"][0]["authenticated"]=False
            with self.assertRaisesRegex(ValueError,"untrusted source"):
                scan_once(RPC,{"pools":[]},
                    source_probe=lambda *_args,**_kw:malformed,
                    route_builder=lambda *_args,**_kw:graph("A"))

    def test_failure_is_recorded_without_replaying_previous_success(self):
        calls=[]
        outcomes=[
            {"status":"READ_ONLY_COVERAGE_SCAN_NOT_PROFITABILITY_VERIFIED",
             "source_topology_unique_start_mints":3,**SAFE},
            ValueError("source fork unavailable")
        ]
        def scan(*_args,**_kwargs):
            item=outcomes.pop(0)
            if isinstance(item,Exception):
                raise item
            return item
        with tempfile.TemporaryDirectory() as directory:
            with patch("arb.continuous_source_scanner.local_rpc_only"):
                run(RPC,{"pools":[]},directory,max_scans=2,
                    interval_seconds=1,sleeper=calls.append,scan=scan)
            history=[json.loads(x) for x in
                     (Path(directory)/"history.jsonl").read_text().splitlines()]
            latest=json.loads((Path(directory)/"latest.json").read_text())
        self.assertEqual(len(history),2)
        self.assertEqual(calls,[1])
        self.assertEqual(latest["status"],"SOURCE_SCAN_FAILED")
        self.assertNotIn("source_topology_unique_start_mints",latest)
        self.assertIsNone(latest["profitable_routes"])
        self.assertFalse(latest["actionable"])

    def test_bad_schedule_rejected(self):
        with patch("arb.continuous_source_scanner.local_rpc_only"):
            with self.assertRaisesRegex(ValueError,"schedule"):
                run(RPC,{"pools":[]},"unused",interval_seconds=0,max_scans=1)



class ShadowFreshnessTests(unittest.TestCase):
    def test_publication_slot_excludes_previously_fresh_models(self):
        ranked=[{"id":"a"},{"id":"b"}]
        observations=[{"id":"a","freshness":shadow_freshness(100,101,103,8),**SAFE},
            {"id":"b","freshness":shadow_freshness(108,108,110,8),**SAFE}]
        self.assertEqual(shadow_current_candidates(ranked,observations,110,8),[ranked[1]])
        self.assertFalse(observations[0]["freshness"]["same_bank_attested"])
        with self.assertRaisesRegex(ValueError,"slot evidence"):
            shadow_current_candidates(ranked,observations,109,8)
        observations[0]["freshness"]["within_slot_lag_budget"]=False
        with self.assertRaisesRegex(ValueError,"slot evidence"):
            shadow_current_candidates(ranked,observations,110,8)

    def test_rejects_invalid_or_regressing_clock(self):
        for values in ((101,100,101,8),(100,103,102,8),(100,101,102,-1),(True,101,102,8)):
            with self.subTest(values=values),self.assertRaises(ValueError):
                shadow_freshness(*values)

    def test_shadow_mode_does_not_use_fixed_pool_cap(self):
        source=fixture()
        source["source_pool_count_limit"]=None
        with patch.dict("os.environ",{"SURFPOOL_DATASOURCE_RPC_URL":"source",
                "SURFPOOL_EXPLICITLY_OFFLINE":""}),patch(
                "arb.continuous_source_scanner.local_rpc_only"),patch(
                "arb.continuous_source_scanner.shadow_economic_scan",return_value={"status":"shadow"}) as shadow:
            def probe(*args,**kwargs):
                self.assertIsNone(kwargs["maximum_per_venue"])
                self.assertTrue(kwargs["batch_pool_headers"])
                self.assertTrue(kwargs["allow_contextual_timestamp_dlmm"])
                return source
            self.assertEqual(scan_once(RPC,{"pools":[]},source_probe=probe,shadow_directory="unused"),
                {"status":"shadow"})
            shadow.assert_called_once()
        with patch.dict("os.environ",{"SURFPOOL_DATASOURCE_RPC_URL":"",
                "SURFPOOL_EXPLICITLY_OFFLINE":"1"}),patch("arb.continuous_source_scanner.local_rpc_only"):
            with self.assertRaisesRegex(ValueError,"source-backed"):
                scan_once(RPC,{"pools":[]},source_probe=lambda *a,**k:source,shadow_directory="unused")


class ShadowPriorityFeeTests(unittest.TestCase):
    def test_wrapped_sol_priority_scenario_reprices_integer_lamports(self):
        from arb.m5_signed_start_mint_economics import modeled_priority_fee_sensitivity,WSOL
        from arb.blockzilla_size_plan import MESSAGE_FEE_SCENARIO
        source={"route_mints":[WSOL,"B",WSOL],"state_accounts_observed_slot":42,
            "state_account_manifest_sha256":"a"*64,**SAFE}
        clock={"clock":{"slot":42,"unix_timestamp":100},"source_slot":42,**SAFE}
        gross=10000+MESSAGE_FEE_SCENARIO
        sample={"amount":100000,"output":100000+gross,"gross":gross,
            "estimated_message_fee":MESSAGE_FEE_SCENARIO,"estimated_net":10000,
            "status":"PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY","net_profit_verified":False,**SAFE}
        with patch("arb.source_snapshot_manifest.verify"),patch(
                "arb.next_ten_fork_pool_probe.contextual_pricing_clock",return_value=clock):
            result=modeled_priority_fee_sensitivity(source,sample=sample,pricing_clock=clock)
            self.assertEqual(result["scenarios"][0]["modeled_net"],10000)
            self.assertEqual(result["scenarios"][3]["hypothetical_priority_fee_lamports"],40000)
            self.assertEqual(result["scenarios"][3]["modeled_net"],-30000)
            self.assertFalse(result["live_fee_quote_verified"])
            self.assertIsNone(result["observed_compute_units"])
            with self.assertRaisesRegex(ValueError,"invalid positive"):
                modeled_priority_fee_sensitivity(source,sample={**sample,"estimated_net":10001},
                    pricing_clock=clock)


class ShadowRotationTests(unittest.TestCase):
    def test_rotation_retains_full_manifest_and_wraps(self):
        from arb.m5_economic_campaign import rotate_shadow_candidates,candidate_manifest
        rows=[]
        for i in range(3):
            legs=[{"venue":"orca","pool":f"p{i}","input":"A","output":"B"},
                {"venue":"raydium_cpmm","pool":f"q{i}","input":"B","output":"A"}]
            rows.append({"hops":2,"start_mint":"A","legs":legs,**SAFE})
        rotated,proof=rotate_shadow_candidates(rows,4)
        self.assertEqual(rotated,rows[1:]+rows[:1])
        self.assertEqual(proof["normalized_offset"],1)
        self.assertEqual(proof["canonical_candidate_inventory_sha256"],candidate_manifest(rows)[1])
        self.assertEqual(rotate_shadow_candidates([],4)[0],[])
        with self.assertRaises(ValueError):
            rotate_shadow_candidates(rows,-1)

    def test_mixed_start_order_preserves_every_route_and_rotates(self):
        from arb.m5_economic_campaign import rotate_shadow_candidates,WSOL
        starts=[WSOL,WSOL,"A","B"]
        rows=[{"hops":2,"start_mint":mint,"legs":[
            {"venue":"orca","pool":f"p{i}","input":mint,"output":"Z"},
            {"venue":"raydium_cpmm","pool":f"q{i}","input":"Z","output":mint}],**SAFE}
            for i,mint in enumerate(starts)]
        mixed,proof=rotate_shadow_candidates(rows,0,mixed_starts=True)
        self.assertEqual([r["start_mint"] for r in mixed],[WSOL,"A",WSOL,"B"])
        rotated,again=rotate_shadow_candidates(rows,2,mixed_starts=True)
        self.assertEqual(rotated,mixed[2:]+mixed[:2])
        self.assertEqual(again["canonical_candidate_inventory_sha256"],proof["canonical_candidate_inventory_sha256"])

    def test_continuous_rotation_advances_by_actual_attempts(self):
        offsets=[]
        def scan(*args,**kwargs):
            offset=kwargs["shadow_rotation_offset"]
            offsets.append(offset)
            if len(offsets)==2:
                raise ValueError("source unavailable")
            return {"capture_attempts":2,"capture_rotation":{"requested_offset":offset},**SAFE}
        with tempfile.TemporaryDirectory() as root,patch("arb.continuous_source_scanner.local_rpc_only"):
            run(RPC,{"pools":[]},root,max_scans=3,candidate_budget=3,shadow=True,
                interval_seconds=1,sleeper=lambda _:None,scan=scan)
        self.assertEqual(offsets,[0,2,2])


class UpstreamMarketEvidenceTests(unittest.TestCase):
    def test_priority_window_is_recent_integer_and_not_a_landing_quote(self):
        from arb.shadow_upstream_market import recent_fee_window
        samples=[{"slot":100+i,"prioritizationFee":100*i} for i in range(10)]
        record={"status":"RPC_READ_OK","value":samples}
        report=recent_fee_window(record,109)
        self.assertEqual(report["sample_count"],10)
        self.assertEqual(report["p50_micro_lamports_per_cu"],400)
        self.assertEqual(report["p90_micro_lamports_per_cu"],800)
        self.assertFalse(report["fee_paid_verified"])
        self.assertEqual(recent_fee_window(record,140)["status"],"UPSTREAM_FEE_WINDOW_INSUFFICIENT")
        self.assertEqual(recent_fee_window(record,108)["status"],"UPSTREAM_FEE_WINDOW_AHEAD_OF_HEAD")
        with self.assertRaisesRegex(ValueError,"duplicate"):
            recent_fee_window({"status":"RPC_READ_OK","value":samples+[samples[0]]},109)

    def test_read_only_guard_and_error_redaction(self):
        from arb.shadow_upstream_market import upstream_read,source_provider_endpoint
        url="https://rpc.example.invalid/secret"
        with patch.dict("os.environ",{"SURFPOOL_DATASOURCE_RPC_URL":url,
                "SURFPOOL_EXPLICITLY_OFFLINE":""}),patch("arb.rpc.call") as call:
            with self.assertRaisesRegex(ValueError,"not allowed"):
                upstream_read("sendTransaction",[])
            call.assert_not_called()
            call.side_effect=RuntimeError(url)
            self.assertEqual(upstream_read("getSlot",[{"commitment":"processed"}]),
                {"status":"RPC_READ_UNAVAILABLE","error_class":"RuntimeError"})
            with patch.dict("os.environ",{"SURFPOOL_EXPLICITLY_OFFLINE":"1"}):
                with self.assertRaisesRegex(ValueError,"prohibited"):
                    source_provider_endpoint()
        with patch.dict("os.environ",{"SURFPOOL_DATASOURCE_RPC_URL":"http://127.0.0.1:8899",
                "SURFPOOL_EXPLICITLY_OFFLINE":""}):
            with self.assertRaisesRegex(ValueError,"HTTPS"):
                source_provider_endpoint()

    def test_unsigned_compiled_lock_subset_matches_header(self):
        from solders.pubkey import Pubkey
        from solders.instruction import Instruction,AccountMeta
        from arb.blockzilla_source_footprint import instruction_footprint
        payer,a,b,program=[Pubkey.from_bytes(bytes([i])*32) for i in range(1,5)]
        first=Instruction(program,b"\x01",[AccountMeta(payer,True,True),AccountMeta(a,False,True),
            AccountMeta(b,False,False)])
        second=Instruction(program,b"\x02",[AccountMeta(payer,True,True),AccountMeta(a,False,False),
            AccountMeta(b,False,True)])
        count,locks=instruction_footprint([first,second],payer,include_writable=True)
        self.assertEqual(count,4)
        self.assertEqual(locks,{str(payer),str(a),str(b)})
        self.assertEqual(instruction_footprint([first,second],payer),4)

    def test_state_recheck_rejects_new_optional_account_and_old_head(self):
        import base64
        from arb.shadow_upstream_market import account_fingerprint,account_recheck
        from arb.next_ten_fork_pool_probe import CLOCK_SYSVAR
        account={"owner":"11111111111111111111111111111111","executable":False,
            "lamports":1,"data":[base64.b64encode(b"state").decode(),"base64"]}
        clock_bytes=(101).to_bytes(8,"little")+bytes(24)+(1000).to_bytes(8,"little",signed=True)
        clock={"owner":"Sysvar1111111111111111111111111111111111111","executable":False,
            "lamports":1,"data":[base64.b64encode(clock_bytes).decode(),"base64"]}
        inventory={"addresses":["a","b",CLOCK_SYSVAR],"expected_fingerprints":{"a":account_fingerprint(account),"b":None},
            "source_pricing_clock":{"clock":{"slot":101,"unix_timestamp":1000}},
            "source_slot":100,"manifest_sha256":"a"*64}
        record={"status":"RPC_READ_OK","value":{"context":{"slot":101},"value":[account,None,clock]}}
        result=account_recheck(inventory,record,102,16)
        self.assertTrue(result["source_context_still_matches"])
        self.assertFalse(result["same_bank_attested"])
        self.assertFalse(account_recheck(inventory,record,99,16)["source_context_still_matches"])
        record["value"]["value"][1]=account
        result=account_recheck(inventory,record,102,16)
        self.assertEqual(result["appeared_addresses"],["b"])
        self.assertFalse(result["source_context_still_matches"])


class DirectUpstreamCaptureTests(unittest.TestCase):
    def test_direct_contextual_read_has_no_local_fallback(self):
        from arb.shadow_upstream_market import direct_contextual_read,direct_head_slot
        from arb.next_ten_fork_pool_probe import CLOCK_SYSVAR
        response={"context":{"slot":123},"value":[None]}
        with patch("arb.shadow_upstream_market.upstream_read",return_value={"status":"RPC_READ_OK","value":response}) as rpc:
            self.assertEqual(direct_contextual_read([CLOCK_SYSVAR]),response)
            rpc.assert_called_once_with("getMultipleAccounts",[[CLOCK_SYSVAR],
                {"encoding":"base64","commitment":"confirmed"}])
            with self.assertRaises(ValueError):
                direct_contextual_read([CLOCK_SYSVAR,CLOCK_SYSVAR])
        with patch("arb.shadow_upstream_market.upstream_read",return_value={
                "status":"RPC_READ_UNAVAILABLE","error_class":"RuntimeError"}):
            with self.assertRaisesRegex(RuntimeError,"unavailable"):
                direct_contextual_read([CLOCK_SYSVAR])
            with self.assertRaisesRegex(RuntimeError,"unavailable"):
                direct_head_slot()

    def test_direct_capture_requires_exact_retained_clock(self):
        from arb.shadow_upstream_market import direct_capture_proof
        from arb.next_ten_fork_pool_probe import CLOCK_SYSVAR
        source={"state_accounts_observed_slot":123,"accounts":{},"state_account_addresses":[],
            "contextual_source_clock":{"context_slot":123,"account":None}}
        with patch("arb.source_snapshot_manifest.verify"),patch(
                "arb.next_ten_fork_pool_probe.contextual_pricing_clock",return_value={"clock":{"slot":124}}):
            with self.assertRaisesRegex(ValueError,"exact contextual Clock"):
                direct_capture_proof(source,[CLOCK_SYSVAR],{"context":{"slot":123},"value":[None]},[])

    def test_direct_capture_requires_explicit_market_mode(self):
        with patch("arb.continuous_source_scanner.local_rpc_only"):
            with self.assertRaisesRegex(ValueError,"explicit shadow mode"):
                run(RPC,{"pools":[]}, "unused",max_scans=1,shadow=True,shadow_direct_upstream=True)


class ProductionSourceTransportTests(unittest.TestCase):
    def test_explicit_read_only_adapter_and_local_signer_separation(self):
        from arb.rpc import ProductionSourceRPC,call,source_rpc_only
        from arb.pumpswap_local_simulation import local_rpc_only
        from unittest.mock import MagicMock
        endpoint="https://rpc.example.invalid/private"
        with patch.dict("os.environ",{"SOLANA_SOURCE_RPC_URL":endpoint,"SURFPOOL_DATASOURCE_RPC_URL":"",
                "SURFPOOL_EXPLICITLY_OFFLINE":""}):
            rpc=ProductionSourceRPC()
            self.assertNotIn(endpoint,repr(rpc))
            source_rpc_only(rpc)
            with self.assertRaises(ValueError):
                local_rpc_only(rpc)
            with patch("arb.rpc.urlopen") as open_url:
                response=MagicMock()
                response.__enter__.return_value=response
                response.read.return_value=b'{"result":123}'
                open_url.return_value=response
                self.assertEqual(call(rpc,"getSlot",[{"commitment":"confirmed"}]),123)
                self.assertEqual(open_url.call_count,1)
                self.assertEqual(open_url.call_args.args[0].full_url,endpoint)
                for method in ("sendTransaction","simulateTransaction","requestAirdrop","surfnet_setAccount",
                               "surfnet_writeProgram","getProgramAccounts"):
                    with self.assertRaises(ValueError):
                        call(rpc,method,[])
                self.assertEqual(open_url.call_count,1)
            with patch.dict("os.environ",{"SURFPOOL_EXPLICITLY_OFFLINE":"1"}):
                with self.assertRaises(ValueError):
                    call(rpc,"getSlot")
            with patch.dict("os.environ",{"SOLANA_SOURCE_RPC_URL":"https://rpc.example.invalid/other"}):
                with self.assertRaises(ValueError):
                    call(rpc,"getSlot")

    def test_production_research_requires_shadow_mode(self):
        from arb.rpc import ProductionSourceRPC
        with patch.dict("os.environ",{"SOLANA_SOURCE_RPC_URL":"https://rpc.example.invalid",
                "SURFPOOL_DATASOURCE_RPC_URL":"","SURFPOOL_EXPLICITLY_OFFLINE":""}):
            rpc=ProductionSourceRPC()
            with self.assertRaisesRegex(ValueError,"production RPC requires"):
                scan_once(rpc,{"pools":[]})
            with self.assertRaisesRegex(ValueError,"production RPC requires"):
                run(rpc,{"pools":[]},"unused",max_scans=1)


class ProductionPoolInventoryTests(unittest.TestCase):
    def test_route_bound_to_full_authenticated_pool_inventory(self):
        from arb.m5_economic_campaign import candidate_manifest,validate_production_pool_inventory,PRODUCTION_POOL_INVENTORY_POLICY
        from arb.rpc import PRODUCTION_SOURCE_TRANSPORT
        rows=[{"venue":"orca","pool":"p","mints":["A","B"],"source_slot":10,**SAFE},
            {"venue":"raydium_cpmm","pool":"q","mints":["A","B"],"source_slot":11,**SAFE}]
        canonical,_=candidate_manifest([{"hops":2,"start_mint":"A","legs":[
            {"venue":"orca","pool":"p","input":"A","output":"B"},
            {"venue":"raydium_cpmm","pool":"q","input":"B","output":"A"}],**SAFE}])
        source={"source_transport":PRODUCTION_SOURCE_TRANSPORT,"source_pool_count":2,
            "source_authenticated_pool_inventory_policy":PRODUCTION_POOL_INVENTORY_POLICY,
            "source_authenticated_pool_inventory":rows}
        self.assertEqual(validate_production_pool_inventory(source,canonical)["candidate_routes_bound"],1)
        rows[1]["mints"]=["A","C"]
        with self.assertRaisesRegex(ValueError,"not bound"):
            validate_production_pool_inventory(source,canonical)


class NativeIntegerRouteTests(unittest.TestCase):
    def test_native_integer_transitions_preserve_existing_sizes(self):
        from arb.m5_source_indicative_route_chain import native_integer_route_proposal
        def blocked(a,depth,venue):
            return {"amount":a,"status":"PRIMARY_SOURCE_ECONOMICS_UNAVAILABLE",
                "blocked_native_prefix":{"completed_legs":depth,"blocked_venue":venue,
                    "blocked_leg_input":a,"native_reason":"native capacity",
                    "full_route_quoted":False,**SAFE},"net_profit_verified":False,**SAFE}
        complete={"amount":100,"status":"PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY",
            "output":90,"gross":-10,"net_profit_verified":False,**SAFE}
        rows=[blocked(10,0,"meteora_dlmm"),complete,blocked(1000,2,"orca")]
        proposal=native_integer_route_proposal(rows,10000)
        self.assertTrue(proposal["additional_amounts"])
        self.assertLessEqual(len(proposal["additional_amounts"]),4)
        self.assertFalse(set(proposal["additional_amounts"]) & {10,100,1000})
        self.assertEqual(proposal,native_integer_route_proposal(rows,10000))
        self.assertTrue(all(0<a<=10000 for a in proposal["additional_amounts"]))
        self.assertFalse(proposal["interpolated_prices_used"])
        self.assertIsNone(native_integer_route_proposal([complete],10000))
        rows[0]["blocked_native_prefix"]["full_route_quoted"]=True
        with self.assertRaises(ValueError):
            native_integer_route_proposal(rows,10000)


if __name__=="__main__":
    unittest.main()
