from datetime import datetime, timezone

from app.models import Order

ORDER_STAGES = [
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED"
]

STAGE_DURATION_SECONDS = 15


def advance_order_status(order: Order) -> str:
    if order.status == "CANCELLED":
        return "CANCELLED"

    if order.created_at is None:
        raise ValueError("Order is missing its creation timestamp")

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    elapsed = now - order.created_at

    completed_stages = int(
        elapsed.total_seconds() // STAGE_DURATION_SECONDS
    )

    stage_index = min(
        max(completed_stages, 0),
        len(ORDER_STAGES) - 1
    )

    status = ORDER_STAGES[stage_index]
    order.status = status

    return status
