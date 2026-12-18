import json
from datetime import time

from guide.agent import plan_day
from guide.models import TripRequest
from tests.fakes import SATURDAY, FakeClient, corpus, dry_weather, response, text, tool_use

U = "https://www.openstreetmap.org/node/"


def stop(pid, name, a, b, mode="start"):
    return {"place_id": pid, "name": name, "arrive": a, "leave": b, "travel_mode": mode,
            "travel_min": 0, "travel_cost_kzt": 0, "est_cost_kzt": 0, "why": "", "source_url": U + pid[5:]}


def plan(stops):
    return {"title": "День", "summary": "s", "weather_note": "", "stops": stops,
            "total_cost_kzt": 0, "tips": []}


GOOD = plan([
    stop("node/1", "Центральный государственный музей", "10:00", "12:00"),
    stop("node/2", "Кафе Жибек", "12:15", "13:30", "walk"),
    stop("node/4", "Кок-Тобе", "14:00", "16:00", "taxi"),
])
REQ = TripRequest(text="музей и обед", date=SATURDAY, start_time=time(10), end_time=time(20),
                  budget_kzt=20000, interests=["museums", "food"])


def test_loop_runs_tools_and_accepts_valid_plan():
    client = FakeClient([
        response(tool_use("a", "get_weather", {"date": SATURDAY.isoformat()})),
        response(tool_use("b", "search_places", {"categories": ["museum"], "keywords": "", "near_place_id": "",
                                                 "radius_km": 0, "indoor_only": False, "kid_friendly": False, "limit": 5})),
        response(tool_use("c", "submit_itinerary", GOOD)),
    ])
    res = plan_day(REQ, client=client, corpus=corpus(), weather_fn=dry_weather, model="test-model")
    assert res.error is None and res.report.score == 1.0
    assert [t["tool"] for t in res.trace] == ["get_weather", "search_places", "submit_itinerary"]
    # the search result went back to the model as a tool_result
    sent = client.requests[2]["messages"][-1]["content"][0]
    assert sent["type"] == "tool_result" and "Центральный" in sent["content"]
    assert client.requests[0]["tools"][0]["strict"] is True
    assert "fallbacks" not in client.requests[0]  # unknown model → no beta fallback


def test_validator_errors_go_back_once_then_fixed_plan_accepted():
    bad = plan([stop("node/1", "Центральный государственный музей", "10:00", "12:00"),
                stop("node/999", "Выдуманное место", "12:30", "13:00", "walk"),
                stop("node/4", "Кок-Тобе", "14:00", "16:00", "taxi")])
    client = FakeClient([
        response(tool_use("a", "submit_itinerary", bad)),
        response(tool_use("b", "submit_itinerary", GOOD)),
    ])
    res = plan_day(REQ, client=client, corpus=corpus(), weather_fn=dry_weather, model="test-model")
    feedback = client.requests[1]["messages"][-1]["content"][0]
    assert feedback["is_error"] is True and "not in the place database" in feedback["content"]
    assert res.report.score == 1.0 and res.turns == 2


def test_unknown_place_id_is_reported_as_tool_error():
    client = FakeClient([
        response(tool_use("a", "check_open", {"place_id": "node/404", "arrive": "10:00", "leave": "11:00"})),
        response(tool_use("b", "submit_itinerary", GOOD)),
    ])
    res = plan_day(REQ, client=client, corpus=corpus(), weather_fn=dry_weather, model="test-model")
    assert res.trace[0]["is_error"] is True and res.itinerary is not None


def test_nudge_when_model_answers_in_text_then_gives_up():
    client = FakeClient([response(text("Вот план..."), stop_reason="end_turn"),
                         response(text("..."), stop_reason="end_turn")])
    res = plan_day(REQ, client=client, corpus=corpus(), weather_fn=dry_weather, model="test-model")
    assert res.itinerary is None and "without submitting" in res.error


def test_refusal_is_handled():
    client = FakeClient([response(stop_reason="refusal")])
    res = plan_day(REQ, client=client, corpus=corpus(), weather_fn=dry_weather, model="test-model")
    assert res.error and res.itinerary is None


def test_trace_is_json_serialisable():
    client = FakeClient([response(tool_use("c", "submit_itinerary", GOOD))])
    res = plan_day(REQ, client=client, corpus=corpus(), weather_fn=dry_weather, model="test-model")
    json.dumps(res.to_dict(), ensure_ascii=False)


def test_gemini_must_submit_on_the_last_turns():
    """A model that keeps searching gets forced to submit instead of failing with 'No plan'."""
    from guide import agent
    from tests.fakes import FakeClient, corpus, dry_weather, response, tool_use

    searching = agent.MAX_TURNS - agent.FORCE_SUBMIT_TURNS
    client = FakeClient([response(tool_use(f"w{i}", "get_weather", {"date": "2026-12-19"}))
                         for i in range(searching)] + [response(tool_use("s", "submit_itinerary", GOOD))])
    res = plan_day(REQ, client=client, corpus=corpus(), weather_fn=dry_weather, model="gemini-test")
    assert res.error is None and res.itinerary is not None
    choices = [r.get("tool_choice") for r in client.requests]
    assert choices[:searching] == [None] * searching
    assert choices[searching] == {"type": "tool", "name": "submit_itinerary"}


def test_claude_is_never_forced():
    from tests.fakes import FakeClient, corpus, dry_weather, response, tool_use

    client = FakeClient([response(tool_use("s", "submit_itinerary", GOOD))])
    plan_day(REQ, client=client, corpus=corpus(), weather_fn=dry_weather, model="claude-test")
    assert "tool_choice" not in client.requests[0]
