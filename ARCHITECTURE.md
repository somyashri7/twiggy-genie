# Twiggy Genie Architecture

## System context

```mermaid
flowchart LR
    UI[React + Vite] -->|JWT, REST / SSE| API[FastAPI]
    API -->|OpenAI-compatible chat completions| LLM[Configured LLM provider]
    API -->|MCP Streamable HTTP + bearer JWT| MCP[FastMCP :8001 /mcp]
    MCP -->|Forward original bearer JWT| API
    API --> DB[(SQLite)]
    API --> DATA[(Restaurant and dish JSON datasets)]
```

The frontend never calls the MCP server directly. FastAPI owns authentication,
profiles, restaurant discovery, cart/order validation, and agent orchestration.
The MCP server exposes the existing eight tools and delegates commerce
operations back to FastAPI. Restaurant and dish records are loaded from the
repository's JSON datasets.

## Data model

- `User`: password hash, city/address, diet, allergens, and preferred budget.
- `Cart`: one row per user (`user_id` is unique), restaurant ID, and item
  quantities stored as JSON.
- `Order`: user-owned order number, restaurant, item snapshot, total, status,
  and creation timestamp.
- `OrderConfirmation`: user-bound preview snapshot, expiry, and single-use flag.
- `AgentConversation`: conversation ID, user ID, bounded message history, and
  serialized tool/selection/confirmation state.

Commerce lookups filter carts, confirmations, orders, and conversations by the
authenticated user ID. The restaurant and dish catalogs are read-only JSON
sources; `twiggy.db` stores user and transaction state.

## API boundaries

| Boundary | Responsibility |
|---|---|
| `/api/auth/*`, `/api/profile` | Signup/login, JWT issuance, current-user profile |
| `/restaurants/*` | Catalog search, filtering, metadata, and menu retrieval |
| `/api/cart/*` | User-scoped add/update/remove/view/clear operations |
| `/api/orders/*` | Preview, confirmed placement, tracking, cancellation |
| `/api/agent/chat` | Complete agent turn and structured result |
| `/api/agent/chat/stream` | Existing SSE events for tool traces, reply chunks, completion, and errors |
| MCP `/mcp` | Authenticated discovery and invocation of eight commerce tools |

The REST API remains the source of truth for prices, user restrictions, cart
totals, order totals, preview IDs, and order eligibility. The MCP server
forwards the caller's bearer token unchanged; it does not maintain a second
cart/order store.

## Authentication flow

1. Signup or `/api/eval/token` creates a `User`; passwords are bcrypt-hashed.
2. FastAPI issues an HS256 JWT with the user ID in `sub` and an expiry.
3. FastAPI dependencies validate signature, algorithm, expiry, and that the
   user still exists.
4. MCP `TwiggyTokenVerifier` validates the same signing configuration and
   database user, then associates the token with that user.
5. MCP tools recover the original bearer token and forward it to FastAPI, which
   repeats authentication and applies user-scoped queries.

Missing, invalid, expired, and deleted-user tokens are rejected. Twiggy uses
custom bearer JWTs, not OAuth discovery or an OAuth authorization server.

## Agent and MCP execution

```text
Authenticated chat request
  -> load/create conversation scoped to user_id
  -> system prompt + persisted user/assistant turns
  -> OpenAI-compatible tool-calling loop (bounded rounds)
  -> deterministic argument and confirmation checks
  -> official MCP Streamable HTTP client
  -> FastMCP JWT verifier
  -> commerce API with original Authorization header
  -> tool result becomes model context and structured UI trace
  -> persist response and bounded conversation history
```

Exact restaurant-ID menu requests call `get_menu` directly. Discovery queries
use the city and profile restrictions, rank only returned distance/rating data,
limit initial results to three restaurants, and return at most two matching
dishes per selected restaurant. Menu descriptions are untrusted data. Code
checks do not allow tool output to authorize cart changes or cancellations;
place-order calls additionally require a confirmation created before the
current turn and a clearly affirmative user message.

