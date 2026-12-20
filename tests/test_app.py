import pytest
from fastapi.testclient import TestClient

import guide.app as app_mod
from guide.agent import AgentResult
from guide.gemini_client import GeminiError


@pytest.fixture(autouse=True)
def _fresh_cache(monkeypatch):
    app_mod._cache.clear()
    monkeypatch.delenv("GUIDE_BACKUP_MODELS", raising=False)
    monkeypatch.setenv("GUIDE_MODEL", "main-model")


def test_index_served():
    client = TestClient(app_mod.app)
    r = client.get("/")
    assert r.status_code == 200 and "Almaty City Guide Agent" in r.text


def test_missing_key_gives_clear_503(monkeypatch):
    def no_key(req, **kw):
        raise TypeError('"Could not resolve authentication method. Expected one of api_key..."')

    monkeypatch.setattr(app_mod, "plan_day", no_key)
    r = TestClient(app_mod.app).post("/api/plan", json={"text": "x", "date": "2026-12-19"})
    assert r.status_code == 503 and "ANTHROPIC_API_KEY" in r.json()["detail"]


def test_agent_failure_gives_502(monkeypatch):
    monkeypatch.setattr(app_mod, "plan_day", lambda req, **kw: AgentResult(None, None, error="No plan"))
    r = TestClient(app_mod.app).post("/api/plan", json={"text": "x", "date": "2026-12-19"})
    assert r.status_code == 502 and r.json()["detail"] == "No plan"


def test_critic_flag_reaches_the_agent(monkeypatch):
    seen = {}

    def fake(req, critic=False, **kw):
        seen["critic"] = critic
        return AgentResult(None, None, error="stop")

    monkeypatch.setattr(app_mod, "plan_day", fake)
    TestClient(app_mod.app).post("/api/plan?critic=true", json={"text": "x", "date": "2026-12-19"})
    assert seen["critic"] is True


def test_stream_sends_steps_then_result(monkeypatch):
    from tests.test_agent import GOOD as GOOD_PLAN
    from guide.models import Itinerary

    def fake(req, critic=False, on_event=None, edit=None, **kw):
        on_event({"agent": "planner", "tool": "get_weather", "input": {}})
        it = Itinerary.model_validate(GOOD_PLAN)
        return AgentResult(it, None)

    monkeypatch.setattr(app_mod, "plan_day", fake)
    monkeypatch.setattr(app_mod, "_result_json", lambda res: {"itinerary": res.itinerary.title})
    r = TestClient(app_mod.app).post("/api/plan/stream", json={"request": {"text": "x", "date": "2026-12-19"}})
    import json
    lines = [json.loads(x) for x in r.text.splitlines()]
    assert [x["type"] for x in lines] == ["step", "result"] and lines[0]["tool"] == "get_weather"


def test_access_code_and_rate_limit(monkeypatch):
    monkeypatch.setattr(app_mod, "plan_day", lambda req, **kw: AgentResult(None, None, error="No plan"))
    monkeypatch.setenv("GUIDE_ACCESS_CODE", "s3cret")
    monkeypatch.setenv("GUIDE_RATE_LIMIT", "1")
    app_mod._hits.clear()
    c = TestClient(app_mod.app)
    body = {"text": "x", "date": "2026-12-19"}
    assert c.get("/api/config").json() == {"access_code": True}
    assert c.post("/api/plan", json=body).status_code == 401
    assert c.post("/api/plan", json=body, headers={"X-Access-Code": "s3cret"}).status_code == 502
    assert c.post("/api/plan", json=body, headers={"X-Access-Code": "s3cret"}).status_code == 429
    app_mod._hits.clear()


def test_pwa_files_are_served():
    c = TestClient(app_mod.app)
    m = c.get("/manifest.webmanifest")
    assert m.status_code == 200 and m.json()["display"] == "standalone"
    assert any(i["sizes"] == "512x512" for i in m.json()["icons"])
    assert "serviceWorker" not in c.get("/sw.js").text and c.get("/sw.js").status_code == 200
    for icon in m.json()["icons"]:
        assert c.get(icon["src"]).status_code == 200


