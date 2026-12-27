import json
from pathlib import Path

DATA_DIR = Path(__file__).parent / "data"


def load_json(filename):
    file_path = DATA_DIR / filename

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


# Load datasets
restaurants = load_json("restaurants.json")
dishes = load_json("dishes.json")
intents = load_json("intents.json")


# Dataset overview
print("===== DATASET OVERVIEW =====")

print("Restaurants:", len(restaurants))
print("Dishes:", len(dishes))
print("Intents:", len(intents))


# Inspect one restaurant
print("\n===== FIRST RESTAURANT =====")
print(restaurants[0])


# Inspect one dish
print("\n===== FIRST DISH =====")
print(dishes[0])


# Inspect one intent
print("\n===== FIRST INTENT =====")
print(intents[0])
