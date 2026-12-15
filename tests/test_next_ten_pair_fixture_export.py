import unittest
from unittest.mock import patch
from arb.next_ten_pair_fixture_export import export
class ReadOnlyPairedFixtureTests(unittest.TestCase):
    def test_remote_source_rejected_before_any_rpc(self):
        with patch("arb.next_ten_pair_fixture_export.call") as c:
            with self.assertRaises(ValueError):
                export("https://api.mainnet-beta.solana.com",{},0,"/tmp/x")
            c.assert_not_called()
    def test_invalid_source_provenance_rejected(self):
        with self.assertRaises(ValueError):
            export("http://localhost:8899",{"source":"fabricated"},0,"/tmp/x")
    def test_route_bounds_rejected(self):
        with self.assertRaises(ValueError):
            export("http://localhost:8899",{},10,"/tmp/x")
    def test_empty_candidates_rejected(self):
        from arb.next_ten_atomic_routes import BATCH_10
        rows=[{"first_venue":a,"second_venue":b,
               "authenticated_pool_pair_candidates":[]} for a,b in BATCH_10]
        with self.assertRaisesRegex(ValueError,"no authenticated compatible"):
            export("http://localhost:8899",
                   {"source":"READ_ONLY_MAINNET_BACKED_SURFPOOL",
                    "route_candidates":rows},0,"/tmp/x")
    def test_program_headers_batched_without_caching_elf(self):
        import base64
        from solders.pubkey import Pubkey
        from arb.next_ten_pair_fixture_export import program_data_accounts,LOADER
        a,b=[str(Pubkey.new_unique()) for _ in range(2)]
        pa,pb=[Pubkey.new_unique() for _ in range(2)]
        def account(raw,executable):
            return {"owner":LOADER,"executable":executable,
                    "data":[base64.b64encode(raw).decode(),"base64"]}
        values={a:account(bytes([2,0,0,0])+bytes(pa),True),
                b:account(bytes([2,0,0,0])+bytes(pb),True),
                str(pa):account(bytes([3,0,0,0])+bytes(41)+b"\x7fELF",False),
                str(pb):account(bytes([3,0,0,0])+bytes(41)+b"\x7fELF",False)}
        with patch("arb.next_ten_pair_fixture_export._fetch",
                   side_effect=lambda rpc,keys:{k:values[k] for k in keys}) as fetch:
            self.assertEqual(program_data_accounts("http://localhost:8899",{a,b}),values)
            self.assertEqual(fetch.call_args_list[0].args[1],sorted([a,b]))
            self.assertEqual(fetch.call_count,3)
            program_data_accounts("http://localhost:8899",{a,b})
            self.assertEqual(fetch.call_count,6)
    def test_optional_source_batch_preserves_nulls_and_context(self):
        from arb.next_ten_pair_fixture_export import optional_source_accounts
        with patch("arb.next_ten_pair_fixture_export.call",return_value={
                "context":{"slot":42},"value":[None,{"test":True}]}) as rpc:
            result,slot=optional_source_accounts("http://localhost:8899",["a","b"])
            self.assertEqual(result,{"a":None,"b":{"test":True}})
            self.assertEqual(slot,42)
            rpc.assert_called_once_with("http://localhost:8899","getMultipleAccounts",
                [["a","b"],{"encoding":"base64","commitment":"confirmed"}])
        for value in ([],[None],[None,False]):
            with patch("arb.next_ten_pair_fixture_export.call",return_value={
                    "context":{"slot":42},"value":value}):
                with self.assertRaises(ValueError):optional_source_accounts("http://localhost:8899",["a","b"])
        with self.assertRaises(ValueError):optional_source_accounts("http://localhost:8899",["a","a"])

    def test_pump_optional_preflight_preserves_buyback_wallet_order(self):
        import base64
        from solders.pubkey import Pubkey
        from arb.token_vaults import TOKEN_PROGRAM
        from arb.next_ten_pair_fixture_export import pumpswap_optional_source_accounts
        from arb.pumpswap_account_resolver import ATA
        mint,w1,w2=[str(Pubkey.new_unique()) for _ in range(3)]
        keys=("protocol_fee_recipient_token_account","coin_creator_vault_ata","global_volume_accumulator")
        derived={k:str(Pubkey.new_unique()) for k in keys}
        def address(w):
            return str(Pubkey.find_program_address([bytes(Pubkey.from_string(w)),
                bytes(Pubkey.from_string(TOKEN_PROGRAM)),bytes(Pubkey.from_string(mint))],Pubkey.from_string(ATA))[0])
        def token(w):
            raw=bytearray(165);raw[:32]=bytes(Pubkey.from_string(mint))
            raw[32:64]=bytes(Pubkey.from_string(w));raw[108]=1
            return {"owner":TOKEN_PROGRAM,"executable":False,"data":[base64.b64encode(raw).decode(),"base64"]}
        # First wallet's ATA contains a different authority: select next.
        values={derived[keys[0]]:None,derived[keys[1]]:{"test":True},derived[keys[2]]:None,
                address(w1):token(w2),address(w2):token(w2)}
        def read(rpc,method,params):
            return {"context":{"slot":42},"value":[values[a] for a in params[0]]}
        with patch("arb.next_ten_pair_fixture_export.call",side_effect=read) as rpc:
            optional,buyback,evidence=pumpswap_optional_source_accounts("http://localhost:8899",derived,[w1,w2],mint)
            self.assertEqual(optional,{keys[1]:derived[keys[1]]})
            self.assertEqual(buyback,address(w2))
            self.assertTrue(evidence["final_contextual_snapshot_required"])
            self.assertFalse(evidence["same_slot_attested"])
            rpc.assert_called_once()

    def test_pump_protocol_fee_recipient_uses_existing_configured_ata(self):
        import base64
        from solders.pubkey import Pubkey
        from arb.token_vaults import TOKEN_PROGRAM
        from arb.next_ten_pair_fixture_export import pumpswap_optional_source_accounts
        from arb.pumpswap_account_resolver import ATA
        mint,w1,w2,b=[str(Pubkey.new_unique()) for _ in range(4)]
        def address(w):
            return str(Pubkey.find_program_address([bytes(Pubkey.from_string(w)),
                bytes(Pubkey.from_string(TOKEN_PROGRAM)),bytes(Pubkey.from_string(mint))],Pubkey.from_string(ATA))[0])
        def token(w):
            raw=bytearray(165);raw[:32]=bytes(Pubkey.from_string(mint))
            raw[32:64]=bytes(Pubkey.from_string(w));raw[108]=1
            return {"owner":TOKEN_PROGRAM,"executable":False,"data":[base64.b64encode(raw).decode(),"base64"]}
        derived={"protocol_fee_recipient_token_account":address(w1),
            "coin_creator_vault_ata":str(Pubkey.new_unique()),"global_volume_accumulator":str(Pubkey.new_unique())}
        values={address(w1):None,address(w2):token(w2),address(b):token(b)}
        def read(rpc,method,params):
            return {"context":{"slot":42},"value":[values.get(a) for a in params[0]]}
        with patch("arb.next_ten_pair_fixture_export.call",side_effect=read) as rpc:
            optional,_,evidence=pumpswap_optional_source_accounts("http://localhost:8899",derived,[b],mint,
                protocol_candidates=[(w1,address(w1)),(w2,address(w2))])
            self.assertEqual(optional["protocol_fee_recipient_token_account"],address(w2))
            self.assertEqual(evidence["selected_protocol_recipient"],w2)
            rpc.assert_called_once()
            values[address(w2)]=token(w1)
            optional,_,evidence=pumpswap_optional_source_accounts("http://localhost:8899",derived,[b],mint,
                protocol_candidates=[(w1,address(w1)),(w2,address(w2))])
            self.assertNotIn("protocol_fee_recipient_token_account",optional)
            self.assertIsNone(evidence["selected_protocol_recipient"])

