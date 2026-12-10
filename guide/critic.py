"""The second agent: a critic that reviews the planner's itinerary for quality.

The validator already checks hard rules (place exists, open, travel time, budget, rain).
The critic looks at what code cannot judge: does the day fit the request, is it varied,
are meals at sensible times, is the pace right, is it suitable for kids, would a first-time
visitor miss something obvious. It has read-only tools to check facts and find alternatives,
and finishes with one `submit_review` call. The planner then gets one chance to revise.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any

from .models import Itinerary, TripRequest
from .tools import TOOLS, ToolContext, run_tool

MAX_TURNS = 10
READ_ONLY_TOOLS = ("get_weather", "search_places", "check_open", "travel")

REVIEW_TOOL: dict = {
    "name": "submit_review",
    "description": "Submit your review of the plan. Call exactly once, at the end.",
    "input_schema": {
        "type": "object",
        "properties": {
            "verdict": {"type": "string", "enum": ["approve", "revise"],
                        "description": "revise only if at least one issue is major"},
            "score": {"type": "integer", "description": "overall quality 1-10"},
            "issues": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "severity": {"type": "string", "enum": ["major", "minor"]},
                        "stop_index": {"type": "integer", "description": "1-based stop number, 0 for the whole plan"},
                        "problem": {"type": "string"},
                        "suggestion": {"type": "string",
                                       "description": "concrete fix; name a place_id from search_places if you suggest a swap"},
                    },
                    "required": ["severity", "stop_index", "problem", "suggestion"],
                    "additionalProperties": False,
                },
            },
            "summary": {"type": "string", "description": "1-2 sentences in the user's language"},
        },
        "required": ["verdict", "score", "issues", "summary"],
        "additionalProperties": False,
    },
}

CRITIC_PROMPT = """You are a strict, experienced Almaty (Kazakhstan) local guide reviewing a one-day
plan written by another agent. A code validator has ALREADY checked the hard rules: every place
exists, is open at those times (when hours are known), travel times are long enough, the budget
fits and outdoor stops avoid rain. Do not repeat those checks unless you see a clear mistake.

Judge what code cannot:
- Fit: does the day match the user's words and interests (not just the interest list)?
- Meals: a proper meal near lunch (12:00-15:00) or dinner time; no two meals back to back.
- Variety: not three similar stops (e.g. three small museums) unless the user asked for that.
- Pace: not rushed, no long empty gaps, not hours in a taxi when similar places are close.
- Kids / walking only / budget-sensitive users: are the choices really suitable?
- Visitor value: would a first-time visitor miss an obvious highlight that fits the request?

You may use the read-only tools to verify facts and to find better alternatives. Suggest only
places returned by search_places, with their place_id. Be fair: a good plan should be approved.
Use verdict "revise" only for major issues that a revision can realistically fix.
Call submit_review exactly once. Write problem/suggestion/summary in constraints.lang
(ru = Russian, kk = Kazakh, en = English)."""


@dataclass
class CriticResult:
    review: dict | None
    trace: list[dict] = field(default_factory=list)
    turns: int = 0
    usage: dict = field(default_factory=dict)
    error: str | None = None

    @property
    def wants_revision(self) -> bool:
        return bool(self.review and self.review.get("verdict") == "revise"
                    and any(i.get("severity") == "major" for i in self.review.get("issues", [])))

    def feedback(self) -> str:
        """Text for the planner: the major issues first."""
        issues = sorted(self.review.get("issues", []), key=lambda i: i.get("severity") != "major")
        lines = [f"- [{i['severity']}] stop {i['stop_index'] or 'all'}: {i['problem']} → {i['suggestion']}"
                 for i in issues]
        return "\n".join(lines)


def critic_tools() -> list[dict]:
    return [{**t, "strict": True} for t in TOOLS if t["name"] in READ_ONLY_TOOLS] + [
        {**REVIEW_TOOL, "strict": True}]


def review_message(req: TripRequest, it: Itinerary, validator_report: dict | None) -> str:
    constraints = req.model_dump(mode="json", exclude={"text"})
    return (
        f"User request: {req.text}\n\nConstraints:\n{json.dumps(constraints, ensure_ascii=False)}\n\n"
        f"Plan to review:\n{json.dumps(it.model_dump(), ensure_ascii=False, indent=1)}\n\n"
        f"Validator report:\n{json.dumps(validator_report or {}, ensure_ascii=False)}"
    )


def review_plan(
    req: TripRequest,
    it: Itinerary,
    client: Any,
    ctx: ToolContext,
    model: str | None = None,
    validator_report: dict | None = None,
    on_event: Any = None,
) -> CriticResult:
    from .agent import DEFAULT_MODEL, FALLBACK_MODELS, USAGE_FIELDS

    model = model or os.getenv("GUIDE_CRITIC_MODEL") or os.getenv("GUIDE_MODEL", DEFAULT_MODEL)
    effort = os.getenv("GUIDE_EFFORT", "medium")
    res = CriticResult(review=None, usage=dict.fromkeys(USAGE_FIELDS, 0))
    messages: list[dict] = [{"role": "user", "content": review_message(req, it, validator_report)}]
    nudged = False

    for turn in range(1, MAX_TURNS + 1):
        res.turns = turn
        kwargs: dict[str, Any] = dict(
            model=model, max_tokens=8000, system=CRITIC_PROMPT, tools=critic_tools(),
            messages=messages, output_config={"effort": effort}, cache_control={"type": "ephemeral"},
        )
        if model in FALLBACK_MODELS:
            kwargs["betas"] = ["server-side-fallback-2026-07-01"]
            kwargs["fallbacks"] = "default"
        resp = client.beta.messages.create(**kwargs)
        usage = getattr(resp, "usage", None)
        if usage is not None:
            for k in USAGE_FIELDS:
                res.usage[k] += getattr(usage, k, 0) or 0
        if resp.stop_reason in ("refusal", "max_tokens"):
            res.error = f"critic stopped: {resp.stop_reason}"
            return res

        messages.append({"role": "assistant", "content": resp.content})
        tool_uses = [b for b in resp.content if getattr(b, "type", None) == "tool_use"]
        if not tool_uses:
            if nudged:
                res.error = "critic stopped without a review"
                return res
            nudged = True
            messages.append({"role": "user", "content": "Please call submit_review."})
            continue

        results = []
        for tu in tool_uses:
            args = tu.input if isinstance(tu.input, dict) else json.loads(tu.input)
            if tu.name == "submit_review":
                res.review = args
                res.trace.append({"tool": "submit_review", "input": args, "output": "", "is_error": False})
                if on_event:
                    on_event({"agent": "critic", "tool": "submit_review", "input": args})
                return res
            if on_event:
                on_event({"agent": "critic", "tool": tu.name, "input": args})
            try:
                if tu.name not in READ_ONLY_TOOLS:
                    raise KeyError(f"Tool {tu.name!r} is not available to the critic")
                content, is_error = run_tool(tu.name, args, ctx), False
            except (KeyError, ValueError, TypeError) as exc:
                content, is_error = f"Error: {exc}", True
            res.trace.append({"tool": tu.name, "input": args, "output": content[:600], "is_error": is_error})
            results.append({"type": "tool_result", "tool_use_id": tu.id, "content": content,
                            "is_error": is_error})
        messages.append({"role": "user", "content": results})

    res.error = f"critic gave no review after {MAX_TURNS} turns"
    return res
