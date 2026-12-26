"""Read-only column contract for public.reconciliation_runs."""

from typing import Protocol


class _Result(Protocol):
    def fetchall(self) -> list[tuple[str | None, ...]]: ...


class _Connection(Protocol):
    def execute(self, statement: str) -> _Result: ...


_COLUMNS_QUERY = """
SELECT column_name, data_type, is_nullable, column_default, identity_generation
FROM information_schema.columns
WHERE table_schema = 'public' AND table_name = 'reconciliation_runs'
ORDER BY ordinal_position
"""

_ATTRIBUTES = ("name", "type", "nullability", "default", "identity generation")
_EXPECTED_COLUMNS = (
    ("id", "bigint", "NO", None, "ALWAYS"),
    ("created_at", "timestamp with time zone", "NO", "now()", None),
    ("request_data", "jsonb", "NO", None, None),
    ("result_data", "jsonb", "NO", None, None),
)


def validate_legacy_schema(connection: _Connection) -> bool:
    """Check only the visible column contract on a caller-owned connection.

    A match cannot establish database identity, constraints, data integrity
    or eligibility for baseline adoption. Query failures propagate to the caller.
    """
    rows = connection.execute(_COLUMNS_QUERY).fetchall()
    if not isinstance(rows, (list, tuple)) or len(rows) != len(_EXPECTED_COLUMNS):
        raise ValueError("Expected four visible columns for public.reconciliation_runs")

    for expected, row in zip(_EXPECTED_COLUMNS, rows, strict=True):
        if not isinstance(row, (tuple, list)) or len(row) != len(_ATTRIBUTES):
            raise ValueError(f"Invalid column metadata for {expected[0]}")
        for attribute, required, actual in zip(_ATTRIBUTES, expected, row, strict=True):
            if actual != required:
                raise ValueError(f"Incompatible {attribute} for {expected[0]}")
    return True
