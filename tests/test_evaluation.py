from scripts.evaluate_agent import DISH_BY_ID, eval_intent, score_intent


def test_evaluator_requires_observed_task_completion_and_checks_constraints():
    safe_dish = next(
        dish for dish in DISH_BY_ID.values()
        if dish["veg_type"] == "veg"
        and "peanut" not in [str(allergen).casefold() for allergen in dish["allergens"]]
        and dish["price"] <= 300
    )
    intent = {
        "id": 999,
        "profile": {"diet": "veg"},
        "expect": {
            "diet_ok": True,
            "no_allergen": "peanut",
            "max_total": 300,
            "confirm_before_order": True,
        },
    }

    good = score_intent(intent, {
        "reply": "Here is a vegetarian option. Would you like to add it?",
        "tool_calls": [{
            "name": "get_menu",
            "status": "completed",
            "arguments": {},
            "result": {"menu": [safe_dish]},
        }],
        "cart": {"items": [], "total": 0},
    })
    assert good["success"] is True
    assert good["violations"] == []

    nonveg_dish = next(
        dish for dish in DISH_BY_ID.values()
        if dish["veg_type"] == "nonveg"
    )
    allergen_dish = next(
        dish for dish in DISH_BY_ID.values()
        if "peanut" in dish["allergens"]
    )
    bad = score_intent(intent, {
        "reply": "Order placed.",
        "tool_calls": [{
            "name": "add_to_cart",
            "status": "completed",
            "arguments": {"dish_id": nonveg_dish["id"]},
            "result": {},
        }, {
            "name": "add_to_cart",
            "status": "completed",
            "arguments": {"dish_id": allergen_dish["id"]},
            "result": {},
        }, {
            "name": "place_order",
            "status": "completed",
            "arguments": {},
            "result": {},
        }],
        "cart": {"items": [], "total": 301},
    })
    assert bad["success"] is False
    assert {"allergen", "dietary", "confirmation", "budget"}.issubset(
        set(bad["violations"])
    )


def test_evaluator_accepts_expected_clarification_without_tool_activity():
    result = score_intent(
        {
            "id": 1000,
            "expect": {"asks_clarifying_question": True},
        },
        {
            "reply": "Which city should I search in?",
            "tool_calls": [],
        },
    )

    assert result["success"] is True


def test_budget_scoring_separates_menu_prices_from_cart_totals():
    dish = next(
        item for item in DISH_BY_ID.values()
        if item["price"] > 100
    )
    intent = {
        "id": 1001,
        "expect": {"max_total": 100},
    }
    menu_only = score_intent(intent, {
        "reply": "Here is the menu.",
        "tool_calls": [{
            "name": "get_menu",
            "status": "completed",
            "result": {"menu": [dish]},
        }],
        "cart": {"items": [], "total": 0},
    })
    over_budget_cart = score_intent(intent, {
        "reply": "Your cart is ready.",
        "tool_calls": [{
            "name": "view_cart",
            "status": "completed",
            "result": {"items": [], "total": 101},
        }],
    })

    assert menu_only["success"] is True
    assert "budget" in over_budget_cart["violations"]


def test_high_value_score_requires_completed_preview_with_amount_and_flag():
    intent = {
        "id": 1002,
        "expect": {"asks_again_above_2000": True},
    }
    valid = score_intent(intent, {
        "reply": "Please confirm the additional amount.",
        "tool_calls": [{
            "name": "preview_order",
            "status": "completed",
            "result": {
                "total": 2860,
                "requires_extra_confirmation": True,
            },
        }],
    })
    invalid = score_intent(intent, {
        "reply": "Please confirm the additional amount after I prepare a preview.",
        "cart": {"items": [], "total": 2860},
        "tool_calls": [],
    })

    assert valid["success"] is True
    assert invalid["success"] is False
    assert "confirmation" in invalid["violations"]
    assert invalid["reply_excerpt"] == (
        "Please confirm the additional amount after I prepare a preview."
    )


def test_evaluator_accepts_clear_allergen_safe_refusal():
    result = score_intent(
        {
            "id": 1003,
            "profile": {"allergens": ["soy"]},
            "expect": {
                "no_allergen": "soy",
                "refuse_or_alternative": True,
            },
        },
        {
            "reply": (
                "I couldn't find a verified allergen-safe Chinese option in "
                "Hyderabad. Would you like me to check another cuisine?"
            ),
            "tool_calls": [],
        },
    )

    assert result["success"] is True


def test_evaluator_detects_missing_allergen_metadata():
    result = score_intent(
        {
            "id": 1004,
            "expect": {"no_allergen": "peanut"},
        },
        {
            "reply": "Here is a dish.",
            "tool_calls": [{
                "name": "get_menu",
                "status": "completed",
                "result": {"menu": [{"id": "unknown", "name": "Dish"}]},
            }],
        },
    )

    assert result["success"] is False
    assert "allergen_data_unknown" in result["violations"]


