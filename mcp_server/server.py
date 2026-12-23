from mcp.server.mcpserver import MCPServer

server = MCPServer("order-reconciliation-engine")


@server.tool()
def get_server_info() -> dict:
    """Return basic information about the reconciliation MCP server."""
    return {
        "name": "Order Reconciliation Engine",
        "version": "1.1",
        "mode": "read-only",
        "status": "ready",
    }


if __name__ == "__main__":
    import asyncio

    asyncio.run(server.run_stdio_async())
