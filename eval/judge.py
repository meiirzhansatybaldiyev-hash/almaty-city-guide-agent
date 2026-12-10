"""Blind pairwise judge: which of two plans is better for the user? (measures quality the validator can't)

    python eval/judge.py eval/results/X.json agent agent_critic

The judge never sees which system wrote a plan. Each pair is judged twice with the order
swapped; a system wins only if it wins in both orders, otherwise it is a tie (removes
position bias). The judge model is different from the planner by default
(GUIDE_JUDGE_MODEL, default claude-sonnet-5-5) to reduce self-preference.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

from guide.agent import USAGE_FIELDS, make_client  # noqa: E402

JUDGE_MODEL = "claude-sonnet-5-5"

JUDGE_PROMPT = """You compare two one-day plans for a visitor in Almaty, Kazakhstan, written for the
same request. Decide which plan the user would be happier with. Consider: fit to the request and
interests, sensible meal times, variety, pace (not rushed, no empty gaps), value for the budget,
weather and season, suitability (kids, walking only), and the quality of explanations.
Hard facts (opening hours, travel times, budget) were checked by code; their check results are
given — a failed check is a real problem. Prices are estimates in both plans. Ignore which plan
is longer or more polished in wording unless it helps the user. Answer "tie" if neither is clearly better."""

SCHEMA = {
    "type": "object",
    "properties": {
        "reason": {"type": "string", "description": "2-4 sentences, compare concretely"},
        "winner": {"type": "string", "enum": ["A", "B", "tie"]},
    },
    "required": ["reason", "winner"],
    "additionalProperties": False,
}


def plan_text(it: dict, report: dict | None) -> str:
    lines = [f"Title: {it['title']}", f"Summary: {it['summary']}"]
    for i, s in enumerate(it["stops"], 1):
        move = "" if s["travel_mode"] == "start" else f" ({s['travel_mode']} {s['travel_min']} min)"
        lines.append(f"{i}. {s['arrive']}-{s['leave']} {s['name']}{move}, ≈{s['est_cost_kzt']} KZT — {s['why']}")
    lines += [f"Tips: {'; '.join(it.get('tips', []))}"]
    if report:
        failed = [k for k, ok in report["checks"].items() if not ok]
        lines.append(f"Code checks failed: {', '.join(failed) or 'none'}; total ≈ {report['computed_cost_kzt']} KZT")
    return "\n".join(lines)


def ask(client: Any, model: str, request: str, a: str, b: str, usage: dict) -> dict:
    resp = client.messages.create(
        model=model,
        max_tokens=4000,
        system=JUDGE_PROMPT,
        messages=[{"role": "user", "content": f"{request}\n\n=== Plan A ===\n{a}\n\n=== Plan B ===\n{b}"}],
        output_config={"effort": "medium", "format": {"type": "json_schema", "schema": SCHEMA}},
    )
    for k in USAGE_FIELDS:
        usage[k] = usage.get(k, 0) + (getattr(resp.usage, k, 0) or 0)
    text = next((blk.text for blk in resp.content if blk.type == "text"), "{}")
    return json.loads(text)


def judge_pair(client: Any, model: str, request: str, x: str, y: str, usage: dict) -> dict:
    """x and y are plan texts of system X and Y. Returns winner 'x' | 'y' | 'tie' and both reasons."""
    first = ask(client, model, request, x, y, usage)   # X is A
    second = ask(client, model, request, y, x, usage)  # X is B
    x_wins = first["winner"] == "A" and second["winner"] == "B"
    y_wins = first["winner"] == "B" and second["winner"] == "A"
    return {"winner": "x" if x_wins else "y" if y_wins else "tie",
            "votes": [first["winner"], second["winner"]], "reasons": [first["reason"], second["reason"]]}


def main() -> int:
    load_dotenv(ROOT / ".env")
    if len(sys.argv) != 4:
        print(__doc__)
        return 2
    path, sx, sy = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    rows = json.loads(path.read_text(encoding="utf-8"))
    cases = {c["id"]: c for c in json.loads((ROOT / "eval" / "cases.json").read_text(encoding="utf-8"))}
    model = os.getenv("GUIDE_JUDGE_MODEL", JUDGE_MODEL)
    client = make_client(model)
    usage: dict = {}
    tally = {"x": 0, "y": 0, "tie": 0}
    for row in rows:
        px, py = row.get(sx, {}).get("itinerary"), row.get(sy, {}).get("itinerary")
        if not px or not py:
            continue
        case = cases[row["id"]]
        request = (f"User request: {case['text']}\nDate: {row['date']}\n"
                   f"Constraints: {json.dumps({k: v for k, v in case.items() if k not in ('id', 'text')}, ensure_ascii=False)}")
        if px == py:
            verdict = {"winner": "tie", "votes": ["same plan"], "reasons": []}
        else:
            verdict = judge_pair(client, model, request, plan_text(px, row[sx]["report"]),
                                 plan_text(py, row[sy]["report"]), usage)
        row.setdefault("judge", {})[f"{sx}_vs_{sy}"] = verdict
        tally[verdict["winner"]] += 1
        print(f"[{row['id']}] {verdict['winner']:>3} {verdict['votes']}", file=sys.stderr)
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    n = sum(tally.values())
    print(f"\nJudge {model}, {n} cases, each judged in both orders:")
    print(f"  {sx} wins {tally['x']}, {sy} wins {tally['y']}, ties {tally['tie']}")
    print(f"  judge tokens: {usage}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
