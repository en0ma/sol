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


class InitializedBitmapPathTests(unittest.TestCase):
    setUp=DlmmDirectionalWindows.setUp

    def source(self,index,**kwargs):
        from arb.meteora_dlmm_source_bin_decoder import EXPECTED_SIZE
        account=DlmmDirectionalWindows.source(self,index,**kwargs)
        raw=base64.b64decode(account["data"][0])
        account["data"][0]=base64.b64encode(raw.ljust(EXPECTED_SIZE,b"\x00")).decode()
        return account

    def pool_account(self,active,indices):
        from arb.meteora_dlmm import DISC,SIZE
        raw=bytearray(SIZE);raw[:8]=DISC
        raw[76:80]=(active*70).to_bytes(4,"little",signed=True)
        raw[80:82]=(25).to_bytes(2,"little")
        for offset in (88,120,152,184,552):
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

    def test_missing_initialized_array_replans_only_on_changed_bitmap(self):
        from arb.meteora_dlmm_bin_preflight import inspect_initialized_bitmap_path
        first=self.pool_account(-5,[-20])
        next_pool=self.pool_account(-5,[-30])
        old={"value":[first,None]}
        missing={"context":{"slot":42},"value":[None]}
        fresh={"value":[next_pool,None]}
        array={"context":{"slot":44},"value":[self.source(-30)]}
        with patch("arb.meteora_dlmm_bin_preflight.call",side_effect=[old,missing,fresh,array]) as rpc:
            proof=inspect_initialized_bitmap_path("http://127.0.0.1:8899",self.pool,input_is_x=True)
            self.assertEqual(proof["initialized_indexes"],[-30])
            self.assertEqual(proof["source_context_slot"],44)
            self.assertEqual(rpc.call_count,4)
            self.assertTrue(verify_directional_bin_snapshot(self.pool,proof,{
                self.pool:next_pool,bin_array_pda(self.pool,-30):self.source(-30)}))
        with patch("arb.meteora_dlmm_bin_preflight.call",side_effect=[old,missing,old]) as rpc:
            with self.assertRaisesRegex(ValueError,"unchanged path"):
                inspect_initialized_bitmap_path("http://127.0.0.1:8899",self.pool,input_is_x=True)
            self.assertEqual(rpc.call_count,3)
        with patch("arb.meteora_dlmm_bin_preflight.call",side_effect=[old,missing,fresh,missing]):
            with self.assertRaisesRegex(ValueError,"after path refresh"):
                inspect_initialized_bitmap_path("http://127.0.0.1:8899",self.pool,input_is_x=True)

    def test_truncated_initialized_array_rejected(self):
        from arb.meteora_dlmm_bin_preflight import inspect_initialized_bitmap_path
        account=self.pool_account(-5,[-20])
        header=DlmmDirectionalWindows.source(self,-20)
        with patch("arb.meteora_dlmm_bin_preflight.call",side_effect=[
                {"value":[account,None]},
                {"context":{"slot":42},"value":[header]}]):
            with self.assertRaisesRegex(ValueError,"canonical layout size"):
                inspect_initialized_bitmap_path("http://127.0.0.1:8899",
                    self.pool,input_is_x=True)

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

