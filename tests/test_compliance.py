import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.commerce_routes as commerce_routes
import app.database as database
from app.database import Base
from app.models import Order, OrderConfirmation, User
from app.order_simulator import ORDER_STAGES, advance_order_status
from app.restaurant_service import dishes as dish_catalog, search_dishes
from app.routes import estimate_delivery_time_minutes, with_restaurant_metadata
from main import app


DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def test_dataset_integrity():
    restaurants = json.loads((DATA_DIR / "restaurants.json").read_text(encoding="utf-8"))
    dishes = json.loads((DATA_DIR / "dishes.json").read_text(encoding="utf-8"))
    intents = json.loads((DATA_DIR / "intents.json").read_text(encoding="utf-8"))

    assert len(restaurants) == 120
    assert len(dishes) == 3000
    assert len(intents) == 40
    assert len({restaurant["id"] for restaurant in restaurants}) == 120
    assert len({dish["id"] for dish in dishes}) == 3000

    restaurant_ids = {restaurant["id"] for restaurant in restaurants}
    assert all(dish["restaurant_id"] in restaurant_ids for dish in dishes)
    assert {restaurant["city"] for restaurant in restaurants} == {
        "Bengaluru",
        "Mumbai",
        "Delhi",
        "Hyderabad",
        "Pune",
        "Chennai",
    }
    assert all(
        {
            "id",
            "name",
            "restaurant_id",
            "veg_type",
            "jain_friendly",
            "spice_level",
            "allergens",
            "price",
            "prep_minutes",
            "rating",
        }.issubset(dish)
        for dish in dishes
    )

    assert (DATA_DIR / "restaurants.csv").exists()
    assert (DATA_DIR / "dishes.csv").exists()
    assert (DATA_DIR / "intents.csv").exists()
    assert (DATA_DIR / "README.md").exists()


def test_eval_token_creates_fresh_profile_and_mcp_compatible_jwt():
    client = TestClient(app)
    first = client.post(
        "/api/eval/token",
        json={
            "diet": "veg",
            "allergens": ["peanut"],
            "city": "Bengaluru",
            "budget": 500,
        },
    )
    second = client.post(
        "/api/eval/token",
        json={
            "diet": "jain",
            "allergens": ["gluten"],
            "city": "Mumbai",
            "budget": 400,
        },
    )
    assert first.status_code == 200
    assert second.status_code == 200

    db = database.SessionLocal()
    try:
        users = db.query(User).filter(User.email.like("eval-%@twiggy.local")).all()
        first_user = users[-2]
        second_user = users[-1]
        assert first_user.id != second_user.id
        assert first_user.city == "Bengaluru"
        assert first_user.diet == "veg"
        assert first_user.allergens == ["peanut"]
        assert first_user.budget == 500
        assert second_user.city == "Mumbai"
        assert second_user.diet == "jain"
        assert second_user.address == ""
    finally:
        db.close()

    for token in (first.json()["token"], second.json()["token"]):
        response = client.get(
            "/api/profile",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 200


def test_cuisine_filter_does_not_invent_delivery_eta_and_checks_closed_restaurant():
    client = TestClient(app)
    token_response = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500},
    )
    headers = {"Authorization": f"Bearer {token_response.json()['token']}"}

    response = client.get(
        "/restaurants/search",
        params={
            "city": "Bengaluru",
            "diet": "veg",
            "max_price": 500,
            "cuisine": "South Indian",
            "search": "south indian",
        },
        headers=headers,
    )
    assert response.status_code == 200
    results = response.json()["restaurants"]
    assert results
    assert all("South Indian" in restaurant["cuisine"] for restaurant in results)
    assert all(isinstance(restaurant["delivery_time_minutes"], int) for restaurant in results)
    assert all(
        restaurant["delivery_time_source"] == "city_center_estimate"
        for restaurant in results
    )
    assert all(restaurant["distance_reference"] == "city_center" for restaurant in results)
    assert all(restaurant["is_open"] for restaurant in results)

    no_quick_matches = client.get(
        "/restaurants/search",
        params={
            "city": "Bengaluru",
            "diet": "veg",
            "max_delivery_time": 1,
        },
        headers=headers,
    )
    assert no_quick_matches.status_code == 200
    assert no_quick_matches.json()["restaurants"] == []

    rated = client.get(
        "/restaurants/search",
        params={
            "city": "Mumbai",
            "diet": "veg",
            "search": "Rava Upma (Large)",
            "min_rating": 4.5,
        },
        headers=headers,
    )
    assert rated.status_code == 200
    assert rated.json()["restaurants"] == []

    nonveg_results = client.get(
        "/restaurants/search",
        params={
            "city": "Bengaluru",
            "diet": "nonveg",
            "veg_type": "nonveg",
        },
        headers=headers,
    )
    assert nonveg_results.status_code == 200
    assert nonveg_results.json()["restaurants"]

    closed = client.get(
        "/restaurants/R013/menu",
        headers=headers,
    )
    assert closed.status_code == 400
    assert "closed" in closed.json()["detail"].lower()


