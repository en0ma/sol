"""Control lifecycle faults are mocked; Actions exercises real signed receipts."""
from contextlib import contextmanager
from copy import deepcopy
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from arb import m5_refresh_epoch as epoch
from arb.m5_offline_candidate_fork import POLICY as FORK_POLICY
from arb.continuous_source_scanner import shadow_native_scope,VALIDATED_NATIVE_POLICY


class WatchSignedControlLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.calls=0;self.fail=False
        self.selected=dict(id='EC-00000',control='watch-nonpositive-4',hops=4,**epoch.SAFE)
        self.choice=dict(evidence_folder='epoch-'+'a'*32,selected=self.selected)
        self.plan=dict(controls=[self.choice],**epoch.SAFE)
        self.model={'status':'MOCKED'}
        patch.dict(os.environ,{'SURFPOOL_EXPLICITLY_OFFLINE':'1','SURFPOOL_DATASOURCE_RPC_URL':''}).start()
        patch.object(epoch,'watch_control_plan',return_value=self.plan).start()
        patch.object(epoch,'_watch_control_binding',return_value=({},self.selected,self.selected,self.model)).start()
        patch('arb.dlmm_offline_clock.contextual_replay_target',return_value={'clock':{'slot':100}}).start()
        patch('arb.m5_offline_candidate_fork.fresh_candidate_fork',side_effect=self.fork).start()
        self.runner=patch('arb.m5_economic_campaign.run_bound_native_control',side_effect=self.run_control).start()
        self.addCleanup(patch.stopall)

    @contextmanager
    def fork(self,*args):
        self.calls+=1
        yield dict(policy=FORK_POLICY,candidate_id='EC-00000',container_id=f'{self.calls:064x}',
            initial_clock={'slot':0,'unix_timestamp':0},source_rpc_configured=False,
            independent_svm_replay=False,**epoch.SAFE)

    def run_control(self,rpc,fixture,original,selected,model,prior,output,**options):
        root=Path(output);root.mkdir()
        epoch.save(root/'source-model.json',model)
        if self.fail:raise RuntimeError('MOCKED interrupted preparation')
        epoch.save(root/'control-result.json',dict(control=selected['control'],selected=selected,
            status='SIGNED_PREPARATION_BLOCKED',receipt_sha256=None,new_packets=[],
            excluded_from_primary_inventory=True,
            excluded_from_positive_economic_inventory=True,net_profit_verified=False,
            independent_svm_replay=False,**epoch.SAFE))

    def test_blocked_control_is_audited_and_retry_does_not_resign(self):
        first=epoch.simulate_watch_controls('http://127.0.0.1:8899',self.root)
        again=epoch.simulate_watch_controls('http://127.0.0.1:8899',self.root)
        self.assertEqual(first,again);self.runner.assert_called_once()
        self.assertEqual((first['signed_receipts'],first['independently_accepted']),(0,0))
        self.assertTrue(first['excluded_from_positive_economic_inventory'])

    def test_interrupted_bytes_are_retained_and_retry_uses_new_attempt(self):
        self.fail=True
        with self.assertRaises(RuntimeError):epoch.simulate_watch_controls('http://127.0.0.1:8899',self.root)
        self.fail=False
        epoch.simulate_watch_controls('http://127.0.0.1:8899',self.root)
        parent=self.root/'nonpositive-controls'/self.selected['control']
        self.assertEqual(len(list(parent.glob('attempt-*'))),2)
        self.assertEqual(self.calls,2)

    def test_mutated_completion_flags_paths_and_fork_claim_fail(self):
        epoch.simulate_watch_controls('http://127.0.0.1:8899',self.root)
        path=self.root/'nonpositive-controls'/(self.selected['control']+'.json');good=epoch.load(path)[0]
        for mutate in (lambda r:r.update(actionable=True),lambda r:r.update(attempt_folder='../escape'),
                lambda r:r.update(plan_sha256='changed'),lambda r:r['isolated_signing_fork'].update(source_rpc_configured=True)):
            bad=deepcopy(good);mutate(bad);epoch.save(path,bad)
            with self.assertRaises(ValueError):epoch.audit_watch_controls(self.root)
        epoch.save(path,good)

    def test_offline_environment_required_before_starting_control(self):
        with patch.dict(os.environ,{'SURFPOOL_EXPLICITLY_OFFLINE':'0'}),self.assertRaises(ValueError):
            epoch.simulate_watch_controls('http://127.0.0.1:8899',self.root)
        self.runner.assert_not_called()


@unittest.skipUnless(os.environ.get('M5_BATCH_SOURCE'),'retained source watch not selected')
class RetainedWatchControlSelectionTests(unittest.TestCase):
    def test_each_selected_amount_reproduces_real_native_source_without_signing(self):
        root=os.environ['M5_BATCH_SOURCE'];plan=epoch.watch_control_plan(root)
        self.assertEqual([c['selected']['hops'] for c in plan['controls']],[4,5,6])
        self.assertTrue(plan['excluded_from_positive_economic_inventory'])
        with shadow_native_scope(VALIDATED_NATIVE_POLICY):
            for choice in plan['controls']:
                _,_,selected,_=epoch._watch_control_binding(root,choice)
                self.assertLessEqual(selected['estimated_net'],0)


if __name__=='__main__':unittest.main()
