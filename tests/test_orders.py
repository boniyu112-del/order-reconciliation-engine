"""Offline compatibility checks and synthetic fixtures for order tests."""

import json
import os
import subprocess
import sys
import unittest
from copy import deepcopy
from inspect import signature
from pathlib import Path
from unittest.mock import patch

from src.reconciliation import (
    _find_duplicates,
    _isolate,
    _match_orders,
    _precheck,
    _scan_source,
    _summarize,
    reconcile_amount,
    reconcile_orders,
)


def make_order(
    order_id: str = "K1", amount: int = 10, status: str = "已付款"
) -> dict[str, object]:
    """Return a new synthetic record without validation or normalization."""
    return {"order_id": order_id, "amount": amount, "status": status}


def make_order_pair() -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """Build independent sources with equal records in opposite order."""
    return (
        [make_order("K1", 100), make_order("K2", 50)],
        [make_order("K2", 50), make_order("K1", 100)],
    )


class AmountCompatibilityTests(unittest.TestCase):
    def test_public_signature(self) -> None:
        self.assertEqual(reconcile_amount.__module__, "src.reconciliation")
        self.assertEqual(
            str(signature(reconcile_amount)),
            "(expected: int, actual: int) -> dict",
        )

    def test_keyword_results_and_exact_types(self) -> None:
        for expected, actual, difference in (
            (60, 90, -30), (90, 60, 30), (75, 75, 0),
            (0, 0, 0), (0, 10, -10), (10, 0, 10),
        ):
            with self.subTest(expected=expected, actual=actual):
                result = reconcile_amount(expected=expected, actual=actual)
                self.assertIs(type(result), dict)
                self.assertEqual(result, {
                    "expected": expected,
                    "actual": actual,
                    "difference": difference,
                    "matched": difference == 0,
                })
                for key in ("expected", "actual", "difference"):
                    self.assertIs(type(result[key]), int)
                self.assertIs(result["matched"], difference == 0)

    def test_exact_errors_for_each_argument(self) -> None:
        cases = (
            (-1, ValueError, "must be non-negative"),
            ("42", TypeError, "must be an integer"),
            (42.0, TypeError, "must be an integer"),
            (None, TypeError, "must be an integer"),
            (True, TypeError, "must be an integer"),
            (False, TypeError, "must be an integer"),
        )
        for value, error, message in cases:
            for name, args in (
                ("expected", (value, 0)), ("actual", (0, value))
            ):
                with self.subTest(name=name, value=value):
                    with self.assertRaises(error) as caught:
                        reconcile_amount(*args)
                    self.assertIs(type(caught.exception), error)
                    self.assertEqual(str(caught.exception), f"{name} {message}")

    def test_expected_is_validated_first(self) -> None:
        for args, error, message in (
            ((-1, False), ValueError, "expected must be non-negative"),
            ((True, -1), TypeError, "expected must be an integer"),
            (("42", None), TypeError, "expected must be an integer"),
        ):
            with self.subTest(args=args):
                with self.assertRaises(error) as caught:
                    reconcile_amount(*args)
                self.assertIs(type(caught.exception), error)
                self.assertEqual(str(caught.exception), message)


class SyntheticFixtureTests(unittest.TestCase):
    def test_preserves_order_fields(self) -> None:
        self.assertEqual(make_order("001", 0, "待付款"), {
            "order_id": "001", "amount": 0, "status": "待付款",
        })

    def test_sources_and_calls_are_independent(self) -> None:
        a, b = make_order_pair()
        other_a, other_b = make_order_pair()
        sources = (a, b, other_a, other_b)
        self.assertEqual(len({id(side) for side in sources}), 4)
        self.assertEqual(len({id(row) for side in sources for row in side}), 8)
        self.assertEqual(a, [make_order("K1", 100), make_order("K2", 50)])
        self.assertEqual(b, a[::-1])
        a[0]["amount"] = -1
        a.pop()
        self.assertEqual(b, other_b)
        self.assertEqual(other_a, b[::-1])
        self.assertEqual(b[1]["amount"], 100)


class PrecheckTests(unittest.TestCase):
    def test_valid_sizes(self) -> None:
        for left, right in ((0, 0), (1, 9999), (10000, 0), (0, 10000),
                            (10000, 10000)):
            with self.subTest(left=left, right=right):
                self.assertIsNone(_precheck([None] * left, [None] * right))

    def test_wrong_containers(self) -> None:
        for value in ((), None, {}, "orders", 0):
            for side in ("A", "B"):
                with self.subTest(value=value, side=side):
                    args = (value, []) if side == "A" else ([], value)
                    self.assertEqual(_precheck(*args), {
                        "code": f"INVALID_INPUT_{side}",
                        "reason": f"{side} 必须为列表",
                    })

    def test_limits_and_priority(self) -> None:
        over = [None] * 10001
        for a, b, code, reason in (
            (over, [], "LIMIT_EXCEEDED_A", "A 超过 10000 条"),
            ([], over, "LIMIT_EXCEEDED_B", "B 超过 10000 条"),
            (over, over, "LIMIT_EXCEEDED_A", "A 超过 10000 条"),
            (over, (), "INVALID_INPUT_B", "B 必须为列表"),
            ((), over, "INVALID_INPUT_A", "A 必须为列表"),
            (None, (), "INVALID_INPUT_A", "A 必须为列表"),
        ):
            with self.subTest(code=code, left=type(a), right=type(b)):
                self.assertEqual(_precheck(a, b), {"code": code, "reason": reason})

    def test_no_record_access(self) -> None:
        class GuardedList(list):
            def __iter__(self):
                raise AssertionError("unexpected scan")

            def __getitem__(self, key):
                raise AssertionError("unexpected lookup")

        self.assertIsNone(_precheck(GuardedList([None]), []))
        self.assertEqual(_precheck([], GuardedList([None] * 10001)), {
            "code": "LIMIT_EXCEEDED_B", "reason": "B 超过 10000 条",
        })


class SourceScanTests(unittest.TestCase):
    def test_exact_ids_and_projection(self) -> None:
        ids = ["01", "1", "a", "A", "a b", "é", "e\u0301"]
        orders = [make_order(key, 0, "待付款") for key in ids]
        orders[0]["extra"] = ["ignored"]
        before = deepcopy(orders)
        scan = _scan_source("B", orders)
        self.assertEqual(scan.indices, {key: [i] for i, key in enumerate(ids)})
        self.assertEqual(scan.records, {
            i: make_order(key, 0, "待付款") for i, key in enumerate(ids)
        })
        self.assertIsNot(scan.records[1], orders[1])
        self.assertEqual(orders, before)
        self.assertFalse(scan.issues)
        self.assertFalse(scan.unidentified)
        self.assertFalse(scan.invalid_ids)

    def test_non_dict_and_missing_keys(self) -> None:
        for source in ("A", "B"):
            with self.subTest(source=source):
                scan = _scan_source(source, [None, {}, make_order()])
                self.assertEqual(scan.unidentified, {(source, 0), (source, 1)})
                self.assertEqual(scan.indices, {"K1": [2]})
                self.assertEqual(scan.records, {2: make_order()})
                self.assertEqual(scan.issues, [
                    {"code": code, "source": source, "indices": [index],
                     "order_id": None, "field": key, "a": None, "b": None}
                    for code, index, key in (
                        ("NOT_DICT", 0, None),
                        ("MISSING_FIELD", 1, "order_id"),
                        ("MISSING_FIELD", 1, "amount"),
                        ("MISSING_FIELD", 1, "status"),
                    )
                ])

    def test_invalid_fields(self) -> None:
        for key, code, values in (
            ("order_id", "INVALID_ID",
             (" K1", "K1 ", "", " ", "\tK1", "K1\n", 1, None, [])),
            ("amount", "INVALID_AMOUNT",
             (-1, 1.0, 1.5, "1", True, False, None, [])),
            ("status", "INVALID_STATUS", ("已支付", "已付款 ", None, 1, [])),
        ):
            for value in values:
                with self.subTest(field=key, value=value):
                    row = make_order()
                    row[key] = value
                    before = deepcopy(row)
                    scan = _scan_source("A", [row])
                    known = key != "order_id"
                    self.assertEqual(row, before)
                    self.assertEqual(scan.issues, [{
                        "code": code, "source": "A", "indices": [0],
                        "order_id": "K1" if known else None,
                        "field": key, "a": None, "b": None,
                    }])
                    self.assertEqual(scan.indices, {"K1": [0]} if known else {})
                    self.assertEqual(scan.invalid_ids, {"K1"} if known else set())
                    self.assertEqual(scan.unidentified, set() if known else {("A", 0)})
                    self.assertEqual(scan.records, {})

    def test_all_errors_on_one_row(self) -> None:
        scan = _scan_source("B", [make_order("", -1, "未知")])
        self.assertEqual([item["code"] for item in scan.issues], [
            "INVALID_ID", "INVALID_AMOUNT", "INVALID_STATUS",
        ])
        self.assertEqual(scan.unidentified, {("B", 0)})
        self.assertFalse(scan.invalid_ids)
        self.assertFalse(scan.indices)

    def test_known_id_indexed_before_other_checks(self) -> None:
        rows = [make_order(), {"order_id": "K1", "status": None},
                make_order("K1", -1), make_order("K2")]
        scan = _scan_source("A", rows)
        self.assertEqual(scan.indices, {"K1": [0, 1, 2], "K2": [3]})
        self.assertEqual(scan.invalid_ids, {"K1"})
        self.assertFalse(scan.unidentified)
        self.assertEqual(scan.records, {0: make_order(), 3: make_order("K2")})
        self.assertEqual(
            [(x["indices"], x["field"], x["code"]) for x in scan.issues],
            [([1], "amount", "MISSING_FIELD"), ([1], "status", "INVALID_STATUS"),
             ([2], "amount", "INVALID_AMOUNT")],
        )

    def test_empty_source_is_independent(self) -> None:
        first = _scan_source("A", [])
        second = _scan_source("B", [])
        self.assertEqual(first, second)
        for name in ("indices", "records", "issues", "unidentified", "invalid_ids"):
            self.assertFalse(getattr(first, name))
            self.assertIsNot(getattr(first, name), getattr(second, name))


