import json
from pathlib import Path

DATA_DIR = Path(__file__).parent / "data"


def load_json(filename):
    file_path = DATA_DIR / filename

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


restaurants = load_json("restaurants.json")
dishes = load_json("dishes.json")


# Find vegetarian dishes under a given price
def find_vegetarian_dishes(max_price):

    results = []

    for dish in dishes:

        if dish["veg_type"] == "veg" and dish["price"] <= max_price:
            results.append(dish)

    return results


# Execute function
filtered_dishes = find_vegetarian_dishes(300)

print("Total matching dishes:", len(filtered_dishes))

print("\nMatching dishes:")

for dish in filtered_dishes[:10]:
    print(
        dish["name"],
        "| Price:", dish["price"],
        "| Rating:", dish["rating"]
    )


def find_safe_vegetarian_dishes(max_price, excluded_allergens):

    results = []

    for dish in dishes:

        # Check dietary preference
        is_vegetarian = dish["veg_type"] == "veg"

        # Check maximum price
        is_affordable = dish["price"] <= max_price

        # Check allergens
        dish_allergens = set(dish["allergens"])
        user_allergens = set(excluded_allergens)

        is_safe = not bool(
            dish_allergens.intersection(user_allergens)
        )

        # Include only dishes satisfying all conditions
        if is_vegetarian and is_affordable and is_safe:
            results.append(dish)

    return results


# Test the upgraded function
safe_dishes = find_safe_vegetarian_dishes(
    max_price=300,
    excluded_allergens=["peanut"]
)

print("\n===== SAFE DISHES =====")
print("Total matching dishes:", len(safe_dishes))

for dish in safe_dishes[:10]:
    print(
        dish["name"],
        "| Price:", dish["price"],
        "| Allergens:", dish["allergens"]
    )
