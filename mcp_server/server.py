import os
import sys
import time
import logging
import faulthandler
import traceback
from pathlib import Path
from typing import Literal, NotRequired, TypedDict

_BOOT_STARTED = time.monotonic()


def _boot_log(message: str) -> None:
    elapsed = time.monotonic() - _BOOT_STARTED
    print(f"[mcp-boot] +{elapsed:.2f}s {message}", flush=True)


_boot_log(f"process started (pid={os.getpid()})")
# If imports stall on a cold instance, emit the active Python stack once so
# deployment logs identify the blocking import or initialization call.
faulthandler.dump_traceback_later(15, file=sys.stderr, repeat=False)

import anyio
import httpx
from jose import jwt, JWTError
from pydantic import AnyHttpUrl

from mcp.server.fastmcp import FastMCP
from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.auth.settings import AuthSettings
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.transport_security import TransportSecuritySettings

_boot_log("third-party imports complete")

PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app.config import config as app_config
from app.database import SessionLocal
from app.models import User

SECRET_KEY = app_config.jwt_secret_key
if not SECRET_KEY or not SECRET_KEY.strip():
    raise RuntimeError(
        "JWT_SECRET_KEY is required. Set it in the project-root .env file "
        "or environment before starting the application."
    )
ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")

_boot_log("app imports complete")


API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")
MCP_HOST = (os.getenv("MCP_HOST") or "127.0.0.1").strip()
MCP_PORT = int((os.getenv("MCP_PORT") or "8001").strip())
ISSUER_URL = os.getenv("ISSUER_URL", "http://127.0.0.1:8000")
MCP_ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv("MCP_ALLOWED_HOSTS", "").split(",")
    if host.strip()
]


class RestaurantResult(TypedDict, total=False):
    id: str
    name: str
    city: str
    cuisine: str
    description: str
    lat: float
    lng: float
    rating: float
    open_hours: str
    is_open: bool
    price_band: int
    distance_km: float | None
    distance_reference: str | None
    preparation_time_minutes: int | None
    delivery_time_minutes: int | None
    delivery_time_source: str | None


class DishResult(TypedDict):
    id: str
    restaurant_id: str
    name: str
    veg_type: Literal["veg", "nonveg", "egg"]
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: int
    prep_minutes: int
    rating: float
    description: NotRequired[str]


class CartItemResult(TypedDict):
    dish_id: str
    name: str
    price: float
    quantity: int
    subtotal: float


class RestaurantSearchResult(TypedDict):
    total: int
    restaurants: list[RestaurantResult]


class MenuResult(TypedDict):
    restaurant: RestaurantResult
    total_dishes: int
    menu: list[DishResult]


class AddToCartResult(TypedDict):
    message: str
    dish: str
    quantity_added: int


class CartResult(TypedDict):
    items: list[CartItemResult]
    total: float
    restaurant: NotRequired[RestaurantResult | None]


class OrderPreviewResult(TypedDict):
    message: str
    confirmation_id: str
    restaurant: str
    items: list[CartItemResult]
    total: float
    currency: str
    expires_in_minutes: int
    requires_extra_confirmation: NotRequired[bool | None]


class PlacedOrderResult(TypedDict):
    message: str
    order_number: str
    total: float
    status: str


class TrackedOrderResult(TypedDict):
    order_number: str
    items: list[CartItemResult]
    total: float
    status: str
    created_at: str


class CancelledOrderResult(TypedDict):
    message: str
    order_number: str
    status: str


class _ExpectedStreamCloseFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if (
            record.name == "mcp.server.streamable_http"
            and record.getMessage() == "Error in standalone SSE writer"
            and record.exc_info is not None
            and isinstance(record.exc_info[1], anyio.ClosedResourceError)
        ):
            return False
        return True


# MCP 1.x logs DELETE-driven standalone SSE closure as an error; it is normal
# session cleanup and is handled explicitly by the upstream 2.x transport.
logging.getLogger("mcp.server.streamable_http").addFilter(_ExpectedStreamCloseFilter())


# --------------------------------------------------
# 1. Authenticate users using existing Twiggy JWTs
# --------------------------------------------------

class TwiggyTokenVerifier(TokenVerifier):

    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            payload = jwt.decode(
                token,
                SECRET_KEY,
                algorithms=[ALGORITHM]
            )

            user_id = int(payload["sub"])
            expires_at = int(payload["exp"])

            db = SessionLocal()
            try:
                user = db.query(User).filter(
                    User.id == user_id
                ).first()
            finally:
                db.close()

            if not user:
                return None

            return AccessToken(
                token=token,
                client_id=str(user_id),
                scopes=["twiggy"],
                expires_at=expires_at,
            )

        except (JWTError, ValueError, KeyError, TypeError):
            return None


_transport_security = (
    TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=MCP_ALLOWED_HOSTS,
    )
    if MCP_ALLOWED_HOSTS
    else None
)

mcp = FastMCP(
    "Twiggy Genie",
    host=MCP_HOST,
    port=MCP_PORT,
    instructions=(
        "Food ordering assistant tools. "
        "Always respect user dietary restrictions and allergens. "
        "Preview orders and obtain customer confirmation before placement."
    ),
    token_verifier=TwiggyTokenVerifier(),
    auth=AuthSettings(
        issuer_url=AnyHttpUrl(ISSUER_URL),
        # Twiggy JWTs are supplied as custom bearer headers, not obtained from
        # an OAuth authorization server. Omitting resource_server_url prevents
        # the SDK from advertising OAuth protected-resource metadata.
        resource_server_url=None,
        required_scopes=["twiggy"],
        validate_token_resource=False
    ),
    transport_security=_transport_security,
)


