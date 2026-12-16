import unittest
from copy import deepcopy
from arb.m5_fee_conversion_audit import audit_fee_source,summarize_fee_audits,MODEL
from arb.m5_fee_conversion_source import prepare_fee_capture,bind_fee_capture
from arb.m5_fee_conversion_paths import SAFE,WSOL
from arb.source_snapshot_manifest import digest

class FeeAuditTests(unittest.TestCase):
    def setUp(self):
        self.leg=dict(venue='orca',pool='p',input=WSOL,output='A')
        self.plan=dict(status='FEE_CONVERSION_TOPOLOGY_ONLY',start_mint='A',candidate_count=1,
            paths=[{'legs':[self.leg]}],conversion_quoted=False,source_context_captured=False,**SAFE)
        self.row=dict(id='a',mints=['A','B','A'],source_fixture_sha256='f'*64,
                      fee_conversion_path_candidates=self.plan)
        keys=['A','signed'];accounts={k:{'test':k} for k in keys}
        self.fixture=dict(source='READ_ONLY_MAINNET_BACKED_SURFPOOL',route_mints=self.row['mints'],
            state_account_count=len(keys),state_account_addresses=keys,accounts=accounts,
            state_accounts_observed_slot=42,state_account_manifest_sha256=digest(accounts,keys,42),**SAFE)
        prepared=prepare_fee_capture(self.plan,'A',keys,load_leg=lambda l:([WSOL,'A','p'],
            dict(venue='orca',pool='p',auxiliary={})),optional_addresses=lambda l:[])
        all_accounts={k:{'test':k} for k in prepared['combined_addresses']}
        self.fixture['fee_conversion_source']=bind_fee_capture(self.fixture,prepared,all_accounts,validate_fixture=lambda f:None)
        self.clock=dict(source_slot=42,clock={'unix_timestamp':100},**SAFE)

    def quote(self,fixture,**kwargs):
        self.assertIs(kwargs['supplemental_only'],True)
        e=fixture['fee_conversion_source'];f=e['fixture'];cost=250
        trace=[dict(leg_index=0,venue='orca',pool='p',input_mint=WSOL,output_mint='A',source_slot=42,
                    input_base_units=kwargs['fee_lamports'],output_base_units=cost)]
        return cost,dict(status=MODEL,source_slot=42,source_fee_lamports=kwargs['fee_lamports'],
            modeled_start_mint_fee_units=cost,fee_manifest_sha256=f['state_account_manifest_sha256'],
            combined_manifest_sha256=e['combined_manifest_sha256'],conversion_legs=trace,
            protocol_exact_verified=False,paid_fee_verified=False,conversion_is_guaranteed_upper_bound=False,**SAFE),'model'

    def audit(self,quote=None,clock=True):
        return audit_fee_source(self.row,self.fixture,fixture_sha256='f'*64,fee_lamports=5000,
            pricing_clock=self.clock if clock else None,quote_conversion=quote or self.quote)

    def test_modeled_and_rejected_still_counted(self):
        r=self.audit()
        for accepted in ([],['a']):
            report=summarize_fee_audits([r],original_rows={'a':self.row},verified_ids=accepted)
            self.assertEqual(report['modeled_fee_routes'],1)
            self.assertEqual(report['modeled_fee_accepted_routes'],len(accepted))
            self.assertFalse(report['net_profit_verified'])

    def test_clock_unavailable_and_native_blocked(self):
        self.assertEqual(self.audit(clock=False)['status'],'CAPTURED_CLOCK_UNAVAILABLE')
        r=self.audit(quote=lambda *a,**k:(None,None,'blocked'))
        self.assertEqual(r['status'],'CAPTURED_NATIVE_QUOTE_BLOCKED')
        self.assertIsNone(r['modeled_fee'])

    def test_candidate_must_match_original(self):
        self.fixture['fee_conversion_source']['candidate_index']=1
        with self.assertRaisesRegex(ValueError,'original topology'):
            self.audit()

    def test_invalid_trace_and_manifest_rejected(self):
        for key,value in [('source_slot',43),('pool','wrong'),('input_base_units',1),('output_base_units',249)]:
            r=self.audit();r['conversion']['conversion_legs'][0][key]=value
            with self.assertRaises(ValueError):
                summarize_fee_audits([r],original_rows={'a':self.row},verified_ids=[])
        r=self.audit();r['conversion']['combined_manifest_sha256']='x'*64
        with self.assertRaises(ValueError):
            summarize_fee_audits([r],original_rows={'a':self.row},verified_ids=[])

    def test_missing_and_blocked_are_not_imputed(self):
        self.fixture.pop('fee_conversion_source')
        r=self.audit();self.assertEqual(r['status'],'NOT_CAPTURED')
        r['modeled_fee']=0
        with self.assertRaises(ValueError):
            summarize_fee_audits([r],original_rows={'a':self.row},verified_ids=[])
        self.fixture['fee_conversion_source']=dict(status='FEE_ONLY_PATH_UNAVAILABLE',conversion_quoted=False,**SAFE)
        self.assertEqual(self.audit()['status'],'FEE_ONLY_PATH_UNAVAILABLE')

    def test_wrong_source_hash_and_missing_row_rejected(self):
        r=self.audit();r['fixture_sha256']='different'
        with self.assertRaises(ValueError):
            summarize_fee_audits([r],original_rows={'a':self.row},verified_ids=[])
        with self.assertRaises(ValueError):
            summarize_fee_audits([],original_rows={'a':self.row},verified_ids=[])
