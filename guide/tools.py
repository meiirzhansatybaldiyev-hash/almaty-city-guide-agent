"""Tool schemas for the agent and the code that runs them."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date
from typing import Callable

from . import geo, opening_hours
from . import places as places_mod
from .models import hhmm_to_time
from .places import Place

CATEGORIES = [
    "museum", "gallery", "attraction", "viewpoint", "theme_park", "zoo", "park", "theatre",
    "restaurant", "cafe", "market", "mall", "monument", "religious", "sport", "university",
]

TOOLS: list[dict] = [
    {
        "name": "get_weather",
        "description": (
            "Weather in Almaty for the trip date: hourly temperature and rain probability "
            "(forecast up to 16 days ahead, otherwise monthly climate averages). Call this first. "
            "The 'mountains' block is the forecast at Shymbulak: use it for Medeu, Shymbulak and other "
            "mountain stops, which are much colder than the city."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"date": {"type": "string", "description": "YYYY-MM-DD"}},
            "required": ["date"],
            "additionalProperties": False,
        },
    },
    {
        "name": "search_places",
        "description": (
            "Search the Almaty place database (OpenStreetMap). Returns ids, names, category, "
            "opening hours, estimated cost (KZT), typical visit length, indoor flag, distance "
            "and source link. Only places returned by this tool may appear in the plan."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "categories": {"type": "array", "items": {"type": "string", "enum": CATEGORIES}},
                "keywords": {"type": "string", "description": "Words to match in the name or cuisine, e.g. 'Медеу', 'plov' or 'kazakh' (local food is tagged 'regional'). One or two words; empty for any."},
                "near_place_id": {"type": "string", "description": "Rank by distance from this place id. Empty for city centre / user start."},
                "radius_km": {"type": "number", "description": "Max distance from the reference point. 0 for no limit."},
                "indoor_only": {"type": "boolean"},
                "kid_friendly": {"type": "boolean", "description": "Put places good for children first (does not hide others)."},
                "limit": {"type": "integer", "description": "1-15"},
            },
            "required": ["categories", "keywords", "near_place_id", "radius_km", "indoor_only", "kid_friendly", "limit"],
            "additionalProperties": False,
        },
    },
    {
        "name": "check_open",
        "description": "Check whether a place is open for a whole visit window on the trip date.",
        "input_schema": {
            "type": "object",
            "properties": {
                "place_id": {"type": "string"},
                "arrive": {"type": "string", "description": "HH:MM"},
                "leave": {"type": "string", "description": "HH:MM"},
            },
            "required": ["place_id", "arrive", "leave"],
            "additionalProperties": False,
        },
    },
    {
        "name": "travel",
        "description": (
            "Distance and travel options between two places (or from the user's start point when "
            "from_place_id is 'start'). `options` has minutes and estimated cost in KZT for every "
            "mode the user allows and that is available (metro only near the line, scooters only "
            "in season), plus the recommended mode. Walking is always listed."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "from_place_id": {"type": "string"},
                "to_place_id": {"type": "string"},
            },
            "required": ["from_place_id", "to_place_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "submit_itinerary",
        "description": (
            "Submit the final one-day plan. Call exactly once when the plan is ready. "
            "Every stop must use a place_id from search_places. Times are HH:MM, 24h."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "summary": {"type": "string", "description": "2-4 sentences, in the user's language"},
                "weather_note": {"type": "string"},
                "stops": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "place_id": {"type": "string"},
                            "name": {"type": "string"},
                            "arrive": {"type": "string"},
                            "leave": {"type": "string"},
                            "travel_mode": {"type": "string",
                                            "enum": ["start", "walk", "bus", "metro", "scooter", "car", "taxi"]},
                            "travel_min": {"type": "integer"},
                            "travel_cost_kzt": {"type": "integer"},
                            "est_cost_kzt": {"type": "integer"},
                            "why": {"type": "string"},
                            "source_url": {"type": "string"},
                        },
                        "required": ["place_id", "name", "arrive", "leave", "travel_mode", "travel_min",
                                     "travel_cost_kzt", "est_cost_kzt", "why", "source_url"],
                        "additionalProperties": False,
                    },
                },
                "total_cost_kzt": {"type": "integer"},
                "tips": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["title", "summary", "weather_note", "stops", "total_cost_kzt", "tips"],
            "additionalProperties": False,
        },
    },
]


@dataclass
class ToolContext:
    corpus: dict[str, Place]
    trip_date: date
    start: tuple[float, float] = geo.CITY_CENTRE
    weather_fn: Callable[[date], dict] | None = None
    weather: dict | None = None
    seen_ids: set[str] = field(default_factory=set)
    modes: list[str] = field(default_factory=lambda: list(geo.MODES))  # allowed travel modes

    def point(self, place_id: str) -> tuple[float, float]:
        if not place_id or place_id == "start":
            return self.start
        if place_id not in self.corpus:
            raise KeyError(f"Unknown place_id {place_id!r}. Use ids from search_places.")
        return self.corpus[place_id].coords


def run_tool(name: str, args: dict, ctx: ToolContext) -> str:
    """Execute a tool and return a JSON string. Raises on bad input (caller reports is_error)."""
    if name == "get_weather":
        day = date.fromisoformat(args["date"])
        if ctx.weather is None or ctx.weather.get("date") != day.isoformat():
            ctx.weather = ctx.weather_fn(day) if ctx.weather_fn else {"date": day.isoformat(), "hourly": []}
        return json.dumps(ctx.weather, ensure_ascii=False)

    if name == "search_places":
        origin = ctx.point(args.get("near_place_id") or "start")
        found = places_mod.search(
            ctx.corpus,
            categories=args.get("categories") or None,
            keywords=args.get("keywords") or None,
            near=origin,
            radius_km=args.get("radius_km") or None,
            indoor_only=bool(args.get("indoor_only")),
            kid_friendly=bool(args.get("kid_friendly")),
            limit=max(1, min(15, int(args.get("limit") or 8))),
        )
        out = places_mod.to_dicts(found, origin)
        for p in out:
            ok, why = opening_hours.check(ctx.corpus[p["id"]].opening_hours, ctx.trip_date,
                                          hhmm_to_time("12:00"), hhmm_to_time("12:01"))
            p["hours_on_trip_day"] = why
        ctx.seen_ids.update(p["id"] for p in out)
        res = {"count": len(out), "places": out}
        if not out:
            res["hint"] = ("Nothing found. Drop keywords or indoor_only, widen radius_km or the categories, "
                           "and don't repeat the same search.")
        return json.dumps(res, ensure_ascii=False)

    if name == "check_open":
        p = ctx.corpus.get(args["place_id"])
        if p is None:
            raise KeyError(f"Unknown place_id {args['place_id']!r}.")
        ok, why = opening_hours.check(p.opening_hours, ctx.trip_date,
                                      hhmm_to_time(args["arrive"]), hhmm_to_time(args["leave"]))
        return json.dumps({"place": p.name, "open": ok, "detail": why}, ensure_ascii=False)

    if name == "travel":
        t = geo.estimate(ctx.point(args["from_place_id"]), ctx.point(args["to_place_id"]),
                         ctx.modes, ctx.trip_date)
        return json.dumps(t.to_dict())

    raise KeyError(f"Unknown tool {name!r}")
