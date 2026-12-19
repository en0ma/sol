"""Preflight planning uses native decoders; final state remains outside reuse."""
import base64
from copy import deepcopy
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from solders.pubkey import Pubkey
from arb import rpc
from arb.m5_four_to_six_source_capture import prefetch_route_accounts,source_preliminary_reads,SAFE
from arb.next_ten_fork_pool_probe import PROGRAMS


class PreliminaryCapturePlanningTests(unittest.TestCase):
    def test_all_seven_native_decoders_supply_references_and_keep_100_key_batches(self):
        pools=[str(Pubkey.from_bytes(bytes([i])*32)) for i in range(1,8)]
        companions=[str(Pubkey.from_bytes(bytes([i])*32)) for i in range(8,118)]
        legs=[dict(venue=v,pool=p,input=companions[0],output=companions[1]) for v,p in zip(PROGRAMS,pools)]
        values=[dict(owner=PROGRAMS[l['venue']],executable=False,data=[base64.b64encode(b'x').decode(),'base64']) for l in legs]
        calls=[];decoders={v:(lambda raw:dict(zip(map(str,range(110)),companions))) for v in PROGRAMS}
        def read(url,method,params):
            calls.append(params[0]);return dict(context={'slot':1},value=values if len(calls)==1 else [None]*len(params[0]))
        with patch('arb.m5_four_to_six_source_capture.call',side_effect=read),patch.dict(
                'arb.m5_four_to_six_source_capture.DECODERS',decoders):
            prefetch_route_accounts('mock',{},dict(legs=legs),{})
        self.assertEqual(calls[0],pools)
        self.assertEqual([len(c) for c in calls],[7,100,10])
        self.assertEqual(set(calls[1]+calls[2]),set(companions))

    def test_disabled_source_mode_adds_no_prefetch_rpc(self):
        with patch('arb.m5_four_to_six_source_capture.prefetch_route_accounts') as load:
            with source_preliminary_reads('unused',{},dict(legs=[]),{}):pass
            load.assert_not_called()

    @unittest.skipUnless(os.environ.get('M5_BATCH_SOURCE'),'retained watch source not selected')
    def test_real_decoded_pool_refs_reduce_reads_without_reusing_final_context(self):
        root=Path(os.environ['M5_BATCH_SOURCE'])
        for file in sorted(root.glob('epoch-*/source/economic-source-*.json')):
            fixture=json.loads(file.read_bytes())
            if 'route_venues' not in fixture:continue
            legs=[dict(venue=v,pool=p,input=a,output=b) for v,p,a,b in zip(fixture['route_venues'],
                fixture['route_pool_addresses'],fixture['route_mints'],fixture['route_mints'][1:])]
            accounts=fixture['accounts'];slot=fixture['state_accounts_observed_slot'];calls=[]
            def read(url,method,params,*args):
                calls.append((method,params))
                if method=='getSlot':return slot+1
                keys=[params[0]] if method=='getAccountInfo' else params[0]
                vals=[deepcopy(accounts.get(k)) for k in keys]
                return dict(context={'slot':slot},value=vals[0] if method=='getAccountInfo' else vals)
            with self.subTest(source=file.name),patch.dict(rpc.os.environ,{
                    'SURFPOOL_DATASOURCE_RPC_URL':'https://rpc.example.invalid/read','SURFPOOL_EXPLICITLY_OFFLINE':'0'}),patch.object(
                    rpc,'_transport_call',side_effect=read),rpc.source_read_scope('http://127.0.0.1:8899',batch_preflight=True) as proof:
                with source_preliminary_reads('http://127.0.0.1:8899',{},dict(legs=legs),{}):
                    for l in legs:
                        result=rpc.call('http://127.0.0.1:8899','getAccountInfo',[
                            l['pool'],{'encoding':'base64','commitment':'confirmed'}])
                        self.assertEqual(result['value'],accounts[l['pool']])
                count=len(calls)
                rpc.call('http://127.0.0.1:8899','getMultipleAccounts',[
                    fixture['route_pool_addresses'],{'encoding':'base64','commitment':'confirmed'}])
                self.assertEqual(len(calls),count+1)
                rpc.call('http://127.0.0.1:8899','getSlot')
            rpc.validate_source_read_proof(proof,captured=1,final_slot=slot+1,source_slots=[slot])
            self.assertEqual(len(proof['preflight_batches'][0]['served']),len(legs))


if __name__=='__main__':unittest.main()
