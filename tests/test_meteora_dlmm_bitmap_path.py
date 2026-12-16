import random
import unittest
from arb.meteora_dlmm_bitmap_path import select_initialized_indexes


def masks(indexes, extension):
    internal = positive = negative = 0
    for i in indexes:
        if -512 <= i <= 511:
            internal |= 1 << (i + 512)
        elif i >= 512:
            positive |= 1 << (i - 512)
        else:
            negative |= 1 << (-i - 513)
    return internal, positive if extension else None, negative if extension else None


class BitmapPathTests(unittest.TestCase):
    def check_path(self, indexes, active, direction, extension, budget):
        low, high = (-6656, 6655) if extension else (-512, 511)
        source = masks(indexes, extension)
        expected = [i for i in sorted(indexes, reverse=direction)
                    if (i <= active if direction else i >= active)]
        if not expected:
            with self.assertRaisesRegex(ValueError, "no initialized"):
                select_initialized_indexes(*source, active_index=active,
                    input_is_x=direction, max_arrays=budget)
        else:
            actual = select_initialized_indexes(*source, active_index=active,
                input_is_x=direction, max_arrays=budget)
            self.assertEqual(actual, (expected[:budget], [low, high],
                "ARRAY_ACCOUNT_BUDGET" if len(expected) > budget else "BITMAP_COVERAGE_END"))

    def test_signed_boundary_and_extension_directions(self):
        indexes = {-6656, -6655, -514, -513, -512, -511, -1, 0, 1,
                   510, 511, 512, 513, 6654, 6655}
        for active in sorted(indexes):
            for direction in (True, False):
                for budget in (1, 4, 8):
                    self.check_path(indexes, active, direction, True, budget)

    def test_absent_extension_is_not_zero_extension(self):
        self.check_path({-512, 0, 511}, 0, False, False, 8)
        with self.assertRaisesRegex(ValueError, "outside"):
            select_initialized_indexes(0, None, None, active_index=512, input_is_x=True)
        self.check_path({-512, 0, 511}, 0, False, True, 8)

    def test_randomized_sparse_and_dense_equivalence(self):
        rng = random.Random(314)
        for _ in range(1200):
            extension = rng.choice([False, True])
            low, high = (-6656, 6655) if extension else (-512, 511)
            indexes = set(rng.sample(range(low, high + 1), rng.randrange(0, 250)))
            active = rng.randint(low, high)
            self.check_path(indexes, active, rng.choice([True, False]), extension,
                            rng.randint(1, 8))
        dense = set(range(-6656, 6656))
        for active in (-6656, -513, -512, 0, 511, 512, 6655):
            for direction in (True, False):
                self.check_path(dense, active, direction, True, 8)

    def test_invalid_masks_and_budget_fail_closed(self):
        cases = [(1 << 1024, None, None), (-1, None, None),
                 (1, 0, None), (1, 1 << 6144, 0), (True, None, None)]
        for case in cases:
            with self.subTest(case=case), self.assertRaises(ValueError):
                select_initialized_indexes(*case, active_index=0, input_is_x=True)
        for budget in (0, 9, True):
            with self.assertRaises(ValueError):
                select_initialized_indexes(1, None, None, active_index=0,
                                           input_is_x=True, max_arrays=budget)


if __name__ == "__main__":
    unittest.main()