class SignedBitmapAccountAuditTests(unittest.TestCase):
    setUp=DlmmDirectionalWindows.setUp
    source=InitializedBitmapPathTests.source
    pool_account=InitializedBitmapPathTests.pool_account

    def make_fixture(self,with_extension=False):
        from arb.meteora_dlmm import decode
        from arb.meteora_dlmm_bin_preflight import (inspect_initialized_bitmap_path,
            contextual_bitmap_extension,bitmap_extension_pda,
            BITMAP_EXTENSION_DISC,BITMAP_EXTENSION_SIZE)
        from arb.source_snapshot_manifest import digest
        indices=[510,552] if with_extension else [-20,-50]
        active=510 if with_extension else -5
        account=self.pool_account(active,[510] if with_extension else indices)
        state=decode(base64.b64decode(account["data"][0]))
        arrays={bin_array_pda(self.pool,i):self.source(i) for i in indices}
        ext_address=bitmap_extension_pda(self.pool)
        ext_account=None
        if with_extension:
            raw=bytearray(BITMAP_EXTENSION_SIZE);raw[:8]=BITMAP_EXTENSION_DISC
            raw[8:40]=bytes(Pubkey.from_string(self.pool))
            raw[40:808]=(1<<40).to_bytes(768,"little")
            ext_account={"owner":PROGRAM,"executable":False,
                         "data":[base64.b64encode(raw).decode(),"base64"]}
        x_to_y=not with_extension
        with patch("arb.meteora_dlmm_bin_preflight.call",side_effect=[
            {"value":[account,ext_account]},
            {"context":{"slot":42},"value":list(arrays.values())}]):
            proof=inspect_initialized_bitmap_path("http://127.0.0.1:8899",
                self.pool,input_is_x=x_to_y)
        accounts={self.pool:account,**arrays}
        if ext_account is not None:
            accounts[ext_address]=ext_account
        for key in ("token_x_mint","token_y_mint","reserve_x","reserve_y","oracle"):
            accounts[state[key]]={"test_fixture_only":True}
        x,y=state["token_x_mint"],state["token_y_mint"]
        mints=[x,y] if x_to_y else [y,x]
        aux={"directional_bin_source":proof,"bin_arrays":list(arrays),
             "active_bin_array_index":active,
             "bitmap_extension_source":contextual_bitmap_extension(self.pool,accounts)}
        fixture={"route_venues":["meteora_dlmm","orca"],"route_pool_addresses":[self.pool,"other"],
            "route_mints":[*mints,mints[0]],"leg_evidence_by_index":[
                {"venue":"meteora_dlmm","pool":self.pool,"auxiliary":aux},{}],
            "state_accounts_observed_slot":42,"accounts":accounts,
            "state_account_addresses":list(accounts),"state_account_count":len(accounts),
            "state_account_manifest_sha256":digest(accounts,list(accounts),42),
            "actionable":False,"broadcast":False,"live_execution_approved":False}
        owner,src,dst=[str(Pubkey.new_unique()) for _ in range(3)]
        builder_state={**state,"input_mint":mints[0],"output_mint":mints[1],
            "active_bin_array_index":active,"directional_bin_source":proof,
            "bitmap_path_reauthenticated":True}
        ix=build_swap(self.pool,builder_state,owner,src,dst,state["oracle"],
            list(arrays),100000,1,input_is_x=x_to_y,
            bitmap_extension=ext_address if with_extension else None)
        return fixture,[str(m.pubkey) for m in ix.accounts],owner,src,dst

    def audit(self,fixture,metas,owner,src,dst):
        from arb.meteora_dlmm_bin_preflight import audit_initialized_bitmap_instruction
        return audit_initialized_bitmap_instruction(fixture,leg_index=0,
            ordered_metas=metas,authority=owner,user_input=src,user_output=dst)

    def test_exact_order_and_optional_extension(self):
        for ext in (False,True):
            with self.subTest(extension=ext):
                f,metas,owner,src,dst=self.make_fixture(ext)
                result=self.audit(f,metas,owner,src,dst)
                self.assertTrue(result["source_account_binding_verified"])
                self.assertEqual(result["ordered_arrays"],metas[15:])
                self.assertEqual(metas[1],result["bitmap_extension"] or PROGRAM)
                self.assertFalse(result["net_profit_verified"])
                for bad in (metas[:-1],metas[:15]+metas[15:][::-1],
                            [*metas,str(Pubkey.new_unique())],
                            [metas[0],str(Pubkey.new_unique()),*metas[2:]],
                            [*metas[:4],metas[5],metas[4],*metas[6:]]):
                    with self.assertRaisesRegex(ValueError,"order or role"):
                        self.audit(f,bad,owner,src,dst)

    def test_manifest_and_direction_are_independently_checked(self):
        from copy import deepcopy
        from arb.source_snapshot_manifest import digest
        f,metas,owner,src,dst=self.make_fixture(True)
        bad=deepcopy(f)
        bad["state_account_addresses"].remove(metas[-1])
        bad["state_account_count"]-=1
        bad["state_account_manifest_sha256"]=digest(bad["accounts"],
            bad["state_account_addresses"],42)
        with self.assertRaisesRegex(ValueError,"outside contextual manifest"):
            self.audit(bad,metas,owner,src,dst)
        bad=deepcopy(f)
        bad["route_mints"][:2]=bad["route_mints"][:2][::-1]
        with self.assertRaisesRegex(ValueError,"direction"):
            self.audit(bad,metas,owner,src,dst)
        bad=deepcopy(f)
        bad["leg_evidence_by_index"][0]["auxiliary"]["bitmap_extension_source"]=None
        with self.assertRaisesRegex(ValueError,"extension binding"):
            self.audit(bad,metas,owner,src,dst)


if __name__=="__main__":
    unittest.main()
