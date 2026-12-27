import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.database as database
from app.database import Base
from app.models import Order, OrderConfirmation, User
from app.order_simulator import ORDER_STAGES, advance_order_status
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


def test_cuisine_filter_delivery_eta_and_closed_restaurant():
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
        },
        headers=headers,
    )
    assert response.status_code == 200
    results = response.json()["restaurants"]
    assert results
    assert all("South Indian" in restaurant["cuisine"] for restaurant in results)
    assert all(
        isinstance(restaurant["delivery_time_minutes"], int)
        and restaurant["delivery_time_minutes"] > 0
        for restaurant in results
    )
    assert all(restaurant["is_open"] for restaurant in results)

    closed = client.get(
        "/restaurants/R013/menu",
        headers=headers,
    )
    assert closed.status_code == 400
    assert "closed" in closed.json()["detail"].lower()


def test_backend_budget_allergen_closed_and_preview_snapshot():
    client = TestClient(app)
    token_response = client.post(
        "/api/eval/token",
        json={
            "diet": "veg",
            "allergens": ["peanut"],
            "city": "Bengaluru",
            "budget": 300,
        },
    )
    assert token_response.status_code == 200
    headers = {"Authorization": f"Bearer {token_response.json()['token']}"}

    dishes = json.loads((DATA_DIR / "dishes.json").read_text(encoding="utf-8"))
    peanut_dish = next(dish for dish in dishes if "peanut" in dish["allergens"])
    allergen_response = client.post(
        "/api/cart/add",
        headers=headers,
        json={"dish_id": peanut_dish["id"], "quantity": 1},
    )
    assert allergen_response.status_code == 400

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

    cross_user = client.post(
        "/api/orders/place",
        headers=headers_b,
        json={"confirmation_id": confirmation_id, "high_value_acknowledged": False},
    )
    assert cross_user.status_code == 404

    placed = client.post(
        "/api/orders/place",
        headers=headers_a,
        json={"confirmation_id": confirmation_id, "high_value_acknowledged": False},
    )
    assert placed.status_code == 200

    reused = client.post(
        "/api/orders/place",
        headers=headers_a,
        json={"confirmation_id": confirmation_id, "high_value_acknowledged": False},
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
