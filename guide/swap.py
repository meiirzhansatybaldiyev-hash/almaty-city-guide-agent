"""Quick swap: replace one stop with a similar place nearby, without an LLM call.

Candidates are places of the same category that are not in the plan yet, ranked by the detour
they add between the previous and the next stop. For each candidate the timeline from that stop on
is rebuilt with our own travel estimates, and the validator decides: the first candidate whose plan
has no errors wins; if none is clean, the one with the highest score.
"""

from __future__ import annotations

from . import geo, validator
from .models import Itinerary, Stop, TripRequest, hhmm_to_time, minutes
from .places import Place

MAX_TRIES = 25  # candidates checked with the validator
WHY = {
    "ru": "Похожее место рядом (быстрая замена «{old}»).",
    "kk": "Жақын жердегі ұқсас орын («{old}» жылдам ауыстыру).",
    "en": "A similar place nearby (quick swap for “{old}”).",
}


def _hhmm(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def candidates(it: Itinerary, idx: int, corpus: dict[str, Place], skip: set[str],
               kids: bool = False) -> list[Place]:
    places = [validator.resolve(s.place_id, s.name, corpus) for s in it.stops]
    old = places[idx]
    if old is None:
        return []
    used = {p.id for p in places if p} | skip
    prev = places[idx - 1] if idx > 0 else None
    nxt = places[idx + 1] if idx + 1 < len(places) else None
    anchors = [p.coords for p in (prev, nxt) if p] or [old.coords]

    def detour(p: Place) -> float:
        return sum(geo.haversine_km(a, p.coords) for a in anchors)

    same = [p for p in corpus.values() if p.category == old.category and p.id not in used]
    # kid places first on a trip with kids, then known hours (more reliable), then the smallest detour
    same.sort(key=lambda p: (kids and not p.kid_friendly, p.opening_hours is None, detour(p)))
    return same[:MAX_TRIES]


def rebuild(it: Itinerary, idx: int, new: Place, req: TripRequest, corpus: dict[str, Place]) -> Itinerary:
    """The plan with stop idx replaced by `new`; later stops move later if travel needs more time."""
    places = [validator.resolve(s.place_id, s.name, corpus) for s in it.stops]
    places[idx] = new
    old = it.stops[idx]
    stops = list(it.stops)
    stops[idx] = old.model_copy(update={
        "place_id": new.id, "name": new.name, "est_cost_kzt": new.cost_kzt,
        "source_url": new.website or new.source_url,
        "why": WHY.get(req.lang, WHY["en"]).format(old=old.name)})
    for j in range(max(idx, 1), len(stops)):
        s, p0, p1 = stops[j], places[j - 1], places[j]
        if not (p0 and p1):
            continue
        t = geo.estimate(p0.coords, p1.coords, req.transport, req.date)
        # the two legs around the new stop get the recommended mode; later legs keep theirs
        keep = j > idx + 1 and t.mode(s.travel_mode)
        mode = s.travel_mode if keep else t.recommended_mode
        opt = t.mode(mode) or {"min": t.recommended_min, "cost_kzt": t.recommended_cost_kzt}
        stay = minutes(hhmm_to_time(s.leave)) - minutes(hhmm_to_time(s.arrive))
        earliest = minutes(hhmm_to_time(stops[j - 1].leave)) + opt["min"]
        arrive = max(minutes(hhmm_to_time(s.arrive)), earliest)
        if arrive + stay >= 24 * 60:
            arrive = 24 * 60 - 1 - stay
        stops[j] = s.model_copy(update={
            "arrive": _hhmm(arrive), "leave": _hhmm(arrive + stay), "travel_mode": mode,
            "travel_min": opt["min"], "travel_cost_kzt": opt["cost_kzt"]})
    return it.model_copy(update={"stops": stops})


def swap(it: Itinerary, idx: int, req: TripRequest, corpus: dict[str, Place], weather: dict,
         skip: set[str] = frozenset()) -> tuple[Itinerary, validator.Report] | None:
    best = None
    for p in candidates(it, idx, corpus, set(skip), req.with_kids or "kids" in req.interests):
        new_it = rebuild(it, idx, p, req, corpus)
        report = validator.validate(new_it, req, corpus, weather)
        if report.ok:
            best = (new_it, report)
            break
        if best is None or report.score > best[1].score:
            best = (new_it, report)
    if best is None:
        return None
    new_it, report = best
    return new_it.model_copy(update={"total_cost_kzt": report.computed_cost_kzt}), report
