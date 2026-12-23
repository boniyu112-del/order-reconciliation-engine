import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from psycopg import OperationalError

from api.main import app


class PersistenceAPIErrorTests(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(app, headers={"X-API-Key": "TEST_ONLY_API_KEY_123456789"})

    @patch("api.main.save_reconciliation_run")
    def test_database_save_failure(self, mock_save):
        with patch.dict(os.environ, {"RECONCILIATION_API_KEY": "TEST_ONLY_API_KEY_123456789"}):
            mock_save.side_effect = OperationalError(
                "SECRET_DATABASE_CONNECTION_DETAILS"
            )

            response = self.client.post(
                "/reconcile/save",
                json={
                    "orders_a": [],
                    "orders_b": [],
                },
            )

            self.assertEqual(response.status_code, 503)
            self.assertNotIn(
                "SECRET_DATABASE_CONNECTION_DETAILS",
                response.text,
            )

    @patch("api.main.get_reconciliation_run")
    def test_database_read_failure(self, mock_get):
        with patch.dict(os.environ, {"RECONCILIATION_API_KEY": "TEST_ONLY_API_KEY_123456789"}):
            mock_get.side_effect = OperationalError(
                "SECRET_DATABASE_CONNECTION_DETAILS"
            )

            response = self.client.get(
                "/reconcile/history/123"
            )

            self.assertEqual(response.status_code, 503)
            self.assertNotIn(
                "SECRET_DATABASE_CONNECTION_DETAILS",
                response.text,
            )


if __name__ == "__main__":
    unittest.main()
