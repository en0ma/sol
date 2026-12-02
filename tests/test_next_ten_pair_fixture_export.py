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