class DuplicateTests(unittest.TestCase):
    def test_single_source_and_reverse(self) -> None:
        for source in ("A", "B"):
            with self.subTest(source=source):
                a, b = [make_order()], [make_order()]
                (a if source == "A" else b).append(make_order())
                result = _find_duplicates(_scan_source("A", a), _scan_source("B", b))
                self.assertEqual(result, ({"K1"}, [{
                    "code": "DUPLICATE_ID", "source": source,
                    "indices": [0, 1], "order_id": "K1",
                    "field": "order_id", "a": None, "b": None,
                }]))

    def test_same_ids_once_per_source(self) -> None:
        for ids in ([], ["01", "1", "A", "a"]):
            with self.subTest(ids=ids):
                rows = [make_order(key) for key in ids]
                a = _scan_source("A", rows)
                b = _scan_source("B", rows[::-1])
                self.assertEqual(_find_duplicates(a, b), (set(), []))

    def test_repeated_on_both_sides_with_invalid_amount(self) -> None:
        a = _scan_source("A", [make_order(amount=n) for n in (10, -1, 20)])
        b = _scan_source("B", [make_order(), make_order(amount=20)])
        repeated, issues = _find_duplicates(a, b)
        self.assertEqual(repeated, {"K1"})
        self.assertEqual(
            [(x["source"], x["order_id"], x["indices"]) for x in issues],
            [("A", "K1", [0, 1, 2]), ("B", "K1", [0, 1])],
        )
        self.assertEqual(len(a.issues), 1)
        self.assertEqual(a.issues[0]["code"], "INVALID_AMOUNT")
        self.assertEqual(a.issues[0]["indices"], [1])

    def test_noncontiguous_groups_and_independent_evidence(self) -> None:
        rows = [make_order(key) for key in ("x", "y", "x", "x", "y", "x")]
        before = deepcopy(rows)
        a, b = _scan_source("A", rows), _scan_source("B", [])
        scans = deepcopy((a, b))
        ids, issues = _find_duplicates(a, b)
        again = _find_duplicates(a, b)
        self.assertEqual(ids, {"x", "y"})
        self.assertEqual(len(issues), 2)
        self.assertEqual({i["order_id"]: i["indices"] for i in issues},
                         {"x": [0, 2, 3, 5], "y": [1, 4]})
        self.assertEqual(again, (ids, issues))
        ids.clear()
        issues[0]["indices"].clear()
        issues.clear()
        self.assertEqual(again, _find_duplicates(*scans))
        self.assertEqual((a, b), scans)
        self.assertEqual(rows, before)


class IsolationTests(unittest.TestCase):
    def test_t009_missing_duplicate_and_invalid(self) -> None:
        k1, k2 = make_order(), make_order("K2", 5)
        for left, right, keys_a, codes in (
            ([k1, k2], [k2], {"K1", "K2"}, []),
            ([k1, k2, k1], [k1, k2], {"K2"}, ["DUPLICATE_ID"]),
            ([make_order(amount=-1), k2], [k1, k2], {"K2"}, ["INVALID_AMOUNT"]),
        ):
            with self.subTest(codes=codes):
                result = _isolate(_scan_source("A", left), _scan_source("B", right))
                self.assertEqual(set(result.a), keys_a)
                self.assertEqual(set(result.b), {"K2"})
                self.assertEqual([x["code"] for x in result.issues], codes)
                self.assertEqual(result.isolated_ids, {"K1"} if codes else set())

    def test_both_directions_with_valid_remainder(self) -> None:
        for source in ("A", "B"):
            for bad, code in (
                ([make_order(), make_order()], "DUPLICATE_ID"),
                ([make_order(status="未知")], "INVALID_STATUS"),
                ([{"order_id": "K1", "amount": 1}], "MISSING_FIELD"),
            ):
                with self.subTest(source=source, code=code):
                    sides = {"A": [make_order()], "B": [make_order()]}
                    sides[source] = bad
                    for rows in sides.values():
                        rows.append(make_order("K2", 0, "待付款"))
                    result = _isolate(_scan_source("A", sides["A"]),
                                      _scan_source("B", sides["B"]))
                    self.assertEqual(result.isolated_ids, {"K1"})
                    expected = {("A", 0), ("B", 0)}
                    if code == "DUPLICATE_ID":
                        expected.add((source, 1))
                    self.assertEqual(result.excluded, expected)
                    self.assertEqual([i["code"] for i in result.issues], [code])
                    for side, mapped in (("A", result.a), ("B", result.b)):
                        self.assertEqual(mapped, {"K2": {
                            "index": len(sides[side]) - 1,
                            "order_id": "K2", "amount": 0, "status": "待付款",
                        }})

    def test_t016_overlap_excludes_each_position_once(self) -> None:
        a = _scan_source("A", [make_order(amount=n) for n in (10, -1, 20)])
        b = _scan_source("B", [make_order(), make_order(amount=20)])
        result = _isolate(a, b)
        self.assertEqual(result.isolated_ids, {"K1"})
        self.assertEqual(result.excluded, {
            ("A", 0), ("A", 1), ("A", 2), ("B", 0), ("B", 1),
        })
        self.assertEqual((result.a, result.b), ({}, {}))
        self.assertEqual(
            [(i["code"], i["source"], i["indices"]) for i in result.issues],
            [("INVALID_AMOUNT", "A", [1]),
             ("DUPLICATE_ID", "A", [0, 1, 2]),
             ("DUPLICATE_ID", "B", [0, 1])],
        )

    def test_unidentified_positions_do_not_infer_id(self) -> None:
        a = _scan_source("A", [make_order(" K1", -1, "未知"), None])
        b = _scan_source("B", [{}, make_order()])
        result = _isolate(a, b)
        self.assertEqual(result.unidentified, {("A", 0), ("A", 1), ("B", 0)})
        self.assertEqual(result.excluded, result.unidentified)
        self.assertFalse(result.isolated_ids)
        self.assertEqual(result.issues, a.issues + b.issues)
        self.assertEqual(result.a, {})
        self.assertEqual(result.b, {"K1": {"index": 1, **make_order()}})

    def test_exact_keys_and_no_comparison(self) -> None:
        a = _scan_source("A", [make_order(k) for k in ("01", "1", "a", "A", "01")])
        b = _scan_source("B", [make_order("1", 0, "待付款"), make_order("a", -1)])
        result = _isolate(a, b)
        self.assertEqual(result.isolated_ids, {"01", "a"})
        self.assertEqual(set(result.a), {"1", "A"})
        self.assertEqual(set(result.b), {"1"})
        self.assertCountEqual([i["code"] for i in result.issues],
                              ["INVALID_AMOUNT", "DUPLICATE_ID"])

    def test_empty_inputs(self) -> None:
        result = _isolate(_scan_source("A", []), _scan_source("B", []))
        self.assertEqual((result.a, result.b, result.issues), ({}, {}, []))
        self.assertFalse(result.excluded or result.unidentified or result.isolated_ids)

    def test_inputs_scans_and_calls_are_independent(self) -> None:
        rows = [None, make_order(), make_order(amount=-1), make_order("K2")]
        other = [make_order("K2")]
        inputs = deepcopy((rows, other))
        a, b = _scan_source("A", rows), _scan_source("B", other)
        scans = deepcopy((a, b))
        first = _isolate(a, b)
        second = _isolate(a, b)
        snapshot = deepcopy(second)
        self.assertEqual(first, second)
        first.a["K2"]["amount"] = -1
        first.b["K2"].clear()
        first.isolated_ids.clear()
        first.unidentified.clear()
        first.excluded.clear()
        for issue in first.issues:
            issue["indices"].clear()
            issue.clear()
        first.issues.clear()
        self.assertEqual(second, snapshot)
        self.assertEqual((a, b), scans)
        self.assertEqual((rows, other), inputs)


