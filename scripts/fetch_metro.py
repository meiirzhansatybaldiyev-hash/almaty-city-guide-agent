"""Build data/metro.json: Almaty metro stations in line order, from OpenStreetMap.

    python scripts/fetch_metro.py

Uses the subway route relation, so the stations come in the order the train visits them.
Data © OpenStreetMap contributors, ODbL.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_places import BBOX, query_overpass  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "data" / "metro.json"

QUERY = f"""[out:json][timeout:120];
relation["route"="subway"]({BBOX});
out body;
>;
out body;
"""


def main() -> int:
    elements = query_overpass(QUERY)
    nodes = {e["id"]: e for e in elements if e["type"] == "node"}
    routes = [e for e in elements if e["type"] == "relation"]
    if not routes:
        print("No subway route found", file=sys.stderr)
        return 1
    # one direction is enough: the relation with the most stops
    route = max(routes, key=lambda r: sum(m["role"].startswith("stop") for m in r["members"]))
    stations, seen = [], set()
    for m in route["members"]:
        if m["type"] != "node" or not m["role"].startswith("stop") or m["ref"] not in nodes:
            continue
        n = nodes[m["ref"]]
        t = n.get("tags", {})
        name = t.get("name:ru") or t.get("name")
        if not name or name in seen:
            continue
        seen.add(name)
        stations.append({"name": name, "name_en": t.get("name:en", ""), "name_kk": t.get("name:kk", ""),
                         "lat": n["lat"], "lon": n["lon"], "osm": f"node/{n['id']}"})
    OUT.write_text(json.dumps({"line": route["tags"].get("name", "Almaty Metro"),
                               "source": f"https://www.openstreetmap.org/relation/{route['id']}",
                               "stations": stations}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Wrote {len(stations)} stations to {OUT}", file=sys.stderr)
    for s in stations:
        print(" ", s["name"], file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
