# Twiggy Genie Architecture

Twiggy Genie uses a FastAPI Commerce API, a Streamable HTTP MCP server, an
OpenRouter/OpenAI-compatible agent, and a React/Vite frontend.

```text
React frontend
  -> POST /api/agent/chat or /api/agent/chat/stream
  -> FastAPI agent service
  -> MCP Streamable HTTP client
  -> JWT-protected MCP server
  -> existing FastAPI Commerce API
  -> SQLite/SQLAlchemy
```

Authentication is custom JWT authentication. The MCP server validates the same
JWT secret and algorithm used by FastAPI and forwards the original bearer token
to Commerce API requests. It does not implement or advertise OAuth authorization.

Conversation state is persisted per authenticated user in
`AgentConversation`. Commerce carts and orders are persisted by `user_id`.
Order previews create short-lived confirmation records. Placement requires the
exact record, an unexpired ID, no previous use, and explicit confirmation.

The MCP endpoint is `http://127.0.0.1:8001/mcp`. The FastAPI endpoint is
`http://127.0.0.1:8000`. The frontend is served by Vite on port 5173.
