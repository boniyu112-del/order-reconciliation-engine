"""Offline SPEC §7 benchmark. Use --trial for a single untimed check per case."""

import argparse
import ctypes
import json
import os
import statistics
import sys
import time
from pathlib import Path

from src import reconciliation


SIZE = 10_000
LIMIT = 5.0
# Status, included IDs, issues, net, absolute, B total.
EXPECTED = {
    "A": ("PASS", 10000, 0, 0, 0, 10000),
    "B": ("ISSUES", 20000, 20000, 0, 20000, 10000),
    "C": ("ISSUES", 10000, 20000, -10000, 10000, 20000),
}


def environment() -> dict:
    """Read local Windows hardware information without network queries."""
    import winreg

    class MemoryStatus(ctypes.Structure):
        _fields_ = [
            ("length", ctypes.c_uint32), ("load", ctypes.c_uint32),
            ("total", ctypes.c_uint64), ("remaining", ctypes.c_uint64 * 6),
        ]

    memory = MemoryStatus()
    memory.length = ctypes.sizeof(memory)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory)):
        raise ctypes.WinError()
    key = r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as processor:
        cpu = winreg.QueryValueEx(processor, "ProcessorNameString")[0].strip()
    version = sys.getwindowsversion()
    return {
        "os": f"Windows {version.major}.{version.minor} build {version.build}",
        "python": sys.version.split()[0],
        "cpu": cpu, "logical_cpus": os.cpu_count(),
        "physical_bytes": memory.total,
    }


def make_inputs(case: str) -> tuple[list, list]:
    """Build fresh independent SPEC fixtures."""
    def rows(prefix, amount, status):
        return [{"order_id": f"{prefix}{i}", "amount": amount, "status": status}
                for i in range(SIZE)]

    left = rows("K", 1, "已付款")
    right = rows("K", 2, "待付款") if case == "C" else rows(
        "L" if case == "B" else "K", 1, "已付款"
    )
    return left, right


def _check_exact(actual: object, expected: object, path: str) -> None:
    """Compare JSON-shaped values without equating bool and int."""
    if type(actual) is not type(expected):
        raise AssertionError(f"{path}: incorrect type")
    if isinstance(expected, dict):
        if any(type(k) is not str for k in actual) or actual.keys() != expected.keys():
            raise AssertionError(f"{path}: incorrect keys")
        for key, value in expected.items():
            _check_exact(actual[key], value, f"{path}.{key}")
    elif isinstance(expected, list):
        if len(actual) != len(expected):
            raise AssertionError(f"{path}: incorrect length")
        for index, value in enumerate(expected):
            _check_exact(actual[index], value, f"{path}[{index}]")
    elif actual != expected:
        raise AssertionError(f"{path}: incorrect value")


def verify(case: str, result: dict) -> None:
    """Check every result including the ordered evidence and zero categories."""
    status, included, problems, net, absolute, total_b = EXPECTED[case]
    counts = dict.fromkeys((
        "NOT_DICT", "MISSING_FIELD", "INVALID_ID", "INVALID_AMOUNT",
        "INVALID_STATUS", "DUPLICATE_ID", "MISSING_ORDER",
        "AMOUNT_MISMATCH", "STATUS_MISMATCH",
    ), 0)
    if case == "B":
        counts["MISSING_ORDER"] = 20000
    if case == "C":
        counts.update(AMOUNT_MISMATCH=10000, STATUS_MISMATCH=10000)
    expected = {
        "total_a": SIZE, "total_b": total_b, "net_difference": net,
        "absolute_difference": absolute, "included_orders": included,
        "issue_orders": included if problems else 0, "unidentified_records": 0,
        "problem_counts": counts,
    }
    scope = {"input_a": SIZE, "input_b": SIZE, "excluded_a": 0,
             "excluded_b": 0, "isolated_ids": []}
    header = {
        "schema_version": "1.1", "status": status, "complete": True,
        "summary": expected, "scope": scope, "error": None,
    }
    if type(result) is not dict or any(type(k) is not str for k in result):
        raise AssertionError(f"{case}: invalid response object")
    if result.keys() != header.keys() | {"issues"}:
        raise AssertionError(f"{case}: incorrect response keys")
    for key, value in header.items():
        _check_exact(result[key], value, f"{case}.{key}")
    if type(result["issues"]) is not list or len(result["issues"]) != problems:
        raise AssertionError(f"{case}: incorrect issue list")
    if not problems:
        return
    indices = sorted(range(SIZE), key=str)
    for pos, issue in enumerate(result["issues"]):
        if case == "B":
            prefix = "K" if pos < SIZE else "L"
            i = indices[pos % SIZE]
            code, field = "MISSING_ORDER", None
            missing = "B" if prefix == "K" else "A"
        else:
            prefix, missing = "K", None
            i = indices[pos // 2]
            code, field = (("AMOUNT_MISMATCH", "amount"),
                           ("STATUS_MISMATCH", "status"))[pos % 2]
        a = {"index": i, "amount": 1, "status": "已付款"}
        b = {"index": i, "amount": 2, "status": "待付款"} if case == "C" else a
        _check_exact(issue, {
            "order_id": f"{prefix}{i}", "code": code, "source": missing,
            "field": field, "indices": [], "a": None if missing == "A" else a,
            "b": None if missing == "B" else b,
        }, f"{case}.issues[{pos}]")


def run(trial: bool) -> bool:
    """Run one validation pass or three groups of five measured calls."""
    root = Path(__file__).resolve().parents[1]
    if Path(reconciliation.__file__).resolve() != root / "src" / "reconciliation.py":
        raise RuntimeError("Unexpected module location")
    print(json.dumps(environment()), flush=True)
    passed = True
    for case in EXPECTED:
        left, right = make_inputs(case)
        verify(case, reconciliation.reconcile_orders(left, right))
        print(case, "trial" if trial else "warmup", "OK", EXPECTED[case], flush=True)
        if trial:
            continue
        samples = []
        for number in range(1, 6):
            left, right = make_inputs(case)
            start = time.perf_counter()
            result = reconciliation.reconcile_orders(left, right)
            elapsed = time.perf_counter() - start
            samples.append(elapsed)
            print(case, number, f"{elapsed:.9f}", end=" ", flush=True)
            verify(case, result)
            print("verified", flush=True)
            del result
        stats = {"min": min(samples), "median": statistics.median(samples),
                 "mean": statistics.mean(samples), "max": max(samples)}
        print(case, json.dumps(stats), flush=True)
        if max(samples) > LIMIT:
            passed = False
    return passed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trial", action="store_true")
    raise SystemExit(0 if run(parser.parse_args().trial) else 1)
