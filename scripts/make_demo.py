"""Make the example plans the site shows when the live agent can't run (quota used up, API down).

    python scripts/make_demo.py                 # model from GUIDE_MODEL / default
    python scripts/make_demo.py --date 2026-12-19 --model claude-opus-5-5
    python scripts/make_demo.py --only kids     # redo one plan, keep the others

Writes data/demo.json: one plan per "quick start" button of the web app (same texts as PRESETS
in guide/static/app.js). Each is a real agent run checked by the validator; only plans with no
validator errors are kept. The UI labels them as examples for the date they were made for.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

from guide.agent import DEFAULT_MODEL, plan_day  # noqa: E402
from guide.app import _result_json  # noqa: E402
from guide.models import TripRequest  # noqa: E402

PRESETS = [
    ("museums", "Хочу спокойный день: пара музеев и хороший обед с казахской кухней.",
     ["museums", "food"], "10:00", "18:00", 20000),
    ("mountains", "Хочу весь день провести в горах: Медеу, Шымбулак, виды и обед.",
     ["mountains", "nature", "food"], "09:00", "18:00", 40000),
    ("evening", "Вечер в центре: прогулка, ужин и вид на огни города.",
     ["culture", "food"], "17:00", "22:00", 25000),
    ("kids", "День с детьми 6 и 9 лет: чтобы было интересно и не слишком много ходить.",
     ["kids", "food"], "10:00", "18:00", 30000),
]
KEEP = ("itinerary", "report", "weather", "points", "places", "turns", "trace", "model")


def next_saturday() -> date:
    d = date.today() + timedelta(days=1)
    return d + timedelta(days=(5 - d.weekday()) % 7)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", type=date.fromisoformat, default=next_saturday())
    ap.add_argument("--model")
    ap.add_argument("--tries", type=int, default=2)
    ap.add_argument("--only", help="key of one preset to (re)make")
    args = ap.parse_args()
    path = ROOT / "data" / "demo.json"
    old = json.loads(path.read_text(encoding="utf-8")) if path.exists() and args.only else []
    out = [x for x in old if x["key"] != args.only]
    for key, text, interests, start, end, budget in PRESETS:
        if args.only and key != args.only:
            continue
        req = TripRequest(text=text, date=args.date, interests=interests, start_time=start,
                          end_time=end, budget_kzt=budget, transport=["walk", "bus", "metro", "taxi"])
        for attempt in range(1, args.tries + 1):
            res = plan_day(req, model=args.model)
            errors = res.report.errors if res.report else [res.error]
            print(f"{key} try {attempt}: score={res.report.score if res.report else None} errors={errors}")
            if res.itinerary and not errors:
                r = _result_json(res)
                r["model"] = args.model or os.getenv("GUIDE_MODEL", DEFAULT_MODEL)
                out.append({"key": key, "request": req.model_dump(mode="json"),
                            "result": {k: r[k] for k in KEEP if k in r}})
                break
    out.sort(key=lambda x: [k for k, *_ in PRESETS].index(x["key"]))
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {len(out)} plans to {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
