import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.main import app


class APIKeyAuthenticationTests(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(app)
        self.valid_key = "TEST_ONLY_API_KEY_123456789"

    def test_health_is_public(self):
        with patch.dict(
            os.environ,
            {"RECONCILIATION_API_KEY": self.valid_key},
        ):
            response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)

    def test_missing_key_returns_401(self):
        with patch.dict(
            os.environ,
            {"RECONCILIATION_API_KEY": self.valid_key},
        ):
            response = self.client.post(
                "/reconcile",
                json={"orders_a": [], "orders_b": []},
            )

        self.assertEqual(response.status_code, 401)

    def test_wrong_key_returns_401(self):
        with patch.dict(
            os.environ,
            {"RECONCILIATION_API_KEY": self.valid_key},
        ):
            response = self.client.post(
                "/reconcile",
                headers={"X-API-Key": "WRONG_KEY"},
                json={"orders_a": [], "orders_b": []},
            )

        self.assertEqual(response.status_code, 401)

    def test_valid_key_allows_reconciliation(self):
        with patch.dict(
            os.environ,
            {"RECONCILIATION_API_KEY": self.valid_key},
        ):
            response = self.client.post(
                "/reconcile",
                headers={"X-API-Key": self.valid_key},
                json={"orders_a": [], "orders_b": []},
            )

        self.assertEqual(response.status_code, 200)

    def test_missing_server_configuration_returns_503(self):
        with patch.dict(os.environ):
            os.environ.pop("RECONCILIATION_API_KEY", None)

            response = self.client.post(
                "/reconcile",
                headers={"X-API-Key": self.valid_key},
                json={"orders_a": [], "orders_b": []},
            )

        self.assertEqual(response.status_code, 503)

    def test_save_requires_key(self):
        with patch.dict(
            os.environ,
            {"RECONCILIATION_API_KEY": self.valid_key},
        ):
            response = self.client.post(
                "/reconcile/save",
                json={"orders_a": [], "orders_b": []},
            )

        self.assertEqual(response.status_code, 401)

    def test_history_requires_key(self):
        with patch.dict(
            os.environ,
            {"RECONCILIATION_API_KEY": self.valid_key},
        ):
            response = self.client.get(
                "/reconcile/history/123"
            )

        self.assertEqual(response.status_code, 401)


if __name__ == "__main__":
    unittest.main()