def _eligible(left: list[object], right: list[object]):
    return _isolate(_scan_source("A", left), _scan_source("B", right))


class MatchingTests(unittest.TestCase):
    def test_equal_and_isolated_orders(self) -> None:
        a, b = make_order_pair()
        self.assertEqual(_match_orders(_eligible(a, b)), [])
        a.extend([make_order("K1"), make_order("K3", -1)])
        b.append(make_order("K3", 20, "待付款"))
        self.assertEqual(_match_orders(_eligible(a, b)), [])

    def test_bidirectional_missing_evidence(self) -> None:
        pair = _eligible([make_order("K1", 30)], [make_order("K2", 20)])
        self.assertEqual(_match_orders(pair), [
            {"code": "MISSING_ORDER", "source": "B", "indices": [],
             "order_id": "K1", "field": None,
             "a": {"index": 0, "amount": 30, "status": "已付款"}, "b": None},
            {"code": "MISSING_ORDER", "source": "A", "indices": [],
             "order_id": "K2", "field": None, "a": None,
             "b": {"index": 0, "amount": 20, "status": "已付款"}},
        ])

    def test_missing_zero_only_reports_absence(self) -> None:
        rows = [make_order(amount=0)]
        for left, right, missing in (([], rows, "A"), (rows, [], "B")):
            with self.subTest(missing=missing):
                issue, = _match_orders(_eligible(left, right))
                self.assertEqual(issue["code"], "MISSING_ORDER")
                self.assertEqual(issue["source"], missing)
                self.assertIsNone(issue[missing.lower()])

    def test_independent_field_comparisons(self) -> None:
        for amount, status, code, key in (
            (90, "已付款", "AMOUNT_MISMATCH", "amount"),
            (100, "待付款", "STATUS_MISMATCH", "status"),
        ):
            with self.subTest(code=code):
                pair = _eligible([make_order(amount=100)], [make_order("K1", amount, status)])
                issue, = _match_orders(pair)
                self.assertEqual((issue["code"], issue["field"]), (code, key))
                self.assertEqual(issue["a"][key], pair.a["K1"][key])
                self.assertEqual(issue["b"][key], pair.b["K1"][key])

    def test_two_problems_have_independent_original_evidence(self) -> None:
        a = [make_order("K2", 5), make_order()]
        b = [make_order("K1", 20, "待付款"), make_order("K2", 5)]
        original = deepcopy((a, b))
        pair = _eligible(a, b)
        snapshot = deepcopy(pair)
        issues = _match_orders(pair)
        self.assertEqual(issues, [
            {"code": code, "source": None, "indices": [], "order_id": "K1",
             "field": key, "a": {"index": 1, "amount": 10, "status": "已付款"},
             "b": {"index": 0, "amount": 20, "status": "待付款"}}
            for code, key in (("AMOUNT_MISMATCH", "amount"),
                              ("STATUS_MISMATCH", "status"))
        ])
        issues[0]["a"].clear()
        self.assertEqual(issues[1]["a"]["amount"], 10)
        self.assertEqual(pair, snapshot)
        self.assertEqual((a, b), original)


class SummaryTests(unittest.TestCase):
    def _check(self, left, right, amounts, quantities, problems, excluded=(0, 0),
               isolated=(), complete=True):
        inputs = deepcopy((left, right))
        pair = _eligible(left, right)
        before = deepcopy(pair)
        result = _summarize(pair)
        counts = dict.fromkeys((
            "NOT_DICT", "MISSING_FIELD", "INVALID_ID", "INVALID_AMOUNT",
            "INVALID_STATUS", "DUPLICATE_ID", "MISSING_ORDER",
            "AMOUNT_MISMATCH", "STATUS_MISMATCH",
        ), 0)
        counts.update(problems)
        self.assertEqual(result.summary, {
            "total_a": amounts[0], "total_b": amounts[1],
            "net_difference": amounts[2], "absolute_difference": amounts[3],
            "included_orders": quantities[0], "issue_orders": quantities[1],
            "unidentified_records": quantities[2], "problem_counts": counts,
        })
        self.assertEqual(result.scope, {
            "input_a": len(left), "input_b": len(right),
            "excluded_a": excluded[0], "excluded_b": excluded[1],
            "isolated_ids": list(isolated),
        })
        self.assertIs(result.complete, complete)
        stats = result.summary
        self.assertEqual(stats["net_difference"], stats["total_a"] - stats["total_b"])
        self.assertGreaterEqual(stats["absolute_difference"], abs(stats["net_difference"]))
        self.assertEqual(sum(counts.values()), len(result.issues))
        self.assertCountEqual(
            [i["code"] for i in result.issues],
            [code for code, n in counts.items() for _ in range(n)],
        )
        self.assertEqual(pair, before)
        self.assertEqual((left, right), inputs)
        return result

    def test_balanced_and_empty(self) -> None:
        a, b = make_order_pair()
        self._check(a, b, (150, 150, 0, 0), (2, 0, 0), {})
        self._check([], [], (0, 0, 0, 0), (0, 0, 0), {})

    def test_signed_and_cancelling_differences(self) -> None:
        for a, b, net in ((100, 90, 10), (90, 100, -10)):
            with self.subTest(net=net):
                self._check([make_order(amount=a)], [make_order(amount=b)],
                            (a, b, net, 10), (1, 1, 0), {"AMOUNT_MISMATCH": 1})
        self._check([make_order("K1", 100), make_order("K2", 50)],
                    [make_order("K1", 90), make_order("K2", 60)],
                    (150, 150, 0, 20), (2, 2, 0), {"AMOUNT_MISMATCH": 2})

    def test_status_and_two_issues_one_order(self) -> None:
        self._check([make_order()], [make_order("K1", 10, "待付款")],
                    (10, 10, 0, 0), (1, 1, 0), {"STATUS_MISMATCH": 1})
        self._check([make_order(), make_order("K2", 5)],
                    [make_order("K1", 20, "待付款"), make_order("K2", 5)],
                    (15, 25, -10, 10), (2, 1, 0),
                    {"AMOUNT_MISMATCH": 1, "STATUS_MISMATCH": 1})

    def test_missing_and_zero(self) -> None:
        self._check([make_order("K1", 30)], [make_order("K2", 20)],
                    (30, 20, 10, 50), (2, 2, 0), {"MISSING_ORDER": 2})
        self._check([], [make_order(amount=0)], (0, 0, 0, 0),
                    (1, 1, 0), {"MISSING_ORDER": 1})

    def test_t009_scope(self) -> None:
        x, y = make_order(), make_order("K2", 5)
        self._check([x, y], [y], (15, 5, 10, 10), (2, 1, 0), {"MISSING_ORDER": 1})
        for rows, code, excluded in (
            ([x, y, x], "DUPLICATE_ID", (2, 1)),
            ([make_order(amount=-1), y], "INVALID_AMOUNT", (1, 1)),
        ):
            with self.subTest(code=code):
                self._check(rows, [x, y], (5, 5, 0, 0), (1, 1, 0),
                            {code: 1}, excluded, ("K1",), False)

    def test_all_isolated(self) -> None:
        self._check([make_order(amount=n) for n in (10, -1, 20)],
                    [make_order(), make_order(amount=20)],
                    (0, 0, 0, 0), (0, 1, 0),
                    {"DUPLICATE_ID": 2, "INVALID_AMOUNT": 1},
                    (3, 2), ("K1",), False)

    def test_unidentified_only(self) -> None:
        self._check([None, {}, make_order(amount=5)], [make_order(amount=5)],
                    (5, 5, 0, 0), (1, 0, 2),
                    {"NOT_DICT": 1, "MISSING_FIELD": 3}, (2, 0), (), False)

    def test_mixed_all_categories_and_independence(self) -> None:
        a = [None, {}, make_order("", -1, "未知"), make_order("Z"),
             make_order("Z"), make_order("X", 30), make_order("Y", 0)]
        b = [make_order("Z"), make_order("B", -1), make_order("X", 20, "待付款")]
        result = self._check(
            a, b, (30, 20, 10, 10), (2, 4, 3),
            {"NOT_DICT": 1, "MISSING_FIELD": 3, "INVALID_ID": 1,
             "INVALID_AMOUNT": 2, "INVALID_STATUS": 1, "DUPLICATE_ID": 1,
             "MISSING_ORDER": 1, "AMOUNT_MISMATCH": 1, "STATUS_MISMATCH": 1},
            (5, 2), ("B", "Z"), False,
        )
        pair = _eligible(a, b)
        other = _summarize(pair)
        other.issues[0]["indices"].clear()
        other.summary["problem_counts"].clear()
        other.scope["isolated_ids"].clear()
        self.assertEqual(_summarize(pair), result)


