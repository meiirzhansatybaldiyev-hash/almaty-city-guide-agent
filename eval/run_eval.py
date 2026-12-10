"""Evaluate the agent against the no-tools baseline on eval/cases.json.

    python eval/run_eval.py                         # all cases, agent + both baselines
    python eval/run_eval.py --limit 3               # first 3 cases
    python eval/run_eval.py --only agent            # just the agent
    python eval/run_eval.py --only baseline_places --add-to eval/results/X.json
    python eval/run_eval.py --rescore eval/results/X.json   # no API calls

Writes eval/results/<timestamp>.json and prints a per-criterion table.
This calls the real Claude API and costs money: check the case count first.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time as clock
from datetime import date, datetime, time, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

from guide import validator  # noqa: E402
from guide.agent import DEFAULT_MODEL, plan_day  # noqa: E402
from guide.baseline import plan_day_baseline  # noqa: E402
from guide.models import Itinerary, TripRequest  # noqa: E402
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


SYSTEMS = ("agent", "agent_critic", "baseline", "baseline_places")
BASELINE_MODES = {"baseline": "knowledge", "baseline_places": "places"}


def main() -> int:
    load_dotenv(ROOT / ".env")
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    ap.add_argument("--ids", help="comma list of case ids to run (default: all)")
    ap.add_argument("--only", default=",".join(SYSTEMS),
                    help=f"comma list of systems to run, from {SYSTEMS}")
    ap.add_argument("--add-to", metavar="RESULTS_JSON",
                    help="run --only systems on the cases/dates of a saved run and save a merged copy")
    ap.add_argument("--rescore", metavar="RESULTS_JSON",
                    help="re-check saved plans with the current validator (no API calls)")
    a = ap.parse_args()

    cases = json.loads((ROOT / "eval" / "cases.json").read_text(encoding="utf-8"))[: a.limit]
    if a.ids:
        wanted = set(a.ids.split(","))
        cases = [c for c in cases if c["id"] in wanted]
    by_id = {c["id"]: c for c in cases}
    corpus = default_corpus()
    if a.rescore:
        return rescore(Path(a.rescore), by_id, corpus)
    systems = [s.strip() for s in a.only.split(",") if s.strip()]
    unknown = set(systems) - set(SYSTEMS)
    if unknown:
        ap.error(f"unknown systems {unknown}")

    if a.add_to:
        rows = [r for r in json.loads(Path(a.add_to).read_text(encoding="utf-8")) if r["id"] in by_id]
    else:
        today = date.today()
        rows = [{"id": c["id"], "date": to_request(c, today).date.isoformat()} for c in cases]

    weather_cache: dict[date, dict] = {}

    def weather(d: date) -> dict:
        if d not in weather_cache:
            weather_cache[d] = get_weather(d)
        return weather_cache[d]

    out_dir = ROOT / "eval" / "results"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / f"{datetime.now():%Y%m%d-%H%M%S}.json"
    import anthropic

    from guide.gemini_client import GeminiError

    for row in rows:
        req = to_request(by_id[row["id"]], date.today())
        req.date = date.fromisoformat(row["date"])
        if row.get("weather"):
            weather_cache.setdefault(req.date, row["weather"])
        print(f"[{row['id']}] {req.date} …", file=sys.stderr)
        try:
            for system in systems:
                row[system] = run_system(system, req, corpus, weather)
        except (anthropic.APIStatusError, GeminiError) as exc:
            # e.g. no credit left: keep what is done; rerun the rest later with --add-to <this file>
            print(f"   stopped: {exc.status_code} {exc.message}", file=sys.stderr)
            break
        row["weather"] = weather(req.date)  # saved so --rescore checks against the same weather
        print("   " + ", ".join(f"{s} {score_of(row, s)}" for s in SYSTEMS if s in row), file=sys.stderr)
        # save after every case, so a crash or an empty balance doesn't lose paid-for results
        out.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")

    out.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print(summary(rows))
    print(cost_lines(rows, os.getenv("GUIDE_MODEL", DEFAULT_MODEL)))
    print(f"\nSaved {out}", file=sys.stderr)
    return 0


def run_system(system: str, req: TripRequest, corpus, weather) -> dict:
    t0 = clock.time()
    if system in ("agent", "agent_critic"):
        res = plan_day(req, corpus=corpus, weather_fn=weather, critic=system == "agent_critic")
        out = {
            "report": res.report.to_dict() if res.report else None,
            "error": res.error, "turns": res.turns,
            "tool_calls": len(res.trace) + len(res.critic_trace),
            "usage": res.usage, "seconds": round(clock.time() - t0, 1),
            "model": os.getenv("GUIDE_MODEL", DEFAULT_MODEL),
            "itinerary": res.itinerary.model_dump() if res.itinerary else None,
        }
        if system == "agent_critic":
            out.update(review=res.review, revised=res.revised, critic_usage=res.critic_usage,
                       first_itinerary=res.first_itinerary.model_dump() if res.first_itinerary else None)
        return out
    usage: dict = {}
    it = plan_day_baseline(req, usage=usage, mode=BASELINE_MODES[system], corpus=corpus)
    rep = validator.validate(it, req, corpus, weather(req.date)) if it else None
    return {"report": rep.to_dict() if rep else None, "usage": usage,
            "seconds": round(clock.time() - t0, 1),
            "itinerary": it.model_dump() if it else None}


def rescore(path: Path, cases: dict[str, dict], corpus) -> int:
    rows = json.loads(path.read_text(encoding="utf-8"))
    for row in rows:
        case = cases[row["id"]]
        req = to_request(case, date.today())
        req.date = date.fromisoformat(row["date"])
        weather = row.get("weather") or get_weather(req.date)
        row["weather"] = weather
        for s in SYSTEMS:
            if s in row and row[s].get("itinerary"):
                it = Itinerary.model_validate(row[s]["itinerary"])
                row[s]["report"] = validator.validate(it, req, corpus, weather).to_dict()
    out = path.with_name(path.stem + "-rescored.json")
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print(summary(rows))
    print(f"\nSaved {out}", file=sys.stderr)
    return 0


# USD per million tokens (input, cache write 5 min, cache read, output). Check current prices:
# https://www.anthropic.com/pricing — these are for the cost estimate in the report only.
PRICES = {
    "claude-opus-5-5": (4.00, 5.00, 0.20, 20.00),
    "claude-sonnet-5-5": (2.00, 2.50, 0.10, 10.00),
    "claude-haiku-5-5": (0.10, 0.125, 0.01, 0.50),
}


def cost_usd(usage: dict | None, model: str) -> float | None:
    if not usage or model not in PRICES:
        return None
    p_in, p_write, p_read, p_out = PRICES[model]
    return (usage.get("input_tokens", 0) * p_in
            + usage.get("cache_creation_input_tokens", 0) * p_write
            + usage.get("cache_read_input_tokens", 0) * p_read
            + usage.get("output_tokens", 0) * p_out) / 1e6


def score_of(row: dict, system: str) -> str:
    rep = (row.get(system) or {}).get("report")
    return "-" if system not in row else (f"{rep['score']:.2f}" if rep else "no plan")


def cost_lines(rows: list[dict], model: str) -> str:
    out = [f"\nModel: {model}"]
    for s in SYSTEMS:
        runs = [r[s] for r in rows if s in r]
        if not runs:
            continue
        costs = [c for c in (cost_usd(x.get("usage"), model) for x in runs) if c is not None]
        secs = [x.get("seconds", 0) for x in runs]
        line = f"{s}: avg {sum(secs) / len(secs):.0f} s per plan"
        if costs:
            line += f", ≈ ${sum(costs) / len(costs):.3f} per plan, ≈ ${sum(costs):.2f} total"
        if s.startswith("agent"):
            calls = [x.get("tool_calls", 0) for x in runs]
            line += f", avg {sum(calls) / len(calls):.1f} tool calls"
        out.append(line)
    return "\n".join(out)


def summary(rows: list[dict]) -> str:
    systems = [s for s in SYSTEMS if any(s in r for r in rows)]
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
