"""Topology growth faults use mocked epoch audit; real new recovery is tested in Actions."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from arb import m5_costed_watchlist as catalog
from arb.m5_refresh_epoch import save
from arb.m5_economic_campaign import SAFE,refresh_target_manifest


def route(label):
    return dict(id='EC-00000',hops=2,start_mint='A',legs=[dict(venue='orca',pool=label+'a',input='A',output='B'),
        dict(venue='raydium_cpmm',pool=label+'b',input='B',output='A')],**SAFE)


def proof(costed):
    return dict(campaign='MOCKED',candidate_id='EC-00000',source_slot=1,costed_model=costed,
        evidence_sha256='a'*64,fixture_sha256='b'*64,manifest_sha256='c'*64)


class CostRecoveryExtensionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.base=catalog.build([(route('base'),proof(True))]);self.new=route('new')
        self.rot=deepcopy(self.new);self.rot['legs'].reverse();self.rot['start_mint']='B'
        self.queue=catalog.recovery_targets([(self.new,proof(False)),(self.rot,proof(False))],self.base)
        self.folder=self.root/('epoch-'+'d'*32);self.folder.mkdir()
        save(self.root/'session.json',dict(epoch_folders=[self.folder.name]))
        save(self.folder/'epoch.json',dict(source_read_proof_sha256='e'*64))
        self.source=dict(refresh_targets=refresh_target_manifest(self.queue['candidate_routes']),
            routes=[dict(r,status='SOURCE_CAPTURED') for r in self.queue['candidate_routes']])
        save(self.folder/'source.json',self.source);(self.folder/'source').mkdir()
        save(self.folder/'source/economic-source-inventory.json',self.source)
        self.records=[(self.new,proof(True)),(self.rot,proof(True)),(self.new,proof(True))]
        patch.object(catalog,'audit_series',return_value={'totals':{'capture_attempts':2}}).start()
        patch.object(catalog,'epoch_records',side_effect=lambda path:self.records).start()
        self.addCleanup(patch.stopall)

    def test_two_recovered_start_variants_are_one_new_directed_cycle(self):
        result,report=catalog.extend_catalog(self.base,self.queue,self.root)
        self.assertEqual((report['added_start_variants'],report['added_unique_cycles']),(2,1))
        self.assertEqual((result['costed_start_variants'],result['unique_directed_cycles']),(3,2))
        self.assertEqual(report['unattempted_start_variants'],0)
        self.assertFalse(result['current_cost_verified'])
        self.assertEqual(catalog.extend_catalog(self.base,self.queue,self.root),(result,report))

    def test_failed_cost_recovery_does_not_admit_a_native_queue_entry(self):
        self.records=[]
        result,report=catalog.extend_catalog(self.base,self.queue,self.root)
        self.assertEqual(result,self.base)
        self.assertEqual(report['added_unique_cycles'],0)

    def test_already_costed_cycles_and_unsafe_or_duplicated_queues_are_rejected(self):
        with self.assertRaises(ValueError):catalog.validate_recovery(self.queue,catalog.build([(self.new,proof(True))]))
        for change in ({'costed_routes_admitted':True},{'start_variants':50},{'unique_directed_cycles':99}):
            bad=deepcopy(self.queue);bad.update(change)
            with self.assertRaises(ValueError):catalog.validate_recovery(bad)

    def test_substituted_targets_missing_upstream_binding_and_external_routes_fail(self):
        state=self.folder/'epoch.json';save(state,{})
        with self.assertRaisesRegex(ValueError,'upstream'):catalog.extend_catalog(self.base,self.queue,self.root)
        save(state,dict(source_read_proof_sha256='e'*64))
        self.source['refresh_targets']=refresh_target_manifest([route('other')])
        save(self.folder/'source/economic-source-inventory.json',self.source)
        with self.assertRaisesRegex(ValueError,'targets differ'):catalog.extend_catalog(self.base,self.queue,self.root)

    def test_empty_remaining_recovery_queue_is_valid_without_invented_costs(self):
        empty=catalog.recovery_targets([],self.base)
        self.assertEqual(catalog.validate_recovery(empty),[])
        self.assertEqual(empty['unique_directed_cycles'],0)


if __name__=='__main__':unittest.main()
