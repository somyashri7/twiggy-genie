import asyncio
import json
import uuid
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.fastmcp import FastMCP
from jose import jwt
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from starlette.testclient import TestClient

import app.database as database
import app.mcp_client as app_mcp_client
import mcp_server.server as mcp_server
from app.config import config as app_config
from app.auth import ALGORITHM, SECRET_KEY, create_access_token
from app.database import Base
from app.mcp_client import MCPClientError, TwiggyMCPClient
from app.models import Order, User
from main import app


@pytest.fixture
def test_sessions(tmp_path, monkeypatch):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'mcp-tests.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    monkeypatch.setattr(database, "SessionLocal", sessions)
    monkeypatch.setattr(mcp_server, "SessionLocal", sessions)
    yield sessions
    engine.dispose()


@pytest.fixture(scope="module")
def mcp_http_client():
    with TestClient(
        mcp_server.mcp.streamable_http_app(),
        base_url="http://127.0.0.1:8001",
    ) as client:
        yield client


@pytest.fixture
def commerce_api_client():
    with TestClient(app) as client:
        yield client


def create_test_user(sessions, *, allergens=None, budget=500):
    db = sessions()
    user = User(
        name="MCP test",
        email=f"{uuid.uuid4()}@example.invalid",
        password_hash="unused",
        city="Bengaluru",
        diet="veg",
        budget=budget,
        allergens=allergens or [],
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(user.id)
    user_id = user.id
    db.close()
    return user_id, token


def response_payload(response):
    if response.headers.get("content-type", "").startswith("application/json"):
        return response.json()
    data = [
        line.removeprefix("data: ").strip()
        for line in response.text.splitlines()
        if line.startswith("data: ")
    ]
    assert data, response.text
    return json.loads(data[-1])


def initialize_mcp_session(client, token):
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json, text/event-stream",
    }
    response = client.post(
        "/mcp",
        headers=headers,
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "twiggy-tests", "version": "1"},
            },
        },
    )
    assert response.status_code == 200
    headers["MCP-Session-Id"] = response.headers["mcp-session-id"]
    headers["MCP-Protocol-Version"] = "2025-03-26"
    initialized = client.post(
        "/mcp",
        headers=headers,
        json={"jsonrpc": "2.0", "method": "notifications/initialized"},
    )
    assert initialized.status_code == 202
    return headers


def call_tool(client, headers, name, arguments=None, request_id=2):
    response = client.post(
        "/mcp",
        headers=headers,
        json={
            "jsonrpc": "2.0",
            "id": request_id,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments or {}},
        },
    )
    assert response.status_code == 200
    return response_payload(response)["result"]


def tool_result_data(result):
    if result.get("structuredContent") is not None:
        return result["structuredContent"]
    text = "\n".join(
        item.get("text", "")
        for item in result.get("content", [])
        if item.get("type") == "text"
    )
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


def test_jwt_verifier_accepts_valid_and_rejects_invalid_or_expired(test_sessions):
    _, token = create_test_user(test_sessions)
    verifier = mcp_server.TwiggyTokenVerifier()

    valid = asyncio.run(verifier.verify_token(token))
    invalid = asyncio.run(verifier.verify_token("not-a-jwt"))
    expired_token = jwt.encode(
        {
            "sub": "1",
            "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
        },
        SECRET_KEY,
        algorithm=ALGORITHM,
    )
    expired = asyncio.run(verifier.verify_token(expired_token))

    assert valid is not None
    assert valid.scopes == ["twiggy"]
    assert invalid is None
    assert expired is None


def test_invalid_and_expired_tokens_get_401_without_oauth_discovery(
    test_sessions, mcp_http_client
):
    expired_token = jwt.encode(
        {
            "sub": "1",
            "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
        },
        SECRET_KEY,
        algorithm=ALGORITHM,
    )

    missing = mcp_http_client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
    )
    assert missing.status_code == 401
    assert "Authentication required" in missing.text

    for token in ("not-a-jwt", expired_token):
        response = mcp_http_client.post(
            "/mcp",
            headers={"Authorization": f"Bearer {token}"},
            json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        )
        assert response.status_code == 401
        assert "resource_metadata=" not in response.headers["www-authenticate"]

    assert mcp_http_client.get("/.well-known/oauth-protected-resource/mcp").status_code == 404
    assert mcp_http_client.get("/authorize").status_code == 404
    assert mcp_http_client.post("/register").status_code == 404


