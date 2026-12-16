import unittest
from arb.fixture_config_quote_projection import derive,quote_cpmm_only
class Tests(unittest.TestCase):
 def test_untrusted_source_refused(self):
  with self.assertRaises(ValueError):derive({},observed_unix=123)
 def test_invalid_observation_refused(self):
  for value in (True,-1,"123"):
   with self.assertRaises(ValueError):derive({},observed_unix=value)
 def test_cpmm_quote_cannot_come_from_empty_fixture(self):
  with self.assertRaises(ValueError):
   quote_cpmm_only({},observed_unix=123,leg={"venue":"raydium_cpmm","pool":"x"},amount_in=1)
 def test_partial_source_quote_never_claims_execution(self):
  import inspect
  s=inspect.getsource(derive)+inspect.getsource(quote_cpmm_only)
  self.assertIn('"full_seven_venue_pricing_verified":False',s)
  self.assertIn('"signed_execution_reconciled":False',s)
 def test_cpmm_inverse_matches_forward_and_predecessor(self):
  from arb.cpmm_creator_fee_quote import minimum_input_for_output,calculate
  # Deterministic synthetic inputs: test integer rounding, not deployed parity.
  for mode in (0,1,2):
   for index in (0,1):
    for enabled in (True,False):
     for target in (1,2,16,32,128,1024):
      args=(987654321,1234567,target,2500,500,mode,index,enabled)
      boundary=minimum_input_for_output(*args)
      gross=boundary["input_base_units"]
      out=calculate(args[0],args[1],gross,*args[3:])["estimated_output_base_units"]
      self.assertGreaterEqual(out,target)
      self.assertLess(boundary["predecessor_modeled_output_base_units"],target)
      self.assertFalse(boundary["protocol_exact_verified"])
  for bad in ((100,100,100,2500,500,0,0,True),(100,100,1,999999,2,0,0,True)):
   with self.assertRaises(ValueError):minimum_input_for_output(*bad)
 def test_cpmm_source_boundary_respects_bound_and_source_identity(self):
  from unittest.mock import patch
  from arb.fixture_config_quote_projection import source_cpmm_output_boundaries
  safe={"actionable":False,"broadcast":False,"live_execution_approved":False}
  fixture={"route_mints":["A","B","A"],"state_account_manifest_sha256":"x"*64,**safe}
  source={"venue":"raydium_cpmm","address":"p","mints":["A","B"],"snapshot_slot":42}
  row={"venue":"raydium_cpmm","address":"p","mints":["A","B"],"slot":42,
       "cpmm_effective_reserves_base_units":[1000000000,1000],"creator_fee_enabled":True,
       "native_trade_fee_ppm":2500,"native_creator_fee_ppm":500,"creator_fee_on":0}
  with patch("arb.fixture_config_quote_projection.extract_pool_states",return_value=[source]),patch(
       "arb.fixture_config_quote_projection.derive",return_value={"snapshots":[row]}):
   result=source_cpmm_output_boundaries(fixture,leg_index=0,observed_unix=100,targets=(1,16,1024),maximum_input=2000000)
   self.assertEqual([r["status"] for r in result["samples"]],["SOURCE_MODEL_ONLY","OUTSIDE_RESEARCH_INPUT_BOUND","SOURCE_MODEL_BLOCKED"])
   self.assertEqual(len(result["candidate_amounts"]),1)
   self.assertEqual(result["source_slot"],42)
   self.assertFalse(result["broadcast"])
if __name__=="__main__":unittest.main()
