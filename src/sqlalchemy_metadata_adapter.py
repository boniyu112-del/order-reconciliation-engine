"""Expose only the approved column query on a caller-owned SQLAlchemy connection."""

from collections.abc import Sequence
from contextlib import closing
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.engine import Connection


# Keep the allowlist independent of the caller so changes require explicit review.
_APPROVED_QUERY = """
SELECT column_name, data_type, is_nullable, column_default, identity_generation
FROM information_schema.columns
WHERE table_schema = 'public' AND table_name = 'reconciliation_runs'
ORDER BY ordinal_position
"""
_PROJECTION = (
    "column_name",
    "data_type",
    "is_nullable",
    "column_default",
    "identity_generation",
)


class MetadataAdapterError(RuntimeError):
    """Base error for violations of the metadata adapter contract."""


class MetadataQueryRejected(MetadataAdapterError):
    """The requested statement is outside the allowlist."""


class MetadataConnectionStateError(MetadataAdapterError):
    """The caller must supply a usable connection in an outer transaction."""


class MetadataResultError(MetadataAdapterError):
    """The returned projection or row shape is incompatible."""


@dataclass
class _MetadataResult:
    """Detached rows for migration_guard's execute(...).fetchall() protocol."""

    rows: list[tuple[str | None, ...]]

    def fetchall(self) -> list[tuple[str | None, ...]]:
        return self.rows


class SQLAlchemyMetadataAdapter:
    """The caller verifies database identity, permissions and transaction mode."""

    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def execute(self, statement: str) -> _MetadataResult:
        """Read column metadata without taking ownership of the transaction."""
        if type(statement) is not str or statement != _APPROVED_QUERY:
            raise MetadataQueryRejected("Only the approved column query is allowed")

        connection = self._connection
        if connection.closed or connection.invalidated:
            raise MetadataConnectionStateError("Connection is closed or invalidated")
        if not connection.in_transaction() or connection.in_nested_transaction():
            raise MetadataConnectionStateError("An active, non-nested transaction is required")

        # Buffer this single table's metadata so no live cursor escapes the adapter.
        rows = []
        with closing(connection.execute(text(_APPROVED_QUERY))) as result:
            if tuple(result.keys()) != _PROJECTION:
                raise MetadataResultError("Unexpected column metadata projection")
            for row in result.fetchall():
                if not isinstance(row, Sequence) or isinstance(row, (str, bytes, bytearray)):
                    raise MetadataResultError("Expected a positional metadata row")
                values = tuple(row)
                if len(values) != len(_PROJECTION):
                    raise MetadataResultError("Expected five metadata attributes")
                rows.append(values)
        return _MetadataResult(rows)
