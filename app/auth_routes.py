import os
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas import (
    SignupRequest,
    LoginRequest,
    EvalTokenRequest
)
from app.auth import (
    hash_password,
    verify_password,
    create_access_token
)

router = APIRouter(prefix="/api", tags=["Authentication"])


@router.post("/auth/signup")
def signup(data: SignupRequest, db: Session = Depends(get_db)):

    existing_user = db.query(User).filter(
        User.email == data.email
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    user = User(
        name=data.name,
        email=data.email,
        password_hash=hash_password(data.password),
        city=data.city,
        address=data.address,
        diet=data.diet,
        allergens=data.allergens,
        budget=data.budget
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id)

    return {
        "message": "Account created successfully",
        "token": token,
        "user_id": user.id
    }


@router.post("/auth/login")
def login(data: LoginRequest, db: Session = Depends(get_db)):

    user = db.query(User).filter(
        User.email == data.email
    ).first()

    if not user or not verify_password(
        data.password,
        user.password_hash
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    token = create_access_token(user.id)

    return {
        "message": "Login successful",
        "token": token,
        "user_id": user.id
    }


def _eval_endpoint_enabled() -> bool:
    explicit = os.getenv("ENABLE_EVAL_ENDPOINT")
    if explicit is not None:
        return explicit.strip().casefold() in {"1", "true", "yes", "on"}
    return os.getenv("ENVIRONMENT", "development").strip().casefold() != "production"


@router.post("/eval/token")
def create_eval_token(
    data: EvalTokenRequest,
    db: Session = Depends(get_db)
):
    if not _eval_endpoint_enabled():
        raise HTTPException(
            status_code=403,
            detail="Evaluation token endpoint is disabled in this environment",
        )
    # Each evaluation receives a completely new user.
    unique_email = f"eval-{uuid.uuid4().hex}@twiggy.local"

    user = User(
        name="Evaluation User",
        email=unique_email,
        password_hash=hash_password(uuid.uuid4().hex),
        city=data.city,
        address=data.address,
        diet=data.diet,
        allergens=data.allergens,
        budget=data.budget
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id)

    return {"token": token}
