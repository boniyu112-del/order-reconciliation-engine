"""Reconcile two non-negative integer amounts."""


from copy import deepcopy
from dataclasses import dataclass, field


def reconcile_amount(expected: int, actual: int) -> dict:
    """Return both amounts, their signed difference, and whether they match."""
    for name, amount in (("expected", expected), ("actual", actual)):
        if isinstance(amount, bool) or not isinstance(amount, int):
            raise TypeError(f"{name} must be an integer")
        if amount < 0:
            raise ValueError(f"{name} must be non-negative")

    difference = expected - actual
    return {
        "expected": expected,
        "actual": actual,
        "difference": difference,
        "matched": difference == 0,
    }


_MAX_ORDERS = 10_000


def _precheck(orders_a: object, orders_b: object) -> dict[str, str] | None:
    """Return the first overall input error without accessing any records."""
    sources = (("A", orders_a), ("B", orders_b))
    for source, orders in sources:
        if not isinstance(orders, list):
            return {
                "code": f"INVALID_INPUT_{source}",
                "reason": f"{source} 必须为列表",
            }
    for source, orders in sources:
        if len(orders) > _MAX_ORDERS:
            return {
                "code": f"LIMIT_EXCEEDED_{source}",
                "reason": f"{source} 超过 {_MAX_ORDERS} 条",
            }
    return None


@dataclass
class _SourceScan:
    """Single-source evidence before duplicate detection or isolation."""

    indices: dict[str, list[int]] = field(default_factory=dict)
    records: dict[int, dict[str, object]] = field(default_factory=dict)
    issues: list[dict[str, object]] = field(default_factory=list)
    unidentified: set[tuple[str, int]] = field(default_factory=set)
    invalid_ids: set[str] = field(default_factory=set)


def _scan_source(source: str, orders: list[object]) -> _SourceScan:
    """Scan a prechecked source without pairing, filtering IDs or mutating rows."""
    result = _SourceScan()
    for index, row in enumerate(orders):
        if not isinstance(row, dict):
            result.unidentified.add((source, index))
            result.issues.append(_record_issue(source, index, None, "NOT_DICT"))
            continue

        errors = []
        # Use base descriptors before comparing, hashing or doing arithmetic.
        # str(value) and int(value) can call subclass overrides.
        raw_id = row.get("order_id")
        order_id = str.__str__(raw_id) if isinstance(raw_id, str) else None
        if (order_id and order_id == order_id.strip()
                and not any("\ud800" <= ch <= "\udfff" for ch in order_id)):
            result.indices.setdefault(order_id, []).append(index)
        else:
            order_id = None
            result.unidentified.add((source, index))
            errors.append(("order_id", "INVALID_ID"))

        raw_amount = row.get("amount")
        amount = None
        if isinstance(raw_amount, int) and not isinstance(raw_amount, bool):
            amount = int.__int__(raw_amount)
        if amount is None or not 0 <= amount <= 100_000_000_000:
            errors.append(("amount", "INVALID_AMOUNT"))

        raw_status = row.get("status")
        status = str.__str__(raw_status) if isinstance(raw_status, str) else None
        if status not in ("已付款", "待付款"):
            errors.append(("status", "INVALID_STATUS"))

        if errors:
            if order_id is not None:
                result.invalid_ids.add(order_id)
            for key, code in errors:
                if key not in row:
                    code = "MISSING_FIELD"
                result.issues.append(
                    _record_issue(source, index, order_id, code, key)
                )
        else:
            result.records[index] = {
                "order_id": order_id, "amount": amount, "status": status,
            }
    return result


def _record_issue(
    source: str,
    index: int,
    order_id: str | None,
    code: str,
    key: str | None = None,
) -> dict[str, object]:
    """Report a field or record problem without copying invalid values."""
    return {
        "code": code,
        "source": source,
        "indices": [index],
        "order_id": order_id,
        "field": key,
        "a": None,
        "b": None,
    }


def _find_duplicates(
    a: _SourceScan, b: _SourceScan
) -> tuple[set[str], list[dict[str, object]]]:
    """Return repeated IDs and one independent issue per source and ID."""
    repeated = set()
    issues = []
    for source, scan in (("A", a), ("B", b)):
        for order_id, indices in scan.indices.items():
            if len(indices) > 1:
                repeated.add(order_id)
                issues.append({
                    "code": "DUPLICATE_ID",
                    "source": source,
                    "indices": indices.copy(),  # Scanned in original order.
                    "order_id": order_id,
                    "field": "order_id",
                    "a": None,
                    "b": None,
                })
    return repeated, issues


@dataclass
class _Isolation:
    """Independent evidence and eligible records before order matching."""

    isolated_ids: set[str]
    unidentified: set[tuple[str, int]]
    excluded: set[tuple[str, int]]
    issues: list[dict[str, object]]
    a: dict[str, dict[str, object]]
    b: dict[str, dict[str, object]]


def _isolate(a: _SourceScan, b: _SourceScan) -> _Isolation:
    """Exclude unidentified positions and both sides of every ID in F or R."""
    repeated, duplicates = _find_duplicates(a, b)
    isolated = a.invalid_ids | b.invalid_ids | repeated
    unidentified = a.unidentified | b.unidentified
    excluded = unidentified.copy()
    issues = deepcopy(a.issues + b.issues)
    issues.extend(duplicates)

    def eligible(source: str, scan: _SourceScan) -> dict[str, dict[str, object]]:
        records = {}
        for order_id, positions in scan.indices.items():
            if order_id in isolated:
                excluded.update((source, pos) for pos in positions)
                continue
            # Outside F and R the ID has exactly one fully valid record.
            index, = positions
            records[order_id] = {"index": index, **scan.records[index]}
        return records

    valid_a = eligible("A", a)
    valid_b = eligible("B", b)
    return _Isolation(isolated, unidentified, excluded, issues, valid_a, valid_b)