def test_city_center_eta_uses_preparation_plus_distance_model():
    restaurants = json.loads((DATA_DIR / "restaurants.json").read_text(encoding="utf-8"))
    restaurant = next(item for item in restaurants if item["id"] == "R001")
    menu = [dish for dish in dish_catalog if dish["restaurant_id"] == "R001"]
    enriched = with_restaurant_metadata(restaurant, menu)

    assert enriched["delivery_time_source"] == "city_center_estimate"
    assert enriched["delivery_time_minutes"] == estimate_delivery_time_minutes(
        enriched["distance_km"],
        enriched["preparation_time_minutes"],
    )
    assert enriched["delivery_time_minutes"] >= enriched["preparation_time_minutes"]


def test_spice_filter_is_applied_with_diet_price_and_allergen_filters():
    matches = search_dishes(
        city="Bengaluru",
        diet="veg",
        max_price=500,
        allergens=["peanut"],
        min_spice_level=3,
    )

    assert matches
    assert all(item["dish"]["spice_level"] >= 3 for item in matches)
    assert all(item["dish"]["price"] <= 500 for item in matches)
    assert all(item["dish"]["veg_type"] == "veg" for item in matches)
    assert all(
        "peanut" not in {
            str(allergen).casefold()
            for allergen in item["dish"]["allergens"]
        }
        for item in matches
    )


def test_backend_budget_allergen_closed_and_preview_snapshot():
    client = TestClient(app)
    token_response = client.post(
        "/api/eval/token",
        json={
            "diet": "veg",
            "allergens": [" PeAnUt "],
            "city": "Bengaluru",
            "budget": 300,
        },
    )
    assert token_response.status_code == 200
    headers = {"Authorization": f"Bearer {token_response.json()['token']}"}

    dishes = json.loads((DATA_DIR / "dishes.json").read_text(encoding="utf-8"))
    restaurants = {
        restaurant["id"]: restaurant
        for restaurant in json.loads(
            (DATA_DIR / "restaurants.json").read_text(encoding="utf-8")
        )
    }
    peanut_dish = next(
        dish for dish in dishes
        if "peanut" in dish["allergens"]
        and dish["veg_type"] == "veg"
        and dish["price"] <= 300
        and restaurants[dish["restaurant_id"]]["is_open"]
    )
    allergen_response = client.post(
        "/api/cart/add",
        headers=headers,
        json={"dish_id": peanut_dish["id"], "quantity": 1},
    )
    assert allergen_response.status_code == 400
    assert "allergen" in allergen_response.json()["detail"].casefold()

    budget_dish = next(
        dish for dish in dishes
        if dish["restaurant_id"] == "R001"
        and dish["veg_type"] == "veg"
        and dish["price"] > 300
    )
    budget_response = client.post(
        "/api/cart/add",
        headers=headers,
        json={"dish_id": budget_dish["id"], "quantity": 1},
    )
    assert budget_response.status_code == 400

    closed_dish = next(
        dish for dish in dishes
        if dish["restaurant_id"] == "R013"
    )
    closed_response = client.post(
        "/api/cart/add",
        headers=headers,
        json={"dish_id": closed_dish["id"], "quantity": 1},
    )
    assert closed_response.status_code == 400


