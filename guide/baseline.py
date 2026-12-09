"""Baseline for the eval: the same model, one call, no tools, same output format."""

from __future__ import annotations

import json
import os
from typing import Any

from pydantic import ValidationError

from .agent import DEFAULT_MODEL, USAGE_FIELDS, make_client, user_message
from .models import Itinerary, TripRequest
from .tools import TOOLS

SCHEMA = next(t["input_schema"] for t in TOOLS if t["name"] == "submit_itinerary")

BASELINE_PROMPT = """You are an Almaty (Kazakhstan) city guide. Plan ONE realistic day for the user
from your own knowledge. Respect their time window, budget in KZT, interests and the season.
Use real place names exactly as they are commonly written (Russian or English).
Leave place_id empty. Give a source_url for every stop if you know one."""


def plan_day_baseline(
    req: TripRequest, client: Any | None = None, model: str | None = None, usage: dict | None = None
) -> Itinerary | None:
    """One call, no tools. If `usage` is given, token counts are added to it."""
    client = client or make_client()
    resp = client.messages.create(
        model=model or os.getenv("GUIDE_MODEL", DEFAULT_MODEL),
        max_tokens=16000,
        system=BASELINE_PROMPT,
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
