import asyncio
import os
from pathlib import Path

import httpx
from mcp.server.mcpserver import MCPServer


server = MCPServer("order-reconciliation-engine")


def load_api_key() -> str:
    key = os.environ.get("RECONCILIATION_API_KEY")

    if key:
        return key

    env_file = Path(__file__).resolve().parents[1] / ".env"

    if not env_file.exists():
        raise RuntimeError("API key configuration missing")

    for line in env_file.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()

        if not line or line.startswith("#"):
            continue

        name, separator, value = line.partition("=")

        if separator and name.strip() == "RECONCILIATION_API_KEY":
            key = value.strip().strip('"').strip("'")

            if key:
                return key

    raise RuntimeError("API key configuration missing")


@server.tool()
def get_server_info() -> dict:
    """Return basic information about this MCP server."""
    return {
        "name": "Order Reconciliation Engine",
        "version": "1.1",
        "mode": "read-only",
        "status": "ready",
    }


@server.tool()
def get_reconciliation_history(record_id: int) -> dict:
    """Read a historical reconciliation record by positive record ID."""

    if isinstance(record_id, bool) or not isinstance(record_id, int):
        return {
            "status": "error",
            "code": "INVALID_ID",
            "message": "Record ID must be an integer",
        }

    if record_id <= 0:
        return {
            "status": "error",
            "code": "INVALID_ID",
            "message": "Record ID must be positive",
        }

    api_key = load_api_key()

    url = (
        "http://127.0.0.1:18000"
        f"/reconcile/history/{record_id}"
    )

    try:
        with httpx.Client(
            timeout=10,
            trust_env=False,
        ) as client:
            response = client.get(
                url,
                headers={"X-API-Key": api_key},
            )

    except httpx.RequestError:
        return {
            "status": "error",
            "code": "API_UNAVAILABLE",
            "message": "Reconciliation API unavailable",
        }

    if response.status_code == 404:
        return {
            "status": "error",
            "code": "NOT_FOUND",
            "message": "Reconciliation record not found",
        }

    if response.status_code in (401, 403):
        return {
            "status": "error",
            "code": "AUTH_FAILED",
            "message": "Reconciliation API authentication failed",
        }

    if response.status_code == 503:
        return {
            "status": "error",
            "code": "DATABASE_UNAVAILABLE",
            "message": "Database temporarily unavailable",
        }

    if response.status_code != 200:
        return {
            "status": "error",
            "code": "API_ERROR",
            "message": "Reconciliation API request failed",
            "http_status": response.status_code,
        }

    try:
        record = response.json()
    except ValueError:
        return {
            "status": "error",
            "code": "INVALID_RESPONSE",
            "message": "API returned invalid JSON",
        }

    return {
        "status": "success",
        "record_id": record_id,
        "data": record,
    }



@server.tool()
def calculate_reconciliation(
    orders_a: list[object],
    orders_b: list[object],
) -> dict:
    """Compare two order lists without saving to the database."""

    from src.reconciliation import reconcile_orders

    return reconcile_orders(
        orders_a,
        orders_b,
    )


if __name__ == "__main__":
    asyncio.run(server.run_stdio_async())
