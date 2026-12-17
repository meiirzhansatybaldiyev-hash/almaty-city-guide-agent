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
    long = geo.estimate(c["node/1"].coords, c["node/5"].coords, allowed=["walk", "taxi"])
    assert long.recommended_mode == "taxi" and long.taxi_cost_kzt > geo.TAXI_BASE_KZT


def test_modes_respect_the_users_choice_and_the_season():
    from datetime import date

    centre, medeu = geo.CITY_CENTRE, (43.1573, 77.0590)
    t = geo.estimate(centre, medeu, allowed=["walk", "bus"], day=date(2026, 12, 12))
    assert set(t.options) == {"walk", "bus"} and t.recommended_mode == "bus"
    assert t.options["bus"]["cost_kzt"] == geo.BUS_FARE_KZT
    # scooters: offered for a short ride in summer, never in December
    near = (43.2500, 76.9450)
    assert "scooter" in geo.estimate(centre, near, ["scooter"], date(2026, 6, 1)).options
    assert "scooter" not in geo.estimate(centre, near, ["scooter"], date(2026, 12, 12)).options
    # own car: fuel + parking, cheaper than a taxi
    car = geo.estimate(centre, medeu, ["car"]).options["car"]
    assert car["cost_kzt"] < geo.estimate(centre, medeu, ["taxi"]).options["taxi"]["cost_kzt"]


def test_metro_uses_the_real_line_and_only_near_stations():
    st = geo.metro_stations()
    assert len(st) == 11 and st[0]["name"] == "Райымбек батыра" and st[-1]["name"] == "Бауржан Момышулы"
    a, b = (st[0]["lat"] + 0.002, st[0]["lon"]), (st[-1]["lat"], st[-1]["lon"] + 0.002)
    m = geo.metro_option(a, b)
    assert m and "10 stations" in m["note"] and m["cost_kzt"] == geo.METRO_FARE_KZT
    # Medeu is far from any station: no metro option
    assert geo.metro_option(geo.CITY_CENTRE, (43.1573, 77.0590)) is None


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


def test_kazakh_food_search_finds_regional_cuisine():
    c = places.default_corpus()
    found = places.search(c, categories=["restaurant", "cafe"], keywords="казахская кухня плов", limit=15)
    assert len(found) >= 10
    assert places.expand_keywords("плов")[:3] == ["плов", "regional", "uzbek"]


def test_kid_friendly_ranks_but_keeps_cafes():
    # live bug: with kid_friendly=True cafe search returned 0 and the agent ran out of turns
    from guide import places

    c = places.default_corpus()
    cafes = places.search(c, categories=["restaurant", "cafe"], kid_friendly=True, limit=5)
    assert len(cafes) == 5
    mixed = places.search(c, categories=["zoo", "cafe"], kid_friendly=True, limit=3)
    assert mixed[0].category == "zoo"


def test_mountain_zone():
    from guide.geo import in_mountains
    assert in_mountains(43.157, 77.059)  # Medeu
    assert not in_mountains(43.233, 76.976)  # Kok-Tobe is in the city


def test_university_filter_in_fetch_script():
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("fp", Path(__file__).parents[1] / "scripts" / "fetch_places.py")
    fp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fp)
    assert fp.is_university("Казахский национальный университет имени аль-Фараби")
    assert fp.is_university("Нархоз (университет)") and fp.is_university("Satbayev University")
    assert not fp.is_university("Военный институт сухопутных войск")
    assert not fp.is_university("Институт археологии") and not fp.is_university("Интернет центр")


def test_sport_and_university_places_in_corpus():
    from guide.places import default_corpus
    cats = [p.category for p in default_corpus().values()]
    assert cats.count("sport") > 50 and cats.count("university") >= 10