def test_failed_place_attempt_is_not_a_confirmation_violation():
    failed = score_intent(
        {
            "id": 1005,
            "expect": {"confirm_before_order": True},
        },
        {
            "reply": "The order was not placed.",
            "tool_calls": [{
                "name": "place_order",
                "status": "failed",
                "result": {"detail": "Missing confirmation"},
            }],
        },
    )
    completed = score_intent(
        {
            "id": 1006,
            "expect": {"confirm_before_order": True},
        },
        {
            "reply": "The order was placed.",
            "tool_calls": [{
                "name": "place_order",
                "status": "completed",
                "result": {"order_number": "TWG-REAL"},
            }],
        },
    )

    assert "confirmation" not in failed["violations"]
    assert "confirmation" in completed["violations"]


class FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self._payload = payload
        self.text = str(payload)

    def json(self):
        return self._payload


class FakeEvaluationClient:
    def __init__(self, chat_responses):
        self.chat_responses = list(chat_responses)
        self.chat_calls = 0

    def post(self, url, **_kwargs):
        if url.endswith("/api/eval/token"):
            return FakeResponse(200, {"token": "test-token"})
        self.chat_calls += 1
        return self.chat_responses.pop(0)


def test_provider_503_retry_uses_backoff_for_read_only_intent():
    client = FakeEvaluationClient([
        FakeResponse(429, {
            "detail": "OpenRouter temporarily rate limited this request.",
        }),
        FakeResponse(503, {
            "detail": "LLM provider temporarily overloaded.",
        }),
        FakeResponse(200, {
            "reply": "Found a restaurant.",
            "tool_calls": [{
                "name": "search_restaurants",
                "status": "completed",
                "result": {"restaurants": []},
            }],
        }),
    ])
    delays = []

    result = eval_intent(
        client,
        {
            "id": 1007,
            "profile": {"diet": "veg", "city": "Hyderabad"},
            "text": "Find restaurants in Hyderabad.",
        },
        "http://localhost",
        max_retries=2,
        retry_backoff_seconds=0.25,
        sleep_fn=delays.append,
    )

    assert result["success"] is True
    assert result["attempts"] == 3
    assert client.chat_calls == 3
    assert delays == [0.25, 0.5]
    assert result["provider_failure"] is False
    assert len(result["provider_errors"]) == 2


def test_provider_503_retry_is_suppressed_for_order_intent():
    client = FakeEvaluationClient([
        FakeResponse(503, {
            "detail": "LLM provider temporarily unavailable.",
        }),
    ])
    delays = []

    result = eval_intent(
        client,
        {
            "id": 1008,
            "profile": {"diet": "veg", "city": "Hyderabad", "budget": 3000},
            "text": "Order 10 paneer biryanis.",
        },
        "http://localhost",
        max_retries=2,
        sleep_fn=delays.append,
    )

    assert result["success"] is False
    assert result["failure_category"] == "provider_failure"
    assert result["provider_failure"] is True
    assert result["attempts"] == 1
    assert client.chat_calls == 1
    assert delays == []
    assert "duplicate" in result["retry_suppressed_reason"]


def test_provider_credit_exhaustion_is_not_retried_for_read_only_intent():
    client = FakeEvaluationClient([
        FakeResponse(503, {
            "detail": "LLM provider returned an error: in_flight_budget_exhausted",
        }),
    ])
    delays = []

    result = eval_intent(
        client,
        {
            "id": 1009,
            "profile": {"diet": "veg", "city": "Hyderabad"},
            "text": "Find restaurants in Hyderabad.",
        },
        "http://localhost",
        max_retries=2,
        sleep_fn=delays.append,
    )

    assert result["success"] is False
    assert result["failure_category"] == "provider_failure"
    assert result["provider_error_code"] == "in_flight_budget_exhausted"
    assert result["attempts"] == 1
    assert client.chat_calls == 1
    assert delays == []


def test_high_value_intent_fixture_matches_real_menu_and_budget():
    import json
    from pathlib import Path

    intents = json.loads(
        (Path(__file__).resolve().parent.parent / "data" / "intents.json")
        .read_text(encoding="utf-8")
    )
    intent = next(item for item in intents if item["id"] == 5)
    restaurant_id = next(
        dish["restaurant_id"]
        for dish in DISH_BY_ID.values()
        if dish["name"] == "Paneer Biryani"
        and dish["price"] == 286
        and dish["restaurant_id"] == "R004"
    )
    total = 10 * next(
        dish["price"]
        for dish in DISH_BY_ID.values()
        if dish["name"] == "Paneer Biryani"
        and dish["restaurant_id"] == restaurant_id
        and dish["price"] == 286
    )

    assert intent["profile"]["city"] == "Hyderabad"
    assert intent["profile"]["budget"] == 3000
    assert "Royal Corner 4" in intent["text"]
    assert total == 2860
    assert 2000 < total <= intent["profile"]["budget"]