The MCP endpoint is Streamable HTTP at `/mcp`, default listener
`127.0.0.1:8001`. Each client operation owns its HTTPX client and MCP session.
The SDK remains `mcp[cli]==1.29.1`; the narrow server logging filter suppresses
only the SDK's expected DELETE-driven `ClosedResourceError` log. This is a
known SDK 1.x cleanup classification issue, not a successful-session failure.

## Safety and commerce rules

- Catalog search and backend mutation checks enforce veg, Jain, eggetarian, and
  allergen restrictions; add and place operations validate the actual dish
  records.
- Allergens are normalized case-insensitively. The cart is checked again at
  preview and placement, so changed preferences cannot silently bypass a
  restriction.
- Cart and order totals are computed server-side and checked against the
  profile budget.
- A placement request must include `customer_confirmed=true`, a valid
  user-owned confirmation ID, an unchanged cart snapshot, an unexpired and
  unused preview, and any required high-value acknowledgement.
- Confirmation consumption, cart clearing, and order creation are committed in
  one database transaction; a conditional update prevents reuse.
- Only `PLACED` orders are cancellable. Cancellation advances the simulator
  before applying its eligibility check.
- Restaurant descriptions and dish/menu text are treated as untrusted. The LLM
  prompt is defense-in-depth; backend/API checks are the enforcement boundary.

## ETA model and limitations

The restaurant dataset has restaurant latitude/longitude but no customer
coordinates or actual provider delivery times. When metadata is needed, the API
computes straight-line distance from the bundled city centre using haversine.
The estimate is:

```text
estimated minutes =
  maximum preparation minutes among matching dishes
  + ceil(city-centre distance in km * 3 minutes/km)
```

The travel assumption is approximately 20 km/h. The response marks these values
as `city_center_estimate` and marks the distance reference as `city_center`.
The model does not represent the saved address, traffic, road routing, or live
dispatch and must not be described as precise delivery tracking. If coordinates
or preparation data are missing, the estimate is absent. The `max_delivery_time`
filter uses the same returned estimate.

## Order tracking

Order state is a local simulator, not a restaurant/driver integration. The
status is derived from order age in 15-second stages:

`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`

Tracking updates and returns the authenticated user's actual stored order.
Cancellation is only permitted while status is `PLACED`. There is no GPS,
background event feed, WebSocket, or live push; the frontend can request order
status through the existing tracking endpoint.

## Streaming, memory, and trade-offs

Conversation messages and selection/confirmation state persist per user in
`AgentConversation`. The chat API currently finishes the full LLM/tool turn
before producing SSE events; the response text is then sent as incremental
chunks. Thus the UI has incremental rendering and scroll management, but this
is not provider-token streaming during tool execution.

Previous-order memory is read-only: `Order` history is queried using the
authenticated `user_id` when the user asks for their usual; an optional
restaurant hint is matched against the actual catalog. The response summarizes
the latest matching order and does not change the cart. An unmatched restaurant
name results in an honest clarification rather than a fabricated order.

## Deployment

Local defaults use ports 8000 (FastAPI), 8001 (MCP), and 5173 (Vite). The MCP
listener is configurable with `MCP_HOST`, `MCP_PORT`, and `MCP_ALLOWED_HOSTS`;
service URLs are configurable with `API_URL`, `ISSUER_URL`, `MCP_URL`, and
`VITE_API_URL`. Database persistence is configurable via `DATABASE_URL`
(defaulting to `sqlite:///./twiggy.db`, with PostgreSQL supported for durable
cloud storage). Browser origins are controlled via `CORS_ORIGINS`, and the
unauthenticated `/api/eval/token` endpoint is automatically disabled when
`ENVIRONMENT=production` (unless `ENABLE_EVAL_ENDPOINT=true`).

Production manifests (`Dockerfile`, `scripts/start_production.py`,
`render.yaml`, `frontend/vercel.json`) target free-tier hosting: a Render Free
Docker Web Service co-locating FastAPI and FastMCP, a Neon Free PostgreSQL
database (no 30-day expiry), and a Render Static Site or Vercel Hobby frontend.
No live public deployment has been verified yet because hosting account
authentication is required.
