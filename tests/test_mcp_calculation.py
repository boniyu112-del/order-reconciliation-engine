import asyncio
import unittest

from mcp_server import history_candidate


class MCPCalculationTests(unittest.TestCase):

    def test_calculation_tool_registered(self):

        tools = asyncio.run(
            history_candidate.server.list_tools()
        )

        names = {tool.name for tool in tools}

        self.assertIn(
            "calculate_reconciliation",
            names,
        )

    def test_empty_orders(self):

        result = history_candidate.calculate_reconciliation(
            [],
            [],
        )

        self.assertEqual(result["schema_version"], "1.1")
        self.assertEqual(result["status"], "PASS")
        self.assertTrue(result["complete"])

    def test_amount_mismatch(self):

        status = "\u5df2\u4ed8\u6b3e"

        orders_a = [
            {
                "order_id": "MCP-001",
                "amount": 100,
                "status": status,
            }
        ]

        orders_b = [
            {
                "order_id": "MCP-001",
                "amount": 90,
                "status": status,
            }
        ]

        result = history_candidate.calculate_reconciliation(
            orders_a,
            orders_b,
        )

        self.assertEqual(result["status"], "ISSUES")

        self.assertEqual(
            result["summary"]["net_difference"],
            10,
        )

        self.assertEqual(
            result["summary"]["problem_counts"]["AMOUNT_MISMATCH"],
            1,
        )

    def test_invalid_amount(self):

        orders = [
            {
                "order_id": "MCP-002",
                "amount": -100,
                "status": "\u5df2\u4ed8\u6b3e",
            }
        ]

        result = history_candidate.calculate_reconciliation(
            orders,
            [],
        )

        self.assertEqual(result["status"], "ISSUES")

        self.assertEqual(
            result["summary"]["problem_counts"]["INVALID_AMOUNT"],
            1,
        )

        self.assertFalse(result["complete"])


if __name__ == "__main__":
    unittest.main()
