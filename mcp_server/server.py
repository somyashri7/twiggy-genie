import os
import sys
from pathlib import Path

import httpx
from jose import jwt, JWTError
from pydantic import AnyHttpUrl

from mcp.server.fastmcp import FastMCP
from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.auth.settings import AuthSettings
from mcp.server.auth.middleware.auth_context import get_access_token

PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app.auth import SECRET_KEY, ALGORITHM
from app.database import SessionLocal
from app.models import User


API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")

ISSUER_URL = "http://127.0.0.1:8000"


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


mcp = FastMCP(
    "Twiggy Genie",
    host="127.0.0.1",
    port=8001,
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
    )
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
    diet: str = "veg",
    max_price: int | None = None,
    allergens: list[str] | None = None,
    min_rating: float | None = None
) -> dict:
    """
    Search available restaurants using city, dietary preferences,
    allergen exclusions, maximum dish price and minimum rating.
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
            }.items()
            if value is not None
        },
    )


@mcp.tool()
def get_menu(restaurant_id: str) -> dict:
    """Retrieve all dishes and details for a restaurant."""

    return api_request(
        "GET",
        f"/restaurants/{restaurant_id}/menu"
    )


@mcp.tool()
def add_to_cart(
    dish_id: str,
    quantity: int = 1
) -> dict:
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
def view_cart() -> dict:
    """View the authenticated user's current cart and total."""

    return api_request("GET", "/api/cart")


@mcp.tool()
def preview_order() -> dict:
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
) -> dict:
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
            "high_value_acknowledged": high_value_acknowledged
        }
    )


@mcp.tool()
def track_order(order_number: str) -> dict:
    """Check the status of an order belonging to the authenticated user."""

    return api_request(
        "GET",
        f"/api/orders/{order_number}"
    )


@mcp.tool()
def cancel_order(order_number: str) -> dict:
    """Cancel an eligible order belonging to the authenticated user."""

    return api_request(
        "POST",
        f"/api/orders/{order_number}/cancel"
    )


# --------------------------------------------------
# 5. Start remote MCP server
# --------------------------------------------------

if __name__ == "__main__":
    mcp.run(
        transport="streamable-http"
    )