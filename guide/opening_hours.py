"""A small parser for the OpenStreetMap ``opening_hours`` tag.

Supports the patterns that cover most Almaty places in OSM:
``24/7``, ``Mo-Fr 09:00-18:00``, ``Mo,We 10:00-12:00,14:00-18:00``, ``Tu-Su 10:00-18:00; Mo off``,
rules without days (``10:00-22:00`` = every day), and ranges past midnight (``18:00-02:00``).
Anything else (public holidays, months, sunrise, comments) makes the result *unknown* (``None``),
never a guess.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, time

DAYS = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
_TIME_RANGE = re.compile(r"^(\d{1,2}):(\d{2})-(\d{1,2}):(\d{2})\+?$")


class UnsupportedHours(ValueError):
    """The opening_hours string uses syntax this parser does not support."""


@dataclass(frozen=True)
class Schedule:
    # minutes from midnight, per weekday (0 = Monday); end may exceed 1440 (past midnight)
    intervals: dict[int, list[tuple[int, int]]]

    def is_open(self, day: date, start: time, end: time) -> bool:
        """True if the place is open for the whole visit [start, end] on `day`."""
        wd = day.weekday()
        s = start.hour * 60 + start.minute
        e = end.hour * 60 + end.minute
        if e <= s:
            e += 24 * 60
        candidates = list(self.intervals.get(wd, []))
        # an interval from the previous day that runs past midnight
        for ps, pe in self.intervals.get((wd - 1) % 7, []):
            if pe > 24 * 60:
                candidates.append((0, pe - 24 * 60))
        return any(cs <= s and e <= ce for cs, ce in candidates)

    def describe(self, day: date) -> str:
        ivs = self.intervals.get(day.weekday(), [])
        if not ivs:
            return "closed"
        return ", ".join(f"{_fmt(a)}-{_fmt(b)}" for a, b in ivs)


def _fmt(minutes: int) -> str:
    minutes %= 24 * 60
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def _parse_days(spec: str) -> list[int]:
    days: list[int] = []
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-", 1)
            if a not in DAYS or b not in DAYS:
                raise UnsupportedHours(spec)
            i, j = DAYS.index(a), DAYS.index(b)
            rng = range(i, j + 1) if i <= j else [*range(i, 7), *range(0, j + 1)]
            days.extend(rng)
        elif part in DAYS:
            days.append(DAYS.index(part))
        else:
            raise UnsupportedHours(spec)
    return days


def _parse_times(spec: str) -> list[tuple[int, int]]:
    out = []
    for part in spec.split(","):
        m = _TIME_RANGE.match(part.strip())
        if not m:
            raise UnsupportedHours(spec)
        h1, m1, h2, m2 = map(int, m.groups())
        s, e = h1 * 60 + m1, h2 * 60 + m2
        if e <= s:  # past midnight, e.g. 18:00-02:00 (or 24:00 as end)
            e += 24 * 60
        out.append((s, e))
    return out


def parse(value: str) -> Schedule:
    """Parse an OSM opening_hours string. Raises UnsupportedHours."""
    value = value.strip()
    if not value:
        raise UnsupportedHours(value)
    if value == "24/7":
        return Schedule({d: [(0, 24 * 60)] for d in range(7)})
    intervals: dict[int, list[tuple[int, int]]] = {}
    for rule in value.split(";"):
        rule = rule.strip()
        if not rule:
            continue
        if rule.startswith("PH"):
            continue  # public holidays: ignored, we plan for ordinary days
        tokens = rule.split(None, 1)
        if tokens[0][:2] in DAYS:
            days = _parse_days(tokens[0])
            rest = tokens[1].strip() if len(tokens) > 1 else ""
        else:
            days = list(range(7))
            rest = rule
        if rest in ("off", "closed"):
            for d in days:
                intervals[d] = []
            continue
        if rest == "24/7" or rest == "00:00-24:00":
            times = [(0, 24 * 60)]
        else:
            times = _parse_times(rest)
        for d in days:  # later rules override earlier ones for the same day (OSM semantics)
            intervals[d] = list(times)
    return Schedule(intervals)


def check(value: str | None, day: date, start: time, end: time) -> tuple[bool | None, str]:
    """Return (is_open, explanation). is_open is None when hours are unknown/unsupported."""
    if not value:
        return None, "opening hours unknown"
    try:
        sched = parse(value)
    except UnsupportedHours:
        return None, f"opening hours not machine-readable: {value!r}"
    ok = sched.is_open(day, start, end)
    return ok, f"{DAYS[day.weekday()]}: {sched.describe(day)}"
