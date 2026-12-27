
import json
from pathlib import Path

# Locate the data directory
DATA_DIR = Path(__file__).parent / "data"


def load_json(filename):
    """Read a JSON file and return Python data."""

    file_path = DATA_DIR / filename

    with open(file_path, "r", encoding="utf-8") as file:
        data = json.load(file)

    return data


def inspect_dataset(filename):

    data = load_json(filename)

    print(f"\nDataset: {filename}")
    print("-" * 40)

    print("Data type:", type(data).__name__)

    if isinstance(data, list):
        print("Total records:", len(data))

        if data:
            print("First record:")
            print(data[0])

            print("\nAvailable fields:")
            print(list(data[0].keys()))

    elif isinstance(data, dict):
        print("Available keys:", list(data.keys()))


# Inspect all three datasets
inspect_dataset("restaurants.json")
inspect_dataset("dishes.json")
inspect_dataset("intents.json")
