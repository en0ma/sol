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
if __name__=="__main__":
    unittest.main()
