import unittest
from arb.m5_unpriced_route_recovery import recover, SAFE, COMPLETE, BLOCKED

def sample(n, depth, *, hops=3):
    full=depth==hops
    result=dict(amount=n,status=COMPLETE if full else BLOCKED,
        output=n+1 if full else None,gross=1 if full else None,
        estimated_message_fee=None,estimated_net=None,net_profit_verified=False,**SAFE)
    if not full and depth>=0:
        result["blocked_native_prefix"]=dict(completed_legs=depth,
            blocked_venue="meteora_dlmm" if depth==0 else "orca",
            blocked_pool=str(depth),native_reason="native blocked",
            blocked_leg_input=n,full_route_quoted=False,**SAFE)
    return result

class RecoveryTests(unittest.TestCase):
    def test_narrow_feasible_interval_between_distinct_blockers(self):
        def quote(n):
            return sample(n,3 if 90<=n<=110 else 0 if n<90 else 2)
        original=[quote(10),quote(1000)]
        r=recover(original,upper=1000,hops=3,measure=quote)
        self.assertEqual(r["stop_reason"],"NATIVE_ROUTE_RECOVERED")
        self.assertTrue(90<=r["additional_amounts"][0]<=110)
        self.assertEqual(original,[quote(10),quote(1000)])

    def test_all_blocked_budget_and_determinism(self):
        def quote(n): return sample(n,1)
        args=dict(upper=1000,hops=3,measure=quote,max_probes=5)
        r=recover([quote(10),quote(100)],**args)
        self.assertEqual(r,recover([quote(10),quote(100)],**args))
        self.assertEqual(len(r["observations"]),5)
        self.assertEqual(r["additional_amounts"],[])

    def test_no_clock_or_complete_does_not_probe(self):
        def forbidden(n): raise AssertionError("unexpected probe")
        for s,reason in ((sample(10,-1),"NO_MEASURED_PREFIX_OR_BOUND"),
                         (sample(10,3),"ALREADY_COMPLETE")):
            self.assertEqual(recover([s],upper=100,hops=3,measure=forbidden)["stop_reason"],reason)

    def test_reject_unsafe_or_mismatched_measurement(self):
        with self.assertRaises(ValueError):
            recover([sample(10,1)],upper=100,hops=3,measure=lambda n:sample(n+1,1))
        with self.assertRaises(ValueError):
            recover([dict(sample(10,1),broadcast=True)],upper=100,hops=3,measure=lambda n:sample(n,1))

if __name__=="__main__": unittest.main()