if __name__=="__main__":
    unittest.main()


class FreshProgramDataBatchTests(unittest.TestCase):
    def setup_accounts(self):
        import base64
        from solders.pubkey import Pubkey
        from arb.next_ten_pair_fixture_export import LOADER
        programs=sorted(str(Pubkey.new_unique()) for _ in range(3))
        pointers={p:str(Pubkey.new_unique()) for p in programs}
        def account(raw,executable):
            return {"owner":LOADER,"executable":executable,"space":len(raw),
                    "data":[base64.b64encode(raw).decode(),"base64"]}
        values={p:account(b"\x02\x00\x00\x00"+bytes(Pubkey.from_string(a)),True)
                for p,a in pointers.items()}
        for i,a in enumerate(pointers.values()):
            values[a]=account(b"\x03\x00\x00\x00"+bytes(41)+b"\x7fELF"+bytes(i+1),False)
        return programs,pointers,values

    def test_size_hints_only_group_fresh_full_bytes(self):
        from arb.next_ten_pair_fixture_export import program_data_accounts
        import base64
        programs,pointers,values=self.setup_accounts()
        sizes={};first={};second={}
        with patch("arb.next_ten_pair_fixture_export._fetch",side_effect=lambda rpc,keys:
                    {a:values[a] for a in keys}) as fetch:
            program_data_accounts("http://localhost:8899",programs,size_hints=sizes,read_evidence=first)
            self.assertEqual(fetch.call_count,4)
            a=next(iter(pointers.values()))
            raw=base64.b64decode(values[a]["data"][0])+b"new"
            values[a]["data"][0]=base64.b64encode(raw).decode();values[a]["space"]=len(raw)
            result=program_data_accounts("http://localhost:8899",programs,size_hints=sizes,read_evidence=second)
            self.assertEqual(fetch.call_count,6)
            self.assertEqual(result[a],values[a])
            self.assertEqual(sizes[a],len(raw))
            self.assertFalse(second["reused_program_bytes"])
            self.assertEqual(second["full_account_read_count"],1)

    def test_response_size_failure_splits_but_owner_failure_does_not(self):
        from arb.next_ten_pair_fixture_export import program_data_accounts
        from arb.rpc import RPCError
        programs,pointers,values=self.setup_accounts()
        sizes={a:values[a]["space"] for a in pointers.values()}
        def fetch(rpc,keys):
            if len(keys)>1 and keys[0] in sizes:raise RPCError("response too large")
            return {a:values[a] for a in keys}
        proof={}
        with patch("arb.next_ten_pair_fixture_export._fetch",side_effect=fetch) as read:
            program_data_accounts("http://localhost:8899",programs,size_hints=sizes,read_evidence=proof)
            self.assertEqual(read.call_count,5)
            self.assertEqual(proof["reads"][0]["status"],"RESPONSE_SIZE_REJECTED")
            self.assertEqual(proof["full_account_read_count"],4)
        values[next(iter(sizes))]["owner"]="wrong"
        with patch("arb.next_ten_pair_fixture_export._fetch",side_effect=lambda rpc,keys:
                    {a:values[a] for a in keys}) as read:
            with self.assertRaises(ValueError):
                program_data_accounts("http://localhost:8899",programs,size_hints=sizes,read_evidence={})
            self.assertEqual(read.call_count,2)

    def test_large_or_unknown_programdata_remains_single_read(self):
        from arb.next_ten_pair_fixture_export import programdata_read_groups
        self.assertEqual(programdata_read_groups(["a","b","c","d","e"],
            {"a":2174397,"b":2229821,"c":10485760,"d":793869,"e":1700205}),
            [["a"],["b"],["c"],["d","e"]])
        self.assertEqual(programdata_read_groups(["a","b","c"],{"a":20,"c":20}),
                         [["a"],["b"],["c"]])


