import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.auth import verify_password
from app.database import Base, get_db
from app.models import User
from main import app


@pytest.fixture
def isolated_client(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'auth-profile-tests.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_get_db():
        db = sessions()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            yield client, sessions
    finally:
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()


def test_signup_login_password_hash_and_profile_persistence(isolated_client):
    client, sessions = isolated_client
    email = f"{uuid.uuid4().hex}@example.com"
    password = "strong-test-password"
    signup = client.post(
        "/api/auth/signup",
        json={
            "name": "Profile Test",
            "email": email,
            "password": password,
            "city": "Hyderabad",
            "address": "Test delivery address",
            "diet": "eggetarian",
            "allergens": ["soy"],
            "budget": 750,
        },
    )

    assert signup.status_code == 200
    token = signup.json()["token"]
    db = sessions()
    try:
        user = db.query(User).filter(User.email == email).one()
        assert user.password_hash != password
        assert verify_password(password, user.password_hash)
        user_id = user.id
    finally:
        db.close()

    headers = {"Authorization": f"Bearer {token}"}
    profile = client.get("/api/profile", headers=headers)
    assert profile.status_code == 200
    assert profile.json() == {
        "user_id": user_id,
        "name": "Profile Test",
        "email": email,
        "city": "Hyderabad",
        "address": "Test delivery address",
        "diet": "eggetarian",
        "allergens": ["soy"],
        "budget": 750,
    }

    updated = client.put(
        "/api/profile",
        headers=headers,
        json={"address": "Updated address", "allergens": ["peanut", "soy"]},
    )
    assert updated.status_code == 200
    assert client.get("/api/profile", headers=headers).json()["address"] == "Updated address"
    assert client.get("/api/profile", headers=headers).json()["allergens"] == ["peanut", "soy"]

    duplicate = client.post(
        "/api/auth/signup",
        json={
            "name": "Duplicate",
            "email": email,
            "password": password,
            "city": "Hyderabad",
        },
    )
    assert duplicate.status_code == 409

    login = client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200
    assert client.get(
        "/api/profile",
        headers={"Authorization": f"Bearer {login.json()['token']}"},
    ).status_code == 200


def test_signup_rejects_invalid_profile_and_password(isolated_client):
    client, _ = isolated_client
    response = client.post(
        "/api/auth/signup",
        json={
            "name": "Invalid",
            "email": f"{uuid.uuid4().hex}@example.com",
            "password": "short",
            "city": "Hyderabad",
            "diet": "pescatarian",
            "budget": 0,
        },
    )
    assert response.status_code == 422
