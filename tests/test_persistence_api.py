import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from api.main import app


class PersistenceAPITests(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(app, headers={"X-API-Key": "TEST_ONLY_API_KEY_123456789"})

    @patch("api.main.save_reconciliation_run")
    def test_reconcile_and_save(self, mock_save):
        with patch.dict(os.environ, {"RECONCILIATION_API_KEY": "TEST_ONLY_API_KEY_123456789"}):
            mock_save.return_value = 123

            response = self.client.post(
                "/reconcile/save",
                json={
                    "orders_a": [],
                    "orders_b": [],
                },
            )

            self.assertEqual(response.status_code, 200)

            data = response.json()

            self.assertEqual(data["id"], 123)
            self.assertEqual(data["result"]["status"], "PASS")
            self.assertEqual(data["result"]["schema_version"], "1.1")

            mock_save.assert_called_once()

    @patch("api.main.get_reconciliation_run")
    def test_get_history(self, mock_get):
        with patch.dict(os.environ, {"RECONCILIATION_API_KEY": "TEST_ONLY_API_KEY_123456789"}):
            mock_get.return_value = {
                "id": 123,
                "request_data": {
                    "orders_a": [],
                    "orders_b": [],
                },
                "result_data": {
                    "status": "PASS",
                },
            }

            response = self.client.get(
                "/reconcile/history/123"
            )

            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["id"], 123)

    @patch("api.main.get_reconciliation_run")
    def test_missing_history(self, mock_get):
        with patch.dict(os.environ, {"RECONCILIATION_API_KEY": "TEST_ONLY_API_KEY_123456789"}):
            mock_get.return_value = None

            response = self.client.get(
                "/reconcile/history/999"
            )

            self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
