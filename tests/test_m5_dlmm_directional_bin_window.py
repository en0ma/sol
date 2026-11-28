"""DLMM source windows never manufacture or reorder remaining bin-array accounts."""
import base64
import unittest
from unittest.mock import patch
from solders.pubkey import Pubkey
from arb.meteora_dlmm import PROGRAM
from arb.meteora_dlmm_bin_preflight import (
    BIN_ARRAY_DISC,bin_array_pda,inspect_directional_bin_arrays,
    verify_directional_bin_snapshot)
from arb.meteora_dlmm_swap import build_swap


class DlmmDirectionalWindows(unittest.TestCase):
    def setUp(self):
        self.pool=str(Pubkey.new_unique())
        self.active=-171
        self.accounts=[str(Pubkey.new_unique()) for _ in range(8)]
        self.index_to_key={
            self.active-i:bin_array_pda(self.pool,self.active-i)
            for i in range(8)}
        self.fake_account=self.pool

    def source(self,index, *, owner=PROGRAM, parent=None):
        raw=bytearray(56)
        raw[:8]=BIN_ARRAY_DISC
        raw[8:16]=index.to_bytes(8,"little",signed=True)
        raw[16]=2
        raw[24:56]=bytes(Pubkey.from_string(parent or self.pool))
        return {"owner":owner,"executable":False,
                "data":[base64.b64encode(raw).decode(),"base64"]}

    def test_skips_absent_arrays_without_inventing_keys(self):
        def rpc(rpc,method,params):
            self.assertEqual(method,"getMultipleAccounts")
            return {"context":{"slot":123},"value":[
                self.source(self.active-i) if i in (0,2,4) else None
                for i in range(8)]}
        with patch("arb.meteora_dlmm_bin_preflight.call",side_effect=rpc):
            report=inspect_directional_bin_arrays(
                "http://127.0.0.1:8899",self.pool,self.active,
                input_is_x=True)
        self.assertEqual(report["bin_arrays"],[
            self.index_to_key[self.active-i] for i in (0,2,4)])
        self.assertEqual(report["max_arrays_checked"],8)
        self.assertFalse(report["executable_liquidity_or_quote_verified"])
        self.assertFalse(report["broadcast"])

    def test_rejects_wrong_owner(self):
        with patch("arb.meteora_dlmm_bin_preflight.call",
                   return_value={"context":{"slot":123},"value":[
                       self.source(self.active,owner=str(Pubkey.new_unique())),
                       *([None]*7)]}):
            with self.assertRaisesRegex(ValueError,"owner"):
                inspect_directional_bin_arrays(
                    "http://127.0.0.1:8899",self.pool,self.active,
                    input_is_x=True)

    def test_rejects_changed_pool_identity(self):
        with patch("arb.meteora_dlmm_bin_preflight.call",
                   return_value={"context":{"slot":123},"value":[
                       self.source(self.active,parent=str(Pubkey.new_unique())),
                       *([None]*7)]}):
            with self.assertRaisesRegex(ValueError,"identity"):
                inspect_directional_bin_arrays(
                    "http://127.0.0.1:8899",self.pool,self.active,
                    input_is_x=True)

    def test_rejects_missing_active(self):
        with patch("arb.meteora_dlmm_bin_preflight.call",
                   return_value={"context":{"slot":123},"value":[
                       None,self.source(self.active-1),*([None]*6)]}):
            with self.assertRaisesRegex(ValueError,"active"):
                inspect_directional_bin_arrays(
                    "http://127.0.0.1:8899",self.pool,self.active,
                    input_is_x=True)

    def test_contextual_account_identity_is_reauthenticated(self):
        def rpc(rpc,method,params):
            return {"context":{"slot":123},"value":[
                self.source(self.active-i) if i in (0,2) else None
                for i in range(8)]}
        with patch("arb.meteora_dlmm_bin_preflight.call",side_effect=rpc):
            report=inspect_directional_bin_arrays(
                "http://127.0.0.1:8899",self.pool,self.active,
                input_is_x=True)
        captured={self.index_to_key[self.active-i]:self.source(self.active-i)
                  for i in (0,2)}
        self.assertTrue(verify_directional_bin_snapshot(
            self.pool,report,captured))
        bad={**captured}
        bad[self.index_to_key[self.active-2]]=self.source(
            self.active-2,owner=str(Pubkey.new_unique()))
        with self.assertRaisesRegex(ValueError,"owner"):
            verify_directional_bin_snapshot(self.pool,report,bad)
        bad={**captured}
        bad[self.index_to_key[self.active-2]]=self.source(
            self.active-2,parent=str(Pubkey.new_unique()))
        with self.assertRaisesRegex(ValueError,"identity"):
            verify_directional_bin_snapshot(self.pool,report,bad)
        # An array that was absent at preflight cannot quietly appear
        # as an allowed source array without a new authenticated read.
        bad={**captured,self.index_to_key[self.active-1]:
             self.source(self.active-1)}
        with self.assertRaisesRegex(ValueError,"unverified"):
            verify_directional_bin_snapshot(self.pool,report,bad)

    def test_builder_binds_exact_directional_order_and_rejects_reversal(self):
        keys=[str(Pubkey.new_unique()) for _ in range(7)]
        active=self.index_to_key[self.active]
        far=self.index_to_key[self.active-4]
        bins=[active,far]
        evidence={"source_authenticated":True,
                  "pool":self.pool,"active_bin_array_index":self.active,
                  "input_is_x":True,"max_arrays_checked":8,
                  "bin_arrays":bins}
        state={
            "status":0,"token_mint_x_program_flag":0,
            "token_mint_y_program_flag":0,
            "token_x_mint":keys[0],"token_y_mint":keys[1],
            "reserve_x":keys[2],"reserve_y":keys[3],
            "input_mint":keys[0],"output_mint":keys[1],
            "active_bin_array_index":self.active,
            "directional_bin_source":evidence}
        ix=build_swap(self.pool,state,keys[4],keys[5],keys[6],
                      str(Pubkey.new_unique()),bins,100000,1,input_is_x=True)
        self.assertEqual([str(m.pubkey) for m in ix.accounts[-2:]],bins)
        with self.assertRaisesRegex(ValueError,"unbound directional"):
            build_swap(self.pool,state,keys[4],keys[5],keys[6],
                       str(Pubkey.new_unique()),bins[::-1],100000,1,
                       input_is_x=True)