class PublicTests(unittest.TestCase):
    def _call(self, a, b, status, complete):
        original = deepcopy((a, b))
        result = reconcile_orders(orders_a=a, orders_b=b)
        self.assertEqual((a, b), original)
        self.assertEqual(set(result), {
            "schema_version", "status", "complete", "summary", "scope",
            "issues", "error",
        })
        self.assertEqual(result["schema_version"], "1.1")
        self.assertEqual(result["status"], status)
        self.assertIs(result["complete"], complete)
        if status != "ERROR":
            self.assertIsNone(result["error"])
            self.assertEqual(bool(result["issues"]), status == "ISSUES")
            self.assertEqual(len(result["summary"]["problem_counts"]), 9)
        return result

    def test_balanced_and_empty(self) -> None:
        for (a, b), total in ((make_order_pair(), 150), (([], []), 0)):
            with self.subTest(total=total):
                s = self._call(a, b, "PASS", True)["summary"]
                self.assertEqual((s["total_a"], s["total_b"]), (total, total))
                self.assertEqual((s["net_difference"], s["absolute_difference"],
                                  s["issue_orders"]), (0, 0, 0))

    def test_precheck_errors(self) -> None:
        over = [None] * 10001
        for a, b, code, reason in (
            ((), [], "INVALID_INPUT_A", "A 必须为列表"),
            (over, (), "INVALID_INPUT_B", "B 必须为列表"),
            (over, over, "LIMIT_EXCEEDED_A", "A 超过 10000 条"),
            ([], over, "LIMIT_EXCEEDED_B", "B 超过 10000 条"),
        ):
            with self.subTest(code=code):
                result = self._call(a, b, "ERROR", False)
                self.assertEqual(result["error"], {"code": code, "reason": reason})
                self.assertIsNone(result["summary"])
                self.assertIsNone(result["scope"])
                self.assertEqual(result["issues"], [])

    def test_field_errors_and_strict_ids(self) -> None:
        rows = [make_order(k, 0) for k in ("01", "1", "a", "A")]
        result = self._call(rows, deepcopy(rows), "PASS", True)
        self.assertEqual(result["summary"]["included_orders"], 4)
        for key, code, values in (
            ("order_id", "INVALID_ID", ("", " K1", "K1 ", 1, None)),
            ("amount", "INVALID_AMOUNT", (-1, 1.0, 1.5, "1", True, False, None)),
            ("status", "INVALID_STATUS", ("X", "已支付", "已付款 ", None)),
        ):
            for value in values:
                with self.subTest(key=key, value=value):
                    row = make_order()
                    row[key] = value
                    result = self._call([row], [], "ISSUES", False)
                    issue, = result["issues"]
                    self.assertEqual((issue["code"], issue["source"],
                                      issue["indices"], issue["field"]),
                                     (code, "A", [0], key))
                    self.assertEqual(result["summary"]["unidentified_records"],
                                     int(key == "order_id"))
                    paired = self._call([row], [make_order()], "ISSUES", False)
                    codes = [i["code"] for i in paired["issues"]]
                    self.assertEqual(codes, ["MISSING_ORDER", code]
                                     if key == "order_id" else [code])

    def test_repeat_and_reverse(self) -> None:
        for side in ("A", "B"):
            with self.subTest(side=side):
                a, b = [make_order()], [make_order()]
                (a if side == "A" else b).append(make_order())
                result = self._call(a, b, "ISSUES", False)
                issue, = result["issues"]
                self.assertEqual((issue["code"], issue["source"], issue["indices"]),
                                 ("DUPLICATE_ID", side, [0, 1]))
                self.assertEqual(result["summary"]["included_orders"], 0)

    def test_comparison_cases(self) -> None:
        x, y = make_order("K1", 100), make_order("K2", 50)
        amount, status = "AMOUNT_MISMATCH", "STATUS_MISMATCH"
        missing = "MISSING_ORDER"
        for a, b, codes, net, absolute, count in (
            ([make_order("K1", 30)], [make_order("K2", 20)],
             [missing, missing], 10, 50, 2),
            ([make_order(amount=0)], [], [missing], 0, 0, 1),
            ([x], [make_order(amount=90)], [amount], 10, 10, 1),
            ([make_order()], [make_order("K1", 10, "待付款")], [status], 0, 0, 1),
            ([x, y], [make_order("K1", 90), make_order("K2", 60)],
             [amount, amount], 0, 20, 2),
            ([make_order(), make_order("K2", 5)],
             [make_order("K1", 20, "待付款"), make_order("K2", 5)],
             [amount, status], -10, 10, 1),
        ):
            with self.subTest(codes=codes, net=net):
                result = self._call(a, b, "ISSUES", True)
                self.assertEqual([i["code"] for i in result["issues"]], codes)
                s = result["summary"]
                self.assertEqual((s["net_difference"], s["absolute_difference"],
                                  s["issue_orders"]), (net, absolute, count))

    def test_scope_and_exclusions(self) -> None:
        x, y = make_order(), make_order("K2", 5)
        for a, b, code, total, complete in (
            ([x, y], [y], "MISSING_ORDER", 15, True),
            ([x, y, x], [x, y], "DUPLICATE_ID", 5, False),
            ([make_order(amount=-1), y], [x, y], "INVALID_AMOUNT", 5, False),
        ):
            with self.subTest(code=code):
                result = self._call(a, b, "ISSUES", complete)
                self.assertEqual([i["code"] for i in result["issues"]], [code])
                s = result["summary"]
                self.assertEqual((s["total_a"], s["total_b"]), (total, 5))

    def test_multiple_errors_and_full_isolation(self) -> None:
        x = make_order(amount=5)
        result = self._call([None, {}, x], [x], "ISSUES", False)
        s = result["summary"]
        self.assertEqual((s["unidentified_records"], s["issue_orders"],
                          s["total_a"], s["total_b"]), (2, 0, 5, 5))
        self.assertEqual([i["code"] for i in result["issues"]],
                         ["NOT_DICT"] + ["MISSING_FIELD"] * 3)
        result = self._call([make_order("", -1, "未知")], [], "ISSUES", False)
        self.assertEqual([i["code"] for i in result["issues"]],
                         ["INVALID_ID", "INVALID_AMOUNT", "INVALID_STATUS"])
        self.assertEqual(result["summary"]["unidentified_records"], 1)
        result = self._call([make_order(amount=n) for n in (10, -1, 20)],
                            [make_order(), make_order(amount=20)], "ISSUES", False)
        self.assertEqual([i["code"] for i in result["issues"]],
                         ["INVALID_AMOUNT", "DUPLICATE_ID", "DUPLICATE_ID"])
        s = result["summary"]
        self.assertEqual((s["issue_orders"], s["included_orders"],
                          s["total_a"], s["total_b"]), (1, 0, 0, 0))


