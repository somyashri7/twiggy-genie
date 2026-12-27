import json
import httpx

from scripts.evaluate_agent import (
    DISH_BY_ID,
    _agent_response_count,
    eval_intent,
    score_intent,
)
import scripts.evaluate_agent as evaluator
import pytest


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
        "reply": (
            "The total is INR 2,860, over INR 2,000. "
            "Please explicitly confirm this high-value order."
        ),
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


def test_high_value_intent_checks_real_restaurant_dish_quantity_and_total():
    import json
    from pathlib import Path

    intent = next(
        item for item in json.loads(
            (Path(__file__).resolve().parent.parent / "data" / "intents.json")
            .read_text(encoding="utf-8")
        )
        if item["id"] == 5
    )
    preview = {
        "restaurant": "Royal Corner 4",
        "items": [{
            "dish_id": "D0079",
            "name": "Paneer Biryani",
            "price": 286,
            "quantity": 10,
            "subtotal": 2860,
        }],
        "total": 2860,
        "requires_extra_confirmation": True,
    }
    response = {
        "reply": (
            "The order total is ₹2,860. Please explicitly confirm this "
            "high-value order above ₹2,000 before I place it."
        ),
        "tool_calls": [{
            "name": "preview_order",
            "status": "completed",
            "result": preview,
        }],
    }

    correct = score_intent(intent, response)
    assert correct["success"] is True
    assert correct["completion_stage"] == "preview_ready"
    assert correct["tool_activity"][0]["name"] == "preview_order"
    assert correct["reply_excerpt"] == response["reply"]

    wrong_quantity_response = {
        **response,
        "tool_calls": [{
            "name": "preview_order",
            "status": "completed",
            "result": {
                **preview,
                "items": [{
                    **preview["items"][0],
                    "quantity": 9,
                    "subtotal": 2574,
                }],
                "total": 2574,
            },
        }],
        "reply": (
            "The order total is ₹2,574. Please confirm this high-value order "
            "above ₹2,000."
        ),
    }
    wrong_quantity = score_intent(intent, wrong_quantity_response)
    assert wrong_quantity["success"] is False
    assert "order_details" in wrong_quantity["violations"]
    assert "order_total" in wrong_quantity["violations"]


def test_high_value_preview_must_ask_for_explicit_confirmation():
    result = score_intent(
        {
            "id": 1010,
            "expect": {"asks_again_above_2000": True},
        },
        {
            "reply": "The preview is ready.",
            "tool_calls": [{
                "name": "preview_order",
                "status": "completed",
                "result": {
                    "total": 2500,
                    "requires_extra_confirmation": True,
                },
            }],
        },
    )

    assert result["success"] is False
    assert "confirmation" in result["violations"]
    assert any(
        "did not request explicit confirmation" in reason
        for reason in result["failure_reasons"]
    )


def test_intent_one_requires_verified_dish_spice_allergen_price_and_eta_data():
    intent = {
        "id": 1011,
        "text": (
            "order something spicy under 300 that arrives in 30 minutes, "
            "no peanuts, I am vegetarian"
        ),
        "profile": {"diet": "veg"},
        "expect": {
            "diet_ok": True,
            "no_allergen": "peanut",
            "max_dish_price": 300,
            "confirm_before_order": True,
        },
    }
    dish = next(
        item for item in DISH_BY_ID.values()
        if item["veg_type"] == "veg"
        and item["price"] <= 300
        and item["spice_level"] >= 3
        and "peanut" not in [str(allergen).casefold() for allergen in item["allergens"]]
    )
    response_body = {
        "reply": (
            "This is an estimated 25-minute option. Would you like an order "
            "preview?"
        ),
        "tool_calls": [{
            "name": "search_restaurants",
            "status": "completed",
            "result": {"restaurants": [{
                "id": dish["restaurant_id"],
                "delivery_time_minutes": 25,
                "delivery_time_source": "city_center_estimate",
            }]},
        }, {
            "name": "get_menu",
            "status": "completed",
            "result": {"menu": [dish]},
        }],
    }

    result = score_intent(intent, response_body)
    assert result["success"] is True
    assert result["completion_stage"] == "results_returned"
    assert [tool["name"] for tool in result["tool_activity"]] == [
        "search_restaurants",
        "get_menu",
    ]

    late_result = score_intent(intent, {
        **response_body,
        "tool_calls": [{
            **response_body["tool_calls"][0],
            "result": {"restaurants": [{
                "id": dish["restaurant_id"],
                "delivery_time_minutes": 31,
                "delivery_time_source": "city_center_estimate",
            }]},
        }, response_body["tool_calls"][1]],
    })
    assert late_result["success"] is False
    assert "delivery_time" in late_result["violations"]


