import asyncio
import os
import json
import unittest
from unittest.mock import patch

import httpx

from mcp_server.history_candidate import (
    server,
    get_server_info,
    get_reconciliation_history,
)


class MCPServerTests(unittest.TestCase):

    def setUp(self):
        env_patch = patch.dict(
            os.environ,
            {"RECONCILIATION_API_KEY": "TEST_ONLY_FAKE_KEY"},
        )

        env_patch.start()
        self.addCleanup(env_patch.stop)

    def assert_error(self, result, expected):

        self.assertEqual(result.get("status"), "error")

        code = result.get("code") or result.get("error_code")

        if code is None and isinstance(result.get("error"), dict):
            code = result["error"].get("code")

        self.assertEqual(code, expected)

        serialized = json.dumps(result)

        self.assertNotIn(
            "SIMULATED_PRIVATE_ERROR",
            serialized,
        )

        self.assertNotIn(
            "TEST_ONLY_FAKE_KEY",
            serialized,
        )

    def test_server_info(self):

        result = get_server_info()

        self.assertEqual(result["version"], "1.1")
        self.assertEqual(result["mode"], "read-only")
        self.assertEqual(result["status"], "ready")

    def test_tool_registration(self):

        tools = asyncio.run(server.list_tools())

        names = {tool.name for tool in tools}

        self.assertEqual(
            names,
            {
                "get_server_info",
                "get_reconciliation_history",
                "calculate_reconciliation",
            },
        )

    @patch("mcp_server.history_candidate.httpx.Client")
    def test_invalid_record_id(self, mock_client):

        for record_id in (0, -1):

            with self.subTest(record_id=record_id):

                result = get_reconciliation_history(record_id)

                self.assert_error(result, "INVALID_ID")

        mock_client.assert_not_called()

    @patch("mcp_server.history_candidate.httpx.Client")
    def test_get_history_success(self, mock_client):

        client = mock_client.return_value.__enter__.return_value

        record = {
            "id": 11,
            "request_data": {
                "orders_a": [],
                "orders_b": [],
            },
            "result_data": {
                "schema_version": "1.1",
                "status": "PASS",
            },
        }

        client.get.return_value = httpx.Response(
            200,
            json=record,
        )

        result = get_reconciliation_history(11)

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["data"], record)

        client.get.assert_called_once()

    def check_http_error(self, status, expected):

        with patch(
            "mcp_server.history_candidate.httpx.Client"
        ) as mock_client:

            client = mock_client.return_value.__enter__.return_value

            client.get.return_value = httpx.Response(
                status,
                json={"detail": "SIMULATED_PRIVATE_ERROR"},
            )

            result = get_reconciliation_history(11)

            self.assert_error(result, expected)

            client.get.assert_called_once()

    def test_missing_record(self):
        self.check_http_error(404, "NOT_FOUND")

    def test_authentication_failure(self):
        self.check_http_error(401, "AUTH_FAILED")

    def test_database_unavailable(self):
        self.check_http_error(503, "DATABASE_UNAVAILABLE")

    @patch("mcp_server.history_candidate.httpx.Client")
    def test_connection_failure(self, mock_client):

        client = mock_client.return_value.__enter__.return_value

        client.get.side_effect = httpx.ConnectError(
            "SIMULATED_PRIVATE_ERROR"
        )

        result = get_reconciliation_history(11)

        self.assert_error(result, "API_UNAVAILABLE")

        client.get.assert_called_once()

    def test_internal_server_error(self):
        self.check_http_error(500, "API_ERROR")


if __name__ == "__main__":
    unittest.main()