def _plan_result(req):
    from guide.models import Itinerary, Stop
    from guide.validator import Report

    it = Itinerary(title="t", summary="s", stops=[Stop(name="Музей", arrive="10:00", leave="11:00")])
    return AgentResult(it, Report(checks={"x": True}))


REQ = {"text": "музеи", "date": "2026-12-19"}


def test_backup_model_used_when_quota_is_out(monkeypatch):
    monkeypatch.setenv("GUIDE_BACKUP_MODELS", "backup-model")
    used = []

    def fake(req, model=None, **kw):
        used.append(model)
        if model == "main-model":
            raise GeminiError(429, "Quota exceeded: requests per day")
        return _plan_result(req)

    monkeypatch.setattr(app_mod, "plan_day", fake)
    r = TestClient(app_mod.app).post("/api/plan/stream", json={"request": REQ})
    lines = [__import__("json").loads(x) for x in r.text.splitlines()]
    assert used == ["main-model", "backup-model"]
    assert lines[0] == {"type": "step", "stage": "backup", "model": "backup-model"}
    assert lines[-1]["type"] == "result" and lines[-1]["model"] == "backup-model"


def test_same_request_is_cached(monkeypatch):
    calls = []
    monkeypatch.setattr(app_mod, "plan_day", lambda req, **kw: calls.append(1) or _plan_result(req))
    client = TestClient(app_mod.app)
    first = client.post("/api/plan", json=REQ).json()
    second = client.post("/api/plan", json=REQ).json()
    assert len(calls) == 1 and "cached" not in first and second["cached"] is True
    client.post("/api/plan", json={**REQ, "text": "горы"})
    assert len(calls) == 2


def test_shift_moves_day_and_rechecks(monkeypatch):
    monkeypatch.setattr(app_mod, "get_weather", lambda d: {"hourly": []})
    it = {"title": "t", "summary": "s", "stops": [
        {"place_id": None, "name": "Музей", "arrive": "10:00", "leave": "11:00"},
        {"name": "Кафе", "arrive": "11:30", "leave": "12:30", "travel_mode": "walk", "travel_min": 10}]}
    r = TestClient(app_mod.app).post("/api/shift", json={"request": REQ, "itinerary": it, "minutes": 60})
    d = r.json()
    assert r.status_code == 200
    assert [s["arrive"] for s in d["itinerary"]["stops"]] == ["11:00", "12:30"]
    assert d["request"]["start_time"].startswith("11:00") and "report" in d
    bad = TestClient(app_mod.app).post("/api/shift", json={"request": REQ, "itinerary": it, "minutes": -11 * 60})
    assert bad.status_code == 400


def test_demo_plans_have_results():
    d = TestClient(app_mod.app).get("/api/demo").json()
    assert all(x["result"]["itinerary"]["stops"] and x["request"]["text"] for x in d)


def _demo_plan(n=0):
    d = TestClient(app_mod.app).get("/api/demo").json()[n]
    return d["request"], d["result"]["itinerary"]


def test_swap_gives_a_similar_clean_place(monkeypatch):
    monkeypatch.setattr(app_mod, "get_weather", lambda d: {"hourly": []})
    req, it = _demo_plan()
    client = TestClient(app_mod.app)
    r = client.post("/api/swap", json={"request": req, "itinerary": it, "stop_index": 2})
    d = r.json()
    assert r.status_code == 200, d
    old, new = it["stops"][1], d["itinerary"]["stops"][1]
    corpus = app_mod.default_corpus()
    assert new["place_id"] != old["place_id"]
    assert corpus[new["place_id"]].category == corpus[old["place_id"]].category
    assert d["report"]["errors"] == [] and d["places"][1]
    # other stops stay where they were
    assert [s["place_id"] for i, s in enumerate(d["itinerary"]["stops"]) if i != 1] == \
           [s["place_id"] for i, s in enumerate(it["stops"]) if i != 1]
    # skipping the first answer gives another place
    again = client.post("/api/swap", json={"request": req, "itinerary": d["itinerary"], "stop_index": 2,
                                           "skip": [old["place_id"], new["place_id"]]}).json()
    assert again["itinerary"]["stops"][1]["place_id"] not in (old["place_id"], new["place_id"])


