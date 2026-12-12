from __future__ import annotations

import json
import sys
from dataclasses import replace

import httpx
import pytest
from fastapi.testclient import TestClient

import guide.__main__ as cli
from guide import backup, backup_gemini, geo
from guide.agent import AgentResult
from guide.app import app
from guide.models import Itinerary, Stop, TripRequest

from .fakes import SATURDAY, corpus, dry_weather


def trip(
    reason: backup.BackupReason = "rain", stop_index: int = 2
) -> backup.BackupRequest:
    return backup.BackupRequest(
        request=TripRequest(
            text="Музей, вид на город и обед",
            date=SATURDAY,
            budget_kzt=15000,
            transport="walk",
        ),
        itinerary=Itinerary(
            title="Один день",
            summary="",
            stops=[
                Stop(place_id="node/1", name="Музей", arrive="10:00", leave="12:00"),
                Stop(
                    place_id="node/4",
                    name="Кок-Тобе",
                    arrive="12:40",
                    leave="14:40",
                    travel_mode="walk",
                ),
                Stop(
                    place_id="node/2",
                    name="Обед",
                    arrive="15:15",
                    leave="16:30",
                    travel_mode="walk",
                ),
            ],
        ),
        stop_index=stop_index,
        reason=reason,
    )


def catalogue():
    rows = corpus()
    return {
        **rows,
        "node/6": replace(
            rows["node/1"],
            id="node/6",
            name="Галерея",
            category="gallery",
            source_url="https://www.openstreetmap.org/node/6",
        ),
    }


@pytest.fixture
def calls(monkeypatch):
    requests = []

    def select(context, options):
        requests.append((context, options))
        return json.dumps({"place_id": "node/6", "why": "Подходит по времени."})

    monkeypatch.setattr(backup, "select_with_gemini", select)
    return requests


def test_rain_replacement_filters_candidates_and_keeps_the_slot(calls):
    spec = trip()
    rows = catalogue()
    option = rows["node/6"]
    rows.update(
        {
            "outdoors": replace(option, id="outdoors", name="Сквер", indoor=False),
            "unknown": replace(
                option, id="unknown", name="Культурный центр", opening_hours=None
            ),
            "closed": replace(
                option, id="closed", name="Выставка", opening_hours="10:00-14:00"
            ),
            "far": replace(option, id="far", name="Дальняя галерея", lat=43.1),
            "costly": replace(
                option, id="costly", name="Дорогая галерея", cost_kzt=9000
            ),
            "duplicate": replace(option, id="duplicate", name=rows["node/1"].name),
            "too_long": replace(
                option, id="too_long", name="Длинная экскурсия", duration_min=121
            ),
            "bad_outbound": replace(
                option, id="bad_outbound", name="Далеко от кафе", lat=43.2190
            ),
        }
    )
    original = spec.itinerary.model_dump()
    res = backup.find_backup(spec, corpus=rows)
    assert res.status == "found"
    assert [p["id"] for p in calls[0][1]] == ["node/6"]
    assert res.replacement["source_url"] == option.source_url
    assert (res.replacement["arrive"], res.replacement["leave"]) == ("12:40", "14:40")
    assert (
        res.replacement["inbound"]["mode"]
        == res.replacement["outbound"]["mode"]
        == "walk"
    )
    assert res.replacement["est_total_kzt"] == 10000
    assert spec.itinerary.model_dump() == original


def test_budget_requires_lower_day_total(calls):
    spec = trip("budget")
    rows = catalogue()
    rows["pricier"] = replace(
        rows["node/6"], id="pricier", name="Галерея 2", cost_kzt=7000
    )
    res = backup.find_backup(spec, corpus=rows, weather=dry_weather(SATURDAY))
    assert res.status == "found"
    assert res.replacement["est_savings_kzt"] == 4500
    assert [p["id"] for p in calls[0][1]] == ["node/6"]


@pytest.mark.parametrize(
    "bad_output",
    [
        '{"place_id": "made-up", "why": "Подходит."}',
        '{"place_id": "node/6", "why": " "}',
        '{"place_id": "node/6", "why": "Подходит.", "est_cost_kzt": 1}',
    ],
)
def test_rejects_unlisted_candidate_or_invalid_response(monkeypatch, bad_output):
    monkeypatch.setattr(backup, "select_with_gemini", lambda *args: bad_output)
    res = backup.find_backup(trip(), corpus=catalogue())
    assert res.status == "unavailable"
    assert res.error == "invalid_selection"
    assert res.replacement is None


