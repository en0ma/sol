import unittest
from unittest.mock import patch
from arb.whirlpool_preflight import verify_oracle, preflight

class PreflightTests(unittest.TestCase):
    @patch("arb.whirlpool_preflight.oracle_address",return_value="oracle")
    @patch("arb.whirlpool_preflight.call")
    def test_reject_missing_oracle(self,call,addr):
        call.return_value={"value":None}
        with self.assertRaises(ValueError):verify_oracle("rpc","pool",True)

    @patch("arb.whirlpool_preflight.verify_oracle",return_value="oracle")
    @patch("arb.whirlpool_preflight.fetch_pool",return_value={"tick_spacing":8,"fee_tier_index_seed":8})
    @patch("arb.whirlpool_preflight.inspect_swap_requirements")
    def test_missing_arrays_block(self,inspect,pool,oracle):
        inspect.return_value={"directions":{"a_to_b":{"available":False}}}
        report=preflight("rpc","pool")
        self.assertFalse(report["swap_success"])
        self.assertEqual(report["status"],"BLOCKED_TICK_ARRAYS")


class SingleOracleObservationTests(unittest.TestCase):
    def test_oracle_presence_and_identity_one_read(self):
        import base64,hashlib
        from arb.whirlpool_preflight import read_oracle_observation,PROGRAM
        raw=hashlib.sha256(b"account:Oracle").digest()[:8]
        account={"owner":PROGRAM,"executable":False,
                 "data":[base64.b64encode(raw).decode(),"base64"]}
        with patch("arb.whirlpool_preflight.oracle_address",return_value="oracle"),patch(
                "arb.whirlpool_preflight.call",return_value={"value":account}) as read:
            got=read_oracle_observation("rpc","pool",adaptive_fee=True)
            self.assertTrue(got["present"])
            self.assertEqual(got["oracle"],"oracle")
            read.assert_called_once()
        with patch("arb.whirlpool_preflight.oracle_address",return_value="oracle"),patch(
                "arb.whirlpool_preflight.call",return_value={"value":None}):
            self.assertFalse(read_oracle_observation("rpc","pool",adaptive_fee=False)["present"])
            with self.assertRaises(ValueError):
                read_oracle_observation("rpc","pool",adaptive_fee=True)
    def test_malformed_oracle_is_not_absence(self):
        from arb.whirlpool_preflight import validate_oracle_account
        for bad in ({},False,{"owner":"wrong","executable":False}):
            with self.assertRaises(ValueError):validate_oracle_account(bad,adaptive_fee=False)
