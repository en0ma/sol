import unittest
from copy import deepcopy
from arb.m5_fee_conversion_source import prepare_fee_capture, bind_fee_capture, verify_fee_capture
from arb.m5_fee_conversion_paths import WSOL, SAFE
from arb.source_snapshot_manifest import digest


def leg(pool, a, b):
    return dict(venue="orca", pool=pool, input=a, output=b)


def plan(*paths):
    return {"status":"FEE_CONVERSION_TOPOLOGY_ONLY", "start_mint":"A",
            "conversion_quoted":False,"paths":[{"legs":p} for p in paths], **SAFE}


def load_leg(l):
    return [l["pool"], l["input"], l["output"], "vault-"+l["pool"]], {
        "pool":l["pool"], "venue":l["venue"], "auxiliary":{}}


class FeeSourceTests(unittest.TestCase):
    def setUp(self):
        self.path=[leg("p",WSOL,"A")]
        self.base=["signed-pool","A"]
        self.prepared=prepare_fee_capture(plan(self.path),"A",self.base,
            load_leg=load_leg,optional_addresses=lambda l:[])
        self.accounts={k:{"test":k} for k in self.prepared["combined_addresses"]}
        self.parent={"source":"READ_ONLY_MAINNET_BACKED_SURFPOOL", "route_mints":["A","B","A"],
            "state_accounts_observed_slot":42,"state_account_count":len(self.base),
            "state_account_addresses":self.base,"accounts":{k:self.accounts[k] for k in self.base},
            "state_account_manifest_sha256":digest(self.accounts,self.base,42),**SAFE}

    def bind(self):
        return bind_fee_capture(self.parent,self.prepared,self.accounts,validate_fixture=lambda f:None)

    def test_partition_leaves_signed_accounts_unchanged(self):
        before=deepcopy(self.parent)
        envelope=self.bind()
        fee=verify_fee_capture(self.parent,envelope)
        self.assertEqual(self.parent,before)
        self.assertNotIn("p",self.parent["accounts"])
        self.assertEqual(fee["route_mints"],[WSOL,"A"])
        self.assertFalse(fee["signed_atomic_simulation_verified"])

    def test_optional_absence_and_required_missing(self):
        prepared=prepare_fee_capture(plan(self.path),"A",self.base,
            load_leg=load_leg,optional_addresses=lambda l:["optional"])
        envelope=bind_fee_capture(self.parent,prepared,self.accounts,validate_fixture=lambda f:None)
        self.assertNotIn("optional",envelope["fixture"]["accounts"])
        self.accounts.pop("vault-p")
        with self.assertRaisesRegex(ValueError,"required contextual"):
            self.bind()

    def test_canonical_orca_null_arrays_are_optional_but_vault_is_not(self):
        from arb.whirlpool_ticks import CANONICAL_SWAP_ARRAY_POLICY
        def load(l):
            keys,proof=load_leg(l)
            return [*keys,"tick-a","tick-b"],{**proof,"auxiliary":{
                "orca_tick_array_policy":CANONICAL_SWAP_ARRAY_POLICY,
                "tick_arrays":["tick-a","tick-b"],"oracle":"oracle"}}
        legacy=prepare_fee_capture(plan(self.path),"A",self.base,
            load_leg=load,optional_addresses=lambda l:[])
        self.assertIn("tick-a",legacy["required_addresses"])
        prepared=prepare_fee_capture(plan(self.path),"A",self.base,
            load_leg=load,optional_addresses=lambda l:[],allow_canonical_orca_sparse=True)
        self.assertEqual(prepared["optional_addresses"],["tick-a","tick-b"])
        self.assertIn("vault-p",prepared["required_addresses"])
        self.assertIn("tick-a",prepared["combined_addresses"])
        self.assertNotIn("tick-a",prepared["required_addresses"])
        # A caller cannot supply an optional tick role that aliases a mint.
        def bad(l):
            keys,proof=load(l)
            proof["auxiliary"]["tick_arrays"]=["A"]
            return keys,proof
        blocked=prepare_fee_capture(plan(self.path),"A",self.base,
            load_leg=bad,optional_addresses=lambda l:[],allow_canonical_orca_sparse=True)
        self.assertEqual(blocked["status"],"FEE_ONLY_PATH_UNAVAILABLE")

    def test_budget_fallback_preserves_route_and_path_order(self):
        prepared=prepare_fee_capture(plan([leg("p",WSOL,"H"),leg("q","H","A")],self.path),
            "A",self.base,load_leg=load_leg,optional_addresses=lambda l:[],max_accounts=5)
        self.assertEqual(prepared["candidate_index"],1)
        self.assertEqual(len(prepared["combined_addresses"]),5)
        self.assertEqual(len(prepared["preflight_failures"]),1)

    def test_prefer_external_keeps_original_candidate_index(self):
        internal=[leg("signed-pool",WSOL,"A")]
        external=[leg("alternate",WSOL,"A")]
        sample=plan(internal,external)
        normal=prepare_fee_capture(sample,"A",self.base,load_leg=load_leg,
            optional_addresses=lambda l:[])
        alternate=prepare_fee_capture(sample,"A",self.base,load_leg=load_leg,
            optional_addresses=lambda l:[],prefer_external=True)
        self.assertEqual(normal["candidate_index"],0)
        self.assertEqual(alternate["candidate_index"],1)
        self.assertEqual(alternate["legs"],external)
        # If the external path cannot fit, retain the original path.
        fallback=prepare_fee_capture(sample,"A",self.base,load_leg=load_leg,
            optional_addresses=lambda l:[],prefer_external=True,max_accounts=4)
        self.assertEqual(fallback["candidate_index"],0)
        self.assertEqual(fallback["preflight_failures"][0]["candidate_index"],1)
        self.assertFalse(fallback["broadcast"])

    def test_tampered_union_and_slot_rejected(self):
        envelope=self.bind()
        for changes in ({"combined_manifest_sha256":"0"*64},
                        {"parent_manifest_sha256":"0"*64},
                        {"combined_requested_addresses":["A"]}):
            with self.assertRaises(ValueError):
                verify_fee_capture(self.parent,{**envelope,**changes})
        bad=deepcopy(envelope);bad["fixture"]["contextual_source_clock"]={"slot":43}
        with self.assertRaisesRegex(ValueError,"clock"):
            verify_fee_capture(self.parent,bad)

    def test_rehashed_shared_account_rejected(self):
        envelope=self.bind();fee=envelope["fixture"]
        fee["accounts"]["A"]={"tampered":True}
        fee["state_account_manifest_sha256"]=digest(fee["accounts"],fee["state_account_addresses"],42)
        with self.assertRaisesRegex(ValueError,"shared contextual"):
            verify_fee_capture(self.parent,envelope)

    def test_wrong_direction_and_repeated_pool_rejected(self):
        for path in ([leg("p","A",WSOL)], [leg("p",WSOL,"H"),leg("p","H","A")]):
            with self.assertRaises(ValueError):
                prepare_fee_capture(plan(path),"A",self.base,load_leg=load_leg,optional_addresses=lambda l:[])