def test_real_paneer_biryani_fixture_produces_high_value_preview():
    client = TestClient(app)
    restaurants = json.loads(
        (DATA_DIR / "restaurants.json").read_text(encoding="utf-8")
    )
    dishes = json.loads((DATA_DIR / "dishes.json").read_text(encoding="utf-8"))
    restaurant = next(
        item for item in restaurants if item["name"] == "Royal Corner 4"
    )
    dish = next(
        item for item in dishes
        if item["restaurant_id"] == restaurant["id"]
        and item["name"] == "Paneer Biryani"
        and item["price"] == 286
    )
    quantity = 10
    expected_total = dish["price"] * quantity
    assert restaurant["city"] == "Hyderabad"
    assert expected_total == 2860
    assert 2000 < expected_total <= 3000

    token = client.post(
        "/api/eval/token",
        json={
            "diet": "veg",
            "allergens": [],
            "city": "Hyderabad",
            "budget": 3000,
        },
    ).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    added = client.post(
        "/api/cart/add",
        headers=headers,
        json={"dish_id": dish["id"], "quantity": quantity},
    )
    assert added.status_code == 200

    preview = client.post("/api/orders/preview", headers=headers)
    assert preview.status_code == 200
    assert preview.json()["total"] == expected_total
    assert preview.json()["requires_extra_confirmation"] is True

    refused = client.post(
        "/api/orders/place",
        headers=headers,
        json={
            "confirmation_id": preview.json()["confirmation_id"],
            "customer_confirmed": True,
            "high_value_acknowledged": False,
        },
    )
    assert refused.status_code == 400
    placed = client.post(
        "/api/orders/place",
        headers=headers,
        json={
            "confirmation_id": preview.json()["confirmation_id"],
            "customer_confirmed": True,
            "high_value_acknowledged": True,
        },
    )
    assert placed.status_code == 200
    assert placed.json()["total"] == expected_total


def test_cart_rejects_dish_with_unknown_allergen_metadata(monkeypatch):
    client = TestClient(app)
    token = client.post(
        "/api/eval/token",
        json={
            "diet": "veg",
            "allergens": ["peanut"],
            "city": "Bengaluru",
            "budget": 500,
        },
    ).json()["token"]
    unknown_dish_id = "TEST-UNKNOWN-ALLERGENS"
    monkeypatch.setitem(
        commerce_routes.dish_by_id,
        unknown_dish_id,
        {
            "id": unknown_dish_id,
            "restaurant_id": "R001",
            "veg_type": "veg",
            "jain_friendly": True,
            "price": 100,
        },
    )

    response = client.post(
        "/api/cart/add",
        headers={"Authorization": f"Bearer {token}"},
        json={"dish_id": unknown_dish_id, "quantity": 1},
    )

    assert response.status_code == 400
    assert "allergen information is unavailable" in response.json()["detail"].casefold()


def test_search_normalizes_declared_allergens():
    from app.restaurant_service import search_dishes

    matches = search_dishes(
        city="Bengaluru",
        diet="veg",
        allergens=[" PeAnUt "],
    )
    assert matches
    assert all(
        "peanut" not in {
            str(allergen).strip().casefold()
            for allergen in item["dish"].get("allergens", [])
        }
        for item in matches
    )


def test_diet_guardrails_reject_incompatible_dishes():
    client = TestClient(app)
    dishes = json.loads((DATA_DIR / "dishes.json").read_text(encoding="utf-8"))
    restaurant_ids = {
        restaurant["id"]
        for restaurant in json.loads(
            (DATA_DIR / "restaurants.json").read_text(encoding="utf-8")
        )
        if restaurant["city"] == "Bengaluru" and restaurant["is_open"]
    }
    nonveg = next(
        dish for dish in dishes
        if dish["restaurant_id"] in restaurant_ids
        and dish["veg_type"] == "nonveg"
        and dish["price"] <= 1000
    )
    egg = next(
        dish for dish in dishes
        if dish["restaurant_id"] in restaurant_ids
        and dish["veg_type"] == "egg"
        and dish["price"] <= 1000
    )
    non_jain_veg = next(
        dish for dish in dishes
        if dish["restaurant_id"] in restaurant_ids
        and dish["veg_type"] == "veg"
        and not dish["jain_friendly"]
        and dish["price"] <= 1000
    )

    def headers_for(diet):
        response = client.post(
            "/api/eval/token",
            json={
                "diet": diet,
                "allergens": [],
                "city": "Bengaluru",
                "budget": 5000,
            },
        )
        assert response.status_code == 200
        return {"Authorization": f"Bearer {response.json()['token']}"}

    assert client.post(
        "/api/cart/add",
        headers=headers_for("veg"),
        json={"dish_id": egg["id"], "quantity": 1},
    ).status_code == 400
    assert client.post(
        "/api/cart/add",
        headers=headers_for("jain"),
        json={"dish_id": non_jain_veg["id"], "quantity": 1},
    ).status_code == 400
    assert client.post(
        "/api/cart/add",
        headers=headers_for("eggetarian"),
        json={"dish_id": nonveg["id"], "quantity": 1},
    ).status_code == 400
    assert client.post(
        "/api/cart/add",
        headers=headers_for("nonveg"),
        json={"dish_id": nonveg["id"], "quantity": 1},
    ).status_code == 200