def _evidence(record: dict[str, object] | None) -> dict[str, object] | None:
    """Project only the three evidence fields into a fresh object."""
    if record is None:
        return None
    return {key: record[key] for key in ("index", "amount", "status")}


def _match_orders(eligible: _Isolation) -> list[dict[str, object]]:
    """Compare eligible records and return only new matching problems."""
    issues = []
    for order_id in sorted(eligible.a.keys() | eligible.b.keys()):
        a = eligible.a.get(order_id)
        b = eligible.b.get(order_id)
        if a is None or b is None:
            issues.append({
                "code": "MISSING_ORDER",
                "source": "A" if a is None else "B",
                "indices": [],
                "order_id": order_id,
                "field": None,
                "a": _evidence(a),
                "b": _evidence(b),
            })
            continue

        for key, code in (("amount", "AMOUNT_MISMATCH"),
                          ("status", "STATUS_MISMATCH")):
            if a[key] != b[key]:
                issues.append({
                    "code": code,
                    "source": None,
                    "indices": [],
                    "order_id": order_id,
                    "field": key,
                    "a": _evidence(a),
                    "b": _evidence(b),
                })
    return issues


_PROBLEM_CODES = (
    "NOT_DICT", "MISSING_FIELD", "INVALID_ID", "INVALID_AMOUNT",
    "INVALID_STATUS", "DUPLICATE_ID", "MISSING_ORDER",
    "AMOUNT_MISMATCH", "STATUS_MISMATCH",
)


@dataclass
class _Statistics:
    """Internal business results before public response construction."""

    summary: dict[str, object]
    scope: dict[str, object]
    complete: bool
    issues: list[dict[str, object]]


def _summarize(eligible: _Isolation) -> _Statistics:
    """Aggregate each eligible ID once and retain all validation evidence."""
    issues = deepcopy(eligible.issues)
    issues.extend(_match_orders(eligible))
    counts = dict.fromkeys(_PROBLEM_CODES, 0)
    affected = set()
    for issue in issues:
        counts[issue["code"]] += 1
        if issue["order_id"] is not None:
            affected.add(issue["order_id"])

    ids = eligible.a.keys() | eligible.b.keys()
    total_a = total_b = net = absolute = 0
    for order_id in ids:
        a = eligible.a.get(order_id)
        b = eligible.b.get(order_id)
        amount_a = a["amount"] if a is not None else 0
        amount_b = b["amount"] if b is not None else 0
        total_a += amount_a
        total_b += amount_b
        delta = amount_a - amount_b
        net += delta
        absolute += abs(delta)

    # Every original position is either excluded or one unique eligible row.
    excluded_a = sum(source == "A" for source, _ in eligible.excluded)
    excluded_b = len(eligible.excluded) - excluded_a
    scope = {
        "input_a": len(eligible.a) + excluded_a,
        "input_b": len(eligible.b) + excluded_b,
        "excluded_a": excluded_a,
        "excluded_b": excluded_b,
        "isolated_ids": sorted(eligible.isolated_ids),
    }
    summary = {
        "total_a": total_a,
        "total_b": total_b,
        "net_difference": net,
        "absolute_difference": absolute,
        "included_orders": len(ids),
        "issue_orders": len(affected),
        "unidentified_records": len(eligible.unidentified),
        "problem_counts": counts,
    }
    return _Statistics(summary, scope, not eligible.excluded, issues)


def _issue_sort_key(issue: dict[str, object]) -> tuple:
    """Order issues by the explicit SPEC section 6 precedence."""
    order_id = issue["order_id"]
    return (
        order_id is None,
        order_id or "",
        _PROBLEM_CODES.index(issue["code"]),
        ("A", "B", None).index(issue["source"]),
        issue["indices"],
        ("order_id", "amount", "status", None).index(issue["field"]),
    )


def _error_result(error: dict[str, str]) -> dict[str, object]:
    """Return a fresh failure response with no partial business results."""
    return {
        "schema_version": "1.1",
        "status": "ERROR",
        "complete": False,
        "summary": None,
        "scope": None,
        "issues": [],
        "error": error,
    }


def reconcile_orders(
    orders_a: list[object],
    orders_b: list[object],
) -> dict[str, object]:
    """Reconcile two local order lists using the V1.1 response contract."""
    try:
        error = _precheck(orders_a, orders_b)
        if error is not None:
            return _error_result(error)

        a = _scan_source("A", orders_a)
        b = _scan_source("B", orders_b)
        stats = _summarize(_isolate(a, b))
        stats.issues.sort(key=_issue_sort_key)
        return {
            "schema_version": "1.1",
            "status": "ISSUES" if stats.issues else "PASS",
            "complete": stats.complete,
            "summary": stats.summary,
            "scope": stats.scope,
            "issues": stats.issues,
            "error": None,
        }
    except Exception:
        # Only the public boundary translates execution failures. Never expose
        # exception text, input values or a partially constructed response.
        return _error_result({
            "code": "EXECUTION_FAILED",
            "reason": "本地对账执行失败",
        })