class ContextualReadTests(unittest.TestCase):
    setUp=FeeSourceTests.setUp

    def read(self, fn, prepared=None):
        from arb.m5_fee_conversion_source import read_contextual_accounts
        return read_contextual_accounts(self.base,
            self.prepared if prepared is None else prepared, read_accounts=fn)

    def test_combined_read_uses_one_snapshot(self):
        calls=[]
        def rpc(keys):
            calls.append(keys)
            return {"context":{"slot":44},"value":[self.accounts[k] for k in keys]}
        keys,response,prepared=self.read(rpc)
        self.assertEqual(calls,[self.prepared["combined_addresses"]])
        self.assertEqual(response["context"]["slot"],44)
        self.assertEqual(prepared,self.prepared)

    def test_transport_or_malformed_envelope_retries_route_only(self):
        for error in (RuntimeError("RPC unavailable"),OSError("transport unavailable"),
                      {"context":{"slot":43},"value":[]}):
            with self.subTest(error=error):
                calls=[]
                def rpc(keys):
                    calls.append(keys)
                    if len(calls)==1:
                        if isinstance(error,Exception):
                            raise error
                        return error
                    return {"context":{"slot":44},"value":[{"fresh":k} for k in keys]}
                keys,response,prepared=self.read(rpc)
                self.assertEqual(calls,[self.prepared["combined_addresses"],self.base])
                self.assertEqual(keys,self.base)
                self.assertEqual(response["value"],[{"fresh":k} for k in self.base])
                self.assertEqual(prepared["status"],"FEE_ONLY_COMBINED_READ_BLOCKED")
                self.assertTrue(prepared["route_only_fallback_succeeded"])
                self.assertFalse(prepared["conversion_quoted"])

    def test_second_transport_failure_is_not_suppressed(self):
        calls=[]
        def rpc(keys):
            calls.append(keys)
            raise RuntimeError("unavailable")
        with self.assertRaisesRegex(RuntimeError,"unavailable"):
            self.read(rpc)
        self.assertEqual(len(calls),2)

    def test_malformed_fee_only_value_drops_only_optional_partition(self):
        calls=[]
        def rpc(keys):
            calls.append(keys)
            return {"context":{"slot":44},"value":["bad" if k=="p" else self.accounts[k] for k in keys]}
        keys,response,prepared=self.read(rpc)
        self.assertEqual(keys,self.base)
        self.assertEqual(response["value"],[self.accounts[k] for k in self.base])
        self.assertEqual(len(calls),1)
        self.assertEqual(prepared["status"],"FEE_ONLY_CONTEXTUAL_SOURCE_BLOCKED")

    def test_malformed_or_missing_signed_account_is_not_repaired(self):
        for bad in (None,"bad"):
            calls=[]
            def rpc(keys):
                calls.append(keys)
                return {"context":{"slot":44},"value":[bad if k=="signed-pool" else self.accounts[k] for k in keys]}
            keys,response,prepared=self.read(rpc)
            self.assertEqual(response["value"][keys.index("signed-pool")],bad)
            self.assertEqual(len(calls),1)
            self.assertEqual(prepared,self.prepared)


