"""Distances and a simple city travel model for Almaty (see DECISIONS.md).

Modes: walk, bus, metro, scooter, car, taxi. All times and prices are ESTIMATES from a speed
model, not real timetables or tariffs. Metro uses the real station list (data/metro.json, OSM).
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass, field
from datetime import date
from functools import lru_cache
from pathlib import Path

EARTH_RADIUS_KM = 6371.0
DETOUR_FACTOR = 1.3  # streets are not straight lines
WALK_KMH = 4.5
WALK_MAX_KM = 1.5  # up to this a walk is recommended

TAXI_KMH = 25.0  # average city speed incl. traffic
TAXI_PICKUP_MIN = 5
TAXI_BASE_KZT = 600  # estimate
TAXI_PER_KM_KZT = 130  # estimate

BUS_KMH = 16.0  # incl. stops and traffic
BUS_WAIT_MIN = 8
BUS_ACCESS_MIN = 6  # walking to and from the bus stops
BUS_FARE_KZT = 200  # estimate, one ride with a transport card
BUS_MIN_KM = 1.0

METRO_MIN_PER_STATION = 2.5
METRO_WAIT_MIN = 5
METRO_FARE_KZT = 200  # estimate
METRO_MAX_ACCESS_KM = 1.2  # max walk to/from a station

SCOOTER_KMH = 14.0
SCOOTER_UNLOCK_MIN = 3
SCOOTER_START_KZT = 150  # estimate
SCOOTER_PER_MIN_KZT = 60  # estimate
SCOOTER_MAX_KM = 6.0
SCOOTER_MONTHS = range(4, 11)  # rental scooters usually run April–October

CAR_KMH = 25.0
CAR_PARKING_MIN = 5  # finding a parking spot
CAR_FUEL_PER_KM_KZT = 25  # estimate (≈ 9 l/100 km)
CAR_PARKING_KZT = 300  # estimate, paid parking in the centre

MODES = ("walk", "bus", "metro", "scooter", "car", "taxi")

# Default start point: Panfilov Park / Zenkov Cathedral area (city centre)
CITY_CENTRE = (43.2587, 76.9535)
METRO_FILE = Path(__file__).resolve().parents[1] / "data" / "metro.json"


MOUNTAIN_LAT = 43.185  # south of this line: Medeu, Shymbulak, the gorges (1.5–3 km high)


def in_mountains(lat: float, lon: float) -> bool:
    """Rough mountain zone south of the city; the weather there is taken from the mountain forecast."""
    return lat < MOUNTAIN_LAT


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(h))


def _round50(x: float) -> int:
    return int(round(x / 50) * 50)


def _walk_min(km: float) -> int:
    return math.ceil(km / WALK_KMH * 60)


@lru_cache(maxsize=1)
def metro_stations() -> tuple[dict, ...]:
    if not METRO_FILE.exists():
        return ()
    return tuple(json.loads(METRO_FILE.read_text(encoding="utf-8"))["stations"])


def _nearest_station(p: tuple[float, float]) -> tuple[int, float]:
    st = metro_stations()
    i = min(range(len(st)), key=lambda k: haversine_km(p, (st[k]["lat"], st[k]["lon"])))
    return i, haversine_km(p, (st[i]["lat"], st[i]["lon"])) * DETOUR_FACTOR


def metro_option(a: tuple[float, float], b: tuple[float, float]) -> dict | None:
    """Walk to the nearest station, ride, walk from the station nearest to b. None if not useful."""
    st = metro_stations()
    if not st:
        return None
    (i, ka), (j, kb) = _nearest_station(a), _nearest_station(b)
    if i == j or ka > METRO_MAX_ACCESS_KM or kb > METRO_MAX_ACCESS_KM:
        return None
    minutes = _walk_min(ka) + METRO_WAIT_MIN + math.ceil(abs(i - j) * METRO_MIN_PER_STATION) + _walk_min(kb)
    return {"min": minutes, "cost_kzt": METRO_FARE_KZT,
            "note": f"{st[i]['name']} → {st[j]['name']} ({abs(i - j)} stations)"}


def options(a: tuple[float, float], b: tuple[float, float], day: date | None = None) -> tuple[float, dict]:
    """All travel options between two points: {mode: {min, cost_kzt, note?}}. Distance in km."""
    km = haversine_km(a, b) * DETOUR_FACTOR
    out: dict[str, dict] = {"walk": {"min": _walk_min(km), "cost_kzt": 0}}
    if km >= BUS_MIN_KM:
        out["bus"] = {"min": math.ceil(km / BUS_KMH * 60) + BUS_WAIT_MIN + BUS_ACCESS_MIN,
                      "cost_kzt": BUS_FARE_KZT, "note": "route not checked, estimate"}
    metro = metro_option(a, b)
    if metro:
        out["metro"] = metro
    in_season = day is None or day.month in SCOOTER_MONTHS
    if km <= SCOOTER_MAX_KM and in_season:
        ride = math.ceil(km / SCOOTER_KMH * 60)
        out["scooter"] = {"min": ride + SCOOTER_UNLOCK_MIN,
                          "cost_kzt": _round50(SCOOTER_START_KZT + SCOOTER_PER_MIN_KZT * ride)}
    out["car"] = {"min": math.ceil(km / CAR_KMH * 60) + CAR_PARKING_MIN,
                  "cost_kzt": _round50(CAR_FUEL_PER_KM_KZT * km + CAR_PARKING_KZT)}
    out["taxi"] = {"min": math.ceil(km / TAXI_KMH * 60) + TAXI_PICKUP_MIN,
                   "cost_kzt": _round50(TAXI_BASE_KZT + TAXI_PER_KM_KZT * km)}
    return km, out


def pick(km: float, opts: dict, allowed: tuple[str, ...] | list[str] = MODES) -> str:
    """Recommended mode: walk for short hops, otherwise the best time+money trade-off
    (1 minute ≈ 100 KZT) among allowed modes. Walking is always possible as a last resort."""
    if km <= WALK_MAX_KM:
        return "walk"
    usable = [m for m in allowed if m in opts and m != "walk"]
    if not usable:
        return "walk"
    return min(usable, key=lambda m: opts[m]["min"] + opts[m]["cost_kzt"] / 100)


@dataclass(frozen=True)
class Travel:
    distance_km: float
    walk_min: int
    taxi_min: int
    taxi_cost_kzt: int
    recommended_mode: str
    recommended_min: int
    recommended_cost_kzt: int
    options: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)

    def mode(self, name: str) -> dict | None:
        return self.options.get(name)


def estimate(a: tuple[float, float], b: tuple[float, float],
             allowed: tuple[str, ...] | list[str] = MODES, day: date | None = None) -> Travel:
    km, opts = options(a, b, day)
    allowed_opts = {m: o for m, o in opts.items() if m in allowed or m == "walk"}
    mode = pick(km, allowed_opts, allowed)
    rec = allowed_opts[mode]
    return Travel(round(km, 2), opts["walk"]["min"], opts["taxi"]["min"], opts["taxi"]["cost_kzt"],
                  mode, rec["min"], rec["cost_kzt"], allowed_opts)
