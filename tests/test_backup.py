from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path
from subprocess import CompletedProcess

import httpx
import pytest
from fastapi.testclient import TestClient

import guide.__main__ as cli
from guide import backup, backup_codex, geo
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

    monkeypatch.setattr(backup, "select_with_codex", select)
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
    monkeypatch.setattr(backup, "select_with_codex", lambda *args: bad_output)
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
    assert output["trace"][-1] == {"step": "codex_selection", "place_id": "node/6"}


def test_web_example_has_a_valid_route_with_a_preset_replacement():
    response = TestClient(app).get("/api/backup/example")
    assert response.status_code == 200
    data = response.json()
    assert data["stop_index"] == 2 and data["reason"] == "rain"
    assert data["plan"]["report"]["errors"] == []
    assert len(data["plan"]["points"]) == 3


def test_codex_cli_only_accepts_shortlisted_ids_in_its_schema(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    def run(args, *, input, cwd, **kwargs):
        assert args[:4] == ["codex", "-a", "never", "exec"]
        assert args[-1] == "-"
        assert "shell_tool" in args and 'web_search="disabled"' in args
        assert not (cwd / ".git").exists()
        schema = Path(args[args.index("--output-schema") + 1])
        props = json.loads(schema.read_text())["properties"]
        assert props["place_id"]["enum"] == ["node/6"]
        assert "Музей" in input
        output = Path(args[args.index("--output-last-message") + 1])
        output.write_text(
            '{"place_id": "node/6", "why": "Подходит."}', encoding="utf-8"
        )
        return CompletedProcess(args, 0, stdout="", stderr="")

    monkeypatch.setattr(backup_codex.subprocess, "run", run)
    res = backup.find_backup(trip(), corpus=catalogue())
    assert res.status == "found"


def test_codex_failure_is_visible_without_cli_diagnostics(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(
        backup_codex.subprocess,
        "run",
        lambda args, **kw: CompletedProcess(
            args, 1, stdout="", stderr="Read-only file system: /machine/private/path"
        ),
    )
    res = backup.find_backup(trip(), corpus=catalogue())
    assert res.status == "unavailable"
    assert res.error == "codex_read_only"
    assert "/machine/private/path" not in str(res)


def test_openai_key_selects_the_codex_responses_api(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.delenv("GUIDE_CODEX_MODEL", raising=False)

    def handle(request):
        assert request.url == "https://api.openai.com/v1/responses"
        assert request.headers["authorization"] == "Bearer test-key"
        body = json.loads(request.content)
        assert body["model"] == "gpt-5.3-codex"
        assert body["store"] is False
        format_ = body["text"]["format"]
        assert format_["strict"] and format_["schema"]["properties"]["place_id"][
            "enum"
        ] == ["node/6"]
        return httpx.Response(
            200,
            json={
                "status": "completed",
                "output": [
                    {"type": "reasoning"},
                    {
                        "type": "message",
                        "content": [
                            {
                                "type": "output_text",
                                "text": '{"place_id":"node/6","why":"Подходит по времени."}',
                            }
                        ],
                    },
                ],
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        monkeypatch.setattr(backup_codex.httpx, "post", client.post)
        res = backup.find_backup(trip(), corpus=catalogue())
    assert res.status == "found"
    assert res.replacement["id"] == "node/6"


def test_codex_api_reports_an_invalid_key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setattr(
        backup_codex.httpx, "post", lambda *args, **kwargs: httpx.Response(401)
    )
    res = backup.find_backup(trip(), corpus=catalogue())
    assert res.status == "unavailable"
    assert res.error == "codex_auth"
