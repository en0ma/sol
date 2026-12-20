"""Cross-partition execution checks; receipt production is mocked in these faults."""
from contextlib import contextmanager
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from arb import m5_refresh_epoch as epoch


class RecoveryExecutionAuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        names=['epoch-'+'a'*32,'epoch-'+'b'*32]
        epoch.save(self.root/'session.json',dict(epoch_folders=names))
        for n in names:
            (self.root/n).mkdir();epoch.save(self.root/n/'epoch.json',dict(source_read_proof_sha256='c'*64))
        self.proofs=[dict(captured_fixtures_rechecked=1,signed_attempts=1,independently_accepted=1,
            packet_signatures=[f'p{i}',f'n{i}'],rejected_packet_signatures=[],rejected_prefix_packet_signatures=[])
            for i in range(2)]
        patch.object(epoch,'audit_series',return_value={'totals':{'source_captured':2}}).start()
        patch.object(epoch,'evidence',return_value={'source_captured':1}).start()
        patch.object(epoch,'audit_simulation',side_effect=lambda p:self.proofs[int(p.name.endswith('b'*32))]).start()
        self.addCleanup(patch.stopall)

    def test_source_bound_signed_epochs_count_each_packet_once(self):
        r=epoch.audit_recovery_simulations(self.root,prior_packets={'historical'})
        self.assertEqual((r['audited_epochs'],r['signed_attempts'],r['independently_accepted']),(2,2,2))
        self.assertEqual(r['distinct_new_packets'],4)
        self.assertFalse(r['current_cost_verified'])

    def test_prior_current_and_rejected_packet_collisions_are_rejected(self):
        with self.assertRaisesRegex(ValueError,'partition repeats'):
            epoch.audit_recovery_simulations(self.root,prior_packets={'p0'})
        self.proofs[1]['rejected_prefix_packet_signatures']=['n0']
        with self.assertRaisesRegex(ValueError,'partition repeats'):epoch.audit_recovery_simulations(self.root)

    def test_omitted_capture_and_missing_upstream_source_fail_closed(self):
        self.proofs[1]['captured_fixtures_rechecked']=0
        with self.assertRaisesRegex(ValueError,'omits captured'):epoch.audit_recovery_simulations(self.root)
        name=epoch.load(self.root/'session.json')[0]['epoch_folders'][0]
        epoch.save(self.root/name/'epoch.json',{})
        with self.assertRaisesRegex(ValueError,'upstream source'):epoch.audit_recovery_simulations(self.root)


class UpstreamRefreshCLITests(unittest.TestCase):
    def test_explicit_upstream_capture_passes_provenance_to_existing_runner(self):
        proof={'test':'MOCKED'}
        @contextmanager
        def scope(rpc,**options):
            self.assertTrue(options['batch_preflight']);yield proof
        with patch('sys.argv',['epoch','capture','--directory','mocked','--readiness','hints','--read-upstream']),patch(
                'arb.rpc.source_read_scope',side_effect=scope),patch.object(epoch,'load',return_value=({},'')),patch.object(
                epoch,'capture',return_value={'mocked':True}) as runner,patch('sys.stdout',new_callable=StringIO):
            epoch.main()
        self.assertIs(runner.call_args.kwargs['source_read_proof'],proof)

    def test_upstream_flag_cannot_be_used_on_signing_commands(self):
        with patch('sys.argv',['epoch','simulate','--directory','mocked','--read-upstream']),patch(
                'sys.stderr',new_callable=StringIO),self.assertRaises(SystemExit):epoch.main()


if __name__=='__main__':unittest.main()
