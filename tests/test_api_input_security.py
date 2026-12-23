import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.main import app


class APIInputSecurityTests(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(app, headers={"X-API-Key": "TEST_ONLY_API_KEY_123456789"})

    @patch("api.main.save_reconciliation_run")
    def test_missing_orders_b(self, mock_save):
        with patch.dict(os.environ, {"RECONCILIATION_API_KEY": "TEST_ONLY_API_KEY_123456789"}):
            response = self.client.post(
                "/reconcile/save",
                json={"orders_a": []},
            )

            self.assertEqual(response.status_code, 422)
            mock_save.assert_not_called()

    @patch("api.main.save_reconciliation_run")
    def test_invalid_orders_a_type(self, mock_save):
        with patch.dict(os.environ, {"RECONCILIATION_API_KEY": "TEST_ONLY_API_KEY_123456789"}):
            response = self.client.post(
                "/reconcile/save",
                json={
                    "orders_a": "invalid",
                    "orders_b": [],
                },
            )

            self.assertEqual(response.status_code, 422)
            mock_save.assert_not_called()

    @patch("api.main.save_reconciliation_run")
    def test_invalid_amount_is_audited(self, mock_save):
        with patch.dict(os.environ, {"RECONCILIATION_API_KEY": "TEST_ONLY_API_KEY_123456789"}):
            mock_save.return_value = 123

            response = self.client.post(
                "/reconcile/save",
                json={
                    "orders_a": [
                        {
                            "order_id": "TEST-001",
                            "amount": "INVALID",
                            "status": "\u5df2\u4ed8\u6b3e",
                        }
                    ],
                    "orders_b": [],
                },
            )

            self.assertEqual(response.status_code, 200)

            result = response.json()["result"]

            self.assertEqual(result["status"], "ISSUES")
            self.assertEqual(
                result["summary"]["problem_counts"]["INVALID_AMOUNT"],
                1,
            )

            mock_save.assert_called_once()


if __name__ == "__main__":
    unittest.main()
