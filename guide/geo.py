"""Distances and a simple city travel model for Almaty (see DECISIONS.md)."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass

EARTH_RADIUS_KM = 6371.0
DETOUR_FACTOR = 1.3  # streets are not straight lines
WALK_KMH = 4.5
TAXI_KMH = 25.0  # average city speed incl. traffic
TAXI_PICKUP_MIN = 5
TAXI_BASE_KZT = 600  # estimate
TAXI_PER_KM_KZT = 130  # estimate
WALK_MAX_KM = 1.5  # above this we recommend a taxi

# Default start point: Panfilov Park / Zenkov Cathedral area (city centre)
CITY_CENTRE = (43.2587, 76.9535)


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(h))


@dataclass(frozen=True)
class Travel:
    distance_km: float
    walk_min: int
    taxi_min: int
    taxi_cost_kzt: int
    recommended_mode: str  # "walk" | "taxi"
    recommended_min: int
    recommended_cost_kzt: int

    def to_dict(self) -> dict:
        return asdict(self)


def estimate(a: tuple[float, float], b: tuple[float, float]) -> Travel:
    km = haversine_km(a, b) * DETOUR_FACTOR
    walk = math.ceil(km / WALK_KMH * 60)
    taxi = math.ceil(km / TAXI_KMH * 60) + TAXI_PICKUP_MIN
    cost = int(round((TAXI_BASE_KZT + TAXI_PER_KM_KZT * km) / 50) * 50)
    if km <= WALK_MAX_KM:
        mode, minutes, mode_cost = "walk", walk, 0
    else:
        mode, minutes, mode_cost = "taxi", taxi, cost
    return Travel(round(km, 2), walk, taxi, cost, mode, minutes, mode_cost)