class FreshProgramDataAuditTests(unittest.TestCase):
    # Run audit on real program IDs with controlled loader account encodings.
    def test_reopen_fresh_read_plan_and_detect_tampering(self):
        from arb.next_ten_pair_fixture_export import (
            PROGRAMS,program_data_accounts,audit_programdata_fresh_reads)
        from copy import deepcopy
        synthetic,pointers,values=FreshProgramDataBatchTests().setup_accounts()
        venues=["raydium_cpmm","meteora_dlmm","raydium_amm_v4"]
        actual=sorted(PROGRAMS[v] for v in venues)
        for old,new in zip(synthetic,actual):
            values[new]=values.pop(old)
        sizes={a:values[a]["space"] for a in pointers.values()}
        evidence={}
        with patch("arb.next_ten_pair_fixture_export._fetch",side_effect=lambda rpc,keys:
                    {a:values[a] for a in keys}):
            accounts=program_data_accounts("http://localhost:8899",actual,size_hints=sizes,
                                           read_evidence=evidence)
        fixture={"source":"READ_ONLY_MAINNET_BACKED_SURFPOOL","route_venues":venues,
                 "accounts":accounts,"programdata_fresh_read_evidence":evidence,
                 "actionable":False,"broadcast":False,"live_execution_approved":False}
        audit=audit_programdata_fresh_reads(fixture)
        self.assertEqual(audit["recorded_read_attempt_difference"],2)
        self.assertEqual(len(audit["programs"]),3)
        self.assertFalse(audit["runtime_elf_identity_independently_attested"])
        for mutate in (lambda f:f["programdata_fresh_read_evidence"]["fresh_raw_lengths"].clear(),
                       lambda f:f["programdata_fresh_read_evidence"]["reads"].clear(),
                       lambda f:f["programdata_fresh_read_evidence"].update(reused_program_bytes=True),
                       lambda f:f["accounts"][actual[0]].update(executable=False)):
            bad=deepcopy(fixture);mutate(bad)
            with self.assertRaises(ValueError):audit_programdata_fresh_reads(bad)
