import importlib
import unittest
from unittest.mock import MagicMock


class LegacySchemaTests(unittest.TestCase):

    def get_validator(self):
        try:
            module = importlib.import_module("src.migration_guard")
        except ModuleNotFoundError as exc:
            if exc.name != "src.migration_guard":
                raise
            self.fail(
                "V1.2.0 must implement src.migration_guard"
            )

        validator = getattr(module, "validate_legacy_schema", None)

        self.assertTrue(
            callable(validator),
            "V1.2.0 must implement validate_legacy_schema",
        )

        return validator

    def test_valid_legacy_schema_is_accepted(self):
        validator = self.get_validator()
        connection = MagicMock()

        connection.execute.return_value.fetchall.return_value = [
            ("id", "bigint", "NO", None, "ALWAYS"),
            ("created_at", "timestamp with time zone", "NO", "now()", None),
            ("request_data", "jsonb", "NO", None, None),
            ("result_data", "jsonb", "NO", None, None),
        ]

        self.assertTrue(validator(connection))

    def test_incompatible_schema_is_rejected(self):
        validator = self.get_validator()
        connection = MagicMock()

        connection.execute.return_value.fetchall.return_value = [
            ("id", "integer", "NO", None, None),
        ]

        with self.assertRaises(ValueError):
            validator(connection)

    def test_single_column_mismatch_is_rejected(self):
        columns = [
            ("id", "bigint", "NO", None, "ALWAYS"),
            ("created_at", "timestamp with time zone", "NO", "now()", None),
            ("request_data", "jsonb", "NO", None, None),
            ("result_data", "jsonb", "NO", None, None),
        ]
        fields = ("name", "type", "nullable", "default", "identity")
        for row, field, value in (
            (0, "type", "integer"),
            (0, "identity", "BY DEFAULT"),
            (1, "type", "timestamp without time zone"),
            (1, "nullable", "YES"),
            (1, "default", None),
            (2, "type", "json"),
            (3, "type", "json"),
        ):
            with self.subTest(column=columns[row][0], field=field):
                validator = self.get_validator()
                rows = columns.copy()
                changed = list(rows[row])
                changed[fields.index(field)] = value
                rows[row] = tuple(changed)
                connection = MagicMock()
                connection.execute.return_value.fetchall.return_value = rows
                with self.assertRaises(ValueError):
                    validator(connection)


if __name__ == "__main__":
    unittest.main()