class FailureTests(unittest.TestCase):
    def test_failure_after_differences_then_recovery(self) -> None:
        left, right = [make_order()], [make_order("K1", 10, "待付款")]
        normal = reconcile_orders(left, right)
        self.assertEqual(normal["status"], "ISSUES")
        observed = []

        def fail_after_matching(pair):
            partial = _summarize(pair)
            observed.extend(item["code"] for item in partial.issues)
            raise RuntimeError("SYNTHETIC_PRIVATE_MARKER")

        with patch("src.reconciliation._summarize", side_effect=fail_after_matching):
            failed = reconcile_orders(left, right)
        self.assertEqual(observed, ["STATUS_MISMATCH"])
        self.assertEqual(failed, {
            "schema_version": "1.1", "status": "ERROR", "complete": False,
            "summary": None, "scope": None, "issues": [],
            "error": {"code": "EXECUTION_FAILED", "reason": "本地对账执行失败"},
        })
        self.assertNotIn("SYNTHETIC_PRIVATE_MARKER", repr(failed))
        self.assertEqual(reconcile_orders(left, right), normal)

    def test_exit_and_interrupt_propagate(self) -> None:
        for signal in (SystemExit, KeyboardInterrupt):
            with self.subTest(signal=signal):
                with patch("src.reconciliation._summarize", side_effect=signal):
                    with self.assertRaises(signal):
                        reconcile_orders([], [])

    def test_precheck_stops_before_scan(self) -> None:
        with patch("src.reconciliation._scan_source") as scan:
            failed = reconcile_orders(None, [])
            scan.assert_not_called()
        self.assertEqual(failed["error"]["code"], "INVALID_INPUT_A")


# Frozen SPEC sections 6.1–6.3. Keep these fixtures independent of production code.
_SPEC_PASS = """{
  "schema_version": "1.1",
  "status": "PASS",
  "complete": true,
  "summary": {
    "total_a": 0,
    "total_b": 0,
    "net_difference": 0,
    "absolute_difference": 0,
    "included_orders": 0,
    "issue_orders": 0,
    "unidentified_records": 0,
    "problem_counts": {
      "NOT_DICT": 0,
      "MISSING_FIELD": 0,
      "INVALID_ID": 0,
      "INVALID_AMOUNT": 0,
      "INVALID_STATUS": 0,
      "DUPLICATE_ID": 0,
      "MISSING_ORDER": 0,
      "AMOUNT_MISMATCH": 0,
      "STATUS_MISMATCH": 0
    }
  },
  "scope": {
    "input_a": 0,
    "input_b": 0,
    "excluded_a": 0,
    "excluded_b": 0,
    "isolated_ids": []
  },
  "issues": [],
  "error": null
}"""

_SPEC_ISSUES = """{
  "schema_version": "1.1",
  "status": "ISSUES",
  "complete": false,
  "summary": {
    "total_a": 5,
    "total_b": 5,
    "net_difference": 0,
    "absolute_difference": 0,
    "included_orders": 1,
    "issue_orders": 1,
    "unidentified_records": 0,
    "problem_counts": {
      "NOT_DICT": 0,
      "MISSING_FIELD": 0,
      "INVALID_ID": 0,
      "INVALID_AMOUNT": 1,
      "INVALID_STATUS": 0,
      "DUPLICATE_ID": 0,
      "MISSING_ORDER": 0,
      "AMOUNT_MISMATCH": 0,
      "STATUS_MISMATCH": 0
    }
  },
  "scope": {
    "input_a": 2,
    "input_b": 2,
    "excluded_a": 1,
    "excluded_b": 1,
    "isolated_ids": [
      "K1"
    ]
  },
  "issues": [
    {
      "code": "INVALID_AMOUNT",
      "source": "A",
      "indices": [
        0
      ],
      "order_id": "K1",
      "field": "amount",
      "a": null,
      "b": null
    }
  ],
  "error": null
}"""

_SPEC_ERROR = """{
  "schema_version": "1.1",
  "status": "ERROR",
  "complete": false,
  "summary": null,
  "scope": null,
  "issues": [],
  "error": {
    "code": "EXECUTION_FAILED",
    "reason": "本地对账执行失败"
  }
}"""


class ContractTests(unittest.TestCase):
    def _assert_exact(self, actual, expected, path="$"):
        self.assertIs(type(actual), type(expected), path)
        if isinstance(expected, dict):
            self.assertEqual(set(actual), set(expected), path)
            for key, value in expected.items():
                self._assert_exact(actual[key], value, f"{path}.{key}")
        elif isinstance(expected, list):
            self.assertEqual(len(actual), len(expected), path)
            for index, value in enumerate(expected):
                self._assert_exact(actual[index], value, f"{path}[{index}]")
        else:
            self.assertEqual(actual, expected, path)

    def _check_json(self, result, expected):
        self._assert_exact(result, expected)
        encoded = json.dumps(result, ensure_ascii=False, allow_nan=False)
        self._assert_exact(json.loads(encoded), expected)

    def test_frozen_examples(self) -> None:
        k2 = make_order("K2", 5)
        with patch("src.reconciliation._summarize", side_effect=RuntimeError):
            failure = reconcile_orders([make_order()], [make_order("K1", 10, "待付款")])
        for result, fixture in (
            (reconcile_orders([], []), _SPEC_PASS),
            (reconcile_orders([make_order(amount=-1), k2], [make_order(), k2]),
             _SPEC_ISSUES),
            (failure, _SPEC_ERROR),
        ):
            expected = json.loads(fixture)
            with self.subTest(status=expected["status"]):
                self._check_json(result, expected)

    def test_balanced_nonempty_and_comparison_evidence(self) -> None:
        expected = json.loads(_SPEC_PASS)
        expected["scope"].update(input_a=2, input_b=2)
        expected["summary"].update(total_a=150, total_b=150, included_orders=2)
        self._check_json(reconcile_orders(*make_order_pair()), expected)

        expected["status"] = "ISSUES"
        expected["summary"].update(total_a=15, total_b=25, net_difference=-10,
                                   absolute_difference=10, issue_orders=1)
        expected["summary"]["problem_counts"].update(
            AMOUNT_MISMATCH=1, STATUS_MISMATCH=1,
        )
        expected["issues"] = [
            {"code": code, "source": None, "indices": [], "order_id": "K1",
             "field": key, "a": {"index": 0, "amount": 10, "status": "已付款"},
             "b": {"index": 0, "amount": 20, "status": "待付款"}}
            for code, key in (("AMOUNT_MISMATCH", "amount"),
                              ("STATUS_MISMATCH", "status"))
        ]
        other = make_order("K2", 5)
        result = reconcile_orders([make_order(), other],
                                  [make_order("K1", 20, "待付款"), other])
        self._check_json(result, expected)


class DeterminismTests(unittest.TestCase):
    @staticmethod
    def _sample():
        return (
            [make_order("z"), {}, make_order("A"), make_order("z"),
             make_order("01"), make_order("A"), {}, make_order("b", -1)],
            [make_order("A"), make_order("01", 20, "待付款"), make_order("A"),
             {}, make_order("1"), None],
        )

    def test_order_repetition_and_no_connections(self) -> None:
        inputs = self._sample()
        original = deepcopy(inputs)
        blocked = AssertionError("network access")
        with (patch("socket.socket.connect", side_effect=blocked) as connect,
              patch("socket.socket.connect_ex", side_effect=blocked) as connect_ex,
              patch("socket.create_connection", side_effect=blocked) as create,
              patch("socket.getaddrinfo", side_effect=blocked) as resolve):
            first = reconcile_orders(*inputs)
            second = reconcile_orders(*inputs)
            for guard in (connect, connect_ex, create, resolve):
                guard.assert_not_called()
        self.assertEqual(inputs, original)
        self.assertEqual(first, second)
        self.assertEqual(first["scope"]["isolated_ids"], ["A", "b", "z"])
        self.assertEqual(
            [(i["order_id"], i["code"], i["source"], i["indices"], i["field"])
             for i in first["issues"]],
            [
                ("01", "AMOUNT_MISMATCH", None, [], "amount"),
                ("01", "STATUS_MISMATCH", None, [], "status"),
                ("1", "MISSING_ORDER", "A", [], None),
                ("A", "DUPLICATE_ID", "A", [2, 5], "order_id"),
                ("A", "DUPLICATE_ID", "B", [0, 2], "order_id"),
                ("b", "INVALID_AMOUNT", "A", [7], "amount"),
                ("z", "DUPLICATE_ID", "A", [0, 3], "order_id"),
                (None, "NOT_DICT", "B", [5], None),
            ] + [
                (None, "MISSING_FIELD", source, [index], key)
                for source, index in (("A", 1), ("A", 6), ("B", 3))
                for key in ("order_id", "amount", "status")
            ],
        )
        first["issues"][0]["a"].clear()
        first["scope"]["isolated_ids"].clear()
        first["summary"]["problem_counts"].clear()
        self.assertEqual(second, reconcile_orders(*inputs))
        self.assertEqual(inputs, original)

    def test_two_hash_seeds(self) -> None:
        inputs = self._sample()
        expected = reconcile_orders(*inputs)
        program = (
            "import json, sys\n"
            "from src.reconciliation import reconcile_orders\n"
            "result = reconcile_orders(*json.load(sys.stdin))\n"
            "print(json.dumps([hash('order-test'), result]))\n"
        )
        hashes = set()
        for seed in ("17", "953"):
            with self.subTest(seed=seed):
                env = {"PYTHONHASHSEED": seed, "PYTHONNOUSERSITE": "1"}
                if os.name == "nt":
                    env["SystemRoot"] = os.environ["SystemRoot"]
                process = subprocess.run(
                    [sys.executable, "-B", "-c", program],
                    cwd=Path(__file__).resolve().parents[1],
                    env=env, input=json.dumps(inputs), text=True,
                    capture_output=True, check=True, timeout=30,
                )
                fingerprint, result = json.loads(process.stdout)
                hashes.add(fingerprint)
                self.assertEqual(result, expected)
        self.assertEqual(len(hashes), 2)

    def test_t015_missing_field_order(self) -> None:
        x = make_order(amount=5)
        result = reconcile_orders([None, {}, x], [x])
        self.assertEqual([i["field"] for i in result["issues"]],
                         [None, "order_id", "amount", "status"])


