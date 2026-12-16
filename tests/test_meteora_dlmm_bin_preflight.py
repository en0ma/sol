import unittest
from unittest.mock import patch
from solders.pubkey import Pubkey
from arb.meteora_dlmm_bin_preflight import active_bin_array_index,bin_array_pda,check_active_bin_array
from arb.meteora_dlmm import PROGRAM

class DlmmBinPreflightTests(unittest.TestCase):
    def test_signed_floor_not_truncation(self):
        for bin_id,expected in [(-141,-3),(-71,-2),(-70,-1),(-1,-1),(0,0),(69,0),(70,1)]:
            with self.subTest(bin_id=bin_id):
                self.assertEqual(active_bin_array_index(bin_id),expected)

    def test_distinct_signed_pdas(self):
        pool=str(Pubkey.new_unique())
        self.assertNotEqual(bin_array_pda(pool,-1),bin_array_pda(pool,0))
        self.assertNotEqual(bin_array_pda(pool,0),bin_array_pda(pool,1))

    def test_disallows_remote_validator(self):
        with patch("arb.meteora_dlmm_bin_preflight.call") as rpc:
            with self.assertRaises(ValueError):
                check_active_bin_array("https://api.mainnet-beta.solana.com",
                                       str(Pubkey.new_unique()))
            rpc.assert_not_called()


class BitmapExtensionSourceTests(unittest.TestCase):
    def test_bitmap_extension_authentication_and_manifest_membership(self):
        import base64
        from solders.pubkey import Pubkey
        from arb.meteora_dlmm_bin_preflight import (bitmap_extension_pda,
            contextual_bitmap_extension,verified_bitmap_extension_address,
            BITMAP_EXTENSION_DISC,BITMAP_EXTENSION_SIZE)
        from arb.meteora_dlmm import PROGRAM
        pool=str(Pubkey.new_unique())
        address=bitmap_extension_pda(pool)
        raw=bytearray(BITMAP_EXTENSION_SIZE)
        raw[:8]=BITMAP_EXTENSION_DISC
        raw[8:40]=bytes(Pubkey.from_string(pool))
        raw[40]=5;raw[808]=128
        record={"owner":PROGRAM,"executable":False,
                "data":[base64.b64encode(raw).decode(),"base64"]}
        accounts={address:record}
        claim=contextual_bitmap_extension(pool,accounts)
        self.assertEqual(claim["positive_initialized_array_count"],2)
        self.assertEqual(claim["negative_initialized_array_count"],1)
        proof={"bitmap_extension_source":claim}
        fixture={"accounts":accounts,"state_account_addresses":[address]}
        self.assertEqual(verified_bitmap_extension_address(pool,proof,fixture),address)
        with self.assertRaisesRegex(ValueError,"outside"):
            verified_bitmap_extension_address(pool,proof,{**fixture,"state_account_addresses":[]})
        with self.assertRaisesRegex(ValueError,"differs"):
            verified_bitmap_extension_address(pool,proof,{"accounts":{},"state_account_addresses":[]})
        absent=contextual_bitmap_extension(pool,{})
        self.assertIsNone(verified_bitmap_extension_address(pool,
            {"bitmap_extension_source":absent},{"accounts":{},"state_account_addresses":[]}))
        with self.assertRaises(ValueError):
            contextual_bitmap_extension(pool,{address:{**record,"owner":"wrong"}})
        raw[8:40]=bytes(Pubkey.new_unique())
        with self.assertRaisesRegex(ValueError,"parent"):
            contextual_bitmap_extension(pool,{address:{**record,
                "data":[base64.b64encode(raw).decode(),"base64"]}})


class DlmmOracleAccountTests(unittest.TestCase):
    def test_authenticated_oracle_bytes_and_bounds(self):
        import base64
        from arb.meteora_dlmm_bin_preflight import authenticate_pool_oracle_account,ORACLE_DISC
        oracle=str(Pubkey.new_unique())
        raw=ORACLE_DISC+(2).to_bytes(8,"little")+(3).to_bytes(8,"little")+(4).to_bytes(8,"little")
        account={"owner":PROGRAM,"executable":False,"data":[base64.b64encode(raw).decode(),"base64"]}
        got=authenticate_pool_oracle_account(oracle,account)
        self.assertEqual(got["observation_index"],2)
        self.assertEqual(got["observation_capacity"],4)
        for bad in (None,{**account,"owner":"wrong"},{**account,"executable":True},
                    {**account,"data":[base64.b64encode(raw).decode(),"jsonParsed"]},
                    {**account,"data":[base64.b64encode(raw[:24]+bytes(8)).decode(),"base64"]}):
            with self.assertRaises(ValueError):
                authenticate_pool_oracle_account(oracle,bad)
    def test_bitmap_oracle_is_read_with_arrays_not_separately(self):
        from arb.meteora_dlmm_bin_preflight import inspect_initialized_bitmap_path,bitmap_extension_pda,bin_array_pda
        pool=str(Pubkey.new_unique());oracle=str(Pubkey.new_unique())
        array=bin_array_pda(pool,0);ext=bitmap_extension_pda(pool)
        plan={"initialized_indexes":[0],"active_bin_array_index":0}
        calls=[]
        def rpc(rpc,method,params):
            calls.append((method,params[0]))
            if params[0]==[pool,ext]:return {"value":[{},None]}
            return {"value":[{},{}],"context":{"slot":42}}
        proof={"oracle":oracle,"authenticated":True}
        with patch("arb.meteora_dlmm_bin_preflight.call",side_effect=rpc),patch(
                "arb.meteora_dlmm_bin_preflight._source_account_bytes",return_value=b"pool"),patch(
                "arb.meteora_dlmm_bin_preflight.decode",return_value={"oracle":oracle}),patch(
                "arb.meteora_dlmm_bin_preflight.initialized_bitmap_path",return_value=plan),patch(
                "arb.meteora_dlmm_bin_preflight._authenticated_bitmap_array",return_value={"pda":array}),patch(
                "arb.meteora_dlmm_bin_preflight.authenticate_pool_oracle_account",return_value=proof):
            got=inspect_initialized_bitmap_path("http://127.0.0.1:8899",pool,input_is_x=True,linked_oracle=oracle)
        self.assertEqual(calls,[("getMultipleAccounts",[pool,ext]),("getMultipleAccounts",[array,oracle])])
        self.assertEqual(got["batched_oracle_observation"],proof)
