from fastapi.testclient import TestClient

import guide.app as app_mod
from guide.agent import AgentResult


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

    def fake(req, critic=False, on_event=None, edit=None):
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