class PortfolioIsolationTests(unittest.TestCase):
    def test_malformed_optional_path_does_not_discard_valid_alternative(self):
        from arb.m5_fee_path_portfolio import prepare_portfolio, bind_portfolio, verify_portfolio
        from arb.m5_fee_conversion_source import read_contextual_accounts
        base=["signed-pool","A"]
        sample=plan([leg("p",WSOL,"A")],[leg("q",WSOL,"A")])
        prepared=prepare_portfolio(sample,"A",base,load_leg=load_leg,
            optional_addresses=lambda l:["optional-"+l["pool"]])
        values={k:{"test":k} for k in prepared["combined_addresses"]}
        values["optional-p"]="malformed"
        parent={"source":"READ_ONLY_MAINNET_BACKED_SURFPOOL",
            "route_mints":["A","B","A"],"state_accounts_observed_slot":42,
            "state_account_count":len(base),"state_account_addresses":base,
            "accounts":{k:values[k] for k in base},
            "state_account_manifest_sha256":digest(values,base,42),**SAFE}
        calls=[]
        def rpc(keys):
            calls.append(keys)
            return {"context":{"slot":42},"value":[values[k] for k in keys]}
        keys,response,selected=read_contextual_accounts(base,prepared,read_accounts=rpc)
        self.assertEqual(len(calls),1)
        self.assertEqual(selected,prepared)
        envelope,portfolio=bind_portfolio(parent,selected,
            dict(zip(keys,response["value"])),validate_fixture=lambda f:None)
        parent.update(fee_conversion_source=envelope,fee_conversion_portfolio=portfolio)
        self.assertEqual(envelope["candidate_index"],1)
        self.assertEqual([r["status"] for r in portfolio["contextual_outcomes"]],
            ["FEE_ONLY_CONTEXTUAL_SOURCE_BLOCKED","FEE_ONLY_CONTEXTUAL_SOURCE_CAPTURED"])
        self.assertEqual(verify_portfolio(parent,portfolio,candidate_plan=sample),[envelope])
        self.assertNotIn("optional-p",envelope["fixture"]["accounts"])

if __name__ == "__main__":
    unittest.main()
