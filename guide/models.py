"""Request and itinerary data models."""

from __future__ import annotations

from datetime import date, time
from typing import Literal

from pydantic import BaseModel, Field

INTEREST_CATEGORIES: dict[str, set[str]] = {
    "museums": {"museum", "gallery"},
    "history": {"museum", "monument", "religious"},
    "art": {"gallery", "museum", "theatre"},
    "nature": {"park", "viewpoint", "attraction"},
    "mountains": {"viewpoint", "attraction"},
    "food": {"restaurant", "cafe", "market"},
    "shopping": {"mall", "market"},
    "kids": {"zoo", "theme_park", "park"},
    "culture": {"theatre", "museum", "religious", "gallery"},
}


class TripRequest(BaseModel):
    text: str = Field(description="Free-text request from the user")
    date: date
    start_time: time = time(10, 0)
    end_time: time = time(20, 0)
    budget_kzt: int | None = None
    interests: list[str] = Field(default_factory=list)
    with_kids: bool = False
    transport: Literal["any", "walk"] = "any"
    start_lat: float | None = None
    start_lon: float | None = None


class Stop(BaseModel):
    place_id: str | None = None
    name: str
    arrive: str  # "HH:MM"
    leave: str  # "HH:MM"
    travel_mode: Literal["start", "walk", "taxi"] = "start"
    travel_min: int = 0
    travel_cost_kzt: int = 0
    est_cost_kzt: int = 0
    why: str = ""
    source_url: str | None = None


class Itinerary(BaseModel):
    title: str
    summary: str
    weather_note: str = ""
    stops: list[Stop]
    total_cost_kzt: int = 0
    tips: list[str] = Field(default_factory=list)


def hhmm_to_time(s: str) -> time:
    h, m = s.strip().split(":")[:2]
    return time(int(h) % 24, int(m))


def minutes(t: time) -> int:
    return t.hour * 60 + t.minute