def test_indoor_shortlist_prioritizes_an_activity_over_an_extra_meal(calls):
    rows = catalogue()
    rows["cafe"] = replace(
        rows["node/6"],
        id="cafe",
        name="Ещё одно кафе",
        category="cafe",
        lon=76.9600,
    )
    res = backup.find_backup(trip(), corpus=rows)
    assert res.status == "found"
    assert [p["id"] for p in calls[0][1]] == ["node/6", "cafe"]


def test_budget_includes_changed_taxi_legs(calls):
    spec = trip("budget")
    spec.request.transport = ["walk", "taxi"]
    spec.request.budget_kzt = 20000
    rows = corpus()
    del rows["node/3"]
    rows["farther"] = replace(
        rows["node/1"],
        id="farther",
        name="Галерея дальше",
        lat=43.1950,
        cost_kzt=5500,
    )
    res = backup.find_backup(spec, corpus=rows, weather=dry_weather(SATURDAY))
    assert res.status == "no_options"
    assert not calls


def test_closure_checks_weather_until_the_end_of_the_visit(calls):
    spec = trip("closed")
    rows = catalogue()
    option = rows["node/6"]
    rows["outdoors"] = replace(option, id="outdoors", name="Сквер", indoor=False)
    weather = dry_weather(SATURDAY)
    weather["hourly"][5]["rain_probability"] = 80  # 13:00, after the 12:40 arrival
    res = backup.find_backup(spec, corpus=rows, weather=weather)
    assert res.status == "found"
    assert [p["id"] for p in calls[0][1]] == ["node/6"]


def test_only_option_cannot_drop_a_requested_interest(calls):
    spec = trip()
    spec.request.interests = [
        "mountains"
    ]  # only Kok-Tobe covers mountains in the itinerary
    res = backup.find_backup(spec, corpus=catalogue())
    assert res.status == "no_options"
    assert not calls


def test_first_stop_checks_explicit_start_and_available_time(calls):
    spec = trip(stop_index=1)
    spec.request.start_lat, spec.request.start_lon = 43.22, 76.95
    res = backup.find_backup(spec, corpus=catalogue())
    assert res.status == "no_options"
    assert not calls

    spec.request.start_lat = spec.request.start_lon = None
    res = backup.find_backup(spec, corpus=catalogue())
    assert res.status == "found"
    assert res.replacement["inbound"] is None
    assert res.replacement["outbound"]["mode"] == "walk"


def test_api_returns_replacement_and_reports_invalid_stop(monkeypatch, calls):
    spec = trip()
    monkeypatch.setattr(backup, "default_corpus", catalogue)
    http = TestClient(app)
    payload = spec.model_dump(mode="json")
    result = http.post("/api/backup", json=payload)
    assert result.status_code == 200
    assert result.json()["replacement"]["id"] == "node/6"

    for invalid_number in (0, 4):
        payload["stop_index"] = invalid_number
        assert http.post("/api/backup", json=payload).status_code == 422


def test_backup_endpoint_requires_the_configured_access_code(monkeypatch, calls):
    monkeypatch.setenv("GUIDE_ACCESS_CODE", "test-only-code")
    payload = trip().model_dump(mode="json")
    assert TestClient(app).post("/api/backup", json=payload).status_code == 401
    assert not calls


def test_transfer_respects_the_selected_public_transport_modes():
    start, end = (43.24, 76.94), (43.26, 76.96)
    travel = geo.estimate(start, end, ["bus"], SATURDAY)
    leg = backup._fit_transfer(travel, 35, save_money=True)
    assert leg is not None and leg.mode == "bus"
    assert leg.est_cost_kzt == geo.BUS_FARE_KZT
    assert backup._fit_transfer(travel, 10, save_money=False) is None


