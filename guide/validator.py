"""Deterministic checks of an itinerary. Used by the agent (self-correction) and by the eval."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import geo, opening_hours
from .models import INTEREST_CATEGORIES, Itinerary, TripRequest, hhmm_to_time, minutes
from .places import Place
from .weather import rain_probability_at

RAIN_THRESHOLD = 50  # % — above this an outdoor stop counts as a weather violation
TRANSFER_SLACK_MIN = 5
MIN_STOPS = 3

CRITERIA = [
    "grounded", "open", "feasible", "time_window", "budget",
    "weather", "interests", "sourced", "enough_stops",
]


@dataclass
class Report:
    checks: dict[str, bool] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    computed_cost_kzt: int = 0
    unknown_hours: int = 0

    @property
    def score(self) -> float:
        return sum(self.checks.values()) / len(self.checks) if self.checks else 0.0

    @property
    def ok(self) -> bool:
        return not self.errors

    def to_dict(self) -> dict:
        return {
            "checks": self.checks,
            "score": round(self.score, 3),
            "errors": self.errors,
            "warnings": self.warnings,
            "computed_cost_kzt": self.computed_cost_kzt,
            "unknown_hours": self.unknown_hours,
        }


STEM_LEN = 5  # crude stemming for Cyrillic: endings change, the first letters don't
NAME_COVERAGE = 0.75  # share of the corpus name's stems that must appear in the stop name
STOP_COVERAGE = 0.6  # share of the stop name's stems that must belong to the corpus name
STOP_WORDS = {"and", "the", "for", "with", "для", "при", "или", "имени"}


def stems(name: str) -> set[str]:
    """'Музей Народных Музыкальных Инструментов им. Ыкыласа' -> {'музей','народ','музык','инстр','ыкыла'}"""
    name = re.sub(r"\([^)]*\)", " ", name.lower().replace("ё", "е"))  # drop "(обед, ...)" comments
    words = re.findall(r"[\w]+", name)
    return {w if w.isascii() else w[:STEM_LEN]
            for w in words if (len(w) > 2 or w.isdigit()) and w not in STOP_WORDS}


def resolve(stop_id: str | None, name: str, corpus: dict[str, Place]) -> Place | None:
    """Find the place a stop refers to: by id, else by exact name, else by shared word stems.

    The stem match lets the no-tools baseline get credit for real places written slightly
    differently ("…музей Республики Казахстан" vs "…музей Казахстана"); see DECISIONS.md.
    """
    if stop_id and stop_id in corpus:
        return corpus[stop_id]
    key = name.strip().lower()
    for p in corpus.values():
        if key in (n.lower() for n in p.all_names):
            return p
    want = stems(name)
    if not want:
        return None
    best, best_score = None, 0.0
    for p in corpus.values():
        for n in p.all_names:
            have = stems(n)
            if not have:
                continue
            shared = want & have
            name_cov, stop_cov = len(shared) / len(have), len(shared) / len(want)
            if name_cov >= NAME_COVERAGE and stop_cov >= STOP_COVERAGE and name_cov + stop_cov > best_score:
                best, best_score = p, name_cov + stop_cov
    return best


def _legs(it: Itinerary, req: TripRequest, places: list[Place | None]) -> list:
    """For each stop after the first: (mode used, its option or None if not allowed/available, Travel)."""
    out: list = [None]
    for i in range(1, len(it.stops)):
        p0, p1 = places[i - 1], places[i]
        if not (p0 and p1):
            out.append(None)
            continue
        t = geo.estimate(p0.coords, p1.coords, req.transport, req.date)
        mode = it.stops[i].travel_mode
        if mode == "start":  # a stop after the first must say how the user got there
            mode = t.recommended_mode
        out.append((mode, t.mode(mode), t))
    return out


def validate(it: Itinerary, req: TripRequest, corpus: dict[str, Place], weather: dict) -> Report:
    r = Report()
    places = [resolve(s.place_id, s.name, corpus) for s in it.stops]

    # 1. grounded
    missing = [s.name for s, p in zip(it.stops, places) if p is None]
    r.checks["grounded"] = bool(it.stops) and not missing
    for name in missing:
        r.errors.append(f"'{name}' is not in the place database (use search_places ids).")

    # 2. open during the visit
    closed = []
    for s, p in zip(it.stops, places):
        if p is None:
            continue
        ok, why = opening_hours.check(p.opening_hours, req.date, hhmm_to_time(s.arrive),
                                      hhmm_to_time(s.leave))
        if ok is None:
            r.unknown_hours += 1
            r.warnings.append(f"{p.name}: {why}.")
        elif not ok:
            closed.append(p.name)
            r.errors.append(f"{p.name} is closed during {s.arrive}-{s.leave} ({why}).")
    r.checks["open"] = any(places) and not closed

    # 3. feasible timeline + allowed transport modes
    infeasible = False
    legs = _legs(it, req, places)
    for i, s in enumerate(it.stops):
        a, b = minutes(hhmm_to_time(s.arrive)), minutes(hhmm_to_time(s.leave))
        if b < a:
            infeasible = True
            r.errors.append(f"{s.name}: leaves ({s.leave}) before it arrives ({s.arrive}).")
        if i == 0:
            continue
        prev = it.stops[i - 1]
        gap = a - minutes(hhmm_to_time(prev.leave))
        if gap < 0:
            infeasible = True
            r.errors.append(f"{prev.name} and {s.name} overlap in time.")
            continue
        p0, p1 = places[i - 1], places[i]
        leg = legs[i]
        if leg is None:
            continue
        mode, opt, t = leg
        if opt is None:
            infeasible = True
            why = ("is not allowed by the user" if mode not in req.transport and mode != "walk"
                   else "is not available for this trip (distance, metro line or season)")
            r.errors.append(f"Travel by {mode} to {s.name} {why}. Allowed: {', '.join(req.transport)}.")
            continue
        if gap + TRANSFER_SLACK_MIN < opt["min"]:
            infeasible = True
            r.errors.append(
                f"Only {gap} min from {p0.name} to {p1.name}, need ~{opt['min']} min by {mode} "
                f"({t.distance_km} km)."
            )
    r.checks["feasible"] = bool(it.stops) and not infeasible

    # 4. time window
    if it.stops:
        first = minutes(hhmm_to_time(it.stops[0].arrive))
        last = minutes(hhmm_to_time(it.stops[-1].leave))
        in_window = first >= minutes(req.start_time) and last <= minutes(req.end_time)
        if not in_window:
            r.errors.append(
                f"Plan runs {it.stops[0].arrive}-{it.stops[-1].leave}, outside "
                f"{req.start_time:%H:%M}-{req.end_time:%H:%M}."
            )
        r.checks["time_window"] = in_window
    else:
        r.checks["time_window"] = False

    # 5. budget — computed from our own estimates, not the model's claim
    cost = 0
    for i, (s, p) in enumerate(zip(it.stops, places)):
        cost += p.cost_kzt if p else s.est_cost_kzt
        leg = legs[i]
        if leg is not None:
            mode, opt, t = leg
            cost += opt["cost_kzt"] if opt else t.recommended_cost_kzt
    r.computed_cost_kzt = cost
    if req.budget_kzt is not None and cost > req.budget_kzt:
        r.errors.append(f"Estimated cost {cost} KZT is over the budget {req.budget_kzt} KZT.")
        r.checks["budget"] = False
    else:
        r.checks["budget"] = True
    if it.total_cost_kzt and cost and abs(it.total_cost_kzt - cost) > 0.25 * cost:
        r.warnings.append(f"Plan says {it.total_cost_kzt} KZT total, our estimate is {cost} KZT.")

    # 6. weather
    wet = []
    for s, p in zip(it.stops, places):
        if p and not p.indoor:
            prob = rain_probability_at(weather, hhmm_to_time(s.arrive).hour, geo.in_mountains(p.lat, p.lon))
            if prob > RAIN_THRESHOLD:
                wet.append(p.name)
                r.errors.append(f"{p.name} is outdoors and rain probability is {prob}% at {s.arrive}.")
    r.checks["weather"] = not wet

    # 7. interests
    cats = {p.category for p in places if p}
    if any(p.kid_friendly for p in places if p):
        cats.add("kids")  # a hand-checked kid place (curated.json) counts for "kids", e.g. indoor in winter
    uncovered = [
        i for i in req.interests
        if i in INTEREST_CATEGORIES and not ((INTEREST_CATEGORIES[i] | {i}) & cats)
    ]
    if uncovered:
        r.errors.append(f"No stop for interest(s): {', '.join(uncovered)}.")
    r.checks["interests"] = not uncovered

    # 8. sourced
    unsourced = [s.name for s in it.stops if not (s.source_url or "").startswith("http")]
    if unsourced:
        r.warnings.append(f"No source link for: {', '.join(unsourced)}.")
    r.checks["sourced"] = bool(it.stops) and not unsourced

    # 9. enough stops
    r.checks["enough_stops"] = len(it.stops) >= MIN_STOPS
    if len(it.stops) < MIN_STOPS:
        r.errors.append(f"Only {len(it.stops)} stop(s); a day plan needs at least {MIN_STOPS}.")
    return r
