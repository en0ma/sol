import unittest
from arb.m5_economic_campaign import SAFE, bound_native_control_cost_matches
from arb.m5_primary_recovered_controls import recovery_population, select_sample, POSITIVE, RECOVERED


class RecoveryControlTests(unittest.TestCase):
    def test_cost_unknown_requires_explicit_opt_in(self):
        selected={"estimated_net":None,"nonpositive":None}
        model={"estimated_net_delta":None,"estimated_message_fee_base_units":None}
        self.assertFalse(bound_native_control_cost_matches(selected,model))
        self.assertTrue(bound_native_control_cost_matches(selected,model,allow_uncosted=True))
        self.assertFalse(bound_native_control_cost_matches({**selected,"nonpositive":False},model,allow_uncosted=True))
        self.assertFalse(bound_native_control_cost_matches(selected,{**model,"estimated_message_fee_base_units":0},allow_uncosted=True))
        self.assertFalse(bound_native_control_cost_matches(selected,model,allow_uncosted=1))

    def test_known_net_and_classification_are_bound(self):
        self.assertTrue(bound_native_control_cost_matches({"estimated_net":5,"nonpositive":False},{"estimated_net_delta":5}))
        self.assertFalse(bound_native_control_cost_matches({"estimated_net":5,"nonpositive":True},{"estimated_net_delta":5}))
        self.assertFalse(bound_native_control_cost_matches({"estimated_net":5,"nonpositive":False},{"estimated_net_delta":6}))

    def test_sample_selection(self):
        a={"amount":100000,"estimated_net":None,**SAFE}
        b={"amount":50000,"estimated_net":None,**SAFE}
        self.assertEqual(select_sample({"new_complete_samples":[b,a]},None),a)
        p={"amount":578125000,"estimated_net":9626300,**SAFE}
        self.assertEqual(select_sample({"new_complete_samples":[p]},{"amount":p["amount"],"modeled_net":p["estimated_net"]}),p)
        with self.assertRaises(ValueError):
            select_sample({"new_complete_samples":[p]},None)

    def test_new_positive_cannot_hide_historical_change(self):
        old=[{"id":f"EC-{i:05d}","amount":1,"modeled_net":1} for i in range(7)]
        p={"id":POSITIVE,"amount":578125000,"modeled_net":9626300}
        s={"attempted":2965,"unattempted":0,"lost_routes":[],"lost_costed_routes":[],
           "changed_complete_sample_routes":[],"recovered_routes":list(RECOVERED),
           "baseline_positive":old,"promoted_positive":[*old[:3],p,*old[3:]]}
        self.assertEqual(recovery_population(s),p)
        with self.assertRaises(ValueError):
            recovery_population({**s,"promoted_positive":[{**old[0],"modeled_net":2},*old[1:],p]})
        with self.assertRaises(ValueError):
            recovery_population({**s,"unattempted":1})
