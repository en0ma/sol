"""Simulated slow ELF transfer must precede the fresh route state response."""
import base64
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from arb.m5_four_to_six_source_capture import capture,SAFE
from arb.orca_whirlpool import PROGRAM


class SourceReadOrderTests(unittest.TestCase):
    def run_capture(self,program_failure=False,context_regression=False):
        pairs={'p0':('A','B'),'p1':('B','C'),'p2':('C','A')}
        graph=dict(status='SOURCE_AUTHENTICATED_ROUTE_DISCOVERY_ONLY',routes=[dict(hops=3,start_mint='A',
            legs=[dict(venue='orca',pool=p,input=a,output=b) for p,(a,b) in pairs.items()])],**SAFE)
        events=[];slot=[100]
        def programs(*args,**kwargs):
            events.append('programs');slot[0]+=80
            if program_failure:raise ValueError('MOCKED invalid executable')
            return {}
        def state(rpc,method,params):
            events.append('state')
            self.assertEqual(params[1].get('minContextSlot'),180)
            return dict(context={'slot':slot[0]-int(context_regression)},value=[dict(owner=PROGRAM if a in pairs else 'token',
                executable=False,lamports=1,data=[base64.b64encode(a.encode()).decode(),'base64']) for a in params[0]])
        def decode(raw):
            a,b=pairs[raw.decode()];return dict(token_mint_a=a,token_mint_b=b)
        with tempfile.TemporaryDirectory() as td,patch('arb.m5_four_to_six_source_capture.snapshot',
                side_effect=lambda rpc,p,v:dict(authenticated=True,slot=100,mints=list(pairs[p]))),patch(
                'arb.m5_four_to_six_source_capture.venue_accounts',side_effect=lambda rpc,v,p,m,**kw:([p,*m],{})),patch(
                'arb.m5_four_to_six_source_capture.program_data_accounts',side_effect=programs),patch(
                'arb.m5_four_to_six_source_capture.call',side_effect=state),patch.dict(
                'arb.m5_four_to_six_source_capture.DECODERS',{'orca':decode}),patch(
                'arb.rpc.upstream_context_floor',side_effect=lambda:slot[0]):
            path=Path(td)/'fixture.json'
            if program_failure or context_regression:
                with self.assertRaisesRegex(ValueError,'invalid executable' if program_failure else 'regressed behind'):
                    capture('http://127.0.0.1:8899',graph,0,path)
                self.assertFalse(path.exists())
            else:
                result=capture('http://127.0.0.1:8899',graph,0,path)
                self.assertEqual(result['source_slot'],180)
                self.assertEqual(json.loads(path.read_bytes())['state_accounts_observed_slot'],180)
        return events

    def test_slow_program_reads_do_not_age_the_final_state(self):
        self.assertEqual(self.run_capture(),['programs','state'])

    def test_failed_program_authentication_never_publishes_state(self):
        self.assertEqual(self.run_capture(program_failure=True),['programs'])

    def test_regressing_context_is_rejected_even_when_server_ignores_minimum(self):
        self.assertEqual(self.run_capture(context_regression=True),['programs','state'])


if __name__=='__main__':unittest.main()
