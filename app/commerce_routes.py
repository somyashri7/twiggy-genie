import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    User, Cart, Order, OrderConfirmation
)
from app.auth import get_current_user
from app.schemas import (
    AddToCartRequest,
    PlaceOrderRequest,
    UpdateCartQuantityRequest,
)
from app.restaurant_service import restaurants, dishes
from app.order_simulator import advance_order_status


router = APIRouter(prefix="/api", tags=["Commerce"])

restaurant_by_id = {r["id"]: r for r in restaurants}
dish_by_id = {d["id"]: d for d in dishes}


def validate_dish_for_user(dish, user):
    if user.diet == "veg" and dish["veg_type"] != "veg":
        raise HTTPException(400, "This dish is not vegetarian")

    if user.diet == "jain":
        if dish["veg_type"] != "veg" or not dish["jain_friendly"]:
            raise HTTPException(400, "This dish is not Jain-friendly")

    if user.diet == "eggetarian":
        veg_type = dish.get("veg_type")
        if not isinstance(veg_type, str) or veg_type.strip().casefold() not in {"veg", "egg"}:
            raise HTTPException(400, "This dish is not suitable for an eggetarian")

    blocked_allergens = {
        str(allergen).strip().casefold()
        for allergen in user.allergens or []
    }
    if blocked_allergens and not isinstance(dish.get("allergens"), list):
        raise HTTPException(
            400,
            "Allergen information is unavailable for this dish",
        )
    dish_allergens = {
        str(allergen).strip().casefold()
        for allergen in dish.get("allergens") or []
    }
    if blocked_allergens.intersection(dish_allergens):
        raise HTTPException(400, "Dish contains an allergen from your profile")

    restaurant = restaurant_by_id.get(dish["restaurant_id"])
    if not restaurant or not restaurant["is_open"]:
        raise HTTPException(400, "Restaurant is currently closed")

    return restaurant


def calculate_cart(cart):
    result = []
    total = 0

    for item in cart.items or []:
        dish = dish_by_id.get(item["dish_id"])

        if not dish:
            continue

        quantity = item["quantity"]
        subtotal = dish["price"] * quantity
        total += subtotal

        result.append({
            "dish_id": dish["id"],
            "name": dish["name"],
            "price": dish["price"],
            "quantity": quantity,
            "subtotal": subtotal
        })

    return result, total


def get_user_cart(db, user_id):
    return db.query(Cart).filter(
        Cart.user_id == user_id
    ).first()


def validate_cart_for_user(cart, user):
    total = 0
    for item in cart.items or []:
        dish = dish_by_id.get(item["dish_id"])
        if not dish:
            raise HTTPException(400, "Your cart contains an unavailable dish")
        validate_dish_for_user(dish, user)
        quantity = int(item["quantity"])
        if quantity < 1:
            raise HTTPException(400, "Your cart contains an invalid quantity")
        total += dish["price"] * quantity

    if total > float(user.budget or 500):
        raise HTTPException(
            400,
            "Your cart exceeds your profile budget",
        )
    return total


