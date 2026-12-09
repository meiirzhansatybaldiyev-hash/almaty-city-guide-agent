"""Evaluate the agent against the no-tools baseline on eval/cases.json.

    python eval/run_eval.py                 # all cases, agent + baseline
    python eval/run_eval.py --limit 3       # first 3 cases
    python eval/run_eval.py --no-baseline

Writes eval/results/<timestamp>.json and prints a per-criterion table.
This calls the real Claude API and costs money: check the case count first.
"""

from __future__ import annotations

import argparse
import json
import sys
import time as clock
from datetime import date, datetime, time, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

from guide import validator  # noqa: E402
from guide.agent import plan_day  # noqa: E402
from guide.baseline import plan_day_baseline  # noqa: E402
from guide.models import TripRequest  # noqa: E402
from guide.places import default_corpus  # noqa: E402
from guide.weather import get_weather  # noqa: E402


def trip_date(spec, today: date) -> date:
    if spec == "next_monday":
        return today + timedelta(days=(7 - today.weekday()) % 7 or 7)
    return today + timedelta(days=int(spec))


def to_request(case: dict, today: date) -> TripRequest:
    return TripRequest(
        text=case["text"],
        date=trip_date(case["days_ahead"], today),
        start_time=time.fromisoformat(case["start_time"]),
        end_time=time.fromisoformat(case["end_time"]),
        budget_kzt=case.get("budget_kzt"),
        interests=case.get("interests", []),
        transport=case.get("transport", "any"),
        with_kids=case.get("with_kids", False),
    )


def main() -> int:
    load_dotenv(ROOT / ".env")
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    ap.add_argument("--no-baseline", action="store_true")
    a = ap.parse_args()

    cases = json.loads((ROOT / "eval" / "cases.json").read_text(encoding="utf-8"))[: a.limit]
    corpus = default_corpus()
    today = date.today()
    weather_cache: dict[date, dict] = {}

    def weather(d: date) -> dict:
        if d not in weather_cache:
            weather_cache[d] = get_weather(d)
        return weather_cache[d]

    rows = []
    for case in cases:
        req = to_request(case, today)
        print(f"[{case['id']}] {req.date} …", file=sys.stderr)
        row = {"id": case["id"], "date": req.date.isoformat()}
        t0 = clock.time()
        res = plan_day(req, corpus=corpus, weather_fn=weather)
        row["agent"] = {
            "report": res.report.to_dict() if res.report else None,
            "error": res.error, "turns": res.turns, "tool_calls": len(res.trace),
            "usage": res.usage, "seconds": round(clock.time() - t0, 1),
            "itinerary": res.itinerary.model_dump() if res.itinerary else None,
        }
        if not a.no_baseline:
            it = plan_day_baseline(req)
            rep = validator.validate(it, req, corpus, weather(req.date)) if it else None
            row["baseline"] = {"report": rep.to_dict() if rep else None,
                               "itinerary": it.model_dump() if it else None}
        rows.append(row)

    out_dir = ROOT / "eval" / "results"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / f"{datetime.now():%Y%m%d-%H%M%S}.json"
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print(summary(rows))
    print(f"\nSaved {out}", file=sys.stderr)
    return 0


def summary(rows: list[dict]) -> str:
    systems = [s for s in ("agent", "baseline") if any(s in r for r in rows)]
    lines = ["| criterion | " + " | ".join(systems) + " |", "|---|" + "---|" * len(systems)]
    for crit in validator.CRITERIA + ["overall"]:
        cells = []
        for s in systems:
            vals = []
            for r in rows:
                rep = (r.get(s) or {}).get("report")
                if rep is None:
                    vals.append(0.0)  # no plan at all counts as failing every check
                else:
                    vals.append(rep["score"] if crit == "overall" else float(rep["checks"][crit]))
            cells.append(f"{sum(vals) / len(vals):.0%}" if vals else "-")
        lines.append(f"| {crit} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
