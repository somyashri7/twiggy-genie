# Twiggy Genie Dataset

The source files in this directory are the repository's original dataset:

- `restaurants.json`: 120 restaurants
- `dishes.json`: 3,000 dishes
- `intents.json`: 40 evaluation intents

The CSV files are derived exports of those JSON sources:

- `restaurants.csv`
- `dishes.csv`
- `intents.csv`

Restaurant and dish IDs are preserved from the JSON source. Dish
`restaurant_id` values reference restaurant `id` values. The intent CSV
flattens the `profile` object into `diet`, `allergens`, `city`, and `budget`
columns and stores `expect` as JSON text.

No data is invented or substituted by these exports.
