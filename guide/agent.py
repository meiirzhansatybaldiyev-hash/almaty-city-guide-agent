"""The planning agent: a manual Claude tool-use loop with a validator self-correction step.

With critic=True a second agent (guide/critic.py) reviews the accepted plan and the planner
may revise it once. The revision is kept only if the validator score does not drop."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any, Callable

from pydantic import ValidationError

from . import critic as critic_mod
from . import geo, validator
from .gemini_client import GeminiClient, is_gemini
from .models import Itinerary, TripRequest
from .places import Place, default_corpus
from .tools import TOOLS, ToolContext, run_tool
from .weather import get_weather

DEFAULT_MODEL = "claude-opus-5-5"
# models that accept server-side refusal fallbacks (beta)
FALLBACK_MODELS = {"claude-opus-5-5", "claude-fable-5-2", "claude-fable-5-1", "claude-opus-5", "claude-sonnet-5-5"}
MAX_TURNS = 16
WRAP_UP_TURNS = 3  # warn the model this many turns before the limit
FORCE_SUBMIT_TURNS = 2  # on the last turns without a plan, Gemini must call submit_itinerary
REVISION_TURNS = 8  # extra turns only after the critic asks for a revision
# input_tokens counts only uncached input; cached prefix tokens are reported separately
USAGE_FIELDS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")
MAX_FIXES = 1

SYSTEM_PROMPT = """You are an Almaty (Kazakhstan) city guide that plans ONE realistic day for a visitor.

How to work:
1. Call get_weather for the trip date first (it includes the sunset time: put viewpoints before
   sunset, or say in "why" that it is an evening view of the city lights).
2. Use search_places to find candidates that match the user's interests. Only places returned
   by search_places may appear in the plan; never invent places, ids or links.
3. Pick 3-6 stops, including a meal. Order them to keep travel short (use travel between
   consecutive stops) and check_open for every stop with the exact arrive/leave times.
4. Respect the user's time window, budget (stop costs + travel costs, all in KZT), allowed
   transport modes (constraints.transport; use only modes the travel tool lists) and weather: if rain probability is above 50% at a time, use an indoor place then.
   For mountain stops use the weather's "mountains" block (it is colder there: mention warm clothes).
   sport = gyms, pools, climbing walls, stadiums: a workout stop; say in "why" that a one-time visit
   price is an estimate and to check it. university = campus visit from the outside: say that
   buildings usually need a pass.
