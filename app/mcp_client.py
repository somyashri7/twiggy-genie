from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from app.config import config


class MCPClientError(RuntimeError):
    pass


def _failure_message(error: Exception) -> str:
    causes: list[Exception] = []
    pending: list[Exception] = [error]
    while pending:
        cause = pending.pop()
        if isinstance(cause, ExceptionGroup):
            pending.extend(cause.exceptions)
        else:
            causes.append(cause)
    if any(isinstance(cause, httpx.ConnectError) for cause in causes):
        return (
            "Cannot connect to the MCP server. Verify it is running and that MCP_URL "
            "points to its Streamable HTTP endpoint."
        )
    if any(isinstance(cause, httpx.TimeoutException) for cause in causes):
        return "The MCP server request timed out. Check the MCP server and timeout settings."
    status_error = next(
        (cause for cause in causes if isinstance(cause, httpx.HTTPStatusError)),
        None,
    )
    if status_error is not None:
        if status_error.response.status_code == 401:
            return "The MCP server rejected the bearer token. Sign in again and retry."
        return f"The MCP server returned HTTP {status_error.response.status_code}."
    detail = next((str(cause).strip() for cause in causes if str(cause).strip()), "")
    return f"MCP request failed: {detail or type(error).__name__}"


class TwiggyMCPClient:
    def __init__(self, token: str):
        self.token = token

    @asynccontextmanager
    async def _session(self) -> AsyncIterator[ClientSession]:
        timeout = httpx.Timeout(
            config.mcp_timeout_seconds,
            connect=config.mcp_connect_timeout_seconds,
            read=config.mcp_sse_read_timeout_seconds,
        )
        try:
            async with httpx.AsyncClient(
                headers={"Authorization": f"Bearer {self.token}"},
                timeout=timeout,
            ) as http_client:
                async with streamable_http_client(
                    config.mcp_url,
                    http_client=http_client,
                    terminate_on_close=True,
                ) as (read_stream, write_stream, _):
                    async with ClientSession(read_stream, write_stream) as session:
                        await session.initialize()
                        yield session
        except MCPClientError:
            raise
        except Exception as exc:
            raise MCPClientError(_failure_message(exc)) from exc

    async def list_tools(self):
        async with self._session() as session:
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
        async with self._session() as session:
            return await session.call_tool(name, arguments)
