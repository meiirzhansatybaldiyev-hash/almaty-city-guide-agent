"""CLI:  python -m guide "request text" [--date YYYY-MM-DD] [--budget 20000] [--interests museums,food]"""

from __future__ import annotations

import argparse
import json
from datetime import date, time, timedelta

from dotenv import load_dotenv

from .agent import plan_day
from .models import TripRequest


def main() -> int:
    load_dotenv()
    ap = argparse.ArgumentParser(description="Plan a day in Almaty")
    ap.add_argument("text")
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
    ap.add_argument("--json", action="store_true", help="print the full result as JSON")
    a = ap.parse_args()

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
    if a.json:
        print(json.dumps(res.to_dict(), ensure_ascii=False, indent=2))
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
    print(f"\nTool calls: {len(res.trace)}, turns: {res.turns}, tokens: {res.usage}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