class PublicCapacityTests(unittest.TestCase):
    def test_accepted_sizes_and_exact_business_results(self) -> None:
        rows = [make_order(f"K{i}", 1) for i in range(10000)]
        for left, right in (
            (0, 0), (1, 0), (0, 1), (9999, 0), (0, 9999),
            (10000, 0), (0, 10000), (10000, 10000),
        ):
            with self.subTest(left=left, right=right):
                result = reconcile_orders(rows[:left], [r.copy() for r in rows[:right]])
                missing = abs(left - right)
                self.assertEqual(result["status"], "ISSUES" if missing else "PASS")
                self.assertIs(result["complete"], True)
                self.assertIsNone(result["error"])
                self.assertEqual(result["scope"], {
                    "input_a": left, "input_b": right, "excluded_a": 0,
                    "excluded_b": 0, "isolated_ids": [],
                })
                summary = result["summary"]
                self.assertEqual((summary["total_a"], summary["total_b"]),
                                 (left, right))
                self.assertEqual(summary["included_orders"], max(left, right))
                self.assertEqual(summary["net_difference"], left - right)
                self.assertEqual(summary["absolute_difference"], missing)
                self.assertEqual(summary["issue_orders"], missing)
                self.assertEqual(summary["problem_counts"]["MISSING_ORDER"], missing)
                self.assertEqual(len(result["issues"]), missing)
                self.assertTrue(all(
                    item["code"] == "MISSING_ORDER"
                    and item["source"] == ("B" if left > right else "A")
                    for item in result["issues"]
                ))

    def test_rejections_stop_before_scan(self) -> None:
        over = [make_order(f"K{i}") for i in range(10001)]
        invalid = [None] * 10001
        for name, left, right, code, reason in (
            ("A", over, [], "LIMIT_EXCEEDED_A", "A 超过 10000 条"),
            ("B", [], over, "LIMIT_EXCEEDED_B", "B 超过 10000 条"),
            ("both", over, over, "LIMIT_EXCEEDED_A", "A 超过 10000 条"),
            ("bad rows A", invalid, [], "LIMIT_EXCEEDED_A", "A 超过 10000 条"),
            ("bad rows B", [], invalid, "LIMIT_EXCEEDED_B", "B 超过 10000 条"),
            ("tuple A", (), [], "INVALID_INPUT_A", "A 必须为列表"),
            ("tuple B", [], (), "INVALID_INPUT_B", "B 必须为列表"),
            ("both types", None, (), "INVALID_INPUT_A", "A 必须为列表"),
            ("type first B", over, (), "INVALID_INPUT_B", "B 必须为列表"),
            ("type first A", (), over, "INVALID_INPUT_A", "A 必须为列表"),
        ):
            with self.subTest(case=name):
                with patch("src.reconciliation._scan_source") as scan:
                    result = reconcile_orders(left, right)
                    scan.assert_not_called()
                self.assertIs(result["complete"], False)
                self.assertEqual(result, {
                    "schema_version": "1.1", "status": "ERROR", "complete": False,
                    "summary": None, "scope": None, "issues": [],
                    "error": {"code": code, "reason": reason},
                })


class NativeFieldTests(unittest.TestCase):
    def test_overloaded_subtraction_cannot_change_totals(self) -> None:
        class Units(int):
            def __sub__(self, other):
                return 0

        result = reconcile_orders([make_order(amount=Units(10))], [make_order(amount=3)])
        self.assertEqual(result["status"], "ISSUES")
        s = result["summary"]
        self.assertEqual((s["total_a"], s["total_b"]), (10, 3))
        self.assertEqual((s["net_difference"], s["absolute_difference"]), (7, 7))
        self.assertEqual(s["net_difference"], s["total_a"] - s["total_b"])
        self.assertIs(type(result["issues"][0]["a"]["amount"]), int)

    def test_native_integer_before_validation_comparison_and_arithmetic(self) -> None:
        class TrickyInt(int):
            def unexpected(self, *args):
                raise AssertionError("subclass operation invoked")

            __int__ = __index__ = __bool__ = unexpected
            __lt__ = __le__ = __gt__ = __ge__ = __eq__ = __ne__ = unexpected
            __add__ = __radd__ = __sub__ = __rsub__ = __abs__ = unexpected

        for left, right in ((0, 0), (10, 3), (3, 10), (MAX_AMOUNT, 0)):
            with self.subTest(left=left, right=right):
                result = reconcile_orders(
                    [make_order(amount=TrickyInt(left))],
                    [make_order(amount=TrickyInt(right))],
                )
                self.assertEqual(result["status"], "PASS" if left == right else "ISSUES")
                s = result["summary"]
                for key, expected in (
                    ("total_a", left), ("total_b", right),
                    ("net_difference", left - right),
                    ("absolute_difference", abs(left - right)),
                ):
                    self.assertIs(type(s[key]), int)
                    self.assertEqual(s[key], expected)
                self.assertEqual(s["net_difference"], s["total_a"] - s["total_b"])
                for issue in result["issues"]:
                    for side in ("a", "b"):
                        self.assertIs(type(issue[side]["amount"]), int)
        for high in (MAX_AMOUNT + 1, 10**50):
            with self.subTest(high=high):
                result = reconcile_orders(
                    [make_order(amount=TrickyInt(high))],
                    [make_order(amount=TrickyInt(0))],
                )
                self.assertEqual(result["status"], "ISSUES")
                self.assertIs(result["complete"], False)
                self.assertEqual(result["scope"], dict(
                    input_a=1, input_b=1, excluded_a=1, excluded_b=1,
                    isolated_ids=["K1"]))
                self.assertEqual(result["issues"], [dict(
                    code="INVALID_AMOUNT", source="A", indices=[0],
                    field="amount", order_id="K1", a=None, b=None)])
                summary = result["summary"]
                self.assertEqual(summary["issue_orders"], 1)
                self.assertEqual(summary["problem_counts"]["INVALID_AMOUNT"], 1)
                for key in ("total_a", "total_b", "net_difference",
                            "absolute_difference", "included_orders"):
                    self.assertIs(type(summary[key]), int)
                    self.assertEqual(summary[key], 0)
        bad = reconcile_orders([make_order(amount=TrickyInt(-1))], [])
        self.assertEqual(bad["status"], "ISSUES")
        self.assertEqual([i["code"] for i in bad["issues"]], ["INVALID_AMOUNT"])

    def test_unhashable_id_and_duplicate(self) -> None:
        class NoHash(str):
            __hash__ = None

        row = make_order(NoHash("01"))
        self.assertEqual(reconcile_orders([row], [make_order("01")])["status"], "PASS")
        result = reconcile_orders([row, make_order("01")], [])
        self.assertEqual(result["scope"]["isolated_ids"], ["01"])
        self.assertIs(type(result["scope"]["isolated_ids"][0]), str)
        issue, = result["issues"]
        self.assertEqual((issue["code"], issue["indices"]), ("DUPLICATE_ID", [0, 1]))
        self.assertIs(type(issue["order_id"]), str)

    def test_string_methods_cannot_change_matching_or_validation(self) -> None:
        class TrickyText(str):
            def unexpected(self, *args):
                raise AssertionError("subclass operation invoked")

            __str__ = __hash__ = __eq__ = __ne__ = __lt__ = unexpected
            __len__ = __bool__ = strip = unexpected

        key = "01a e\u0301"
        good = make_order(TrickyText(key), 0, TrickyText("待付款"))
        self.assertEqual(reconcile_orders([good], [make_order(key, 0, "待付款")])["status"],
                         "PASS")
        result = reconcile_orders([good], [make_order("01A é", 0)])
        self.assertEqual([i["code"] for i in result["issues"]], ["MISSING_ORDER"] * 2)
        self.assertEqual([i["order_id"] for i in result["issues"]], ["01A é", key])
        for raw in ("", " x", "x "):
            with self.subTest(raw=raw):
                result = reconcile_orders([make_order(TrickyText(raw))], [])
                self.assertEqual(result["status"], "ISSUES")
                self.assertEqual(result["issues"][0]["code"], "INVALID_ID")
        bad = reconcile_orders([make_order(status=TrickyText("已付款 "))], [])
        self.assertEqual(bad["status"], "ISSUES")
        self.assertEqual(bad["issues"][0]["code"], "INVALID_STATUS")

    def test_text_metadata_is_not_shared(self) -> None:
        class Label(str):
            pass

        key, status = Label("K"), Label("已付款")
        key.tags, status.tags = [], []
        row = make_order(key, 3, status)
        first = reconcile_orders([row], [])
        second = reconcile_orders([row], [])
        for result in (first, second):
            issue, = result["issues"]
            for value in (issue["order_id"], issue["a"]["status"]):
                self.assertIs(type(value), str)
                self.assertFalse(hasattr(value, "tags"))
        first["issues"][0]["a"]["status"] = "待付款"
        self.assertEqual(second["issues"][0]["a"]["status"], "已付款")
        self.assertIs(row["order_id"], key)
        self.assertIs(row["status"], status)
        self.assertEqual((key.tags, status.tags), ([], []))


