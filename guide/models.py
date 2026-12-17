"""Request and itinerary data models."""

from __future__ import annotations

from datetime import date, time
from typing import Literal

from pydantic import BaseModel, Field, field_validator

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
    "sport": {"sport"},
    "universities": {"university"},
}


Mode = Literal["walk", "bus", "metro", "scooter", "car", "taxi"]
ALL_MODES: list[str] = ["walk", "bus", "metro", "scooter", "car", "taxi"]
# what "any" meant before the transport choice existed: no own car, no scooter
DEFAULT_MODES: list[str] = ["walk", "bus", "metro", "taxi"]
Lang = Literal["ru", "kk", "en"]


class TripRequest(BaseModel):
    text: str = Field(description="Free-text request from the user")
    date: date
    start_time: time = time(10, 0)
    end_time: time = time(20, 0)
    budget_kzt: int | None = None
    interests: list[str] = Field(default_factory=list)
    with_kids: bool = False
    transport: list[Mode] = Field(default_factory=lambda: list(DEFAULT_MODES),
                                  description="allowed travel modes; short walks are always allowed")
    lang: Lang = "ru"  # language of the plan texts
    start_lat: float | None = None
    start_lon: float | None = None


    @field_validator("transport", mode="before")
    @classmethod
    def _legacy_transport(cls, v):
        """Old requests and eval cases use "any" / "walk"."""
        if v in (None, "any", []):
            return list(DEFAULT_MODES)
        if isinstance(v, str):
            return [v]
        return v

    @property
    def walk_only(self) -> bool:
        return set(self.transport) <= {"walk"}


class Stop(BaseModel):
    place_id: str | None = None
    name: str
    arrive: str  # "HH:MM"
    leave: str  # "HH:MM"
    travel_mode: Literal["start", "walk", "bus", "metro", "scooter", "car", "taxi"] = "start"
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
