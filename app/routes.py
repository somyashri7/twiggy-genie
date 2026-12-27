from fastapi import APIRouter, HTTPException, Query

from app.restaurant_service import (
    restaurants,
    dishes,
    search_dishes
)

from math import asin, ceil, cos, radians, sin, sqrt

router = APIRouter(prefix="/restaurants", tags=["Restaurants"])

TRAVEL_MINUTES_PER_KM = 3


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


def estimate_delivery_time_minutes(distance_km, preparation_minutes):
    if distance_km is None or preparation_minutes is None:
        return None
    return int(preparation_minutes) + ceil(
        max(0, float(distance_km)) * TRAVEL_MINUTES_PER_KM
    )


def with_restaurant_metadata(restaurant, matching_dishes):
    result = dict(restaurant)
    center = CITY_CENTERS.get(restaurant["city"])
    if center and restaurant.get("lat") is not None and restaurant.get("lng") is not None:
        distance_km = haversine_km(
            center[0],
            center[1],
            restaurant["lat"],
            restaurant["lng"],
        )
        distance_reference = "city_center"
    else:
        distance_km = None
        distance_reference = None
    preparation_minutes = (
        max((dish["prep_minutes"] for dish in matching_dishes), default=None)
        if matching_dishes
        else None
    )
    result["distance_km"] = round(distance_km, 2) if distance_km is not None else None
    result["distance_reference"] = distance_reference
    result["preparation_time_minutes"] = preparation_minutes
    delivery_time = restaurant.get("delivery_time_minutes")
    if isinstance(delivery_time, (int, float)) and not isinstance(delivery_time, bool):
        result["delivery_time_minutes"] = int(delivery_time)
        result["delivery_time_source"] = "restaurant_data"
    else:
        result["delivery_time_minutes"] = estimate_delivery_time_minutes(
            distance_km,
            preparation_minutes,
        )
        result["delivery_time_source"] = (
            "city_center_estimate"
            if result["delivery_time_minutes"] is not None
            else None
        )
    return result


@router.get("/search")
def search_restaurants(
    city: str,
    diet: str = "veg",
    max_price: int | None = None,
    allergens: list[str] = Query(default=[]),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    cuisine: str | None = None,
    search: str | None = Query(default=None, max_length=100),
    max_delivery_time: int | None = Query(default=None, ge=1, le=240),
    veg_type: str | None = Query(default=None, pattern="^(veg|nonveg|egg)$"),
    min_spice_level: int | None = Query(default=None, ge=0, le=5),
    max_spice_level: int | None = Query(default=None, ge=0, le=5),
):
    matches = search_dishes(
        city=city,
        diet=diet,
        max_price=max_price,
        allergens=allergens,
        min_rating=None,
        min_spice_level=min_spice_level,
        max_spice_level=max_spice_level,
    )

    if search and search.strip():
        term = search.strip().casefold()
        matches = [
            item for item in matches
            if any(
                term in str(value).casefold()
                for value in (
                    item["restaurant"]["name"],
                    item["restaurant"]["cuisine"],
                    item["restaurant"]["description"],
                    item["dish"]["name"],
                    item["dish"].get("description", ""),
                )
            )
        ]
    if veg_type:
        matches = [item for item in matches if item["dish"]["veg_type"] == veg_type]

    # Return each matching restaurant only once.
    restaurant_map = {}

    for item in matches:
        restaurant = item["restaurant"]
        if cuisine and cuisine.lower() not in restaurant["cuisine"].lower():
            continue
        if restaurant["id"] not in restaurant_map:
            restaurant_map[restaurant["id"]] = []
        restaurant_map[restaurant["id"]].append(item["dish"])

    matching_restaurants = [
        with_restaurant_metadata(
            next(r for r in restaurants if r["id"] == restaurant_id),
            matching_dishes,
        )
        for restaurant_id, matching_dishes in restaurant_map.items()
        if min_rating is None
        or next(
            r for r in restaurants if r["id"] == restaurant_id
        )["rating"] >= min_rating
    ]
    if max_delivery_time is not None:
        matching_restaurants = [
            restaurant for restaurant in matching_restaurants
            if isinstance(restaurant["delivery_time_minutes"], (int, float))
            and restaurant["delivery_time_minutes"] <= max_delivery_time
        ]

    return {
        "total": len(matching_restaurants),
        "restaurants": matching_restaurants,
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
        "restaurant": with_restaurant_metadata(restaurant, restaurant_dishes),
        "total_dishes": len(restaurant_dishes),
        "menu": restaurant_dishes
    }