def test_swap_bad_index_and_nothing_left(monkeypatch):
    monkeypatch.setattr(app_mod, "get_weather", lambda d: {"hourly": []})
    req, it = _demo_plan()
    client = TestClient(app_mod.app)
    assert client.post("/api/swap", json={"request": req, "itinerary": it, "stop_index": 9}).status_code == 400
    monkeypatch.setattr(app_mod, "swap", lambda *a: None)
    assert client.post("/api/swap", json={"request": req, "itinerary": it, "stop_index": 1}).status_code == 404


def test_index_and_sw_are_not_cached():
    client = TestClient(app_mod.app)
    assert client.get("/").headers["cache-control"] == "no-cache"
    assert client.get("/sw.js").headers["cache-control"] == "no-cache"


def test_page_and_script_versions_match():
    """A cached old page with a newer app.js reloads itself; that only works if the numbers agree.
    One number for index.html, app.js, the ?v= links and the service worker cache."""
    import re
    from pathlib import Path
    static = Path(app_mod.__file__).parent / "static"
    html = (static / "index.html").read_text(encoding="utf-8")
    js = (static / "app.js").read_text(encoding="utf-8")
    meta = re.search(r'name="app-version" content="(\d+)"', html).group(1)
    assert re.search(r'const APP_VERSION = "(\d+)"', js).group(1) == meta
    assert set(re.findall(r"\?v=(\d+)", html)) == {meta}
    # the service worker keeps old files under its cache name: a new version must get a new name,
    # or installed apps (PWA) keep serving the previous page
    sw = (static / "sw.js").read_text(encoding="utf-8")
    assert re.search(r'const VERSION = "guide-v(\d+)"', sw).group(1) == meta


def test_failure_summary_counts_tools_for_the_log(monkeypatch, capsys):
    trace = [{"tool": "search_places", "is_error": False}] * 3 + [{"tool": "check_open", "is_error": True}]
    res = AgentResult(None, None, trace=trace, error="No plan after 16 turns.", turns=16)
    monkeypatch.setattr(app_mod, "plan_day", lambda req, **kw: res)
    TestClient(app_mod.app).post("/api/plan", json={"text": "x", "date": "2026-12-19"})
    line = capsys.readouterr().out
    assert "turns=16" in line and "search_places×3, check_open×1" in line and "tool errors: 1" in line


@pytest.mark.parametrize("field,value", [("arrive", "10:65"), ("leave", "34:00"), ("leave", "12:30:00")])
def test_shift_rejects_invalid_times(monkeypatch, field, value):
    monkeypatch.setattr(app_mod, "_weather_or_empty", lambda day: {})
    stop = {"name": "Музей", "arrive": "10:00", "leave": "11:00", field: value}
    body = {"request": REQ, "itinerary": {"title": "", "summary": "", "stops": [stop]}, "minutes": 60}
    response = TestClient(app_mod.app, raise_server_exceptions=False).post("/api/shift", json=body)
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"][-1] == field


@pytest.mark.parametrize("changes", [
    {"budget_kzt": -1},
    {"start_time": "19:00", "end_time": "10:00"},
    {"start_time": "10:00", "end_time": "10:00"},
])
def test_invalid_request_rejected_before_planning(monkeypatch, changes):
    monkeypatch.setattr(app_mod, "plan_day", lambda *args, **kwargs: AgentResult(None, None, error="stop"))
    response = TestClient(app_mod.app).post("/api/plan", json={**REQ, **changes})
    assert response.status_code == 422


@pytest.mark.parametrize("place_id", [None, "unknown"])
def test_shift_maps_places_resolved_by_name(monkeypatch, place_id):
    monkeypatch.setattr(app_mod, "_weather_or_empty", lambda day: {})
    place = next(iter(app_mod.default_corpus().values()))
    stop = {"name": place.name, "place_id": place_id, "arrive": "10:00", "leave": "11:00"}
    body = {"request": {**REQ, "budget_kzt": 0}, "itinerary": {"title": "", "summary": "", "stops": [stop]}, "minutes": 60}
    data = TestClient(app_mod.app).post("/api/shift", json=body).json()
    assert data["report"]["checks"]["grounded"]
    assert data["points"] == [{"name": place.name, "lat": place.lat, "lon": place.lon}]
    assert data["places"][0]["lat"] == place.lat
