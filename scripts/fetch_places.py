"""Build data/places.json from OpenStreetMap (Overpass API).

Run once (or when you want fresh data):  python scripts/fetch_places.py
Data © OpenStreetMap contributors, ODbL.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "places.json"
OVERPASS = "https://overpass-api.de/api/interpreter"
# south, west, north, east — city + Medeu/Shymbulak in the foothills
BBOX = "43.10,76.75,43.40,77.12"

SELECTORS = {
    'tourism="museum"': "museum",
    'tourism="gallery"': "gallery",
    'tourism="attraction"': "attraction",
    'tourism="viewpoint"': "viewpoint",
    'tourism="theme_park"': "theme_park",
    'tourism="zoo"': "zoo",
    'leisure="park"': "park",
    'leisure="garden"': "park",
    'amenity="theatre"': "theatre",
    'amenity="restaurant"': "restaurant",
    'amenity="cafe"': "cafe",
    'amenity="marketplace"': "market",
    'shop="mall"': "mall",
    'historic="monument"': "monument",
    'historic="memorial"': "monument",
    'amenity="place_of_worship"["building"~"cathedral|mosque|church"]': "religious",
}
# restaurants/cafes are numerous: keep only ones with opening hours
NEEDS_HOURS = {"restaurant", "cafe"}


def build_query() -> str:
    parts = []
    for sel in SELECTORS:
        for kind in ("node", "way"):
            parts.append(f'{kind}[{sel}]["name"]({BBOX});')
    return f"[out:json][timeout:120];({''.join(parts)});out center tags;"


def category_of(tags: dict) -> str | None:
    """First matching selector wins (same order as SELECTORS)."""
    for sel, cat in SELECTORS.items():
        key, value = sel.split("[")[0].split("=")
        if tags.get(key) != value.strip('"'):
            continue
        if cat == "religious" and tags.get("building") not in ("cathedral", "mosque", "church"):
            continue
        return cat
    return None


def convert(el: dict) -> dict | None:
    tags = el.get("tags", {})
    cat = category_of(tags)
    if not cat:
        return None
    if cat in NEEDS_HOURS and "opening_hours" not in tags:
        return None
    lat = el.get("lat") or el.get("center", {}).get("lat")
    lon = el.get("lon") or el.get("center", {}).get("lon")
    if lat is None or lon is None:
        return None
    osm_id = f"{el['type']}/{el['id']}"
    return {
        "id": osm_id,
        "name": tags.get("name"),
        "name_en": tags.get("name:en"),
        "category": cat,
        "lat": round(lat, 6),
        "lon": round(lon, 6),
        "opening_hours": tags.get("opening_hours"),
        "website": tags.get("website") or tags.get("contact:website"),
        "cuisine": tags.get("cuisine"),
        "source_url": f"https://www.openstreetmap.org/{osm_id}",
    }


def main() -> int:
    print("Querying Overpass…", file=sys.stderr)
    r = httpx.post(OVERPASS, data={"data": build_query()}, timeout=180,
                   headers={"User-Agent": "almaty-guide-student-project/0.1"})
    r.raise_for_status()
    seen: set[tuple[str, int, int]] = set()
    places = []
    for el in r.json()["elements"]:
        p = convert(el)
        if not p:
            continue
        key = (p["name"].lower(), round(p["lat"] * 1000), round(p["lon"] * 1000))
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
