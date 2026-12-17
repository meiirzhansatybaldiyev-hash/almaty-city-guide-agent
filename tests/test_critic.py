from guide.agent import plan_day
from guide.critic import CriticResult, critic_tools
from tests.fakes import FakeClient, corpus, dry_weather, response, tool_use
from tests.test_agent import GOOD, REQ, plan, stop

BETTER = plan([
    stop("node/1", "Центральный государственный музей", "10:00", "12:00"),
    stop("node/2", "Кафе Жибек", "12:15", "13:30", "walk"),
    stop("node/5", "Медеу", "14:30", "16:30", "taxi"),
])


def review(verdict, severity="major"):
    return {"verdict": verdict, "score": 6 if verdict == "revise" else 9, "summary": "ok",
            "issues": [{"severity": severity, "stop_index": 3, "problem": "Кок-Тобе вечером лучше",
                        "suggestion": "заменить на node/5"}]}


def run(responses):
    client = FakeClient(responses)
    res = plan_day(REQ, client=client, corpus=corpus(), weather_fn=dry_weather, model="m", critic=True)
    return res, client


def test_critic_tools_are_read_only():
    names = {t["name"] for t in critic_tools()}
    assert names == {"get_weather", "search_places", "check_open", "travel", "submit_review"}
    assert all(t["strict"] for t in critic_tools())


def test_approved_plan_is_kept_and_review_recorded():
    res, client = run([
        response(tool_use("a", "submit_itinerary", GOOD)),         # planner
        response(tool_use("r", "submit_review", review("approve", "minor"))),  # critic
    ])
    assert res.review["verdict"] == "approve" and not res.revised
    assert res.itinerary.stops[2].place_id == "node/4"
    # the critic got the plan and its own prompt, without the planner's submit tool
    critic_req = client.requests[1]
    assert "Plan to review" in critic_req["messages"][0]["content"]
    assert "submit_itinerary" not in {t["name"] for t in critic_req["tools"]}
    assert res.usage["input_tokens"] == 200  # planner + critic


def test_revise_sends_feedback_to_planner_and_keeps_revision():
    res, client = run([
        response(tool_use("a", "submit_itinerary", GOOD)),
        response(tool_use("c1", "travel", {"from_place_id": "node/2", "to_place_id": "node/5"})),  # critic checks
        response(tool_use("r", "submit_review", review("revise"))),
        response(tool_use("b", "submit_itinerary", BETTER)),      # planner revises
    ])
    feedback = client.requests[3]["messages"][-1]["content"][0]
    assert feedback["tool_use_id"] == "a" and "critic" in feedback["content"]
    assert "Кок-Тобе вечером лучше" in feedback["content"]
    assert res.revised and res.itinerary.stops[2].place_id == "node/5"
    assert res.first_itinerary.stops[2].place_id == "node/4"
    assert [t["tool"] for t in res.critic_trace] == ["travel", "submit_review"]


def test_revision_that_breaks_validation_is_dropped():
    broken = plan([stop("node/1", "Центральный государственный музей", "10:00", "12:00"),
                   stop("node/999", "Выдуманное место", "12:30", "13:00", "walk"),
                   stop("node/4", "Кок-Тобе", "14:00", "16:00", "taxi")])
    res, _ = run([
        response(tool_use("a", "submit_itinerary", GOOD)),
        response(tool_use("r", "submit_review", review("revise"))),
        response(tool_use("b", "submit_itinerary", broken)),   # validator error → one fix allowed
        response(tool_use("c", "submit_itinerary", broken)),   # still broken → keep the original
    ])
    assert not res.revised and res.report.score == 1.0
    assert res.itinerary.stops[1].place_id == "node/2"


def test_revise_with_only_minor_issues_does_not_trigger_revision():
    cr = CriticResult(review=review("revise", "minor"))
    assert not cr.wants_revision


def test_critic_mode_gives_the_planner_no_extra_turns_before_the_review():
    from guide import agent
    from tests.fakes import text

    talk = [response(text("думаю…"), stop_reason="end_turn")]
    # the planner never submits: with or without the critic it must stop at MAX_TURNS
    client = FakeClient([response(tool_use(f"t{i}", "get_weather", {"date": "2026-12-19"}))
                         for i in range(agent.MAX_TURNS)] + talk)
    res = plan_day(REQ, client=client, corpus=corpus(), weather_fn=dry_weather, model="m", critic=True)
    assert res.itinerary is None and res.turns == agent.MAX_TURNS


def test_events_and_edit_mode():
    events = []
    client = FakeClient([
        response(tool_use("a", "submit_itinerary", GOOD)),
        response(tool_use("c1", "travel", {"from_place_id": "node/2", "to_place_id": "node/5"})),
        response(tool_use("r", "submit_review", review("revise"))),
        response(tool_use("b", "submit_itinerary", BETTER)),
    ])
    from guide.models import Itinerary
    edit = {"itinerary": Itinerary.model_validate(GOOD), "stop_index": 3, "wish": "что-то в горах"}
    plan_day(REQ, client=client, corpus=corpus(), weather_fn=dry_weather, model="m", critic=True,
             on_event=events.append, edit=edit)
    seq = [(e.get("agent"), e.get("tool") or e.get("stage")) for e in events]
    assert seq == [("planner", "submit_itinerary"), (None, "critic"), ("critic", "travel"),
                   ("critic", "submit_review"), (None, "revise"), ("planner", "submit_itinerary")]
    first = client.requests[0]["messages"][0]["content"]
    assert "EDIT of an existing plan" in first and "Replace stop 3 (Кок-Тобе)" in first and "в горах" in first


def test_critic_failure_keeps_the_valid_plan():
    """Quota or timeout in the critic must not throw away a plan that passed every check."""
    events = []
    client = FakeClient([response(tool_use("a", "submit_itinerary", GOOD)), RuntimeError("429 quota")])
    res = plan_day(REQ, client=client, corpus=corpus(), weather_fn=dry_weather, model="m", critic=True,
                   on_event=events.append)
    assert res.itinerary is not None and res.report.score == 1.0 and res.error is None
    assert res.review is None and "429" in res.critic_error
    assert {"stage": "critic_failed"} in events and res.to_dict()["critic_error"]


def test_revision_failure_keeps_the_reviewed_plan():
    res, _ = run([
        response(tool_use("a", "submit_itinerary", GOOD)),
        response(tool_use("r", "submit_review", review("revise"))),
        TimeoutError("model too slow"),
    ])
    assert res.itinerary.stops[1].place_id == "node/2" and not res.revised
    assert res.review["verdict"] == "revise" and "revision failed" in res.critic_error


def test_planner_failure_without_critic_still_raises():
    import pytest

    client = FakeClient([RuntimeError("429 quota")])
    with pytest.raises(RuntimeError):
        plan_day(REQ, client=client, corpus=corpus(), weather_fn=dry_weather, model="m", critic=True)
