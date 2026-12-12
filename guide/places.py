"""The place corpus: OSM places enriched with curated cost/duration estimates."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path

from . import geo

DATA = Path(__file__).resolve().parents[1] / "data"


@dataclass
class Place:
    id: str
    name: str
    category: str
    lat: float
    lon: float
    opening_hours: str | None
    source_url: str
    website: str | None = None
    name_en: str | None = None
    name_local: str | None = None
    name_kk: str | None = None
    cuisine: str | None = None
    cost_kzt: int = 0
    duration_min: int = 60
    indoor: bool = False
    kid_friendly: bool = False

    @property
    def coords(self) -> tuple[float, float]:
        return (self.lat, self.lon)

    @property
    def all_names(self) -> list[str]:
        return [n for n in (self.name, self.name_local, self.name_kk, self.name_en) if n]

    def brief(self, origin: tuple[float, float] | None = None) -> dict:
        d = {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "opening_hours": self.opening_hours or "unknown",
            "est_cost_kzt": self.cost_kzt,
            "typical_visit_min": self.duration_min,
            "indoor": self.indoor,
            "source_url": self.website or self.source_url,
        }
        if self.name_en:
            d["name_en"] = self.name_en
        if self.cuisine:
            d["cuisine"] = self.cuisine
        if origin:
            d["distance_km"] = round(geo.haversine_km(origin, self.coords), 2)
        return d


def _enrich(raw: dict, curated: dict) -> Place:
    p = Place(**{k: raw.get(k) for k in
                 ("id", "name", "category", "lat", "lon", "opening_hours", "source_url",
                  "website", "name_en", "name_local", "name_kk", "cuisine")})
    defaults = curated["category_defaults"].get(p.category, {})
    for k, v in defaults.items():
        setattr(p, k, v)
    names = " ".join(p.all_names).lower()
    for ov in curated["overrides"]:
        if "categories" in ov and p.category not in ov["categories"]:
            continue
        if any(m.lower() in names for m in ov["match"]):
            for k in ("cost_kzt", "duration_min", "indoor", "kid_friendly"):
                if k in ov:
                    setattr(p, k, ov[k])
            break
    if p.category in ("zoo", "theme_park"):
        p.kid_friendly = True
    return p


def load(places_path: Path | None = None, curated_path: Path | None = None) -> dict[str, Place]:
    raw = json.loads((places_path or DATA / "places.json").read_text(encoding="utf-8"))
    curated = json.loads((curated_path or DATA / "curated.json").read_text(encoding="utf-8"))
    return {r["id"]: _enrich(r, curated) for r in raw}


@lru_cache(maxsize=1)
def default_corpus() -> dict[str, Place]:
    return load()


def search(
    corpus: dict[str, Place],
    categories: list[str] | None = None,
    keywords: str | None = None,
    near: tuple[float, float] | None = None,
    radius_km: float | None = None,
    indoor_only: bool = False,
    kid_friendly: bool = False,
    max_cost_kzt: int | None = None,
    limit: int = 10,
) -> list[Place]:
    words = expand_keywords(keywords)
    out = []
    for p in corpus.values():
        if categories and p.category not in categories:
            continue
        if indoor_only and not p.indoor:
            continue
        if max_cost_kzt is not None and p.cost_kzt > max_cost_kzt:
            continue
        hay = " ".join([*p.all_names, p.cuisine or ""]).lower()
        if words and not any(w in hay for w in words):
            continue
        if near and radius_km and geo.haversine_km(near, p.coords) > radius_km:
            continue
        out.append(p)

    def rank(p: Place) -> tuple:
        # prefer places with known hours and curated info, then closer ones
        dist = geo.haversine_km(near, p.coords) if near else 0.0
        # kid_friendly only ranks: few places are tagged, and cafes, malls etc. are fine with kids
        kid_first = kid_friendly and not (p.kid_friendly or p.category in ("park", "museum", "zoo", "theme_park"))
        return (kid_first, p.opening_hours is None, p.website is None, dist)

    out.sort(key=rank)
    return out[:limit]


# In Almaty OSM data local food is mostly tagged cuisine=regional, so a search for "kazakh" or
# "плов" must also match it. Keys are word stems; values are cuisine tags to add.
CUISINE_SYNONYMS: dict[str, tuple[str, ...]] = {
    "казах": ("kazakh", "regional"), "қазақ": ("kazakh", "regional"), "kazakh": ("kazakh", "regional"),
    "национал": ("kazakh", "regional"), "national": ("kazakh", "regional"), "local": ("regional", "local"),
    "плов": ("regional", "uzbek"), "plov": ("regional", "uzbek"), "палау": ("regional", "uzbek"),
    "бешбармак": ("kazakh", "regional"), "beshbarmak": ("kazakh", "regional"),
    "узбек": ("uzbek",), "uzbek": ("uzbek",), "чайхан": ("uzbek", "regional"),
    "кофе": ("coffee_shop",), "coffee": ("coffee_shop",), "пицц": ("pizza",), "pizza": ("pizza",),
}


def expand_keywords(keywords: str | None) -> list[str]:
    words = [w.lower() for w in (keywords or "").split() if len(w) > 2]
    out = list(words)
    for w in words:
        for stem, tags in CUISINE_SYNONYMS.items():
            if w.startswith(stem) or stem.startswith(w):
                out += [t for t in tags if t not in out]
    return out


def to_dicts(places: list[Place], origin: tuple[float, float] | None = None) -> list[dict]:
    return [p.brief(origin) for p in places]


def as_dict(p: Place) -> dict:
    return asdict(p)
