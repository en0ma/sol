import unittest
from arb.meteora_damm_v2_sdk_boundaries import (
    candidate_measurements,reconcile_reply,boundary_scope,active_boundary_policy,SAFE,REVISION)

class BoundaryTests(unittest.TestCase):
    def request(self):
        return {"quote_mode":"partial_input","amount_in":100,"input_is_a":True,
            "fork_unix_timestamp":1000,"fork_clock_slot":2000}
    def reply(self):
        return {"status":"OFFICIAL_METEORA_DAMM_V2_BOUNDARY_RESEARCH",
            "quote_mode":"partial_input","requested_amount":100,"input_is_a":True,
            "fork_unix_timestamp":1000,"fork_clock_slot":2000,
            "official_repository_revision":REVISION,"amount_out":30,"amount_left":40,
            "included_fee_input_amount":55,"excluded_fee_input_amount":50,
            "claiming_fee":3,"compounding_fee":1,"protocol_fee":1,"referral_fee":0,**SAFE}
    def test_gross_not_inferred_from_net_remainder(self):
        q=reconcile_reply(self.reply(),self.request())
        self.assertEqual(q["included_fee_input_amount"],55)
        self.assertNotEqual(q["included_fee_input_amount"],100-q["amount_left"])
    def test_identity_and_bounds(self):
        for change in ({"fork_clock_slot":3},{"included_fee_input_amount":101},
                       {"referral_fee":1},{"amount_out":True},{"broadcast":True}):
            with self.assertRaises(ValueError):
                reconcile_reply({**self.reply(),**change},self.request())
    def test_exact_output_must_match(self):
        req={**self.request(),"quote_mode":"exact_output","amount_out":30}
        r={**self.reply(),"quote_mode":"exact_output","requested_amount":30,"amount_left":0}
        self.assertEqual(reconcile_reply(r,req)["amount_out"],30)
        with self.assertRaises(ValueError):
            reconcile_reply({**r,"amount_out":29},req)
    def test_partial_only_used_as_size_hint(self):
        def measure(mode,n):
            return {"status":"SDK_BOUNDARY_MEASURED","mode":mode,"requested":n,
                "included_fee_input_amount":55,"amount_out":30,**SAFE}
        r=candidate_measurements(observed=[100,200],upper=100,output_targets=[20],
            measure=measure,requote=lambda n: 29 if n==55 else None)
        self.assertEqual(r["candidate_amounts"],[55])
        self.assertEqual(r["targets"][0]["output"],29)
        self.assertFalse(r["partial_fill_accepted"])
    def test_scope_restores_default(self):
        self.assertIsNone(active_boundary_policy())
        with boundary_scope():
            self.assertIsNotNone(active_boundary_policy())
        self.assertIsNone(active_boundary_policy())