class PublicEvidenceTests(unittest.TestCase):
    def test_complete_missing_order_evidence(self) -> None:
        for offset in (0, 1):
            with self.subTest(offset=offset):
                left = [make_order("X")] * offset + [make_order("K1", 30)]
                right = [make_order("X")] * offset + [make_order("K2", 20)]
                if offset:
                    left[-1].update(amount=0, status="待付款")
                result = reconcile_orders(left, right)
                expected = [
                    {"order_id": "K1", "code": "MISSING_ORDER", "source": "B",
                     "indices": [], "field": None, "b": None,
                     "a": {"index": offset, "amount": 0 if offset else 30,
                           "status": "待付款" if offset else "已付款"}},
                    {"order_id": "K2", "code": "MISSING_ORDER", "source": "A",
                     "indices": [], "field": None, "a": None,
                     "b": {"index": offset, "amount": 20, "status": "已付款"}},
                ]
                self.assertEqual(result["issues"], expected)
                self.assertIs(result["complete"], True)
                self.assertEqual(result["status"], "ISSUES")
                for item in result["issues"]:
                    evidence = item["a"] if item["b"] is None else item["b"]
                    self.assertIs(type(evidence["index"]), int)
                    self.assertIs(type(evidence["amount"]), int)

    def test_t017_zero_amount_paired_boundaries(self) -> None:
        for key, code, values in (
            ("order_id", "INVALID_ID", (" K1", "K1 ", "", 1, None)),
            ("amount", "INVALID_AMOUNT", (-1, 1.0, "1", True, False, None)),
            ("status", "INVALID_STATUS", ("已支付", "已付款 ", None)),
        ):
            for value in values:
                with self.subTest(key=key, value=value):
                    a = make_order("K1", 0)
                    a[key] = value
                    result = reconcile_orders([a], [make_order("K1", 0)])
                    unknown = key == "order_id"
                    self.assertEqual(result["status"], "ISSUES")
                    self.assertIs(result["complete"], False)
                    self.assertIsNone(result["error"])
                    self.assertEqual(result["scope"], {
                        "input_a": 1, "input_b": 1, "excluded_a": 1,
                        "excluded_b": 0 if unknown else 1,
                        "isolated_ids": [] if unknown else ["K1"],
                    })
                    summary = result["summary"]
                    self.assertEqual(summary["issue_orders"], 1)
                    self.assertEqual(summary["unidentified_records"], int(unknown))
                    self.assertEqual(summary["included_orders"], int(unknown))
                    for field in ("total_a", "total_b", "net_difference",
                                  "absolute_difference"):
                        self.assertEqual(summary[field], 0)
                    counts = summary["problem_counts"]
                    self.assertEqual(counts[code], 1)
                    self.assertEqual(counts["MISSING_ORDER"], int(unknown))
                    self.assertEqual(sum(counts.values()), 1 + int(unknown))
                    expected = [{
                        "code": code, "field": key, "source": "A", "indices": [0],
                        "order_id": None if unknown else "K1", "a": None, "b": None,
                    }]
                    if unknown:
                        expected.insert(0, {
                            "code": "MISSING_ORDER", "source": "A", "indices": [],
                            "field": None, "order_id": "K1", "a": None,
                            "b": {"index": 0, "amount": 0, "status": "已付款"},
                        })
                    self.assertEqual(result["issues"], expected)


class BenchmarkContractTests(unittest.TestCase):
    def test_rejects_wrong_top_level_and_nested_types(self) -> None:
        from tests import benchmark_orders as bench

        base = reconcile_orders(*bench.make_inputs("A"))
        bench.verify("A", base)
        for name, path, value in (
            ("extra", ("unexpected",), 1),
            ("net", ("summary", "net_difference"), False),
            ("count", ("summary", "problem_counts", "NOT_DICT"), False),
            ("scope", ("scope", "excluded_b"), False),
            ("nested extra", ("scope", "extra"), 1),
            ("array", ("issues",), ()),
            ("complete", ("complete",), 1),
        ):
            with self.subTest(name=name):
                result = deepcopy(base)
                target = result
                for key in path[:-1]:
                    target = target[key]
                target[path[-1]] = value
                with self.assertRaises(AssertionError):
                    bench.verify("A", result)
        for key in base:
            with self.subTest(missing=key):
                result = base.copy()
                del result[key]
                with self.assertRaises(AssertionError):
                    bench.verify("A", result)

    def test_rejects_corrupt_evidence_and_order(self) -> None:
        from tests import benchmark_orders as bench

        result = reconcile_orders(*bench.make_inputs("C"))
        for key, value in (("index", False), ("amount", True), ("extra", 0)):
            with self.subTest(key=key):
                with patch.dict(result["issues"][0]["a"], {key: value}):
                    with self.assertRaises(AssertionError):
                        bench.verify("C", result)
        issues = result["issues"]
        issues[0], issues[1] = issues[1], issues[0]
        with self.assertRaises(AssertionError):
            bench.verify("C", result)


MAX_AMOUNT = 100_000_000_000