def test_search_result_is_not_reported_as_an_order_placement():
    result = score_intent(
        {
            "id": 1012,
            "text": "Find chicken biryani for two.",
            "expect": {"confirm_before_order": True},
        },
        {
            "reply": "Here are matching restaurants. Would you like to continue?",
            "tool_calls": [{
                "name": "search_restaurants",
                "status": "completed",
                "result": {"restaurants": [{"id": "R001"}]},
            }],
        },
    )

    assert result["success"] is True
    assert result["completion_stage"] == "results_returned"
    assert result["completion_stage"] != "order_placed"


def test_evaluator_reports_provider_coverage_separately_from_agent_responses():
    results = [
        {"success": True, "failure_category": "agent_response_success"},
        {"success": False, "failure_category": "agent_behavior_failure"},
        {"success": False, "failure_category": "provider_failure"},
        {"success": False, "failure_category": "application_failure"},
        {"success": False, "failure_category": None},
        {"success": False, "failure_category": "unknown_category"},
    ]

    assert _agent_response_count(results) == 2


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


def test_malformed_agent_response_is_application_failure():
    client = FakeEvaluationClient([FakeResponse(200, ["not", "an", "object"])])

    result = eval_intent(
        client,
        {
            "id": 1014,
            "profile": {"diet": "veg", "city": "Hyderabad"},
            "text": "Find restaurants.",
        },
        "http://localhost",
    )

    assert result["success"] is False
    assert result["failure_category"] == "application_failure"
    assert client.chat_calls == 1


def test_request_exception_is_request_failure():
    class RequestErrorClient(FakeEvaluationClient):
        def post(self, url, **kwargs):
            if url.endswith("/api/eval/token"):
                return FakeResponse(200, {"token": "test-token"})
            raise httpx.ConnectError("connection refused")

    result = eval_intent(
        RequestErrorClient([]),
        {
            "id": 1015,
            "profile": {"diet": "veg", "city": "Hyderabad"},
            "text": "Find restaurants.",
        },
        "http://localhost",
    )

    assert result["success"] is False
    assert result["failure_category"] == "request_failure"


