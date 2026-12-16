import unittest
from arb.meteora_dlmm_bitmap_path import research_array_cap_scope,research_array_limit,active_research_array_cap


class ResearchArrayCapTests(unittest.TestCase):
    def test_default_and_nested_scope(self):
        self.assertIsNone(active_research_array_cap())
        self.assertEqual(research_array_limit(12),12)
        with research_array_cap_scope(8):
            self.assertEqual(research_array_limit(12),8)
            self.assertEqual(research_array_limit(3),3)
            with research_array_cap_scope():
                self.assertEqual(research_array_limit(12),12)
            self.assertEqual(research_array_limit(12),8)
        self.assertIsNone(active_research_array_cap())

    def test_fail_closed_and_restore(self):
        with self.assertRaises(ValueError):
            with research_array_cap_scope(12):
                pass
        with self.assertRaises(RuntimeError):
            with research_array_cap_scope(8):
                raise RuntimeError("test")
        self.assertEqual(research_array_limit(12),12)
        with self.assertRaises(ValueError):
            research_array_limit(13)
