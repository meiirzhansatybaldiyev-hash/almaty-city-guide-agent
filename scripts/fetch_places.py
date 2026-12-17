"""Build data/places.json from OpenStreetMap (Overpass API).

Run once (or when you want fresh data):  python scripts/fetch_places.py
Add only some categories to the existing file (others stay as they are):
    python scripts/fetch_places.py --only sport,university
Data © OpenStreetMap contributors, ODbL.
"""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "places.json"
MIRRORS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
]
# south, west, north, east — city + Medeu/Shymbulak in the foothills
BBOX = "43.10,76.75,43.40,77.12"

# (OSM key, OSM value, our category); first match wins
SELECTORS = [
    ("tourism", "museum", "museum"),
    ("tourism", "gallery", "gallery"),
    ("tourism", "theme_park", "theme_park"),
    ("tourism", "zoo", "zoo"),
    ("tourism", "viewpoint", "viewpoint"),
    # before "attraction": the Ascension Cathedral is tagged both ways and must count as history
    ("amenity", "place_of_worship", "religious"),
    ("tourism", "attraction", "attraction"),
    ("amenity", "theatre", "theatre"),
    ("amenity", "restaurant", "restaurant"),
    ("amenity", "cafe", "cafe"),
    ("amenity", "marketplace", "market"),
    ("shop", "mall", "mall"),
    ("leisure", "park", "park"),
    ("leisure", "garden", "park"),
    ("historic", "monument", "monument"),
    ("historic", "memorial", "monument"),
    ("leisure", "ice_rink", "attraction"),  # Medeu
    ("aerialway", "station", "attraction"),  # Kok-Tobe / Shymbulak cable cars
    # sport: places to train (added 2026-12-18); after the rows above so nothing old changes category
    ("leisure", "fitness_centre", "sport"),
    ("leisure", "sports_centre", "sport"),
    ("leisure", "swimming_pool", "sport"),
    ("leisure", "stadium", "sport"),
    ("amenity", "university", "university"),
]
RELIGIOUS_BUILDINGS = ("cathedral", "mosque", "church")
# restaurants/cafes are numerous: keep only ones with opening hours
NEEDS_HOURS = {"restaurant", "cafe"}
# Landmarks whose OSM tags don't match any selector (found by probing OSM, see DECISIONS.md)
FORCED = {
    "way/171504564": "attraction",  # Медеу (leisure=sports_centre)
    "way/1254871130": "attraction",  # Шымбулак (landuse=winter_sports)
}


def build_query(only: set[str] | None = None) -> str:
    parts = []
    for key, value, cat in SELECTORS:
        if only and cat not in only:
            continue
        extra = f'["building"~"{"|".join(RELIGIOUS_BUILDINGS)}"]' if cat == "religious" else ""
        for kind in ("node", "way", "relation"):
            parts.append(f'{kind}["{key}"="{value}"]{extra}["name"]({BBOX});')
    by_kind: dict[str, list[str]] = {}
    for osm_id in FORCED:
        kind, num = osm_id.split("/")
        by_kind.setdefault(kind, []).append(num)
    for kind, nums in by_kind.items():
        if only:
            break
        parts.append(f"{kind}(id:{','.join(nums)});")
    return f"[out:json][timeout:120];({''.join(parts)});out center tags;"


def category_of(tags: dict) -> str | None:
    for key, value, cat in SELECTORS:
        if tags.get(key) != value:
            continue
        if cat == "religious" and tags.get("building") not in RELIGIOUS_BUILDINGS:
            continue
        return cat
    return None


# amenity=university in Almaty also tags research institutes, a military institute, a rector's office
# and an internet café: keep real universities / academies only, each name once
UNIVERSITY_NAME = re.compile(r"университет|university|академ|КазГАСА|КИМЭП|Нархоз", re.I)
NOT_UNIVERSITY = re.compile(r"военн|колледж|ректорат|факультет|технопарк", re.I)


def is_university(name: str) -> bool:
    return bool(UNIVERSITY_NAME.search(name)) and not NOT_UNIVERSITY.search(name)


def convert(el: dict) -> dict | None:
    tags = el.get("tags", {})
    cat = FORCED.get(f"{el['type']}/{el['id']}") or category_of(tags)
    if not cat:
        return None
    if cat in NEEDS_HOURS and "opening_hours" not in tags:
        return None
    if cat == "university" and not is_university(tags.get("name:ru") or tags.get("name", "")):
        return None
    lat = el.get("lat") or el.get("center", {}).get("lat")
    lon = el.get("lon") or el.get("center", {}).get("lon")
    if lat is None or lon is None:
        return None
    osm_id = f"{el['type']}/{el['id']}"
    # Many Almaty objects have a Kazakh `name`; show Russian when available, keep all for search
    return {
        "id": osm_id,
        "name": tags.get("name:ru") or tags.get("name"),
        "name_local": tags.get("name"),
        "name_kk": tags.get("name:kk"),
        "name_en": tags.get("name:en"),
        "category": cat,
        "lat": round(lat, 6),
        "lon": round(lon, 6),
        "opening_hours": tags.get("opening_hours"),
        "website": tags.get("website") or tags.get("contact:website"),
        "cuisine": tags.get("cuisine"),
        "source_url": f"https://www.openstreetmap.org/{osm_id}",
    }


def query_overpass(query: str) -> list[dict]:
    """Try each mirror a few times: public Overpass servers often answer 429/502/504 under load."""
    last: Exception | None = None
    for attempt in range(3):
        for url in MIRRORS:
            print(f"Querying {url} (attempt {attempt + 1})…", file=sys.stderr)
            try:
                r = httpx.post(url, data={"data": query}, timeout=180,
                               headers={"User-Agent": "almaty-guide-student-project/0.1"})
                r.raise_for_status()
                return r.json()["elements"]
            except (httpx.HTTPError, ValueError, KeyError) as exc:
                print(f"  failed: {exc}", file=sys.stderr)
                last = exc
        time.sleep(20 * (attempt + 1))
    raise RuntimeError(f"All Overpass mirrors failed: {last}")


def main() -> int:
    only = set(sys.argv[sys.argv.index("--only") + 1].split(",")) if "--only" in sys.argv else None
    elements = query_overpass(build_query(only))
    seen: set[tuple[str, int, int]] = set()
    places = []
    if only:  # keep everything else from the current file
        old = json.loads(OUT.read_text(encoding="utf-8"))
        places = [p for p in old if p["category"] not in only]
        seen = {(p["name"].lower(), round(p["lat"] * 1000), round(p["lon"] * 1000)) for p in places}
    for el in elements:
        p = convert(el)
        if not p or (only and p["category"] not in only):
            continue
        key = (p["name"].lower(), round(p["lat"] * 1000), round(p["lon"] * 1000))
        if p["category"] == "university":
            key = (p["name"].lower(), 0, 0)  # one entry per university, not per building
        if key in seen:  # same place mapped as node and way
            continue
        seen.add(key)
        places.append(p)
    places.sort(key=lambda p: (p["category"], p["name"]))
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(places, ensure_ascii=False, indent=1), encoding="utf-8")
    counts: dict[str, int] = {}
    for p in places:
        counts[p["category"]] = counts.get(p["category"], 0) + 1
    print(f"Wrote {len(places)} places to {OUT}: {counts}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
