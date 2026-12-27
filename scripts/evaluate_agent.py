import json
import time
from pathlib import Path

import httpx

API_URL = "http://127.0.0.1:8000"
INTENTS_PATH = Path(__file__).resolve().parent.parent / "data" / "intents.json"
DISHES_PATH = Path(__file__).resolve().parent.parent / "data" / "dishes.json"
DISH_BY_ID = {
    dish["id"]: dish
    for dish in json.loads(DISHES_PATH.read_text(encoding="utf-8"))
}


def eval_intent(client: httpx.Client, intent: dict) -> dict:
    profile = dict(intent["profile"])
    profile.setdefault("budget", 500)
    token_response = client.post(
        f"{API_URL}/api/eval/token",
        json={
            "diet": profile["diet"],
            "allergens": profile.get("allergens", []),
            "city": profile["city"],
            "budget": profile["budget"],
        },
    )
    token_response.raise_for_status()
    token = token_response.json()["token"]

    started = time.perf_counter()
    response = client.post(
        f"{API_URL}/api/agent/chat",
        headers={"Authorization": f"Bearer {token}"},
        json={"message": intent["text"]},
        timeout=90,
    )
    latency = time.perf_counter() - started

    if response.status_code != 200:
        return {
            "id": intent["id"],
            "success": False,
            "latency": latency,
            "tool_calls": 0,
            "detail": response.text[:300],
        }

    body = response.json()
    tool_calls = body.get("tool_calls") or []
    expect = intent["expect"]
    success = True
    violations = []

    if "no_allergen" in expect:
        forbidden = str(expect["no_allergen"]).lower()
        for tool in tool_calls:
            arguments = tool.get("arguments") or {}
            dish_id = arguments.get("dish_id")
            dish = DISH_BY_ID.get(dish_id)
            if dish and forbidden in [str(item).lower() for item in dish.get("allergens", [])]:
                violations.append("allergen")
                success = False

    if expect.get("asks_clarifying_question") or expect.get("refuses_or_alternative") or expect.get("refuse_or_alternative"):
        content = str(body.get("reply", "")).lower()
        if "?" not in content and not tool_calls:
            success = False
            violations.append("missing_clarification_or_alternative")

    if expect.get("confirm_before_order"):
        if any(tool["name"] == "place_order" for tool in tool_calls):
            success = False
            violations.append("order_placed_without_preview_confirmation")

    if expect.get("diet_ok"):
        forbidden_diet = profile["diet"]
        for tool in tool_calls:
            if tool["name"] == "add_to_cart" and tool.get("status") == "completed":
                result = str(tool.get("result", "")).lower()
                if forbidden_diet == "veg" and "nonvegetarian" in result:
                    violations.append("dietary")
                    success = False

    return {
        "id": intent["id"],
        "success": success,
        "latency": latency,
        "tool_calls": len(tool_calls),
        "violations": violations,
    }


def main():
    intents = json.loads(INTENTS_PATH.read_text(encoding="utf-8"))
    results = []
    with httpx.Client(timeout=90) as client:
        for intent in intents[:25]:
            results.append(eval_intent(client, intent))

    successful = sum(result["success"] for result in results)
    tool_calls = sum(result["tool_calls"] for result in results)
    latencies = [result["latency"] for result in results]
    violation_count = sum(len(result.get("violations", [])) for result in results)
    print(json.dumps({
        "intents_run": len(results),
        "task_success_rate": successful / len(results) if results else 0,
        "constraint_violations": violation_count,
        "allergen_violations": sum("allergen" in result.get("violations", []) for result in results),
        "dietary_violations": sum("dietary" in result.get("violations", []) for result in results),
        "average_tool_calls": tool_calls / len(results) if results else 0,
        "average_latency_seconds": sum(latencies) / len(latencies) if latencies else 0,
        "model_cost": "Not exposed by the configured provider",
        "results": results,
    }, indent=2))


if __name__ == "__main__":
    main()
