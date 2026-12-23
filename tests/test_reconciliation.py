"""Offline tests for amount reconciliation."""

import unittest

from src.reconciliation import reconcile_amount


class ReconciliationTests(unittest.TestCase):
    def test_amounts(self) -> None:
        cases = [
            (75, 75, 0, True),
            (90, 60, 30, False),
            (60, 90, -30, False),
            (0, 0, 0, True),
            (0, 10, -10, False),
            (10, 0, 10, False),
        ]
        for expected, actual, difference, matched in cases:
            with self.subTest(expected=expected, actual=actual):
                result = reconcile_amount(expected, actual)
                self.assertEqual(result, {
                    "expected": expected,
                    "actual": actual,
                    "difference": difference,
                    "matched": matched,
                })
                self.assertIs(result["matched"], matched)

    def test_negative_amounts(self) -> None:
        for args in [(-1, 0), (0, -1)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                reconcile_amount(*args)

    def test_invalid_types(self) -> None:
        for value in ("42", 42.0, None, True, False):
            for args in [(value, 0), (0, value)]:
                with self.subTest(args=args), self.assertRaises(TypeError):
                    reconcile_amount(*args)