def test_official_client_handles_repeated_concurrent_and_cancelled_sessions(
    test_sessions, monkeypatch, caplog
):
    user_id, token = create_test_user(test_sessions)
    server = FastMCP(
        "Twiggy lifecycle test",
        token_verifier=mcp_server.TwiggyTokenVerifier(),
        auth=mcp_server.mcp.settings.auth,
    )
    request_started = asyncio.Event()

    @server.tool()
    def authenticated_user() -> str:
        access_token = get_access_token()
        assert access_token is not None
        return access_token.client_id

    @server.tool()
    async def wait_for_cancellation() -> str:
        request_started.set()
        await asyncio.Event().wait()
        return "unexpected"

    server_app = server.streamable_http_app()
    original_async_client = httpx.AsyncClient
    monkeypatch.setattr(app_config, "mcp_url", "http://127.0.0.1:8001/mcp")

    def asgi_client(*args, **kwargs):
        return original_async_client(
            *args,
            transport=httpx.ASGITransport(app=server_app),
            base_url="http://127.0.0.1:8001",
            **kwargs,
        )

    monkeypatch.setattr(app_mcp_client.httpx, "AsyncClient", asgi_client)
    caplog.set_level("ERROR", logger="mcp.server.streamable_http")

    async def exercise():
        async with server_app.router.lifespan_context(server_app):
            async def round_trip():
                client = TwiggyMCPClient(token)
                tools = await client.list_tools()
                assert {tool["name"] for tool in tools} == {
                    "authenticated_user",
                    "wait_for_cancellation",
                }
                result = await client.call_tool("authenticated_user", {})
                assert result.content[0].text == str(user_id)

            await asyncio.gather(*(round_trip() for _ in range(4)))

            client = TwiggyMCPClient(token)
            pending = asyncio.create_task(
                client.call_tool("wait_for_cancellation", {})
            )
            await asyncio.wait_for(request_started.wait(), timeout=2)
            pending.cancel()
            with pytest.raises(asyncio.CancelledError):
                await pending
            await asyncio.sleep(0)

    asyncio.run(exercise())
    assert "Error in standalone SSE writer" not in caplog.text


def test_mcp_client_reports_connect_failure_and_recovers(test_sessions, monkeypatch):
    _, token = create_test_user(test_sessions)
    server = FastMCP("Twiggy recovery test")
    server_app = server.streamable_http_app()
    original_async_client = httpx.AsyncClient
    should_fail = True
    monkeypatch.setattr(app_config, "mcp_url", "http://127.0.0.1:8001/mcp")

    def recovering_client(*args, **kwargs):
        nonlocal should_fail
        if should_fail:
            should_fail = False
            raise httpx.ConnectError("All connection attempts failed")
        return original_async_client(
            *args,
            transport=httpx.ASGITransport(app=server_app),
            base_url="http://127.0.0.1:8001",
            **kwargs,
        )

    monkeypatch.setattr(app_mcp_client.httpx, "AsyncClient", recovering_client)

    async def exercise():
        async with server_app.router.lifespan_context(server_app):
            client = TwiggyMCPClient(token)
            with pytest.raises(MCPClientError, match="Cannot connect to the MCP server"):
                await client.list_tools()
            assert await client.list_tools() == []

    asyncio.run(exercise())


