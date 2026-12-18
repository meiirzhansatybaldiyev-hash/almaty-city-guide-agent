import json
from types import SimpleNamespace

import pytest

from guide.agent import plan_day
from guide.gemini_client import GeminiClient, GeminiError, to_contents
from tests.fakes import dry_weather, corpus
from tests.test_agent import GOOD, REQ


class FakeHttp:
    """Scripted Gemini REST answers; records request bodies."""

    def __init__(self, answers):
        self.answers, self.bodies = list(answers), []

    def post(self, url, headers, json):
        self.bodies.append(json)
        status, body = self.answers.pop(0)
        return SimpleNamespace(status_code=status, json=lambda: body, text=str(body))


def call(name, args, sig="sig-1"):
    return {"candidates": [{"content": {"role": "model", "parts": [
        {"functionCall": {"name": name, "args": args}, "thoughtSignature": sig}]}, "finishReason": "STOP"}],
        "usageMetadata": {"promptTokenCount": 100, "candidatesTokenCount": 20, "thoughtsTokenCount": 5}}


def test_agent_runs_on_gemini_and_sends_thought_signatures_back():
    http = FakeHttp([(200, call("get_weather", {"date": "2026-12-19"})), (200, call("submit_itinerary", GOOD))])
    client = GeminiClient(api_key="k", http=http, sleep=lambda s: None)
    res = plan_day(REQ, client=client, corpus=corpus(), weather_fn=dry_weather, model="gemini-test")
    assert res.error is None and res.report.score == 1.0
    first, second = http.bodies
    assert first["tools"][0]["functionDeclarations"][0]["parametersJsonSchema"]["type"] == "object"
    assert "city guide" in first["systemInstruction"]["parts"][0]["text"]
    model_turn, tool_turn = second["contents"][1], second["contents"][2]
    assert model_turn["role"] == "model" and model_turn["parts"][0]["thoughtSignature"] == "sig-1"
    resp = tool_turn["parts"][0]["functionResponse"]
    assert resp["name"] == "get_weather" and resp["id"] == model_turn["parts"][0]["functionCall"]["id"]
    assert res.usage["input_tokens"] == 200 and res.usage["output_tokens"] == 50


def test_json_schema_output_and_system_blocks():
    answer = {"candidates": [{"content": {"parts": [{"text": json.dumps({"a": 1})}]}, "finishReason": "STOP"}]}
    http = FakeHttp([(200, answer)])
    r = GeminiClient(api_key="k", http=http).messages.create(
        model="gemini-x", max_tokens=10, system=[{"type": "text", "text": "S"}],
        messages=[{"role": "user", "content": "hi"}],
        output_config={"format": {"type": "json_schema", "schema": {"type": "object"}}})
    cfg = http.bodies[0]["generationConfig"]
    assert cfg["responseMimeType"] == "application/json" and cfg["responseJsonSchema"] == {"type": "object"}
    assert r.stop_reason == "end_turn" and r.content[0].text == '{"a": 1}'


def test_rate_limit_is_retried_with_the_suggested_delay_then_gives_up():
    limit = {"error": {"message": "quota", "details": [{"retryDelay": "7s"}]}}
    waits = []
    ok = {"candidates": [{"content": {"parts": [{"text": "ok"}]}, "finishReason": "STOP"}]}
    client = GeminiClient(api_key="k", http=FakeHttp([(429, limit), (200, ok)]), sleep=waits.append)
    assert client.messages.create(model="g", messages=[{"role": "user", "content": "x"}]).content[0].text == "ok"
    assert waits == [8.0]
    bad = GeminiClient(api_key="k", http=FakeHttp([(400, {"error": {"message": "bad request"}})]))
    with pytest.raises(GeminiError) as e:
        bad.messages.create(model="g", messages=[{"role": "user", "content": "x"}])
    assert e.value.status_code == 400


def test_error_tool_results_and_blocked_answers():
    tu = SimpleNamespace(type="tool_use", id="c1", name="travel", input={})
    contents = to_contents([
        {"role": "user", "content": "q"},
        {"role": "assistant", "content": [tu]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "c1", "content": "Error: x", "is_error": True}]},
    ])
    assert contents[2]["parts"][0]["functionResponse"] == {"id": "c1", "name": "travel", "response": {"error": "Error: x"}}
    blocked = GeminiClient(api_key="k", http=FakeHttp([(200, {"promptFeedback": {"blockReason": "SAFETY"}})]))
    assert blocked.messages.create(model="g", messages=[{"role": "user", "content": "x"}]).stop_reason == "refusal"


def test_daily_quota_is_not_retried():
    daily = {"error": {"message": "Generate content requests per day limit exceeded on Free Tier"}}
    waits = []
    client = GeminiClient(api_key="k", http=FakeHttp([(429, daily)]), sleep=waits.append)
    with pytest.raises(GeminiError):
        client.messages.create(model="g", messages=[{"role": "user", "content": "x"}])
    assert waits == []


def test_tool_choice_forces_one_function():
    http = FakeHttp([(200, call("submit_itinerary", GOOD)), (200, call("get_weather", {}))])
    client = GeminiClient(api_key="k", http=http, sleep=lambda s: None)
    tools = [{"name": "submit_itinerary", "description": "", "input_schema": {"type": "object"}}]
    msgs = [{"role": "user", "content": "plan"}]
    client.create(model="gemini-test", messages=msgs, tools=tools,
                  tool_choice={"type": "tool", "name": "submit_itinerary"})
    client.create(model="gemini-test", messages=msgs, tools=tools)
    forced, free = http.bodies
    assert forced["toolConfig"] == {"functionCallingConfig": {"mode": "ANY",
                                                              "allowedFunctionNames": ["submit_itinerary"]}}
    assert "toolConfig" not in free
