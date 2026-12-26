import importlib
import unittest
from unittest.mock import MagicMock


class MigrationSafetyTests(unittest.TestCase):

    def test_incompatible_schema_never_writes(self):
        try:
            module = importlib.import_module("src.migration_guard")
        except ModuleNotFoundError as exc:
            if exc.name != "src.migration_guard":
                raise
            self.fail("Migration guard is not implemented")

        validator = getattr(module, "validate_legacy_schema", None)
        self.assertTrue(callable(validator))

        connection = MagicMock()
        connection.execute.return_value.fetchall.return_value = [
            ("id", "integer", "NO", None, None),
        ]

        with self.assertRaises(ValueError):
            validator(connection)

        connection.commit.assert_not_called()

        sql_calls = [
            str(call.args[0]).strip().upper()
            for call in connection.execute.call_args_list
        ]

        for sql in sql_calls:
            self.assertTrue(
                sql.startswith("SELECT") or sql.startswith("WITH"),
                f"Unexpected SQL during schema validation: {sql}",
            )

    def test_valid_columns_checked_without_writes_or_commit(self):
        try:
            module = importlib.import_module("src.migration_guard")
        except ModuleNotFoundError as exc:
            if exc.name != "src.migration_guard":
                raise
            self.fail("Migration guard is not implemented")

        connection = MagicMock(spec_set=["execute", "commit", "rollback"])
        connection.execute.return_value.fetchall.return_value = [
            ("id", "bigint", "NO", None, "ALWAYS"),
            ("created_at", "timestamp with time zone", "NO", "now()", None),
            ("request_data", "jsonb", "NO", None, None),
            ("result_data", "jsonb", "NO", None, None),
        ]
        self.assertTrue(module.validate_legacy_schema(connection))
        connection.execute.assert_called()
        connection.commit.assert_not_called()
        # Screen observed statements only. This cannot prove database read-only mode.
        for call in connection.execute.call_args_list:
            statement = str(call.args[0]).upper()
            self.assertRegex(statement, r"^\s*(SELECT|WITH)\b")
            self.assertNotRegex(
                statement,
                r"\b(INSERT|UPDATE|DELETE|MERGE|TRUNCATE|CREATE|ALTER|DROP|COMMIT)\b",
            )


if __name__ == "__main__":
    unittest.main()
