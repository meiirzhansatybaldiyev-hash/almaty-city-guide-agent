"""A third agent that prepares a checked substitute for one itinerary stop."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import time
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from . import geo, opening_hours
from .backup_gemini import GeminiSelectionError, select_with_gemini
from .models import INTEREST_CATEGORIES, Itinerary, Mode, TripRequest, minutes
from .places import Place, default_corpus
from .validator import RAIN_THRESHOLD
from .weather import get_weather, rain_probability_at

BackupReason = Literal["rain", "closed", "budget"]
MAX_OPTIONS = 12
CLOCK = re.compile(r"(?:[01]\d|2[0-3]):[0-5]\d")


class BackupRequest(BaseModel):
    request: TripRequest
    itinerary: Itinerary
    stop_index: int = Field(ge=1, description="1-based stop number in the itinerary")
    reason: BackupReason


class BackupSelection(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    place_id: str
    why: str = Field(min_length=1, max_length=500)


@dataclass(frozen=True)
class Visit:
    place: Place
    arrive: time
    leave: time
    mode: Mode | Literal["start"]


@dataclass(frozen=True)
class Transfer:
    mode: str
    minutes: int
    est_cost_kzt: int


@dataclass(frozen=True)
class BackupOption:
    place: Place
    hours: str
    inbound: Transfer | None
    outbound: Transfer | None
    total_kzt: int
    savings_kzt: int

    def to_dict(self) -> dict:
        return {
            **self.place.brief(),
            "source_url": self.place.source_url,
            "kid_friendly": self.place.kid_friendly,
            "hours_on_trip_day": self.hours,
            "inbound": asdict(self.inbound) if self.inbound else None,
            "outbound": asdict(self.outbound) if self.outbound else None,
            "est_total_kzt": self.total_kzt,
            "est_savings_kzt": self.savings_kzt,
        }


@dataclass
class BackupResult:
    status: Literal["found", "no_options", "invalid_plan", "unavailable"]
    stop_index: int
    reason: BackupReason
    replacement: dict | None = None
    trace: list[dict] = field(default_factory=list)
    error: str | None = None


def _visits(
    itinerary: Itinerary, req: TripRequest, corpus: dict[str, Place]
) -> list[Visit]:
    visits: list[Visit] = []
    previous = minutes(req.start_time)
    for stop in itinerary.stops:
        if stop.place_id not in corpus:
            raise ValueError("Each stop needs a place ID from the catalogue.")
        if not CLOCK.fullmatch(stop.arrive) or not CLOCK.fullmatch(stop.leave):
            raise ValueError("Bad stop times.")
        arrive, leave = time.fromisoformat(stop.arrive), time.fromisoformat(stop.leave)
        if not previous <= minutes(arrive) < minutes(leave) <= minutes(req.end_time):
            raise ValueError("Stops must be ordered and inside the trip window.")
        visits.append(Visit(corpus[stop.place_id], arrive, leave, stop.travel_mode))
        previous = minutes(leave)
    return visits


def _fit_transfer(travel: geo.Travel, gap: int, save_money: bool) -> Transfer | None:
    fitting = {mode: leg for mode, leg in travel.options.items() if leg["min"] <= gap}
    if not fitting:
        return None
    preferred = travel.recommended_mode
    if save_money:
        preferred = min(fitting, key=lambda mode: (fitting[mode]["cost_kzt"], fitting[mode]["min"]))
    elif preferred not in fitting:
        preferred = min(fitting, key=lambda mode: fitting[mode]["min"] + fitting[mode]["cost_kzt"] / 100)
    leg = fitting[preferred]
    return Transfer(preferred, leg["min"], leg["cost_kzt"])


def _original_leg_cost(
    start: tuple[float, float] | None,
    visit: Visit,
    req: TripRequest,
) -> int:
    if start is None or req.walk_only or visit.mode == "walk":
        return 0
    travel = geo.estimate(start, visit.place.coords, req.transport, req.date)
    leg = travel.mode(visit.mode)
    return leg["cost_kzt"] if leg else travel.recommended_cost_kzt


def _options(
    spec: BackupRequest,
    visits: list[Visit],
    corpus: dict[str, Place],
    start: tuple[float, float] | None,
    weather: dict,
) -> list[BackupOption]:
    req = spec.request
    index = spec.stop_index - 1
    target = visits[index]
    following = visits[index + 1] if index + 1 < len(visits) else None
    prev = visits[index - 1] if index else None
    origin = prev.place.coords if prev else start
    before = minutes(target.arrive) - minutes(prev.leave if prev else req.start_time)
    after = minutes(following.arrive) - minutes(target.leave) if following else 0
    visit_minutes = minutes(target.leave) - minutes(target.arrive)
    save_money = spec.reason == "budget"
    origins = [start] + [visit.place.coords for visit in visits[:-1]]
    old_legs = [
        _original_leg_cost(point, visit, req)
        for point, visit in zip(origins, visits)
    ]
    old_total = sum(visit.place.cost_kzt for visit in visits) + sum(old_legs)
    fixed_cost = old_total - target.place.cost_kzt - sum(old_legs[index : index + 2])

    used_ids = {visit.place.id for visit in visits}
    used_names = [
        ({name.casefold() for name in v.place.all_names}, v.place.coords)
        for v in visits
    ]
    other_categories = {
        visit.place.category for i, visit in enumerate(visits) if i != index
    }
    needed_categories = [
        INTEREST_CATEGORIES[interest]
        for interest in req.interests
        if interest in INTEREST_CATEGORIES
        and target.place.category in INTEREST_CATEGORIES[interest]
        and not other_categories & INTEREST_CATEGORIES[interest]
    ]
    wet_slot = any(
        rain_probability_at(weather, hour) > RAIN_THRESHOLD
        for hour in range(target.arrive.hour, (minutes(target.leave) - 1) // 60 + 1)
    )
    target_interests = [
        categories
        for categories in INTEREST_CATEGORIES.values()
        if target.place.category in categories
    ]
    food_categories = INTEREST_CATEGORIES["food"]
    options: list[BackupOption] = []
    for place in corpus.values():
        if place.id in used_ids or place.duration_min > visit_minutes:
            continue
        if (spec.reason == "rain" or wet_slot) and not place.indoor:
            continue
        if any(place.category not in categories for categories in needed_categories):
            continue
        names = {name.casefold() for name in place.all_names}
        if any(
            names & aliases and geo.haversine_km(coords, place.coords) < 0.15
            for aliases, coords in used_names
        ):
            continue
        # The shared parser ignores public-holiday rules. Treat those hours as uncertain here.
        if not place.opening_hours or "PH" in place.opening_hours:
            continue
        is_open, hours = opening_hours.check(
            place.opening_hours, req.date, target.arrive, target.leave
        )
        if is_open is not True:
            continue

        inbound = (
            _fit_transfer(
                geo.estimate(origin, place.coords, req.transport, req.date), before, save_money
            )
            if origin
            else None
        )
        if origin and inbound is None:
            continue
        outbound = (
            _fit_transfer(
                geo.estimate(place.coords, following.place.coords, req.transport, req.date),
                after,
                save_money,
            )
            if following
            else None
        )
        if following and outbound is None:
            continue
        total = (
            fixed_cost
            + place.cost_kzt
            + sum(leg.est_cost_kzt for leg in (inbound, outbound) if leg)
        )
        savings = old_total - total
        if req.budget_kzt is not None and total > req.budget_kzt:
            continue
        if spec.reason == "budget" and savings <= 0:
            continue
        if place.opening_hours.strip() == "24/7":
            hours = "24/7"
        options.append(BackupOption(place, hours, inbound, outbound, total, savings))

    options.sort(
        key=lambda option: (
            option.place.category != target.place.category,
            (option.place.category in food_categories)
            != (target.place.category in food_categories),
            -sum(
                option.place.category in categories for categories in target_interests
            ),
            req.with_kids and not option.place.kid_friendly,
            option.total_kzt
            if spec.reason == "budget"
            else geo.haversine_km(target.place.coords, option.place.coords),
            option.place.id,
        )
    )
    return options[:MAX_OPTIONS]


def find_backup(
    spec: BackupRequest,
    corpus: dict[str, Place] | None = None,
    weather: dict | None = None,
) -> BackupResult:
    """Check the short list locally, then let Gemini choose using the visitor's preferences."""
    result = BackupResult("invalid_plan", spec.stop_index, spec.reason)
    if spec.stop_index > len(spec.itinerary.stops):
        return result
    req = spec.request
    corpus = default_corpus() if corpus is None else corpus
    try:
        visits = _visits(spec.itinerary, req, corpus)
    except ValueError:
        return result
    start = None
    if req.start_lat is not None or req.start_lon is not None:
        if req.start_lat is None or req.start_lon is None:
            return result
        if not (-90 <= req.start_lat <= 90 and -180 <= req.start_lon <= 180):
            return result
        start = (req.start_lat, req.start_lon)

    if spec.reason != "rain" and (
        not weather or weather.get("date") != req.date.isoformat()
    ):
        weather = get_weather(req.date)
    options = _options(spec, visits, corpus, start, weather or {})
    if not options:
        result.status = "no_options"
        return result

    target = visits[spec.stop_index - 1]
    context = {
        "trip": req.model_dump(mode="json"),
        "reason": spec.reason,
        "replace": {
            "name": target.place.name,
            "category": target.place.category,
            "arrive": target.arrive.strftime("%H:%M"),
            "leave": target.leave.strftime("%H:%M"),
        },
    }
    by_id = {option.place.id: option for option in options}
    result.trace.append({"step": "search_places", "option_ids": list(by_id)})
    result.status = "unavailable"
    try:
        raw = select_with_gemini(context, [option.to_dict() for option in options])
        choice = BackupSelection.model_validate_json(raw)
        option = by_id[choice.place_id]
    except GeminiSelectionError as exc:
        result.error = str(exc)
    except (ValidationError, KeyError):
        result.error = "invalid_selection"

    if result.error:
        result.trace.append({"step": "gemini_selection", "error": result.error})
        return result

    result.status = "found"
    result.replacement = {
        **option.to_dict(),
        "arrive": context["replace"]["arrive"],
        "leave": context["replace"]["leave"],
        "why": choice.why,
    }
    result.trace.append({"step": "gemini_selection", "place_id": choice.place_id})
    return result
