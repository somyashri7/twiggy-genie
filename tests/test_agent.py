from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.agent_service import AgentService
from app.config import config
from app.models import AgentConversation
from main import app


def make_service():
    service = AgentService.__new__(AgentService)
    service.user = SimpleNamespace(
        id=1,
        city="Bengaluru",
        diet="veg",
        allergens=["peanut"],
        budget=500,
    )
    return service


def make_conversation(state=None):
    return SimpleNamespace(
        conversation_id="test-conversation",
        messages=[],
        state=state or {
            "selected_restaurant": None,
            "selected_dishes": [],
            "pending_confirmation": None,
            "requires_extra_confirmation": False,
            "cart": {"items": [], "total": 0},
        },
    )


def test_search_enforces_profile_safety():
    service = make_service()
    conversation = make_conversation()

    args, error = service._safe_tool_arguments(
        "search_restaurants",
        {"city": "Mumbai", "diet": "nonveg", "max_price": 900, "allergens": []},
        conversation,
        False,
        "find food",
    )

    assert error is None
    assert args["city"] == "Bengaluru"
    assert args["diet"] == "veg"
    assert args["allergens"] == ["peanut"]
    assert args["max_price"] == 500


def test_add_rejects_profile_allergen():
    service = make_service()
    conversation = make_conversation({
        "selected_dishes": [{
            "id": "D1",
            "name": "Peanut rice",
            "veg_type": "veg",
            "jain_friendly": True,
            "allergens": ["peanut"],
            "price": 300,
        }],
        "cart": {"items": [], "total": 0},
        "pending_confirmation": None,
        "requires_extra_confirmation": False,
    })

    args, error = service._safe_tool_arguments(
        "add_to_cart",
        {"dish_id": "D1", "quantity": 1},
        conversation,
        False,
        "add it",
    )

    assert args is None
    assert "allergen" in error


def test_place_requires_preview_confirmation_id():
    service = make_service()
    conversation = make_conversation({
        "pending_confirmation": None,
        "requires_extra_confirmation": False,
        "selected_dishes": [],
        "cart": {"items": [], "total": 0},
    })

    args, error = service._safe_tool_arguments(
        "place_order",
        {"confirmation_id": "invented-id"},
        conversation,
        True,
        "yes place the order",
    )

    assert args is None
    assert "preview" in error


def test_place_requires_exact_pending_confirmation():
    service = make_service()
    conversation = make_conversation({
        "pending_confirmation": "real-confirmation-id",
        "requires_extra_confirmation": False,
        "selected_dishes": [],
        "cart": {"items": [], "total": 0},
    })

    args, error = service._safe_tool_arguments(
        "place_order",
        {"confirmation_id": "invented-id"},
        conversation,
        True,
        "yes place the order",
    )

    assert args is None
    assert "does not match" in error


def test_place_requires_explicit_confirmation():
    service = make_service()
    conversation = make_conversation({
        "pending_confirmation": "real-confirmation-id",
        "requires_extra_confirmation": False,
        "selected_dishes": [],
        "cart": {"items": [], "total": 0},
    })

    args, error = service._safe_tool_arguments(
        "place_order",
        {"confirmation_id": "real-confirmation-id"},
        conversation,
        False,
        "okay",
    )

    assert args is None
    assert "explicitly confirm" in error


def test_high_value_requires_acknowledgement():
    service = make_service()
    conversation = make_conversation({
        "pending_confirmation": "real-confirmation-id",
        "requires_extra_confirmation": True,
        "selected_dishes": [],
        "cart": {"items": [], "total": 2500},
    })

    args, error = service._safe_tool_arguments(
        "place_order",
        {"confirmation_id": "real-confirmation-id"},
        conversation,
        True,
        "yes place the order",
    )

    assert args is not None
    assert args["customer_confirmed"] is True
    assert args["high_value_acknowledged"] is True


def test_authenticated_chat_reports_missing_llm_configuration():
    previous_key = config.llm_api_key
    config.llm_api_key = None
    client = TestClient(app)

    signup = client.post("/api/auth/signup", json={
        "name": "Agent Tester",
        "email": "agent-test@example.com",
        "password": "testpassword",
        "city": "Bengaluru",
        "diet": "veg",
        "allergens": ["peanut"],
        "budget": 500,
    })
    if signup.status_code == 409:
        login = client.post("/api/auth/login", json={
            "email": "agent-test@example.com",
            "password": "testpassword",
        })
        token = login.json()["token"]
    else:
        assert signup.status_code == 200
        token = signup.json()["token"]

    response = client.post(
        "/api/agent/chat",
        headers={"Authorization": f"Bearer {token}"},
        json={"message": "Find vegetarian food under 500 rupees"},
    )

    config.llm_api_key = previous_key

    assert response.status_code == 503
    assert "AI chat is not configured" in response.json()["detail"]
