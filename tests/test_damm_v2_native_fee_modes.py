import base64,unittest
from unittest.mock import patch
from types import SimpleNamespace
from arb.meteora_damm_v2_native_quote import quote_pool_account
from arb.meteora_damm_v2 import PROGRAM

class OfficialSDKOnlyTests(unittest.TestCase):
 def test_quote_uses_official_sdk_and_authenticated_pool(self):
  import json
  from arb.meteora_damm_v2 import SIZE,DISC
  raw=bytearray(SIZE);raw[:8]=DISC;raw[48]=20
  for pos,value in ((424,1),(440,1000),(456,100)):
   raw[pos:pos+16]=value.to_bytes(16,"little")
  account={"owner":PROGRAM,"executable":False,
           "data":[base64.b64encode(raw).decode(),"base64"]}
  reply={"status":"OFFICIAL_METEORA_DAMM_V2_EXACT_INPUT","official_repository_revision":"5398b5c7c534de014091132da37c6478cce671a8",
         "amount_in":1000,"amount_out":124,"amount_left":0,"included_fee_input_amount":1000,
         "excluded_fee_input_amount":1000,"claiming_fee":8,"compounding_fee":0,"protocol_fee":2,
         "next_sqrt_price":"99","actionable":False,"broadcast":False,"live_execution_approved":False}
  with patch("arb.meteora_damm_v2_native_quote.decode",return_value={
      "token_a_mint":"A","token_b_mint":"B"}),patch(
      "arb.meteora_damm_v2_native_quote.subprocess.run",
      return_value=SimpleNamespace(returncode=0,stdout=json.dumps(reply),stderr="")) as run:
   result=quote_pool_account(account,mint_in="A",amount_in=1000,
      fork_unix_timestamp=42,fork_clock_slot=70)
   self.assertEqual(result["amount_out"],124)
   self.assertEqual(result["native_pricing_engine"],"OFFICIAL_METEORA_RUST_SDK")
   self.assertTrue(run.called)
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

class NativeFeeAccountingTests(unittest.TestCase):
 def test_input_fee_and_source_split(self):
  from arb.meteora_damm_v2 import SIZE,DISC
  from arb.meteora_damm_v2_native_quote import reconcile_native_fee_result
  raw=bytearray(SIZE);raw[:8]=DISC;raw[48]=20;raw[484]=2
  raw[54:56]=(5000).to_bytes(2,"little")
  raw[456:472]=(100).to_bytes(16,"little")
  r={"amount_in":1000,"amount_out":400,"included_fee_input_amount":1000,
     "excluded_fee_input_amount":900,"claiming_fee":40,"compounding_fee":40,
     "protocol_fee":20,"next_sqrt_price":"101"}
  result=reconcile_native_fee_result(bytes(raw),r,input_is_a=False)
  self.assertEqual(result["total_fee_base_units"],100)
  self.assertEqual(result["curve_input_base_units"],900)
  self.assertTrue(result["fee_on_input"])
  self.assertFalse(result["paid_fee_verified"])
  for bad in ({**r,"protocol_fee":21},{**r,"excluded_fee_input_amount":901},
              {**r,"next_sqrt_price":"0"}):
   with self.assertRaises(ValueError):
    reconcile_native_fee_result(bytes(raw),bad,input_is_a=False)

if __name__=="__main__":unittest.main()
