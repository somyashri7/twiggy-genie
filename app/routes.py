from fastapi import APIRouter, HTTPException, Query

from app.restaurant_service import (
    restaurants,
    dishes,
    search_dishes
)

from math import asin, cos, radians, sin, sqrt

router = APIRouter(prefix="/restaurants", tags=["Restaurants"])


CITY_CENTERS = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.7041, 77.1025),
    "Hyderabad": (17.3850, 78.4867),
    "Pune": (18.5204, 73.8567),
    "Chennai": (13.0827, 80.2707),
}


def haversine_km(latitude_a, longitude_a, latitude_b, longitude_b):
    latitude_a, longitude_a, latitude_b, longitude_b = map(
        radians,
        [latitude_a, longitude_a, latitude_b, longitude_b],
    )
    delta_latitude = latitude_b - latitude_a
    delta_longitude = longitude_b - longitude_a
    value = (
        sin(delta_latitude / 2) ** 2
        + cos(latitude_a) * cos(latitude_b) * sin(delta_longitude / 2) ** 2
    )
    return 6371 * 2 * asin(sqrt(value))


def with_delivery_eta(restaurant, matching_dishes):
    result = dict(restaurant)
    center = CITY_CENTERS.get(restaurant["city"])
    if center and restaurant.get("lat") is not None and restaurant.get("lng") is not None:
        distance_km = haversine_km(
            center[0],
            center[1],
            restaurant["lat"],
            restaurant["lng"],
        )
        travel_minutes = round(distance_km / 24 * 60)
    else:
        distance_km = 0
        travel_minutes = 0
    preparation_minutes = (
        max((dish["prep_minutes"] for dish in matching_dishes), default=20)
        if matching_dishes
        else 20
    )
    result["distance_km"] = round(distance_km, 2)
    result["preparation_time_minutes"] = preparation_minutes
    result["delivery_time_minutes"] = preparation_minutes + travel_minutes
    return result


@router.get("/search")
def search_restaurants(
    city: str,
    diet: str = "veg",
    max_price: int | None = None,
    allergens: list[str] = Query(default=[]),
    min_rating: float | None = None,
    cuisine: str | None = None,
):
    matches = search_dishes(
        city=city,
        diet=diet,
        max_price=max_price,
        allergens=allergens,
        min_rating=min_rating
    )

    # Return each matching restaurant only once.
    restaurant_map = {}

    for item in matches:
        restaurant = item["restaurant"]
        if cuisine and cuisine.lower() not in restaurant["cuisine"].lower():
            continue
        if restaurant["id"] not in restaurant_map:
            restaurant_map[restaurant["id"]] = []
        restaurant_map[restaurant["id"]].append(item["dish"])

    return {
        "total": len(restaurant_map),
        "restaurants": [
            with_delivery_eta(
                next(r for r in restaurants if r["id"] == restaurant_id),
                matching_dishes,
            )
            for restaurant_id, matching_dishes in restaurant_map.items()
        ],
    }


@router.get("/{restaurant_id}/menu")
def get_menu(restaurant_id: str):

    restaurant = next(
        (r for r in restaurants if r["id"] == restaurant_id),
        None
    )

    if restaurant is None:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    if not restaurant["is_open"]:
        raise HTTPException(
            status_code=400,
            detail="Restaurant is currently closed",
        )

    restaurant_dishes = [
        dish for dish in dishes
        if dish["restaurant_id"] == restaurant_id
    ]

    return {
        "restaurant": with_delivery_eta(restaurant, restaurant_dishes),
        "total_dishes": len(restaurant_dishes),
        "menu": restaurant_dishes
    }