5. Call submit_itinerary exactly once with the final plan. For each stop copy place_id and
   source_url from search_places, set travel_mode/travel_min/travel_cost_kzt from the travel
   tool for the mode you choose (first stop: travel from 'start'; prefer the recommended mode
   unless the user's words say otherwise), and est_cost_kzt from the place's est_cost_kzt.
   Write title, summary, why and tips in constraints.lang (ru = Russian, kk = Kazakh, en = English). Costs are estimates: say so in tips.
If the tool result says the validator found problems, fix exactly those problems and submit again."""


@dataclass
class AgentResult:
    itinerary: Itinerary | None
    report: validator.Report | None
    trace: list[dict] = field(default_factory=list)
    weather: dict | None = None
    error: str | None = None
    turns: int = 0
    usage: dict = field(default_factory=lambda: dict.fromkeys(USAGE_FIELDS, 0))
    review: dict | None = None  # the critic's review, if the critic ran
    critic_trace: list[dict] = field(default_factory=list)
    critic_usage: dict | None = None
    revised: bool = False  # the planner changed the plan after the review and we kept it
    first_itinerary: Itinerary | None = None  # the plan before the critic's review
    critic_error: str | None = None  # the critic or the revision failed; the planner's plan is kept

    def to_dict(self) -> dict:
        return {
            "itinerary": self.itinerary.model_dump() if self.itinerary else None,
            "report": self.report.to_dict() if self.report else None,
            "trace": self.trace,
            "weather": self.weather,
            "error": self.error,
            "turns": self.turns,
            "usage": self.usage,
            "review": self.review,
            "critic_trace": self.critic_trace,
            "critic_usage": self.critic_usage,
            "revised": self.revised,
            "first_itinerary": self.first_itinerary.model_dump() if self.first_itinerary else None,
            "critic_error": self.critic_error,
        }


def make_client(model: str | None = None) -> Any:
    """Claude by default; a Gemini adapter when the model name starts with 'gemini'."""
    model = model or os.getenv("GUIDE_MODEL", DEFAULT_MODEL)
    if is_gemini(model):
        return GeminiClient()
    import anthropic  # imported lazily so tests run without the package configured

    return anthropic.Anthropic()


def user_message(req: TripRequest) -> str:
    constraints = req.model_dump(mode="json", exclude={"text"})
    return (
        f"User request: {req.text}\n\n"
        f"Structured constraints (these win over the text if they conflict):\n"
        f"{json.dumps(constraints, ensure_ascii=False, indent=1)}"
    )


def edit_message(edit: dict | None) -> str:
    if not edit:
        return ""
    it = edit["itinerary"]
    it = it.model_dump() if hasattr(it, "model_dump") else it
    n = int(edit["stop_index"])
    name = it["stops"][n - 1]["name"] if 0 < n <= len(it["stops"]) else "?"
    wish = (edit.get("wish") or "").strip() or "something different"
    return (
        f"\n\nThis is an EDIT of an existing plan:\n{json.dumps(it, ensure_ascii=False)}\n"
        f"Replace stop {n} ({name}). The user's wish for the new stop: {wish}.\n"
        "Keep the other stops and their order if you can; adjust times and travel so everything "
        "still fits. Use the tools for the new stop and changed legs, then submit the full plan."
    )


def _create(client: Any, model: str, messages: list, effort: str, tool_choice: dict | None = None) -> Any:
    kwargs: dict[str, Any] = dict(
        model=model,
        max_tokens=16000,
        system=SYSTEM_PROMPT,
        tools=[{**t, "strict": True} for t in TOOLS],
        messages=messages,
        output_config={"effort": effort},
        cache_control={"type": "ephemeral"},
    )
    if model in FALLBACK_MODELS:
        kwargs["betas"] = ["server-side-fallback-2026-07-01"]
        kwargs["fallbacks"] = "default"
    if tool_choice:
        kwargs["tool_choice"] = tool_choice
    return client.beta.messages.create(**kwargs)


def plan_day(
    req: TripRequest,
    client: Any | None = None,
    corpus: dict[str, Place] | None = None,
    weather_fn=get_weather,
    model: str | None = None,
    critic: bool = False,
    on_event: Callable[[dict], None] | None = None,
    edit: dict | None = None,
) -> AgentResult:
    """Plan a day. `on_event` gets every tool call as it happens (for live progress in the UI).
    `edit` = {"itinerary": Itinerary, "stop_index": 1-based, "wish": str} asks the planner to
    replace one stop of an existing plan instead of starting from scratch."""
    emit = on_event or (lambda e: None)
    model = model or os.getenv("GUIDE_MODEL", DEFAULT_MODEL)
    client = client or make_client(model)
    corpus = corpus or default_corpus()
    effort = os.getenv("GUIDE_EFFORT", "medium")
    start = (req.start_lat, req.start_lon) if req.start_lat and req.start_lon else geo.CITY_CENTRE
    ctx = ToolContext(corpus=corpus, trip_date=req.date, start=start, weather_fn=weather_fn,
                      modes=list(req.transport))
    result = AgentResult(itinerary=None, report=None)
    messages: list[dict] = [{"role": "user", "content": user_message(req) + edit_message(edit)}]
    fixes = 0
    nudged = False
    reviewed = False
    best: tuple[Itinerary, validator.Report] | None = None  # plan before the critic's review
    max_turns = MAX_TURNS

    turn = 0
    while turn < max_turns:
        turn += 1
        result.turns = turn
        # Gemini sometimes keeps searching until the limit ("No plan after 16 turns"): on the last
        # turns it may only submit. Not for Claude: a forced tool call does not mix with thinking.
        force = is_gemini(model) and result.itinerary is None and max_turns - turn < FORCE_SUBMIT_TURNS
        try:
            resp = _create(client, model, messages, effort,
                           {"type": "tool", "name": "submit_itinerary"} if force else None)
        except Exception as exc:  # noqa: BLE001
            if best is None:
                raise
            # the model failed during the critic's revision (quota, timeout): keep the reviewed plan
            result.critic_error = f"revision failed: {type(exc).__name__}: {exc}"[:300]
            emit({"stage": "critic_failed"})
            break
        usage = getattr(resp, "usage", None)
        if usage is not None:
            for k in USAGE_FIELDS:
                result.usage[k] += getattr(usage, k, 0) or 0

        if resp.stop_reason == "refusal":
            result.error = "The model declined this request."
            return result
        if resp.stop_reason == "max_tokens":
            result.error = "The model ran out of output tokens."
            return result

        messages.append({"role": "assistant", "content": resp.content})
        tool_uses = [b for b in resp.content if getattr(b, "type", None) == "tool_use"]

        if not tool_uses:
            if nudged:
                result.error = "The agent stopped without submitting a plan."
                return result
            nudged = True
            messages.append({"role": "user", "content": "Please call submit_itinerary with the final plan."})
            continue

        results = []
        done = False
        for tu in tool_uses:
            args = tu.input if isinstance(tu.input, dict) else json.loads(tu.input)
            # announce the call before running it, so the UI shows what the agent is doing now
            emit({"agent": "planner", "tool": tu.name,
                  "input": {} if tu.name == "submit_itinerary" else args})
            if tu.name == "submit_itinerary":
                content, is_error, done = _handle_submit(args, req, ctx, result, fixes)
                if is_error:
                    fixes += 1
                    emit({"stage": "fix", "errors": result.report.errors if result.report else []})
                if done and critic and not reviewed and not result.report.errors:
                    reviewed = True
                    emit({"stage": "critic"})
                    try:
                        feedback = _run_critic(req, ctx, client, result, emit, model)
                    except Exception as exc:  # noqa: BLE001
                        # quota or timeout in the critic: the plan is valid, so return it without a review
                        result.critic_error = f"{type(exc).__name__}: {exc}"[:300]
                        emit({"stage": "critic_failed"})
                        feedback = None
                    if feedback:
                        emit({"stage": "revise", "review": result.review})
                        best = (result.itinerary, result.report)
                        content, done, fixes = feedback, False, 0
                        # same budget as without the critic until the review, then a few more
                        max_turns = turn + REVISION_TURNS
            else:
                try:
                    content, is_error = run_tool(tu.name, args, ctx), False
                except (KeyError, ValueError, TypeError) as exc:
                    content, is_error = f"Error: {exc}", True
            result.trace.append({"tool": tu.name, "input": args,
                                 "output": content[:600], "is_error": is_error})
            results.append({"type": "tool_result", "tool_use_id": tu.id,
                            "content": content, "is_error": is_error})
        if done:
            result.weather = ctx.weather
            _keep_better(result, best)
            return result
        left = max_turns - turn
        if 0 < left <= WRAP_UP_TURNS and result.itinerary is None:
            # weaker models keep searching forever; tell them to finish with what they have
            results.append({"type": "text", "text": f"Only {left} turn(s) left. Stop searching and call "
                            "submit_itinerary now with the places you already found."})
        messages.append({"role": "user", "content": results})

    result.weather = ctx.weather
    _keep_better(result, best)
    if result.itinerary is None:
        result.error = f"No plan after {max_turns} turns."
    return result


def _run_critic(req: TripRequest, ctx: ToolContext, client: Any, result: AgentResult,
                emit: Callable[[dict], None] = lambda e: None, model: str | None = None) -> str | None:
    """Run the critic on the accepted plan. Returns feedback for the planner, or None if approved."""
    cr = critic_mod.review_plan(req, result.itinerary, client, ctx, model=os.getenv("GUIDE_CRITIC_MODEL") or model,
                                validator_report=result.report.to_dict(), on_event=emit)
    result.review, result.critic_trace, result.critic_usage = cr.review, cr.trace, cr.usage
    for k in USAGE_FIELDS:
        result.usage[k] += cr.usage.get(k, 0)
    if cr.error or not cr.wants_revision:
        return None
    result.first_itinerary = result.itinerary
    return ("A second agent (a local-guide critic) reviewed your plan and asks for changes:\n"
            + cr.feedback()
            + "\nRevise the plan to fix the major issues (you may ignore a suggestion you are sure is "
            "wrong). All rules still apply: only places from search_places, check_open and travel for "
            "changed stops. Then call submit_itinerary again with the full revised plan.")


def _keep_better(result: AgentResult, best: tuple[Itinerary, validator.Report] | None) -> None:
    """After a critic-driven revision keep it only if the validator score did not drop."""
    if best is None:
        return
    changed = result.itinerary is not None and result.itinerary.model_dump() != best[0].model_dump()
    if changed and result.report is not None and result.report.score >= best[1].score:
        result.revised = True
        return
    result.itinerary, result.report = best
    result.revised = False


def _handle_submit(args: dict, req: TripRequest, ctx: ToolContext, result: AgentResult,
                   fixes: int) -> tuple[str, bool, bool]:
    """Returns (tool_result content, is_error, finished)."""
    try:
        it = Itinerary.model_validate(args)
    except ValidationError as exc:
        return f"Invalid itinerary: {exc}", True, False
    weather = ctx.weather or (ctx.weather_fn(req.date) if ctx.weather_fn else {"hourly": []})
    ctx.weather = weather
    report = validator.validate(it, req, ctx.corpus, weather)
    result.itinerary, result.report = it, report
    if report.errors and fixes < MAX_FIXES:
        msg = "The validator found problems. Fix them and call submit_itinerary again:\n- "
        return msg + "\n- ".join(report.errors), True, False
    return "Plan accepted.", False, True
