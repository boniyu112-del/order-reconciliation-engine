import unittest
from unittest.mock import MagicMock, patch

from src.reconciliation_store import (
    save_reconciliation_run,
    get_reconciliation_run,
)


class ReconciliationStoreTests(unittest.TestCase):

    @patch("src.reconciliation_store.get_connection")
    def test_save_reconciliation_run(self, mock_connection):
        conn = MagicMock()
        mock_connection.return_value.__enter__.return_value = conn

        cursor = conn.cursor.return_value.__enter__.return_value
        cursor.fetchone.return_value = (123,)

        record_id = save_reconciliation_run(
            {"orders_a": [], "orders_b": []},
            {"status": "PASS"},
        )

        self.assertEqual(record_id, 123)
        cursor.execute.assert_called_once()

    @patch("src.reconciliation_store.get_connection")
    def test_get_reconciliation_run(self, mock_connection):
        conn = MagicMock()
        mock_connection.return_value.__enter__.return_value = conn

        cursor = conn.cursor.return_value.__enter__.return_value
        cursor.fetchone.return_value = (
            123,
            '{"orders_a":[],"orders_b":[]}',
            '{"status":"PASS"}',
        )

        record = get_reconciliation_run(123)

        self.assertEqual(record["id"], 123)
        self.assertEqual(record["request_data"]["orders_a"], [])
        self.assertEqual(record["result_data"]["status"], "PASS")

    @patch("src.reconciliation_store.get_connection")
    def test_get_missing_run(self, mock_connection):
        conn = MagicMock()
        mock_connection.return_value.__enter__.return_value = conn

        cursor = conn.cursor.return_value.__enter__.return_value
        cursor.fetchone.return_value = None

        self.assertIsNone(get_reconciliation_run(999))


if __name__ == "__main__":
    unittest.main()
