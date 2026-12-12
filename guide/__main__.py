"""CLI:  python -m guide "request text" [--date YYYY-MM-DD] [--budget 20000] [--interests museums,food]"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from datetime import date, time, timedelta
from pathlib import Path

from dotenv import load_dotenv
from pydantic import ValidationError

from .agent import plan_day
from .backup import BackupRequest, find_backup
from .backup_gemini import GEMINI_BACKUP_ERRORS
from .models import TripRequest


def print_backup(backup: dict) -> None:
    number = backup["stop_index"]
    option = backup["replacement"]
    if option is None:
        message = {
            "no_options": "No replacement fits the current time slot and constraints.",
            "invalid_plan": "Choose an existing stop from a plan with valid times and place IDs.",
            "unavailable": GEMINI_BACKUP_ERRORS.get(backup.get("error"), "Gemini could not select a replacement."),
        }[backup["status"]]
        print(f"\nPlan B for stop {number} — {message}")
        return
    print(f"\nPlan B for stop {number} — {option['arrive']}–{option['leave']} {option['name']}")
    print(option["why"])
    print(f"OSM hours: {option['hours_on_trip_day']}. {option['source_url']}")
    for key, label in (("inbound", "To replacement"), ("outbound", "To next stop")):
        if leg := option[key]:
            print(f"{label} — {leg['mode']} {leg['minutes']} min, ≈{leg['est_cost_kzt']} KZT")
    print(f"Visit ≈{option['est_cost_kzt']} KZT, day ≈{option['est_total_kzt']} KZT (estimates).")
    if option["est_savings_kzt"]:
        print(f"Estimated savings: {option['est_savings_kzt']:+d} KZT.")


def main() -> int:
    load_dotenv()
    ap = argparse.ArgumentParser(description="Plan a day in Almaty")
    ap.add_argument("text", nargs="?")
    ap.add_argument("--date", default=(date.today() + timedelta(days=1)).isoformat())
    ap.add_argument("--start", default="10:00")
    ap.add_argument("--end", default="20:00")
    ap.add_argument("--budget", type=int)
    ap.add_argument("--interests", default="")
    ap.add_argument("--walk", action="store_true", help="walking only")
    ap.add_argument("--transport", help="comma list of walk,bus,metro,scooter,car,taxi")
    ap.add_argument("--lang", default="ru", choices=["ru", "kk", "en"])
    ap.add_argument("--kids", action="store_true")
    ap.add_argument("--critic", action="store_true", help="second agent reviews the plan, planner may revise")
    ap.add_argument("--backup-stop", type=int, help="prepare a Plan B for a 1-based stop number")
    ap.add_argument("--backup-input", type=Path, help="run Plan B on a JSON file with a saved plan")
    ap.add_argument(
        "--backup-reason",
        choices=["rain", "closed", "budget"],
        help="why the selected stop needs replacing (default: closed)",
    )
    ap.add_argument("--json", action="store_true", help="print the full result as JSON")
    a = ap.parse_args()
    if a.backup_input is not None:
        if a.text or a.backup_stop or a.backup_reason:
            ap.error("--backup-input takes the request, stop and reason from the JSON file")
        try:
            spec = BackupRequest.model_validate_json(a.backup_input.read_bytes())
        except (OSError, ValidationError) as exc:
            ap.error(f"Could not read the Plan B input ({exc})")
        backup = asdict(find_backup(spec))
        if a.json:
            print(json.dumps(backup, ensure_ascii=False, indent=2))
        else:
            print_backup(backup)
        return 0 if backup["status"] in {"found", "no_options"} else 1
    if not a.text:
        ap.error("provide a trip request or use --backup-input")
    if a.backup_stop is not None and a.backup_stop < 1:
        ap.error("--backup-stop must be at least 1")
    if a.backup_reason and a.backup_stop is None:
        ap.error("--backup-reason requires --backup-stop")

    req = TripRequest(
        text=a.text,
        date=date.fromisoformat(a.date),
        start_time=time.fromisoformat(a.start),
        end_time=time.fromisoformat(a.end),
        budget_kzt=a.budget,
        interests=[i for i in a.interests.split(",") if i],
        transport="walk" if a.walk else (a.transport.split(",") if a.transport else "any"),
        lang=a.lang,
        with_kids=a.kids,
    )
    res = plan_day(req, critic=a.critic)
    backup = None
    if res.itinerary is not None and a.backup_stop is not None:
        spec = BackupRequest(
            request=req, itinerary=res.itinerary, stop_index=a.backup_stop,
            reason=a.backup_reason or "closed",
        )
        backup = asdict(find_backup(spec, weather=res.weather))
    if a.json:
        out = res.to_dict()
        if backup is not None:
            out["backup"] = backup
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0 if res.itinerary else 1
    if res.error and not res.itinerary:
        print("Error:", res.error)
        return 1
    it = res.itinerary
    print(f"\n{it.title}\n{it.summary}\n{it.weather_note}\n")
    for s in it.stops:
        move = "" if s.travel_mode == "start" else f"  ({s.travel_mode} {s.travel_min} min)"
        print(f"{s.arrive}-{s.leave}  {s.name}  ≈{s.est_cost_kzt} KZT{move}\n      {s.why}\n      {s.source_url}")
    print(f"\nTotal ≈ {res.report.computed_cost_kzt} KZT (estimate). Score {res.report.score:.2f}")
    for w in res.report.errors + res.report.warnings:
        print("!", w)
    if res.review:
        r = res.review
        print(f"\nCritic: {r['verdict']}, {r['score']}/10 — {r['summary']}"
              + (" (plan revised)" if res.revised else ""))
        for i in r["issues"]:
            print(f"  [{i['severity']}] {i['problem']} → {i['suggestion']}")
    if backup is not None:
        print_backup(backup)
    print(f"\nTool calls: {len(res.trace)}, turns: {res.turns}, tokens: {res.usage}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