# --------------------------------------------------
# 2. Get authenticated user's token
# --------------------------------------------------

def get_user_token():
    access_token = get_access_token()

    if access_token is None:
        raise RuntimeError("Authentication required")

    return access_token.token


# --------------------------------------------------
# 3. Reuse existing Commerce API
# --------------------------------------------------

def api_request(method: str, path: str, **kwargs):

    token = get_user_token()

    headers = {
        "Authorization": f"Bearer {token}"
    }

    try:
        response = httpx.request(
            method,
            f"{API_URL}{path}",
            headers=headers,
            timeout=20,
            **kwargs
        )

        response.raise_for_status()
        return response.json()

    except httpx.HTTPStatusError as exc:
        try:
            detail = exc.response.json().get(
                "detail",
                "Commerce API request failed"
            )
        except ValueError:
            detail = "Commerce API request failed"

        raise RuntimeError(str(detail)) from exc

    except httpx.RequestError as exc:
        raise RuntimeError(
            "Cannot connect to Twiggy Commerce API"
        ) from exc


# --------------------------------------------------
# 4. MCP TOOLS
# --------------------------------------------------

@mcp.tool()
def search_restaurants(
    city: str,
    diet: Literal["veg", "nonveg", "jain", "eggetarian"] = "veg",
    max_price: int | None = None,
    allergens: list[str] | None = None,
    min_rating: float | None = None,
    cuisine: str | None = None,
    search: str | None = None,
    max_delivery_time: int | None = None,
    veg_type: Literal["veg", "nonveg", "egg"] | None = None,
    min_spice_level: int | None = None,
    max_spice_level: int | None = None,
) -> RestaurantSearchResult:
    """
    Search available restaurants using city, dietary preferences,
    allergen exclusions, maximum dish price, minimum rating and optional
    cuisine, delivery-time, spice-level, dish or restaurant search terms.
    """

    return api_request(
        "GET",
        "/restaurants/search",
        params={
            key: value
            for key, value in {
                "city": city,
                "diet": diet,
                "max_price": max_price,
                "allergens": allergens or [],
                "min_rating": min_rating,
                "cuisine": cuisine,
                "search": search,
                "max_delivery_time": max_delivery_time,
                "veg_type": veg_type,
                "min_spice_level": min_spice_level,
                "max_spice_level": max_spice_level,
            }.items()
            if value is not None
        },
    )


@mcp.tool()
def get_menu(restaurant_id: str) -> MenuResult:
    """Retrieve all dishes and details for a restaurant."""

    return api_request(
        "GET",
        f"/restaurants/{restaurant_id}/menu"
    )


@mcp.tool()
def add_to_cart(
    dish_id: str,
    quantity: int = 1
) -> AddToCartResult:
    """Add a dish to the authenticated user's shopping cart."""

    return api_request(
        "POST",
        "/api/cart/add",
        json={
            "dish_id": dish_id,
            "quantity": quantity
        }
    )


@mcp.tool()
def view_cart() -> CartResult:
    """View the authenticated user's current cart and total."""

    return api_request("GET", "/api/cart")


@mcp.tool()
def preview_order() -> OrderPreviewResult:
    """
    Preview the complete cart and generate a confirmation ID.
    Never place an order using this tool alone.
    """

    return api_request("POST", "/api/orders/preview")


@mcp.tool()
def place_order(
    confirmation_id: str,
    customer_confirmed: bool,
    high_value_acknowledged: bool = False
) -> PlacedOrderResult:
    """
    Place an order using a valid confirmation ID and explicit customer confirmation.
    For totals above ₹2,000, require additional customer approval.
    """

    if not customer_confirmed:
        raise RuntimeError("Explicit customer confirmation is required before placing an order")

    return api_request(
        "POST",
        "/api/orders/place",
        json={
            "confirmation_id": confirmation_id,
            "customer_confirmed": customer_confirmed,
            "high_value_acknowledged": high_value_acknowledged
        }
    )


@mcp.tool()
def track_order(order_number: str) -> TrackedOrderResult:
    """Check the status of an order belonging to the authenticated user."""

    return api_request(
        "GET",
        f"/api/orders/{order_number}"
    )


@mcp.tool()
def cancel_order(order_number: str) -> CancelledOrderResult:
    """Cancel an eligible order belonging to the authenticated user."""

    return api_request(
        "POST",
        f"/api/orders/{order_number}/cancel"
    )


# --------------------------------------------------
# 5. Start remote MCP server
# --------------------------------------------------

if __name__ == "__main__":
    faulthandler.cancel_dump_traceback_later()
    _boot_log("module initialization complete")
    _boot_log(
        f"starting streamable-http on {mcp.settings.host}:{mcp.settings.port}"
        f"{mcp.settings.streamable_http_path}"
    )
    try:
        mcp.run(
            transport="streamable-http"
        )
    except Exception:
        traceback.print_exc()
        sys.stderr.flush()
        raise