if __name__=="__main__":
    unittest.main()

class InitializedBitmapPathTests(unittest.TestCase):
    setUp=DlmmDirectionalWindows.setUp
    source=DlmmDirectionalWindows.source

    def pool_account(self,active,indices):
        from arb.meteora_dlmm import DISC,SIZE
        raw=bytearray(SIZE);raw[:8]=DISC
        raw[76:80]=(active*70).to_bytes(4,"little",signed=True)
        raw[80:82]=(25).to_bytes(2,"little")
        for offset in (88,120,152,184):
            raw[offset:offset+32]=bytes(Pubkey.new_unique())
        raw[584:712]=sum(1<<(i+512) for i in indices).to_bytes(128,"little")
        return {"owner":PROGRAM,"executable":False,
                "data":[base64.b64encode(raw).decode(),"base64"]}

    def test_distant_initialized_arrays_and_contextual_recheck(self):
        from arb.meteora_dlmm_bin_preflight import inspect_initialized_bitmap_path
        indices=[-20,-50,-100]
        account=self.pool_account(-5,indices)
        arrays={bin_array_pda(self.pool,i):self.source(i) for i in indices}
        responses=[{"value":[account,None]},
                   {"context":{"slot":42},"value":list(arrays.values())}]
        with patch("arb.meteora_dlmm_bin_preflight.call",side_effect=responses) as rpc:
            proof=inspect_initialized_bitmap_path("http://127.0.0.1:8899",
                self.pool,input_is_x=True)
        self.assertEqual(proof["initialized_indexes"],indices)
        self.assertEqual(rpc.call_args_list[1].args[2][0],list(arrays))
        captured={self.pool:account,**arrays}
        self.assertTrue(verify_directional_bin_snapshot(self.pool,proof,captured))
        bad={**captured,self.pool:self.pool_account(-5,[-10,*indices])}
        with self.assertRaisesRegex(ValueError,"changed"):
            verify_directional_bin_snapshot(self.pool,proof,bad)
        with self.assertRaises(ValueError):
            verify_directional_bin_snapshot(self.pool,proof,{self.pool:account})

    def test_external_coverage_requires_real_extension(self):
        from arb.meteora_dlmm_bin_preflight import (initialized_bitmap_path,
            bitmap_extension_pda,BITMAP_EXTENSION_DISC,BITMAP_EXTENSION_SIZE)
        account=self.pool_account(510,[510])
        ext=bitmap_extension_pda(self.pool)
        raw=bytearray(BITMAP_EXTENSION_SIZE);raw[:8]=BITMAP_EXTENSION_DISC
        raw[8:40]=bytes(Pubkey.from_string(self.pool))
        raw[40:808]=(1<<40).to_bytes(768,"little")
        ext_account={"owner":PROGRAM,"executable":False,
                     "data":[base64.b64encode(raw).decode(),"base64"]}
        plan=initialized_bitmap_path(self.pool,{self.pool:account},input_is_x=False)
        self.assertEqual(plan["initialized_indexes"],[510])
        self.assertIsNone(plan["bitmap_extension_address"])
        plan=initialized_bitmap_path(self.pool,{self.pool:account,ext:ext_account},
            input_is_x=False)
        self.assertEqual(plan["initialized_indexes"],[510,552])
        self.assertEqual(plan["bitmap_extension_address"],ext)

    def test_builder_refuses_unverified_and_reordered_bitmap_path(self):
        from arb.meteora_dlmm_bin_preflight import BITMAP_PATH_MODE
        keys=[str(Pubkey.new_unique()) for _ in range(8)]
        indexes=[-20,-50]
        bins=[bin_array_pda(self.pool,i) for i in indexes]
        proof={"mode":BITMAP_PATH_MODE,"source_authenticated":True,
               "pool":self.pool,"active_bin_array_index":-5,
               "input_is_x":True,"max_arrays_checked":8,"bin_arrays":bins,
               "initialized_indexes":indexes,"bitmap_extension_address":None}
        state={"status":0,"token_mint_x_program_flag":0,
            "token_mint_y_program_flag":0,
            "token_x_mint":keys[0],"token_y_mint":keys[1],
            "reserve_x":keys[2],"reserve_y":keys[3],
            "input_mint":keys[0],"output_mint":keys[1],
            "active_bin_array_index":-5,"directional_bin_source":proof,
            "bitmap_path_reauthenticated":True}
        ix=build_swap(self.pool,state,keys[4],keys[5],keys[6],keys[7],
            bins,100000,1,input_is_x=True)
        self.assertEqual([str(m.pubkey) for m in ix.accounts[-2:]],bins)
        with self.assertRaises(ValueError):
            build_swap(self.pool,{**state,"bitmap_path_reauthenticated":False},
                keys[4],keys[5],keys[6],keys[7],bins,100000,1,input_is_x=True)
        with self.assertRaises(ValueError):
            build_swap(self.pool,state,keys[4],keys[5],keys[6],keys[7],
                bins[::-1],100000,1,input_is_x=True)
