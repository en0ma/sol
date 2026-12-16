import unittest
from arb.m5_unpriced_route_recovery import SAFE, COMPLETE, BLOCKED, TARGET_POLICY, TARGET_PROBES, validate_metadata
from arb.m5_measured_target_recovery import recover_targets,target_seed_amounts,LOCAL_PROBES


def blocked(n, depth=1, leg_input=None):
    return {"amount":n,"status":BLOCKED,"output":None,"gross":None,
            "estimated_message_fee":None,"estimated_net":None,"net_profit_verified":False,
            "blocked_native_prefix":{"completed_legs":depth,"blocked_venue":"meteora_dlmm",
                "blocked_pool":"pool","native_reason":"blocked","blocked_leg_input":n if leg_input is None else leg_input,
                "full_route_quoted":False,**SAFE},**SAFE}


def full(n):
    return {"amount":n,"status":COMPLETE,"output":n+1,"gross":1,
            "estimated_message_fee":None,"estimated_net":None,"net_profit_verified":False,**SAFE}


class MeasuredTargetsTests(unittest.TestCase):
    def test_target_reaches_narrow_integer_window(self):
        initial=[blocked(1,leg_input=2),blocked(100,leg_input=200)]
        r=recover_targets(initial,upper=100,hops=2,
            measure=lambda n:full(n) if n==50 else blocked(n,leg_input=n*2),
            measure_leg=lambda i,n:1 if n==100 else None)
        self.assertEqual(r["policy"],TARGET_POLICY)
        self.assertEqual(r["additional_amounts"],[50])
        self.assertEqual(r["probe_selections"][0]["kind"],"MEASURED_LEG_TARGET")
        self.assertFalse(r["net_profit_verified"])

    def test_metadata_and_tamper_rejection(self):
        initial=[blocked(1),blocked(100)]
        r=recover_targets(initial,upper=100,hops=2,
            measure=lambda n:full(n) if n==50 else blocked(n),
            measure_leg=lambda i,n:2 if n==50 else None)
        meta={**r,"source_slot":1,"manifest_sha256":"hash","pricing_clock":{}}
        args=dict(upper=100,hops=2,slot=1,manifest="hash",clock={})
        self.assertEqual(validate_metadata(meta,[initial[0],full(50),initial[1]],{1,100},**args),[50])
        altered={**meta,"probe_selections":[{"amount":50,"kind":"BROAD_INTEGER_INTERVAL","target":None}]}
        with self.assertRaises(ValueError):
            validate_metadata(altered,[initial[0],full(50),initial[1]],{1,100},**args)

    def test_unknown_and_exhausted_are_not_liquidity(self):
        r=recover_targets([blocked(1),blocked(1000000)],upper=1000000,hops=2,
            measure=lambda n:blocked(n),measure_leg=lambda i,n:None)
        self.assertEqual(r["additional_amounts"],[])
        self.assertEqual(len(r["observations"]),TARGET_PROBES)
        self.assertLessEqual(len(r["local_observations"]),LOCAL_PROBES)
        self.assertEqual(len({o["amount"] for o in r["observations"]}),TARGET_PROBES)
        self.assertFalse(r["exhaustive_search"])

    def test_small_exhausted_interval(self):
        r=recover_targets([blocked(1),blocked(2)],upper=2,hops=2,
            measure=lambda n:self.fail("no integer left"),measure_leg=lambda i,n:None)
        self.assertEqual(r["stop_reason"],"NO_REMAINING_MEASURED_INTERVAL")

    def test_invalid_and_already_complete(self):
        with self.assertRaises(ValueError):
            target_seed_amounts([0])
        r=recover_targets([full(1)],upper=100,hops=2,
            measure=lambda n:self.fail("already complete"),measure_leg=lambda i,n:self.fail("already complete"))
        self.assertEqual(r["stop_reason"],"ALREADY_COMPLETE")
