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

    def fake(req, critic=False):
        seen["critic"] = critic
        return AgentResult(None, None, error="stop")

    monkeypatch.setattr(app_mod, "plan_day", fake)
    TestClient(app_mod.app).post("/api/plan?critic=true", json={"text": "x", "date": "2026-12-19"})
    assert seen["critic"] is True
