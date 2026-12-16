import unittest
from arb.raydium_clmm_ticks import start_tick,SIZE,initialized_tick_starts,POOL_BITMAP_OFFSET
class ClmmTickTests(unittest.TestCase):
    def test_negative_floor(self):
        self.assertEqual(start_tick(-1,10),-600)
        self.assertEqual(start_tick(-600,10),-600)
        self.assertEqual(start_tick(601,10),600)
    def test_layout_size(self):
        self.assertEqual(SIZE,8+32+4+168*60+1+115)
    def test_initialized_bitmap_skips_noninitialized_current_array(self):
        raw=bytearray(1544)
        # tick_spacing=10 -> span=600; current tick=125 -> index 0
        # Current array (bitmap bit 512) is absent. Initialized arrays: -600,-1200,+600.
        for tick_start in (-1200,-600,600):
            bit=tick_start//600+512
            byte=POOL_BITMAP_OFFSET+bit//8
            raw[byte]|=1<<(bit%8)
        self.assertEqual(initialized_tick_starts(raw,125,10,True),
                         [-600,-1200])
        self.assertEqual(initialized_tick_starts(raw,125,10,False),
                         [600])
        with self.assertRaises(ValueError):
            initialized_tick_starts(bytes(1544),125,10,True)
    def test_bitmap_default_range_fail_closed(self):
        with self.assertRaises(ValueError):
            initialized_tick_starts(bytes(1544),400000,1,True)
    def test_validation(self):
        for spacing in (0,-1,32768):
            with self.assertRaises(ValueError):start_tick(3,spacing)

    def test_official_extension_positive_negative_word_order(self):
        from arb.raydium_clmm_ticks import bitmap_bit,extended_tick_starts
        from arb.raydium_clmm_bitmap_extension_source import LENGTH,DISC
        ext=bytearray(LENGTH);ext[:8]=DISC
        # Positive array 512 starts at word zero; negative -513 is high bit.
        ext[40]=1;ext[40+14*64+63]=128;ext[40+14*64+64]=1
        ext=bytes(ext);default=bytes(128)
        self.assertTrue(bitmap_bit(default,512,ext))
        self.assertTrue(bitmap_bit(default,-513,ext))
        self.assertTrue(bitmap_bit(default,-1536,ext))
        self.assertFalse(bitmap_bit(default,-514,ext))
        self.assertEqual(extended_tick_starts(bytes(1544),ext,-30780,1,True,arrays=2),[-30780,-92160])
        with self.assertRaisesRegex(ValueError,"extension required"):
            bitmap_bit(default,-513)

    def test_directional_context_verifier_rejects_shift_and_reverse(self):
        import base64
        from unittest.mock import patch
        from solders.pubkey import Pubkey
        from arb.raydium_clmm_ticks import (PROGRAM,DISC,tick_array_pda,
            verify_captured_direction)
        from arb.source_snapshot_manifest import digest
        pool=str(Pubkey.new_unique())
        def account(raw):
            return {"owner":PROGRAM,"executable":False,
                    "data":[base64.b64encode(raw).decode(),"base64"]}
        raw=bytearray(1544)
        for start in (-600,-1200):
            bit=start//600+512
            raw[POOL_BITMAP_OFFSET+bit//8]|=1<<(bit%8)
        addresses=[tick_array_pda(pool,s) for s in (-600,-1200)]
        accounts={pool:account(raw)}
        for address,start in zip(addresses,(-600,-1200)):
            data=bytearray(SIZE);data[:8]=DISC;data[8:40]=bytes(Pubkey.from_string(pool))
            data[40:44]=start.to_bytes(4,"little",signed=True)
            accounts[address]=account(data)
        keys=list(accounts)
        fixture={"accounts":accounts,"state_account_addresses":keys,"state_account_count":len(keys),
                 "state_accounts_observed_slot":42,"state_account_manifest_sha256":digest(accounts,keys,42)}
        state={"tick_current":125,"tick_spacing":10,"token_mint_0":"A","token_mint_1":"B"}
        aux={"directional_source_policy":"CLMM_EXACT_INPUT_DIRECTION_V1",
             "tick_arrays_by_direction":{"0_to_1":addresses}}
        with patch("arb.raydium_clmm_ticks.decode",return_value=state):
            self.assertEqual(verify_captured_direction(pool,"A",aux,fixture),(None,addresses))
            with self.assertRaises(ValueError):
                verify_captured_direction(pool,"B",aux,fixture)
            with self.assertRaisesRegex(ValueError,"traversal changed"):
                verify_captured_direction(pool,"A",{**aux,"tick_arrays_by_direction":
                    {"0_to_1":addresses[::-1]}},fixture)
            raw[POOL_BITMAP_OFFSET+512//8]|=1
            accounts[pool]=account(raw)
            fixture["state_account_manifest_sha256"]=digest(accounts,keys,42)
            with self.assertRaisesRegex(ValueError,"traversal changed"):
                verify_captured_direction(pool,"A",aux,fixture)
