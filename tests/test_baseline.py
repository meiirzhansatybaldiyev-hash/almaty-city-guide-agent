import json

from guide.baseline import plan_day_baseline
from guide.models import TripRequest

from tests.fakes import MONDAY, FakeClient, corpus, response, text

PLAN = {
    "title": "t", "summary": "s",
    "stops": [{"place_id": "node/1", "name": "Центральный государственный музей", "arrive": "10:00",
               "leave": "11:30", "travel_mode": "start", "est_cost_kzt": 1000,
               "source_url": "https://www.openstreetmap.org/node/1"}],
    "total_cost_kzt": 1000,
}


def req() -> TripRequest:
    return TripRequest(text="музеи", date=MONDAY, interests=["museums"])


def test_place_list_baseline_puts_ids_in_the_cached_system_prompt():
    client = FakeClient([response(text(json.dumps(PLAN)), stop_reason="end_turn")])
    usage: dict = {}
    it = plan_day_baseline(req(), client=client, model="m", usage=usage, mode="places", corpus=corpus())
    assert it is not None and it.stops[0].place_id == "node/1"
    system = client.requests[0]["system"][0]
    assert "node/1 | Центральный государственный музей | museum" in system["text"]
    assert system["cache_control"] == {"type": "ephemeral"}
    assert "tools" not in client.requests[0]
    assert usage["input_tokens"] == 100


def test_knowledge_baseline_has_no_place_list_and_bad_json_gives_none():
    client = FakeClient([response(text("not json"), stop_reason="end_turn")])
    assert plan_day_baseline(req(), client=client, model="m", mode="knowledge") is None
    assert "node/1" not in client.requests[0]["system"][0]["text"]


def test_judge_counts_a_win_only_if_both_orders_agree():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
    from judge import judge_pair

    def verdict(w):
        return response(text(json.dumps({"reason": "r", "winner": w})), stop_reason="end_turn")

    usage: dict = {}
    # X wins as A, then X wins as B → X wins
    assert judge_pair(FakeClient([verdict("A"), verdict("B")]), "m", "req", "x", "y", usage)["winner"] == "x"
    # "A" twice means the judge prefers whatever is first → tie
    assert judge_pair(FakeClient([verdict("A"), verdict("A")]), "m", "req", "x", "y", usage)["winner"] == "tie"
    assert judge_pair(FakeClient([verdict("B"), verdict("A")]), "m", "req", "x", "y", usage)["winner"] == "y"
    assert usage["input_tokens"] == 600