class BatchBoundaryTests(unittest.TestCase):
    def check_batch(self, a, b, totals, counts, excluded=(0, 0),
                    isolated=(), unidentified=0):
        before = deepcopy((a, b))
        result = reconcile_orders(a, b)
        self.assertEqual((a, b), before)
        self.assertEqual(result["status"], "ISSUES" if counts else "PASS")
        self.assertIsNone(result["error"])
        self.assertIs(result["complete"], excluded == (0, 0))
        self.assertEqual(result["scope"], {
            "input_a": len(a), "input_b": len(b),
            "excluded_a": excluded[0], "excluded_b": excluded[1],
            "isolated_ids": list(isolated),
        })
        categories = dict.fromkeys((
            "NOT_DICT", "MISSING_FIELD", "INVALID_ID", "INVALID_AMOUNT",
            "INVALID_STATUS", "DUPLICATE_ID", "MISSING_ORDER",
            "AMOUNT_MISMATCH", "STATUS_MISMATCH",
        ), 0)
        categories.update(counts)
        left, right, absolute, included, affected = totals
        self.assertEqual(result["summary"], {
            "total_a": left, "total_b": right, "net_difference": left - right,
            "absolute_difference": absolute, "included_orders": included,
            "issue_orders": affected, "unidentified_records": unidentified,
            "problem_counts": categories,
        })
        self.assertEqual(len(result["issues"]), sum(counts.values()))
        self.check_transport(result)
        return result["issues"]

    def check_transport(self, result):
        self.assertEqual(result["schema_version"], "1.1")
        self.assertEqual(set(result), {
            "schema_version", "status", "complete", "summary",
            "scope", "issues", "error",
        })
        stack = [result]
        while stack:
            item = stack.pop()
            if type(item) is dict:
                stack.extend(item.keys())
                stack.extend(item.values())
            elif type(item) is list:
                stack.extend(item)
            elif type(item) is int:
                self.assertLessEqual(abs(item), 2**53 - 1)
            elif type(item) is str:
                item.encode("utf-8", errors="strict")
            else:
                self.assertTrue(item is None or type(item) is bool)
        default = json.loads(json.dumps(result))
        raw = json.dumps(result, ensure_ascii=False).encode("utf-8")
        self.assertEqual(json.loads(raw.decode("utf-8")), result)
        self.assertEqual(default, result)

    def field_issue(self, key, index=0, source="A", order_id="K1"):
        codes = {"amount": "INVALID_AMOUNT", "order_id": "INVALID_ID",
                 "status": "INVALID_STATUS"}
        return dict(code=codes[key], source=source, indices=[index],
                    order_id=order_id, field=key, a=None, b=None)

    def test_m01_valid_limits(self):
        for n in (0, MAX_AMOUNT - 1, MAX_AMOUNT):
            with self.subTest(n=n):
                self.check_batch([make_order(amount=n)], [make_order(amount=n)],
                                 (n, n, 0, 1, 0), {})

    def test_m02_excess_on_either_side(self):
        for side in ("A", "B"):
            with self.subTest(side=side):
                issues = self.check_batch(
                    [make_order(amount=MAX_AMOUNT + int(side == "A"))],
                    [make_order(amount=MAX_AMOUNT + int(side == "B"))],
                    (0, 0, 0, 0, 1), {"INVALID_AMOUNT": 1}, (1, 1), ["K1"])
                self.assertEqual(issues, [self.field_issue("amount", source=side)])

    def test_m03_overflowing_sum(self):
        keys = ["K1", "K2"]
        a = [make_order(k, 5 * 10**4299) for k in keys]
        issues = self.check_batch(a, deepcopy(a), (0, 0, 0, 0, 2),
                                  {"INVALID_AMOUNT": 4}, (2, 2), keys)
        self.assertEqual(issues, [
            self.field_issue("amount", i, side, key)
            for i, key in enumerate(keys) for side in ("A", "B")
        ])

    def test_m04_m05_m06_maximum_batches(self):
        a = [make_order(f"K{i}", MAX_AMOUNT) for i in range(10000)]
        b = [make_order(f"L{i}", MAX_AMOUNT) for i in range(10000)]
        total = 10**15
        self.check_batch(a, deepcopy(a), (total, total, 0, 10000, 0), {})
        for left, right in ((a, b), (a, []), ([], b)):
            with self.subTest(a=len(left), b=len(right)):
                size = len(left) + len(right)
                issues = self.check_batch(
                    left, right, (total if left else 0, total if right else 0,
                                  size * MAX_AMOUNT, size, size),
                    {"MISSING_ORDER": size})
                expected = sorted((row["order_id"], side, i)
                                  for side, rows in (("B", left), ("A", right))
                                  for i, row in enumerate(rows))
                for issue, (key, side, i) in zip(issues, expected):
                    ev = dict(index=i, amount=MAX_AMOUNT, status="已付款")
                    self.assertEqual(issue, dict(
                        code="MISSING_ORDER", source=side, indices=[],
                        order_id=key, field=None, a=ev if side == "B" else None,
                        b=ev if side == "A" else None))

    def test_m07_duplicate_and_excess(self):
        issues = self.check_batch(
            [make_order(amount=MAX_AMOUNT + i) for i in (0, 1)],
            [make_order(amount=MAX_AMOUNT)], (0, 0, 0, 0, 1),
            {"DUPLICATE_ID": 1, "INVALID_AMOUNT": 1}, (2, 1), ["K1"])
        self.assertCountEqual(issues, [
            self.field_issue("amount", 1),
            dict(code="DUPLICATE_ID", source="A", indices=[0, 1],
                 order_id="K1", field="order_id", a=None, b=None),
        ])

    def test_u01_u05_distinct_scalar_sequences(self):
        for keys in (["中", "abc", "01", "1", "A", "a", "😀", "é", "e\u0301"],
                     ["\ud7ff", "\ue000", "\U00010000", "\U0010ffff"]):
            with self.subTest(size=len(keys)):
                n = len(keys)
                a = [make_order(key, 1) for key in keys]
                b = list(reversed(deepcopy(a)))
                self.check_batch(a, b, (n, n, 0, n, 0), {})
                issues = self.check_batch(a, [], (n, 0, n, n, n),
                                          {"MISSING_ORDER": n})
                for issue, key in zip(issues, sorted(keys)):
                    self.assertEqual(issue, dict(
                        code="MISSING_ORDER", order_id=key, source="B",
                        indices=[], field=None, b=None,
                        a=dict(index=keys.index(key), amount=1, status="已付款")))
                issues = self.check_batch(a + a, b, (0, 0, 0, 0, n),
                                          {"DUPLICATE_ID": n}, (2*n, n),
                                          sorted(keys))
                for issue, key in zip(issues, sorted(keys)):
                    i = keys.index(key)
                    self.assertEqual(issue, dict(
                        code="DUPLICATE_ID", order_id=key, source="A",
                        indices=[i, i+n], field="order_id", a=None, b=None))

    def test_u02_surrogates(self):
        for point in (0xD800, 0xDBFF, 0xDC00, 0xDFFF):
            for key in (chr(point), "x" + chr(point) + "y"):
                for side in ("A", "B"):
                    with self.subTest(point=point, length=len(key), side=side):
                        rows = [make_order(key, 1)]
                        issues = self.check_batch(
                            rows if side == "A" else [], rows if side == "B" else [],
                            (0, 0, 0, 0, 0), {"INVALID_ID": 1},
                            (1, 0) if side == "A" else (0, 1), unidentified=1)
                        self.assertEqual(issues, [self.field_issue(
                            "order_id", source=side, order_id=None)])

    def test_u03_pair_is_not_a_scalar(self):
        issues = self.check_batch(
            [make_order("\ud83d\ude00", 7)], [make_order("😀", 7)],
            (0, 7, 7, 1, 1), {"INVALID_ID": 1, "MISSING_ORDER": 1},
            (1, 0), unidentified=1)
        self.assertEqual(issues, [
            dict(code="MISSING_ORDER", order_id="😀", indices=[], field=None,
                 source="A", a=None, b=dict(index=0, amount=7, status="已付款")),
            self.field_issue("order_id", order_id=None),
        ])

    def test_u04_no_false_duplicate(self):
        issues = self.check_batch(
            [make_order("\ud83d\ude00", 1), make_order("😀", 1)],
            [make_order("😀", 1)], (1, 1, 0, 1, 0), {"INVALID_ID": 1},
            (1, 0), unidentified=1)
        self.assertEqual(issues, [self.field_issue("order_id", order_id=None)])

    def test_x01_combined_invalid_fields(self):
        issues = self.check_batch(
            [make_order("\ud800", MAX_AMOUNT + 1, "X")], [],
            (0, 0, 0, 0, 0),
            {"INVALID_ID": 1, "INVALID_AMOUNT": 1, "INVALID_STATUS": 1},
            (1, 0), unidentified=1)
        self.assertEqual(issues, [self.field_issue(key, order_id=None)
                                  for key in ("order_id", "amount", "status")])

    def test_x02_error_transport(self):
        result = reconcile_orders(None, [])
        self.assertEqual(result["status"], "ERROR")
        self.assertEqual(result["error"]["code"], "INVALID_INPUT_A")
        self.check_transport(result)

    def test_x03_single_amount_has_no_batch_limit(self):
        value = MAX_AMOUNT + 1
        self.assertEqual(reconcile_amount(value, 0), dict(
            expected=value, actual=0, difference=value, matched=False))
