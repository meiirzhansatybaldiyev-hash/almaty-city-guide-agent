from guide import geo, places
from tests.fakes import corpus


def test_haversine_known_distance():
    # centre → Medeu is roughly 12 km in a straight line
    d = geo.haversine_km(geo.CITY_CENTRE, (43.1573, 77.0590))
    assert 11 < d < 15


def test_short_hop_is_walk_long_is_taxi():
    c = corpus()
    short = geo.estimate(c["node/1"].coords, c["node/2"].coords)
    assert short.recommended_mode == "walk" and short.recommended_cost_kzt == 0
    long = geo.estimate(c["node/1"].coords, c["node/5"].coords)
    assert long.recommended_mode == "taxi" and long.taxi_cost_kzt > geo.TAXI_BASE_KZT


def test_search_filters_and_ranks_known_hours_first():
    c = corpus()
    found = places.search(c, categories=["attraction"])
    assert [p.name for p in found] == ["Кок-Тобе", "Медеу"]  # Медеу has unknown hours
    assert all(p.indoor for p in places.search(c, indoor_only=True))
    assert places.search(c, keywords="кок")[0].id == "node/4"


def test_real_corpus_loads_and_is_enriched():
    c = places.default_corpus()
    assert len(c) > 50
    assert all(p.source_url.startswith("https://www.openstreetmap.org/") for p in c.values())
