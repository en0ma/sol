import base64,unittest
from unittest.mock import patch
from types import SimpleNamespace
from arb.meteora_damm_v2_native_quote import quote_pool_account
from arb.meteora_damm_v2 import PROGRAM

class OfficialSDKOnlyTests(unittest.TestCase):
 def test_quote_uses_official_sdk_and_authenticated_pool(self):
  account={"owner":PROGRAM,"executable":False,
           "data":[base64.b64encode(b"pool").decode(),"base64"]}
  with patch("arb.meteora_damm_v2_native_quote.decode",return_value={
      "token_a_mint":"A","token_b_mint":"B"}),patch(
      "arb.meteora_damm_v2_native_quote.subprocess.run",
      return_value=SimpleNamespace(returncode=0,stdout='{"status":"OFFICIAL_METEORA_DAMM_V2_EXACT_INPUT","official_repository_revision":"5398b5c7c534de014091132da37c6478cce671a8","amount_in":1000,"amount_out":124,"amount_left":0,"actionable":false,"broadcast":false,"live_execution_approved":false}',stderr="")) as run:
   result=quote_pool_account(account,mint_in="A",amount_in=1000,
      fork_unix_timestamp=42,fork_clock_slot=70)
   self.assertEqual(result["amount_out"],124)
   self.assertEqual(result["native_pricing_engine"],"OFFICIAL_METEORA_RUST_SDK")
   self.assertTrue(run.called)
 def test_incomplete_sdk_response_is_rejected(self):
  account={"owner":PROGRAM,"executable":False,"data":[base64.b64encode(b"pool").decode(),"base64"]}
  with patch("arb.meteora_damm_v2_native_quote.decode",return_value={"token_a_mint":"A","token_b_mint":"B"}),patch(
      "arb.meteora_damm_v2_native_quote.subprocess.run",return_value=SimpleNamespace(returncode=0,stdout='{"amount_out":124}',stderr="")):
   with self.assertRaisesRegex(ValueError,"incomplete or inconsistent"):
    quote_pool_account(account,mint_in="A",amount_in=1000,fork_unix_timestamp=42,fork_clock_slot=70)
 def test_unauthenticated_pool_is_rejected(self):
  with self.assertRaises(ValueError):
   quote_pool_account({"owner":"wrong","executable":False},mint_in="A",
      amount_in=100,fork_unix_timestamp=42,fork_clock_slot=70)
class ClockScenarioTests(unittest.TestCase):
 def test_explicit_clock_slot_reaches_official_sdk_without_changing_source_identity(self):
  from arb.meteora_damm_v2_source_scenarios import scenario_envelope
  safe={"actionable":False,"broadcast":False,"live_execution_approved":False}
  f={"state_accounts_observed_slot":200,"accounts":{"p":{"owner":PROGRAM}},**safe}
  row={"venue":"meteora_damm_v2","address":"p"}
  with patch("arb.meteora_damm_v2_source_scenarios.verify"),patch(
      "arb.meteora_damm_v2_source_scenarios.extract_pool_states",return_value=[row]),patch(
      "arb.meteora_damm_v2_source_scenarios.quote_pool_account",return_value={"amount_out":123}) as sdk:
   result=scenario_envelope(f,pool="p",mint_in="A",amount_in=100,
       observed_unix=42,pricing_clock_slot=201)
   self.assertEqual(sdk.call_args.kwargs["fork_clock_slot"],201)
   self.assertEqual(result["source_slot"],200)
   self.assertFalse(result["source_clock_scenario"]["same_slot_clock_attested"])
   for invalid in (0,-1,True,2**64):
    with self.assertRaises(ValueError):
     scenario_envelope(f,pool="p",mint_in="A",amount_in=100,
        observed_unix=42,pricing_clock_slot=invalid)
 def test_execution_clock_slot_cannot_be_inferred_from_equal_seconds(self):
  from arb.meteora_dlmm_signed_event_audit import stable_execution_clock,stable_execution_timestamp
  before={"slot":12,"unix_timestamp":100}
  e={"positive_execution_clock_before":before,
     "positive_execution_clock_after":{"slot":13,"unix_timestamp":100}}
  self.assertEqual(stable_execution_timestamp(e),100)
  self.assertIsNone(stable_execution_clock(e))
  e["positive_execution_clock_after"]=before.copy()
  self.assertEqual(stable_execution_clock(e),before)

if __name__=="__main__":unittest.main()