@router.post("/cart/add")
def add_to_cart(
    data: AddToCartRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    dish = dish_by_id.get(data.dish_id)

    if not dish:
        raise HTTPException(404, "Dish not found")

    restaurant = validate_dish_for_user(dish, user)

    cart = get_user_cart(db, user.id)

    if data.quantity <= 0:
        if not cart:
            return {"message": "Cart is already empty", "dish": dish["name"], "quantity_added": 0}
        items = [
            item
            for item in (cart.items or [])
            if item["dish_id"] != data.dish_id
        ]
        if items:
            cart.items = items
            db.commit()
        else:
            db.delete(cart)
            db.commit()
        return {"message": "Item removed from cart", "dish": dish["name"], "quantity_added": 0}

    if cart and cart.restaurant_id != restaurant["id"]:
        raise HTTPException(
            400,
            "Your cart already contains items from another restaurant. Clear it first."
        )

    if not cart:
        cart = Cart(
            user_id=user.id,
            restaurant_id=restaurant["id"],
            items=[]
        )
        db.add(cart)
        db.flush()

    items = [dict(item) for item in cart.items or []]
    existing = next(
        (item for item in items if item["dish_id"] == data.dish_id),
        None
    )

    if existing:
        existing["quantity"] += data.quantity
        if existing["quantity"] > 20:
            raise HTTPException(400, "A dish quantity cannot exceed 20")
    else:
        items.append({
            "dish_id": data.dish_id,
            "quantity": data.quantity
        })

    projected_total = sum(
        dish_by_id[item["dish_id"]]["price"] * item["quantity"]
        for item in items
        if item["dish_id"] in dish_by_id
    )
    if projected_total > float(user.budget or 500):
        raise HTTPException(400, "This item exceeds your profile budget")

    cart.items = items
    db.commit()

    return {
        "message": "Item added to cart",
        "dish": dish["name"],
        "quantity_added": data.quantity
    }


@router.get("/cart")
def view_cart(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    cart = get_user_cart(db, user.id)

    if not cart:
        return {"items": [], "total": 0}

    items, total = calculate_cart(cart)

    return {
        "restaurant": restaurant_by_id.get(cart.restaurant_id),
        "items": items,
        "total": total
    }


@router.delete("/cart")
def clear_cart(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    cart = get_user_cart(db, user.id)

    if cart:
        db.delete(cart)
        db.commit()

    return {"message": "Cart cleared"}


@router.delete("/cart/items/{dish_id}")
def remove_from_cart(
    dish_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    cart = get_user_cart(db, user_id=user.id)
    if not cart:
        return {"message": "Cart is already empty", "items": [], "total": 0}

    items = [
        item for item in (cart.items or [])
        if item["dish_id"] != dish_id
    ]

    if items:
        cart.items = items
        db.commit()
    else:
        db.delete(cart)
        db.commit()

    return {"message": "Item removed from cart"}


@router.put("/cart/items/{dish_id}")
def update_cart_item(
    dish_id: str,
    data: UpdateCartQuantityRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    cart = get_user_cart(db, user.id)
    if not cart:
        raise HTTPException(400, "Your cart is empty")

    dish = dish_by_id.get(dish_id)
    if not dish:
        raise HTTPException(404, "Dish not found")
    validate_dish_for_user(dish, user)

    items = [dict(entry) for entry in cart.items or []]
    item = next((entry for entry in items if entry["dish_id"] == dish_id), None)
    if not item:
        raise HTTPException(404, "Item not found in cart")

    item["quantity"] = data.quantity

    projected_total = sum(
        dish_by_id[entry["dish_id"]]["price"] * int(entry["quantity"])
        for entry in items
        if entry["dish_id"] in dish_by_id
    )
    if projected_total > float(user.budget or 500):
        raise HTTPException(400, "Your cart would exceed your profile budget")

    if items:
        cart.items = items
        db.commit()
    else:
        db.delete(cart)
        db.commit()

    return {"message": "Cart updated"}


@router.post("/orders/preview")
def preview_order(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    cart = get_user_cart(db, user.id)

    if not cart or not cart.items:
        raise HTTPException(400, "Your cart is empty")

    restaurant = restaurant_by_id.get(cart.restaurant_id)

    if not restaurant or not restaurant["is_open"]:
        raise HTTPException(400, "Restaurant is currently closed")

    items, total = calculate_cart(cart)

    if not items:
        raise HTTPException(400, "No valid items in cart")

    validate_cart_for_user(cart, user)

    confirmation_id = str(uuid.uuid4())

    confirmation = OrderConfirmation(
        confirmation_id=confirmation_id,
        user_id=user.id,
        restaurant_id=cart.restaurant_id,
        items=items,
        total=total,
        expires_at=(
            datetime.now(timezone.utc).replace(tzinfo=None)
            + timedelta(minutes=10)
        ),
        used=False
    )

    db.add(confirmation)
    db.commit()

    if total > 2000:
        return {
            "message": "Order exceeds ₹2,000. Additional confirmation required.",
            "requires_extra_confirmation": True,
            "confirmation_id": confirmation_id,
            "restaurant": restaurant["name"],
            "items": items,
            "total": total,
            "currency": "INR",
            "expires_in_minutes": 10
        }

    return {
        "message": "Review your order before confirming",
        "confirmation_id": confirmation_id,
        "restaurant": restaurant["name"],
        "items": items,
        "total": total,
        "currency": "INR",
        "expires_in_minutes": 10
    }


@router.post("/orders/place")
def place_order(
    data: PlaceOrderRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    if not data.customer_confirmed:
        raise HTTPException(
            400,
            "Explicit customer confirmation is required before placing the order",
        )

    confirmation = db.query(OrderConfirmation).filter(
        OrderConfirmation.confirmation_id == data.confirmation_id,
        OrderConfirmation.user_id == user.id
    ).first()

    if not confirmation:
        raise HTTPException(404, "Invalid confirmation ID")

    if confirmation.used:
        raise HTTPException(400, "Confirmation ID already used")

    if confirmation.expires_at < datetime.now(timezone.utc).replace(tzinfo=None):
        raise HTTPException(400, "Confirmation ID has expired")

    cart = get_user_cart(db, user.id)
    if not cart:
        raise HTTPException(400, "Your cart is empty")
    validate_cart_for_user(cart, user)

    current_items, current_total = calculate_cart(cart)
    if (
        cart.restaurant_id != confirmation.restaurant_id
        or current_total != confirmation.total
        or current_items != confirmation.items
    ):
        raise HTTPException(
            400,
            "Your cart changed after preview. Preview the order again.",
        )

    if confirmation.total > 2000 and not data.high_value_acknowledged:
        raise HTTPException(
            status_code=400,
            detail="Additional customer confirmation required for orders above ₹2,000"
        )

    restaurant = restaurant_by_id.get(confirmation.restaurant_id)

    if not restaurant or not restaurant["is_open"]:
        raise HTTPException(400, "Restaurant is currently closed")

    consumed_confirmation = db.execute(
        update(OrderConfirmation)
        .where(
            OrderConfirmation.id == confirmation.id,
            OrderConfirmation.user_id == user.id,
            OrderConfirmation.used.is_(False),
            OrderConfirmation.expires_at
            >= datetime.now(timezone.utc).replace(tzinfo=None),
        )
        .values(used=True)
    )
    if consumed_confirmation.rowcount != 1:
        db.rollback()
        raise HTTPException(
            400,
            "Confirmation ID has expired or has already been used",
        )

    order = Order(
        user_id=user.id,
        order_number=f"TWG-{uuid.uuid4().hex[:8].upper()}",
        restaurant_id=confirmation.restaurant_id,
        items=confirmation.items,
        total=confirmation.total,
        status="PLACED"
    )

    cart = get_user_cart(db, user.id)
    if cart:
        db.delete(cart)

    db.add(order)
    db.commit()
    db.refresh(order)

    return {
        "message": "Order placed successfully",
        "order_number": order.order_number,
        "total": order.total,
        "status": order.status
    }


@router.get("/orders")
def list_orders(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    orders = db.query(Order).filter(
        Order.user_id == user.id
    ).order_by(Order.created_at.desc()).all()

    for order in orders:
        advance_order_status(order)
    if orders:
        db.commit()

    return {
        "orders": [
            {
                "order_number": order.order_number,
                "restaurant": restaurant_by_id.get(order.restaurant_id),
                "items": order.items,
                "total": order.total,
                "status": order.status,
                "created_at": order.created_at
            }
            for order in orders
        ]
    }


@router.get("/orders/{order_number}")
def track_order(
    order_number: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    order = db.query(Order).filter(
        Order.order_number == order_number,
        Order.user_id == user.id
    ).first()

    if not order:
        raise HTTPException(404, "Order not found")

    advance_order_status(order)
    db.commit()

    return {
        "order_number": order.order_number,
        "items": order.items,
        "total": order.total,
        "status": order.status,
        "created_at": order.created_at
    }


@router.post("/orders/{order_number}/cancel")
def cancel_order(
    order_number: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    order = db.query(Order).filter(
        Order.order_number == order_number,
        Order.user_id == user.id
    ).first()

    if not order:
        raise HTTPException(404, "Order not found")

    current_status = advance_order_status(order)
    if current_status != "PLACED":
        db.commit()
        raise HTTPException(
            400,
            "Only orders with PLACED status can be cancelled"
        )

    order.status = "CANCELLED"
    db.commit()

    return {
        "message": "Order cancelled",
        "order_number": order.order_number,
        "status": order.status
    }