def test_authenticated_discovery_and_commerce_tool_execution_are_user_scoped(
    test_sessions, mcp_http_client, commerce_api_client, monkeypatch
):
    user_a_id, token_a = create_test_user(test_sessions, budget=5000)
    user_b_id, token_b = create_test_user(test_sessions)

    def forward_to_commerce_api(method, url, *, headers, timeout, **kwargs):
        assert headers.get("Authorization")
        return commerce_api_client.request(
            method,
            url.removeprefix(mcp_server.API_URL),
            headers=headers,
            **kwargs,
        )

    monkeypatch.setattr(mcp_server, "API_URL", "http://api.test")
    monkeypatch.setattr(httpx, "request", forward_to_commerce_api)

    headers_a = initialize_mcp_session(mcp_http_client, token_a)
    headers_b = initialize_mcp_session(mcp_http_client, token_b)

    listing = mcp_http_client.post(
        "/mcp",
        headers=headers_a,
        json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    )
    discovered = response_payload(listing)["result"]["tools"]
    expected_tools = {
        "search_restaurants",
        "get_menu",
        "add_to_cart",
        "view_cart",
        "preview_order",
        "place_order",
        "track_order",
        "cancel_order",
    }
    assert {tool["name"] for tool in discovered} == expected_tools
    schemas = {tool["name"]: tool for tool in discovered}
    for name in expected_tools:
        assert schemas[name]["inputSchema"]["type"] == "object"
        assert schemas[name]["outputSchema"]["type"] == "object"
        assert schemas[name]["outputSchema"]["properties"]
    assert {"confirmation_id", "customer_confirmed"}.issubset(
        set(schemas["place_order"]["inputSchema"]["required"])
    )
    assert {
        "cuisine",
        "max_delivery_time",
        "min_spice_level",
    }.issubset(set(schemas["search_restaurants"]["inputSchema"]["properties"]))

    exact_menu = tool_result_data(
        call_tool(
            mcp_http_client,
            headers_a,
            "get_menu",
            {"restaurant_id": "R016"},
            request_id=30,
        )
    )
    assert exact_menu["restaurant"]["name"] == "Spice Kitchen 16"
    assert len(exact_menu["menu"]) == 25
    assert all(
        {"id", "name", "price", "rating", "veg_type"}.issubset(dish)
        for dish in exact_menu["menu"]
    )

    dosa_menu = tool_result_data(
        call_tool(
            mcp_http_client,
            headers_a,
            "get_menu",
            {"restaurant_id": "R058"},
            request_id=32,
        )
    )
    assert dosa_menu["restaurant"]["id"] == "R058"
    assert dosa_menu["restaurant"]["name"] == "Dosa Darbar 58"
    assert any(
        dish["name"] == "Chettinad Chicken"
        and "peanut" not in {allergen.casefold() for allergen in dish["allergens"]}
        for dish in dosa_menu["menu"]
    )

    invalid_menu = call_tool(
        mcp_http_client,
        headers_a,
        "get_menu",
        {"restaurant_id": "R999"},
        request_id=31,
    )
    assert invalid_menu.get("isError") is True

    restaurants = tool_result_data(
        call_tool(
            mcp_http_client,
            headers_a,
            "search_restaurants",
            {"city": "Bengaluru", "diet": "veg", "max_price": 500},
            request_id=3,
        )
    )
    assert restaurants["restaurants"]

    filtered_search_args = {
        "city": "Bengaluru",
        "diet": "veg",
        "max_price": 500,
        "cuisine": "South Indian",
        "max_delivery_time": 240,
        "min_spice_level": 3,
    }
    filtered_restaurants = tool_result_data(
        call_tool(
            mcp_http_client,
            headers_a,
            "search_restaurants",
            filtered_search_args,
            request_id=34,
        )
    )
    direct_filtered_restaurants = commerce_api_client.get(
        "/restaurants/search",
        params=filtered_search_args,
    ).json()
    assert filtered_restaurants == direct_filtered_restaurants
    assert filtered_restaurants["restaurants"]
    assert all(
        "South Indian" in restaurant["cuisine"]
        for restaurant in filtered_restaurants["restaurants"]
    )

    no_quick_matches = tool_result_data(
        call_tool(
            mcp_http_client,
            headers_a,
            "search_restaurants",
            {**filtered_search_args, "max_delivery_time": 1},
            request_id=35,
        )
    )
    assert no_quick_matches["restaurants"] == []

    restaurant_id = restaurants["restaurants"][0]["id"]

    dish = None
    for candidate_restaurant in restaurants["restaurants"]:
        candidate_menu = tool_result_data(
            call_tool(
                mcp_http_client,
                headers_a,
                "get_menu",
                {"restaurant_id": candidate_restaurant["id"]},
                request_id=4,
            )
        )
        dish = next(
            (
                item
                for item in candidate_menu["menu"]
                if item["veg_type"] == "veg"
                and not item.get("allergens")
                and item["price"] <= 250
            ),
            None,
        )
        if dish:
            restaurant_id = candidate_restaurant["id"]
            break
    assert dish is not None

    added = tool_result_data(
        call_tool(
            mcp_http_client,
            headers_a,
            "add_to_cart",
            {"dish_id": dish["id"], "quantity": 2},
            request_id=5,
        )
    )
    assert added["quantity_added"] == 2

    cart_a = tool_result_data(
        call_tool(mcp_http_client, headers_a, "view_cart", request_id=6)
    )
    cart_b = tool_result_data(
        call_tool(mcp_http_client, headers_b, "view_cart", request_id=3)
    )
    assert len(cart_a["items"]) == 1
    assert cart_a["items"][0]["quantity"] == 2
    assert cart_b["items"] == []
    assert cart_b["total"] == 0
    assert cart_b.get("restaurant") is None

    updated_cart = commerce_api_client.put(
        f"/api/cart/items/{dish['id']}",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"quantity": 3},
    )
    assert updated_cart.status_code == 200
    assert tool_result_data(
        call_tool(mcp_http_client, headers_a, "view_cart", request_id=24)
    )["items"][0]["quantity"] == 3
    removed = commerce_api_client.delete(
        f"/api/cart/items/{dish['id']}",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert removed.status_code == 200
    assert tool_result_data(
        call_tool(mcp_http_client, headers_a, "view_cart", request_id=25)
    )["items"] == []
    call_tool(
        mcp_http_client,
        headers_a,
        "add_to_cart",
        {"dish_id": dish["id"], "quantity": 2},
        request_id=26,
    )

    preview = tool_result_data(
        call_tool(mcp_http_client, headers_a, "preview_order", request_id=7)
    )
    confirmation_id = preview["confirmation_id"]

    cross_user_confirmation = call_tool(
        mcp_http_client,
        headers_b,
        "place_order",
        {
            "confirmation_id": confirmation_id,
            "customer_confirmed": True,
        },
        request_id=20,
    )
    assert cross_user_confirmation.get("isError") is True

    blocked = call_tool(
        mcp_http_client,
        headers_a,
        "place_order",
        {
            "confirmation_id": confirmation_id,
            "customer_confirmed": False,
        },
        request_id=8,
    )
    assert blocked.get("isError") is True
    assert "confirmation" in str(tool_result_data(blocked)).lower()

    placed = tool_result_data(
        call_tool(
            mcp_http_client,
            headers_a,
            "place_order",
            {
                "confirmation_id": confirmation_id,
                "customer_confirmed": True,
            },
            request_id=9,
        )
    )
    assert placed["status"] == "PLACED"
    db = test_sessions()
    first_order = db.query(Order).filter(
        Order.order_number == placed["order_number"]
    ).one()
    first_order.created_at = (
        datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(seconds=30)
    )
    db.commit()
    db.close()

    ineligible_cancel = call_tool(
        mcp_http_client,
        headers_a,
        "cancel_order",
        {"order_number": placed["order_number"]},
        request_id=27,
    )
    assert ineligible_cancel.get("isError") is True

    tracked = tool_result_data(
        call_tool(
            mcp_http_client,
            headers_a,
            "track_order",
            {"order_number": placed["order_number"]},
            request_id=10,
        )
    )
    assert tracked["order_number"] == placed["order_number"]
    assert tracked["status"] == "PREPARING"

    cross_user_track = call_tool(
        mcp_http_client,
        headers_b,
        "track_order",
        {"order_number": placed["order_number"]},
        request_id=21,
    )
    cross_user_cancel = call_tool(
        mcp_http_client,
        headers_b,
        "cancel_order",
        {"order_number": placed["order_number"]},
        request_id=22,
    )
    assert cross_user_track.get("isError") is True
    assert cross_user_cancel.get("isError") is True
    assert placed["order_number"] not in str(tool_result_data(cross_user_track))
    assert placed["order_number"] not in str(tool_result_data(cross_user_cancel))

    invalid_confirmation = call_tool(
        mcp_http_client,
        headers_a,
        "place_order",
        {
            "confirmation_id": "not-a-valid-confirmation",
            "customer_confirmed": True,
        },
        request_id=11,
    )
    assert invalid_confirmation.get("isError") is True
    db = test_sessions()
    assert db.query(Order).filter(Order.user_id == user_a_id).count() == 1
    db.close()

    high_value_dish = None
    for candidate_restaurant in restaurants["restaurants"]:
        candidate_menu = tool_result_data(
            call_tool(
                mcp_http_client,
                headers_a,
                "get_menu",
                {"restaurant_id": candidate_restaurant["id"]},
                request_id=12,
            )
        )
        high_value_dish = next(
            (
                item
                for item in candidate_menu["menu"]
                if item["veg_type"] == "veg"
                and not item.get("allergens")
                and item["price"] > 100
            ),
            None,
        )
        if high_value_dish:
            break
    assert high_value_dish is not None
    high_value_quantity = 2000 // high_value_dish["price"] + 1
    call_tool(
        mcp_http_client,
        headers_a,
        "add_to_cart",
        {
            "dish_id": high_value_dish["id"],
            "quantity": high_value_quantity,
        },
        request_id=13,
    )
    high_value_preview = tool_result_data(
        call_tool(mcp_http_client, headers_a, "preview_order", request_id=14)
    )
    assert high_value_preview["total"] > 2000

    missing_high_value_ack = call_tool(
        mcp_http_client,
        headers_a,
        "place_order",
        {
            "confirmation_id": high_value_preview["confirmation_id"],
            "customer_confirmed": True,
        },
        request_id=15,
    )
    assert missing_high_value_ack.get("isError") is True
    db = test_sessions()
    assert db.query(Order).filter(Order.user_id == user_a_id).count() == 1
    db.close()

    high_value_placed = tool_result_data(
        call_tool(
            mcp_http_client,
            headers_a,
            "place_order",
            {
                "confirmation_id": high_value_preview["confirmation_id"],
                "customer_confirmed": True,
                "high_value_acknowledged": True,
            },
            request_id=16,
        )
    )
    assert high_value_placed["status"] == "PLACED"
    cancelled = tool_result_data(
        call_tool(
            mcp_http_client,
            headers_a,
            "cancel_order",
            {"order_number": high_value_placed["order_number"]},
            request_id=17,
        )
    )
    assert cancelled["status"] == "CANCELLED"
    db = test_sessions()
    assert db.query(Order).filter(Order.user_id == user_a_id).count() == 2
    db.close()

    assert user_a_id != user_b_id
