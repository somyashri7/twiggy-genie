from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.auth import get_current_user
from app.schemas import ProfileUpdate

router = APIRouter(prefix="/api/profile", tags=["User Profile"])


@router.get("")
def get_profile(
    current_user: User = Depends(get_current_user)
):
    return {
        "user_id": current_user.id,
        "name": current_user.name,
        "email": current_user.email,
        "city": current_user.city,
        "address": current_user.address or "",
        "diet": current_user.diet,
        "allergens": current_user.allergens,
        "budget": current_user.budget
    }


@router.put("")
def update_profile(
    data: ProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    updates = data.model_dump(exclude_unset=True)

    for field, value in updates.items():
        setattr(current_user, field, value)

    db.commit()
    db.refresh(current_user)

    return {
        "message": "Profile updated successfully",
        "city": current_user.city,
        "address": current_user.address or "",
        "diet": current_user.diet,
        "allergens": current_user.allergens,
        "budget": current_user.budget
    }