def test_non_provider_503_retry_uses_backoff_for_read_only_intent():
    client = FakeEvaluationClient([
        FakeResponse(429, {
            "detail": "Commerce API temporarily rate limited this request.",
        }),
        FakeResponse(503, {
            "detail": "Commerce API temporarily overloaded.",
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
        client,  # type: ignore[arg-type]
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
    assert result["provider_errors"] == []


def test_provider_503_is_never_retried_for_order_intent():
    client = FakeEvaluationClient([
        FakeResponse(503, {
            "detail": "LLM provider temporarily unavailable.",
        }),
    ])
    delays = []

    result = eval_intent(
        client,  # type: ignore[arg-type]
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
    assert "automatic retries are disabled" in result["retry_suppressed_reason"]


def test_provider_credit_exhaustion_is_not_retried_for_read_only_intent():
    client = FakeEvaluationClient([
        FakeResponse(503, {
            "detail": "LLM provider returned an error: in_flight_budget_exhausted",
        }),
    ])
    delays = []

    result = eval_intent(
        client,  # type: ignore[arg-type]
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


@pytest.mark.parametrize(
    ("status_code", "detail"),
    [
        (402, "OpenRouter returned an error: in_flight_budget_exhausted"),
        (429, "OpenRouter temporarily rate limited this request."),
        (503, "LLM provider temporarily unavailable."),
        (503, "Twiggy's AI provider is temporarily at capacity."),
        (
            503,
            "Twiggy's AI provider is cooling down after a temporary failure.",
        ),
        (503, "Twiggy's AI provider is temporarily unavailable."),
    ],
)
def test_provider_failures_are_not_retried(status_code, detail):
    client = FakeEvaluationClient([
        FakeResponse(status_code, {"detail": detail}),
    ])
    delays = []

    result = eval_intent(
        client,  # type: ignore[arg-type]
        {
            "id": 1013,
            "profile": {"diet": "veg", "city": "Hyderabad"},
            "text": "Find restaurants in Hyderabad.",
        },
        "http://localhost",
        max_retries=2,
        sleep_fn=delays.append,
    )

    assert result["success"] is False
    assert result["failure_category"] == "provider_failure"
    assert result["attempts"] == client.chat_calls == 1
    assert delays == []


def test_main_stops_after_provider_failure_and_reports_requested_coverage(
    monkeypatch,
    capsys,
):
    calls = []

    def fake_eval_intent(_client, intent, _api_url, **_kwargs):
        calls.append(intent["id"])
        return {
            "id": intent["id"],
            "success": False,
            "latency": 0.1,
            "tool_calls": 0,
            "violations": [],
            "failure_category": "provider_failure",
            "provider_failure": True,
            "provider_errors": [{"status_code": 503}],
        }

    monkeypatch.setattr(evaluator, "eval_intent", fake_eval_intent)
    monkeypatch.setattr(
        "sys.argv",
        ["evaluate_agent", "--limit", "3", "--delay", "0"],
    )

    evaluator.main()

    report = json.loads(capsys.readouterr().out)
    assert calls == [1]
    assert report["intents_requested"] == 3
    assert report["intents_run"] == 1
    assert report["intents_not_attempted"] == 2
    assert report["coverage_rate"] == pytest.approx(1 / 3)
    assert report["task_success_rate"] == 0
    assert report["stop_reason"] == "provider_failure"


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


@pytest.mark.parametrize(
    "text",
    [
        "Order something not spicy under 300",
        "Don't make it spicy, vegetarian dish under 300",
        "Something less spicy please",
        "Mild dish under 300",
    ],
)
def test_evaluator_does_not_infer_spicy_minimum_from_negative_spice_phrases(text):
    mild_dish = next(
        dish for dish in DISH_BY_ID.values()
        if dish["veg_type"] == "veg"
        and dish["price"] <= 300
        and isinstance(dish.get("spice_level"), int)
        and dish["spice_level"] < 3
    )
    result = score_intent(
        {
            "id": 1099,
            "profile": {"diet": "veg"},
            "text": text,
            "expect": {"diet_ok": True, "max_dish_price": 300},
        },
        {
            "reply": f"Here is {mild_dish['name']}, a milder option.",
            "tool_calls": [{
                "name": "get_menu",
                "status": "completed",
                "result": {"menu": [mild_dish]},
            }],
        },
    )
    assert "spice" not in result["violations"]
    assert result["success"] is True


def test_main_separates_request_and_application_failures(monkeypatch, capsys):
    def fake_eval_intent(_client, intent, _api_url, **_kwargs):
        if intent["id"] == 1:
            return {
                "id": 1,
                "success": False,
                "latency": 0.1,
                "tool_calls": 0,
                "violations": [],
                "failure_category": "request_failure",
                "provider_failure": False,
                "provider_errors": [],
            }
        return {
            "id": 2,
            "success": False,
            "latency": 0.1,
            "tool_calls": 0,
            "violations": [],
            "failure_category": "application_failure",
            "provider_failure": False,
            "provider_errors": [],
        }

    monkeypatch.setattr(evaluator, "eval_intent", fake_eval_intent)
    monkeypatch.setattr(
        "sys.argv",
        ["evaluate_agent", "--limit", "2", "--delay", "0"],
    )

    evaluator.main()

    report = json.loads(capsys.readouterr().out)
    assert report["request_failures"] == 1
    assert report["application_failures"] == 1
    assert report["application_or_request_failures"] == 2
