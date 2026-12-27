import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def load_json(filename):
    with open(DATA_DIR / filename, encoding="utf-8") as file:
        return json.load(file)


restaurants = load_json("restaurants.json")
dishes = load_json("dishes.json")


def search_dishes(
    city=None,
    diet=None,
    max_price=None,
    allergens=None,
    min_rating=None
):
    results = []

    allergens = {
        str(allergen).strip().casefold()
        for allergen in allergens or []
    }

    for dish in dishes:

        restaurant = next(
            (r for r in restaurants if r["id"] == dish["restaurant_id"]),
            None
        )

        if restaurant is None:
            continue

        if city and restaurant["city"].lower() != city.lower():
            continue

        if not restaurant["is_open"]:
            continue

        if diet == "veg" and dish["veg_type"] != "veg":
            continue

        if diet == "jain" and not (
            dish["veg_type"] == "veg" and dish["jain_friendly"]
        ):
            continue

        if diet == "eggetarian" and dish["veg_type"] == "nonveg":
            continue

        if max_price is not None and dish["price"] > max_price:
            continue

        if allergens and not isinstance(dish.get("allergens"), list):
            continue
        dish_allergens = {
            str(allergen).strip().casefold()
            for allergen in dish.get("allergens") or []
        }
        if allergens.intersection(dish_allergens):
            continue

        if min_rating is not None and dish["rating"] < min_rating:
            continue

        results.append({
            "dish": dish,
            "restaurant": restaurant
        })

    return results


if __name__ == "__main__":
    matches = search_dishes(
        city="Bengaluru",
        diet="veg",
        max_price=300,
        allergens=["peanut"],
        min_rating=3.5
    )

    print("Matching dishes:", len(matches))

    for item in matches[:10]:
        print(
            item["dish"]["name"],
            "|", item["restaurant"]["name"],
            "| INR", item["dish"]["price"]
        )