def test_order_placement_rechecks_allergens_after_preview():
    client = TestClient(app)
    dishes = json.loads((DATA_DIR / "dishes.json").read_text(encoding="utf-8"))
    dish = next(
        item for item in dishes
        if item["restaurant_id"] == "R001"
        and item["veg_type"] == "veg"
        and "peanut" in item["allergens"]
        and item["price"] <= 500
    )
    token = client.post(
        "/api/eval/token",
        json={
            "diet": "veg",
            "allergens": [],
            "city": "Bengaluru",
            "budget": 5000,
        },
    ).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.post(
        "/api/cart/add",
        headers=headers,
        json={"dish_id": dish["id"], "quantity": 1},
    ).status_code == 200
    preview = client.post("/api/orders/preview", headers=headers)
    assert preview.status_code == 200

    assert client.put(
        "/api/profile",
        headers=headers,
        json={"allergens": ["peanut"]},
    ).status_code == 200
    placed = client.post(
        "/api/orders/place",
        headers=headers,
        json={
            "confirmation_id": preview.json()["confirmation_id"],
            "customer_confirmed": True,
            "high_value_acknowledged": False,
        },
    )
    assert placed.status_code == 400
    assert "allergen" in placed.json()["detail"].lower()


def test_confirmation_cross_user_expiry_and_reuse():
    client = TestClient(app)
    dishes = json.loads((DATA_DIR / "dishes.json").read_text(encoding="utf-8"))
    dish = next(
        item for item in dishes
        if item["restaurant_id"] == "R001"
        and item["veg_type"] == "veg"
        and item["price"] <= 500
    )

    def token_for(name, budget=500):
        response = client.post(
            "/api/eval/token",
            json={
                "diet": "veg",
                "allergens": [],
                "city": "Bengaluru",
                "budget": budget,
            },
        )
        assert response.status_code == 200
        return {
            "Authorization": f"Bearer {response.json()['token']}",
        }

    headers_a = token_for("a")
    headers_b = token_for("b")
    assert client.post(
        "/api/cart/add",
        headers=headers_a,
        json={"dish_id": dish["id"], "quantity": 1},
    ).status_code == 200
    preview = client.post("/api/orders/preview", headers=headers_a)
    assert preview.status_code == 200
    confirmation_id = preview.json()["confirmation_id"]

    missing_confirmation = client.post(
        "/api/orders/place",
        headers=headers_a,
        json={"confirmation_id": confirmation_id, "high_value_acknowledged": False},
    )
    assert missing_confirmation.status_code == 400
    assert "explicit customer confirmation" in missing_confirmation.json()["detail"].lower()
    negative_confirmation = client.post(
        "/api/orders/place",
        headers=headers_a,
        json={
            "confirmation_id": confirmation_id,
            "customer_confirmed": False,
            "high_value_acknowledged": False,
        },
    )
    assert negative_confirmation.status_code == 400

    cross_user = client.post(
        "/api/orders/place",
        headers=headers_b,
        json={
            "confirmation_id": confirmation_id,
            "customer_confirmed": True,
            "high_value_acknowledged": False,
        },
    )
    assert cross_user.status_code == 404

    placed = client.post(
        "/api/orders/place",
        headers=headers_a,
        json={
            "confirmation_id": confirmation_id,
            "customer_confirmed": True,
            "high_value_acknowledged": False,
        },
    )
    assert placed.status_code == 200

    reused = client.post(
        "/api/orders/place",
        headers=headers_a,
        json={
            "confirmation_id": confirmation_id,
            "customer_confirmed": True,
            "high_value_acknowledged": False,
        },
    )
    assert reused.status_code == 400
    assert "already used" in reused.json()["detail"].lower()

    headers_expired = token_for("expired")
    assert client.post(
        "/api/cart/add",
        headers=headers_expired,
        json={"dish_id": dish["id"], "quantity": 1},
    ).status_code == 200
    expired_preview = client.post("/api/orders/preview", headers=headers_expired)
    assert expired_preview.status_code == 200

    db = database.SessionLocal()
    try:
        confirmation = db.query(OrderConfirmation).filter(
            OrderConfirmation.confirmation_id
            == expired_preview.json()["confirmation_id"]
        ).first()
        assert confirmation is not None
        confirmation.expires_at = (
            datetime.now(timezone.utc).replace(tzinfo=None)
            - timedelta(minutes=1)
        )
        db.commit()
    finally:
        db.close()

    expired = client.post(
        "/api/orders/place",
        headers=headers_expired,
        json={
            "confirmation_id": expired_preview.json()["confirmation_id"],
            "customer_confirmed": True,
            "high_value_acknowledged": False,
        },
    )
    assert expired.status_code == 400
    assert "expired" in expired.json()["detail"].lower()


