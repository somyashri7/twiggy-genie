import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from app.config import config


class MCPClientError(RuntimeError):
    pass


class TwiggyMCPClient:
    def __init__(self, token: str):
        self.token = token

    async def list_tools(self):
        headers = {"Authorization": f"Bearer {self.token}"}
        async with httpx.AsyncClient(
            headers=headers,
            timeout=config.mcp_timeout_seconds,
        ) as http_client:
            async with streamable_http_client(
                config.mcp_url,
                http_client=http_client,
            ) as (read_stream, write_stream, _):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    result = await session.list_tools()
                    return [
                        {
                            "name": tool.name,
                            "description": tool.description,
                            "input_schema": tool.inputSchema,
                        }
                        for tool in result.tools
                    ]

    async def call_tool(self, name: str, arguments: dict):
        headers = {"Authorization": f"Bearer {self.token}"}
        try:
            async with httpx.AsyncClient(
                headers=headers,
                timeout=config.mcp_timeout_seconds,
            ) as http_client:
                async with streamable_http_client(
                    config.mcp_url,
                    http_client=http_client,
                ) as (read_stream, write_stream, _):
                    async with ClientSession(read_stream, write_stream) as session:
                        await session.initialize()
                        return await session.call_tool(name, arguments)
        except Exception as exc:
            raise MCPClientError(f"MCP tool '{name}' failed: {exc}") from exc
