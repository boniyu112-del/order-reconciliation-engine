from unittest.mock import patch
import os
import unittest

from fastapi.testclient import TestClient
from api.main import app


class APITests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app, headers={"X-API-Key": "TEST_ONLY_API_KEY_123456789"})

    def test_health(self):
        with patch.dict(os.environ, {"RECONCILIATION_API_KEY": "TEST_ONLY_API_KEY_123456789"}):
            response = self.client.get("/health")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), {"status": "ok"})

    def test_empty_orders(self):
        with patch.dict(os.environ, {"RECONCILIATION_API_KEY": "TEST_ONLY_API_KEY_123456789"}):
            response = self.client.post(
                "/reconcile",
                json={"orders_a": [], "orders_b": []},
            )
            self.assertEqual(response.status_code, 200)
            result = response.json()
            self.assertEqual(result["status"], "PASS")
            self.assertTrue(result["complete"])

    def test_amount_mismatch(self):
        with patch.dict(os.environ, {"RECONCILIATION_API_KEY": "TEST_ONLY_API_KEY_123456789"}):
            response = self.client.post(
                "/reconcile",
                json={
                    "orders_a": [
                        {"order_id": "ORDER001", "amount": 100, "status": "\u5f85\u4ed8\u6b3e"}
                    ],
                    "orders_b": [
                        {"order_id": "ORDER001", "amount": 90, "status": "\u5f85\u4ed8\u6b3e"}
                    ],
                },
            )
            self.assertEqual(response.status_code, 200)
            result = response.json()
            self.assertEqual(result["status"], "ISSUES")
            self.assertEqual(result["summary"]["net_difference"], 10)
            self.assertEqual(
                result["summary"]["problem_counts"]["AMOUNT_MISMATCH"], 1
            )

    def test_unicode_preserved(self):
        with patch.dict(os.environ, {"RECONCILIATION_API_KEY": "TEST_ONLY_API_KEY_123456789"}):
            status = "\u5f85\u4ed8\u6b3e"
            response = self.client.post(
                "/reconcile",
                json={
                    "orders_a": [
                        {"order_id": "ORDER001", "amount": 100, "status": status}
                    ],
                    "orders_b": [
                        {"order_id": "ORDER001", "amount": 90, "status": status}
                    ],
                },
            )
            self.assertEqual(response.status_code, 200)
            issue = response.json()["issues"][0]
            self.assertEqual(issue["a"]["status"], status)
            self.assertEqual(issue["b"]["status"], status)


if __name__ == "__main__":
    unittest.main()
