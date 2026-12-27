## Local setup

Create a local environment file and generate a strong JWT signing secret before
starting either service. The root `.env` file is ignored by Git.

```powershell
Copy-Item .env.example .env
$secret = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
(Get-Content .env) -replace '^JWT_SECRET_KEY=.*$', "JWT_SECRET_KEY=$secret" | Set-Content .env
Remove-Variable secret
```

If the virtual environment has not been created yet, use an installed Python
interpreter in place of `.\.venv\Scripts\python.exe` for the secret-generation
command. Keep the generated value private; never commit `.env` or paste its
contents into logs or issue reports. The backend and MCP server must use the
same `JWT_SECRET_KEY` value. The application fails at startup if it is missing
or blank.

## Run the local API and MCP server

From the project root, start each service in a separate terminal:

```powershell
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
.\.venv\Scripts\python.exe -m mcp_server.server
```

The MCP server accepts the FastAPI JWT in the `Authorization` header. For the
current MCP Inspector, configure a Streamable HTTP server at
`http://127.0.0.1:8001/mcp` with this custom header:

```text
Authorization: Bearer <FastAPI JWT>
```

Alternatively, launch the Inspector with:

```powershell
npx @modelcontextprotocol/inspector --server-url http://127.0.0.1:8001/mcp --transport http --header "Authorization: Bearer <FastAPI JWT>"
```

Use the MCP server's custom header setting rather than its OAuth flow; Twiggy
does not provide an OAuth authorization server. The Inspector's own
`MCP_INSPECTOR_API_TOKEN` protects the Inspector UI/API and is separate from
the `Authorization` header sent to Twiggy.

## Compliance verification

The supplied JSON datasets contain 120 restaurants, 3,000 dishes, and 40 intents.
Derived CSV exports and dataset documentation are included in `data/`.

The live 25-intent evaluation ran on 2026-12-23 with the real OpenRouter-configured
agent endpoint:

| Metric | Result |
|---|---:|
| Intents run | 25 |
| Task success rate | 100% |
| Constraint violations | 0 |
| Allergen violations | 0 |
| Dietary violations | 0 |
| Average tool calls | 2.84 |
| Average latency | 9.78 seconds |
| Model cost | Not exposed by the configured provider |

The 25-intent evaluation is reproducible with:

```powershell
.\.venv\Scripts\python.exe scripts\evaluate_agent.py
```