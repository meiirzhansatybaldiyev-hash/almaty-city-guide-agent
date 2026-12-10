"""Baselines for the eval: the same model, ONE call, no tools, the same output format.

- "knowledge": only the model's own knowledge of Almaty (like the team's first Gemini prototype);
- "places": the whole place list (id, name, category, hours, cost, indoor) is in the prompt,
  but there is no weather, no opening-hours check and no travel-time tool.
Comparing the agent with "places" shows what the tools and the validator loop add on top of the data.
"""

from __future__ import annotations

import json
import os
from typing import Any, Literal

from pydantic import ValidationError

from .agent import DEFAULT_MODEL, USAGE_FIELDS, make_client, user_message
from .models import Itinerary, TripRequest
from .places import Place, default_corpus
from .tools import TOOLS

SCHEMA = next(t["input_schema"] for t in TOOLS if t["name"] == "submit_itinerary")

KNOWLEDGE_PROMPT = """You are an Almaty (Kazakhstan) city guide. Plan ONE realistic day for the user
from your own knowledge. Respect their time window, budget in KZT, interests and the season.
Use real place names exactly as they are commonly written (Russian or English).
Leave place_id empty. Give a source_url for every stop if you know one."""

PLACES_PROMPT = """You are an Almaty (Kazakhstan) city guide. Plan ONE realistic day for the user.
Respect their time window, budget in KZT (stop costs plus taxi), interests, transport preference
and the season. Choose stops ONLY from the place list below; copy place_id, name and source_url
exactly. est_cost_kzt and visit length are our estimates.

Place list (id | name | category | opening_hours | est_cost_kzt | typical_visit_min | indoor | source_url):
"""

BaselineMode = Literal["knowledge", "places"]


def place_list(corpus: dict[str, Place]) -> str:
    rows = sorted(corpus.values(), key=lambda p: (p.category, p.name))
    return "\n".join(
        f"{p.id} | {p.name} | {p.category} | {p.opening_hours or 'unknown'} | {p.cost_kzt} | "
        f"{p.duration_min} | {'indoor' if p.indoor else 'outdoor'} | {p.website or p.source_url}"
        for p in rows
    )


def system_prompt(mode: BaselineMode, corpus: dict[str, Place] | None = None) -> str:
    if mode == "knowledge":
        return KNOWLEDGE_PROMPT
    return PLACES_PROMPT + place_list(corpus or default_corpus())


def plan_day_baseline(
    req: TripRequest,
    client: Any | None = None,
    model: str | None = None,
    usage: dict | None = None,
    mode: BaselineMode = "knowledge",
    corpus: dict[str, Place] | None = None,
) -> Itinerary | None:
    """One call, no tools. If `usage` is given, token counts are added to it."""
    model = model or os.getenv("GUIDE_MODEL", DEFAULT_MODEL)
    client = client or make_client(model)
    resp = client.messages.create(
        model=model,
        max_tokens=16000,
        # the long place list is the same for every case: cache it
        system=[{"type": "text", "text": system_prompt(mode, corpus),
                 "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": user_message(req)}],
        output_config={
            "effort": os.getenv("GUIDE_EFFORT", "medium"),
            "format": {"type": "json_schema", "schema": SCHEMA},
        },
    )
    if usage is not None and getattr(resp, "usage", None) is not None:
        for k in USAGE_FIELDS:
            usage[k] = usage.get(k, 0) + (getattr(resp.usage, k, 0) or 0)
    if resp.stop_reason in ("refusal", "max_tokens"):
        return None
    text = next((b.text for b in resp.content if b.type == "text"), "")
    try:
        return Itinerary.model_validate(json.loads(text))
    except (json.JSONDecodeError, ValidationError):
        return None