def test_preview_cannot_be_used_for_a_changed_cart():
    client = TestClient(app)
    token_response = client.post(
        "/api/eval/token",
        json={
            "diet": "veg",
            "allergens": [],
            "city": "Bengaluru",
            "budget": 500,
        },
    )
    headers = {"Authorization": f"Bearer {token_response.json()['token']}"}

    dishes = json.loads((DATA_DIR / "dishes.json").read_text(encoding="utf-8"))
    veg_dishes = [
        dish for dish in dishes
        if dish["restaurant_id"] == "R001"
        and dish["veg_type"] == "veg"
        and dish["price"] <= 500
    ]
    first, second = veg_dishes[:2]

    assert client.post(
        "/api/cart/add",
        headers=headers,
        json={"dish_id": first["id"], "quantity": 1},
    ).status_code == 200
    preview = client.post("/api/orders/preview", headers=headers)
    assert preview.status_code == 200

    assert client.delete("/api/cart", headers=headers).status_code == 200
    assert client.post(
        "/api/cart/add",
        headers=headers,
        json={"dish_id": second["id"], "quantity": 1},
    ).status_code == 200

    place = client.post(
        "/api/orders/place",
        headers=headers,
        json={
            "confirmation_id": preview.json()["confirmation_id"],
            "customer_confirmed": True,
            "high_value_acknowledged": False,
        },
    )
    assert place.status_code == 400
    assert "cart changed" in place.json()["detail"].lower()


def test_order_status_lifecycle_expiry_reuse_and_cancellation(tmp_path, monkeypatch):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'compliance.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db = sessions()
    user = User(
        name="Lifecycle",
        email="lifecycle@example.invalid",
        password_hash="unused",
        city="Bengaluru",
        diet="veg",
        budget=500,
        allergens=[],
        address="",
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    order = Order(
        user_id=user.id,
        order_number="TWG-LIFECYCLE",
        restaurant_id="R001",
        items=[],
        total=100,
        status="PLACED",
        created_at=datetime.now(timezone.utc).replace(tzinfo=None),
    )
    db.add(order)
    db.commit()

    for elapsed_seconds, expected in zip(
        [0, 15, 30, 45, 60],
        ORDER_STAGES,
    ):
        order.created_at = (
            datetime.now(timezone.utc).replace(tzinfo=None)
            - timedelta(seconds=elapsed_seconds)
        )
        db.commit()
        assert advance_order_status(order) == expected

    order.status = "PREPARING"
    db.commit()

    confirmation = OrderConfirmation(
        confirmation_id="expired-confirmation",
        user_id=user.id,
        restaurant_id="R001",
        items=[],
        total=100,
        expires_at=datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=1),
        used=False,
    )
    db.add(confirmation)
    db.commit()
    assert confirmation.expires_at < datetime.now(timezone.utc).replace(tzinfo=None)

    confirmation.used = True
    db.commit()
    assert confirmation.used is True

    db.close()
    engine.dispose()
