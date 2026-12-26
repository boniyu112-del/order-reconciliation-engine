"""Offline adapter contracts. No engine, database or driver is needed."""

import importlib
import importlib.util
import unittest
from collections.abc import Sequence
from unittest.mock import Mock

from sqlalchemy.sql.elements import TextClause

from src.migration_guard import validate_legacy_schema


MODULE = "src.sqlalchemy_metadata_adapter"
QUERY = """
SELECT column_name, data_type, is_nullable, column_default, identity_generation
FROM information_schema.columns
WHERE table_schema = 'public' AND table_name = 'reconciliation_runs'
ORDER BY ordinal_position
"""
KEYS = ("column_name", "data_type", "is_nullable", "column_default", "identity_generation")
COLUMNS = (
    ("id", "bigint", "NO", None, "ALWAYS"),
    ("created_at", "timestamp with time zone", "NO", "now()", None),
    ("request_data", "jsonb", "NO", None, None),
    ("result_data", "jsonb", "NO", None, None),
)


class SyntheticRow(Sequence):
    """Positional row with no tuple/list inheritance."""

    def __init__(self, values):
        self._values = values

    def __getitem__(self, index):
        return self._values[index]

    def __len__(self):
        return len(self._values)


class SQLAlchemyMetadataAdapterTests(unittest.TestCase):
    def setUp(self):
        self.connection = Mock(spec_set=[
            "closed", "invalidated", "in_transaction", "in_nested_transaction",
            "execute", "commit", "rollback",
        ])
        self.connection.closed = False
        self.connection.invalidated = False
        self.connection.in_transaction.return_value = True
        self.connection.in_nested_transaction.return_value = False
        self.result = Mock(spec_set=["keys", "fetchall", "close"])
        self.result.keys.return_value = KEYS
        self.result.fetchall.return_value = [SyntheticRow(row) for row in COLUMNS]
        self.connection.execute.return_value = self.result

        # Absence is a missing deliverable. Import failures in existing code must surface.
        if importlib.util.find_spec(MODULE) is None:
            self.fail("Missing implementation: src.sqlalchemy_metadata_adapter")
        self.api = importlib.import_module(MODULE)

    def adapter(self):
        return self.api.SQLAlchemyMetadataAdapter(self.connection)

    def read_columns(self):
        return self.adapter().execute(QUERY).fetchall()

    def test_fixed_query_becomes_text_clause(self):
        self.read_columns()
        self.connection.execute.assert_called_once()
        statement = self.connection.execute.call_args.args[0]
        self.assertIsInstance(statement, TextClause)
        self.assertEqual(statement.text, QUERY)

    def test_non_allowlisted_query_is_rejected(self):
        changed = QUERY.replace("reconciliation_runs", "other_table")
        with self.assertRaises(self.api.MetadataQueryRejected):
            self.adapter().execute(changed).fetchall()
        self.connection.execute.assert_not_called()

    def test_rows_become_builtin_five_tuples(self):
        rows = self.read_columns()
        self.assertIs(type(rows), list)
        self.assertEqual(rows, list(COLUMNS))
        for row in rows:
            self.assertIs(type(row), tuple)
            self.assertEqual(len(row), 5)

    def test_out_of_order_projection_is_rejected(self):
        self.result.keys.return_value = (*KEYS[:3], KEYS[4], KEYS[3])
        with self.assertRaises(self.api.MetadataResultError):
            self.read_columns()

    def test_none_is_preserved(self):
        rows = self.read_columns()
        self.assertIsNone(rows[0][3])
        self.assertIsNone(rows[1][4])

    def test_missing_outer_transaction_blocks_execution(self):
        self.connection.in_transaction.return_value = False
        with self.assertRaises(self.api.MetadataConnectionStateError):
            self.read_columns()
        self.connection.execute.assert_not_called()

    def test_closed_or_invalidated_connection_blocks_execution(self):
        for state in ("closed", "invalidated"):
            with self.subTest(state=state):
                self.connection.closed = state == "closed"
                self.connection.invalidated = state == "invalidated"
                with self.assertRaises(self.api.MetadataConnectionStateError):
                    self.read_columns()
                self.connection.execute.assert_not_called()

    def test_transaction_stays_with_caller(self):
        self.read_columns()
        self.connection.commit.assert_not_called()
        self.connection.rollback.assert_not_called()

    def test_query_error_propagates(self):
        failure = RuntimeError("synthetic execution failure")
        self.connection.execute.side_effect = failure
        with self.assertRaises(RuntimeError) as raised:
            self.read_columns()
        self.assertIs(raised.exception, failure)

    def test_result_is_released_on_success_and_failure(self):
        for fail in (False, True):
            with self.subTest(fetch_failure=fail):
                self.result.close.reset_mock()
                if fail:
                    failure = RuntimeError("synthetic fetch failure")
                    self.result.fetchall.side_effect = failure
                    with self.assertRaises(RuntimeError) as raised:
                        self.read_columns()
                    self.assertIs(raised.exception, failure)
                else:
                    self.read_columns()
                self.result.close.assert_called_once_with()

    def test_guard_accepts_valid_columns(self):
        self.assertIs(validate_legacy_schema(self.adapter()), True)
        self.result.fetchall.assert_called_once_with()

    def test_guard_rejects_invalid_columns(self):
        self.result.fetchall.return_value[0] = SyntheticRow(
            ("id", "integer", "NO", None, "ALWAYS")
        )
        with self.assertRaisesRegex(ValueError, "^Incompatible type for id$"):
            validate_legacy_schema(self.adapter())
        self.result.fetchall.assert_called_once_with()