def test_cli_json_includes_plan_b(monkeypatch, capsys, calls):
    spec = trip()
    monkeypatch.setattr(
        cli, "plan_day", lambda req, **kwargs: AgentResult(spec.itinerary, None)
    )
    monkeypatch.setattr(backup, "default_corpus", catalogue)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "guide",
            "Алматы",
            "--date",
            SATURDAY.isoformat(),
            "--walk",
            "--backup-stop",
            "2",
            "--backup-reason",
            "rain",
            "--json",
        ],
    )
    assert cli.main() == 0
    output = json.loads(capsys.readouterr().out)
    assert output["itinerary"]["stops"][1]["place_id"] == "node/4"
    assert output["backup"]["replacement"]["id"] == "node/6"


def test_cli_can_run_without_calling_the_planner(monkeypatch, capsys, tmp_path, calls):
    plan = tmp_path / "route.json"
    plan.write_text(trip().model_dump_json(), encoding="utf-8")
    monkeypatch.setattr(backup, "default_corpus", catalogue)
    monkeypatch.setattr(sys, "argv", ["guide", "--backup-input", str(plan), "--json"])
    assert cli.main() == 0
    output = json.loads(capsys.readouterr().out)
    assert output["replacement"]["id"] == "node/6"
    assert output["trace"][-1] == {"step": "gemini_selection", "place_id": "node/6"}


def test_web_example_has_a_valid_route_with_a_preset_replacement():
    response = TestClient(app).get("/api/backup/example")
    assert response.status_code == 200
    data = response.json()
    assert data["stop_index"] == 2 and data["reason"] == "rain"
    assert data["plan"]["report"]["errors"] == []
    assert len(data["plan"]["points"]) == 3


def test_gemini_key_uses_the_shared_adapter_with_shortlisted_ids(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.delenv("GUIDE_BACKUP_MODEL", raising=False)

    def handle(request):
        assert request.url == (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            "gemini-3.5-flash-lite:generateContent"
        )
        assert request.headers["x-goog-api-key"] == "test-key"
        body = json.loads(request.content)
        assert "Plan B" in body["systemInstruction"]["parts"][0]["text"]
        data = json.loads(body["contents"][0]["parts"][0]["text"])
        assert data["reason"] == "rain"
        assert [place["id"] for place in data["verified_candidates"]] == ["node/6"]
        config = body["generationConfig"]
        assert config["responseMimeType"] == "application/json"
        assert config["responseJsonSchema"]["properties"]["place_id"]["enum"] == [
            "node/6"
        ]
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "finishReason": "STOP",
                        "content": {
                            "parts": [
                                {"text": "Model reasoning", "thought": True},
                                {
                                    "text": '{"place_id":"node/6","why":"Подходит по времени."}'
                                },
                            ]
                        },
                    }
                ],
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handle))
    monkeypatch.setattr(backup_gemini.httpx, "Client", lambda **_: client)
    res = backup.find_backup(trip(), corpus=catalogue())
    assert res.status == "found"
    assert res.replacement["id"] == "node/6"


def test_missing_gemini_key_skips_network(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    def unexpected_client(**kwargs):
        pytest.fail("Plan B must skip the HTTP request when GEMINI_API_KEY is missing")

    monkeypatch.setattr(backup_gemini.httpx, "Client", unexpected_client)
    res = backup.find_backup(trip(), corpus=catalogue())
    assert res.status == "unavailable"
    assert res.error == "gemini_missing"


@pytest.mark.parametrize(
    ("status", "message", "error"),
    [
        (400, "API key not valid. Private provider diagnostics", "gemini_auth"),
        (403, "Private provider diagnostics", "gemini_auth"),
        (429, "Private provider diagnostics", "gemini_rate"),
        (500, "Private provider diagnostics", "gemini_failed"),
    ],
)
def test_gemini_api_errors_hide_provider_details(monkeypatch, status, message, error):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    requests = []

    def handle(request):
        requests.append(request)
        return httpx.Response(status, json={"error": {"message": message}})

    client = httpx.Client(transport=httpx.MockTransport(handle))
    monkeypatch.setattr(backup_gemini.httpx, "Client", lambda **_: client)
    res = backup.find_backup(trip(), corpus=catalogue())
    assert res.status == "unavailable"
    assert res.error == error
    assert "Private provider diagnostics" not in str(res)
    assert len(requests) == 1
