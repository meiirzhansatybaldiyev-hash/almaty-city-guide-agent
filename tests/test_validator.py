from dataclasses import replace
from datetime import time

from guide.models import Itinerary, Stop, TripRequest
from guide.validator import CRITERIA, validate
from tests.fakes import MONDAY, SATURDAY, corpus, dry_weather, rainy_afternoon

U = "https://www.openstreetmap.org/node/"


def good_plan() -> Itinerary:
    return Itinerary(title="t", summary="s", stops=[
        Stop(place_id="node/1", name="Центральный государственный музей", arrive="10:00", leave="12:00", source_url=U + "1"),
        Stop(place_id="node/2", name="Кафе Жибек", arrive="12:15", leave="13:30", travel_mode="walk", travel_min=5, source_url=U + "2"),
        Stop(place_id="node/4", name="Кок-Тобе", arrive="14:00", leave="16:00", travel_mode="taxi", travel_min=13, source_url=U + "4"),
    ])


def req(**kw) -> TripRequest:
    base = dict(text="x", date=SATURDAY, start_time=time(10), end_time=time(20),
                budget_kzt=20000, interests=["museums", "food"])
    return TripRequest(**{**base, **kw})


def test_good_plan_passes_everything():
    r = validate(good_plan(), req(), corpus(), dry_weather(SATURDAY))
    assert r.errors == [], r.errors
    assert set(r.checks) == set(CRITERIA) and r.score == 1.0


def test_closed_on_monday():
    r = validate(good_plan(), req(date=MONDAY), corpus(), dry_weather(MONDAY))
    assert r.checks["open"] is False
    assert any("closed" in e for e in r.errors)


def test_hallucinated_place_fails_grounding():
    plan = good_plan()
    plan.stops[1] = Stop(name="Несуществующий ресторан", arrive="12:15", leave="13:30", source_url="https://x")
    r = validate(plan, req(), corpus(), dry_weather(SATURDAY))
    assert r.checks["grounded"] is False


def test_baseline_names_resolve_without_ids():
    plan = good_plan()
    for s in plan.stops:
        s.place_id = None
    assert validate(plan, req(), corpus(), dry_weather(SATURDAY)).checks["grounded"] is True


def test_impossible_transfer():
    plan = good_plan()
    plan.stops[2].arrive = "13:31"  # 13 min taxi needed
    r = validate(plan, req(), corpus(), dry_weather(SATURDAY))
    assert r.checks["feasible"] is False


def test_budget_uses_our_estimates():
    r = validate(good_plan(), req(budget_kzt=5000), corpus(), dry_weather(SATURDAY))
    assert r.checks["budget"] is False and r.computed_cost_kzt > 5000


def test_outdoor_in_rain():
    r = validate(good_plan(), req(), corpus(), rainy_afternoon(SATURDAY))
    assert r.checks["weather"] is False  # Кок-Тобе at 14:00, 90% rain


def test_interest_not_covered_and_time_window():
    r = validate(good_plan(), req(interests=["kids"], end_time=time(15)), corpus(), dry_weather(SATURDAY))
    assert r.checks["interests"] is False and r.checks["time_window"] is False


def test_walk_only_rejects_taxi():
    r = validate(good_plan(), req(transport="walk"), corpus(), dry_weather(SATURDAY))
    assert r.checks["feasible"] is False


def test_baseline_names_written_differently_still_resolve():
    from guide.places import Place
    from guide.validator import resolve

    c = corpus()
    c["way/7"] = Place("way/7", "Музей Народных Музыкальных Инструментов им. Ыкыласа", "museum",
                       43.26, 76.96, None, U + "7")
    assert resolve(None, "Центральный государственный музей", c).id == "node/1"
    assert resolve(None, "Кафе Жибек (обед, казахская кухня)", c).id == "node/2"
    assert resolve(None, "Музей казахских народных музыкальных инструментов им. Ыхласа", c).id == "way/7"
    # a vague description must not match a random place
    assert resolve(None, "Кофейня рядом с парком", c) is None
    assert resolve(None, "Выдуманный ресторан", c) is None


def test_house_museum_does_not_match_a_monument_of_the_same_person():
    from guide.places import Place
    from guide.validator import resolve

    c = corpus()
    c["node/8"] = Place("node/8", "Мухтар Ауэзов", "monument", 43.25, 76.95, None, U + "8")
    assert resolve(None, "Дом-музей Мухтара Ауэзова", c) is None



def test_brand_names_are_not_stemmed():
    from guide.places import Place
    from guide.validator import resolve

    c = corpus()
    c["node/9"] = Place("node/9", "Coffeeroom", "cafe", 43.24, 76.95, None, U + "9")
    assert resolve(None, "Coffeedelia", c) is None
    assert resolve(None, "Coffeeroom (кофе с собой)", c).id == "node/9"


def test_mode_not_allowed_by_user_is_an_error_and_cost_uses_the_mode():
    from datetime import date

    plan = good_plan()
    plan.stops[2].travel_mode = "metro"  # Кафе Жибек → Кок-Тобе: no metro there
    r = validate(plan, req(transport=["walk", "metro"]), corpus(), dry_weather(SATURDAY))
    assert not r.checks["feasible"] and any("by metro" in e for e in r.errors)
    plan.stops[2].travel_mode = "taxi"
    r = validate(plan, req(transport=["walk", "bus"]), corpus(), dry_weather(SATURDAY))
    assert any("not allowed by the user" in e for e in r.errors)


def test_legacy_transport_values_still_work():
    assert req(transport="any").transport == ["walk", "bus", "metro", "taxi"]
    assert req(transport="walk").walk_only


def test_kids_interest_needs_a_kid_place():
    c = corpus()
    r = validate(good_plan(), req(interests=["kids"]), c, dry_weather(SATURDAY))
    assert r.checks["interests"] is False  # museum, cafe, Kok-Tobe: none is a kid place
    c = {**c, "node/4": replace(c["node/4"], kid_friendly=True)}  # as curated.json marks the real Kok-Tobe
    r = validate(good_plan(), req(interests=["kids"]), c, dry_weather(SATURDAY))
    assert r.checks["interests"] is True


def test_curated_indoor_kid_places():
    from guide.places import default_corpus

    kid = {p.name: p for p in default_corpus().values() if p.name in ("Дельфинарий", "Музей Мороженого")}
    assert len(kid) == 2 and all(p.indoor and p.kid_friendly for p in kid.values())


def test_sport_and_universities_interests_need_their_places():
    r = validate(good_plan(), req(interests=["sport", "universities"]), corpus(), dry_weather(SATURDAY))
    assert r.checks["interests"] is False and "sport" in r.errors[-1] and "universities" in r.errors[-1]


def test_mountain_stop_checked_with_mountain_weather():
    plan = Itinerary(title="t", summary="s", stops=[
        Stop(place_id="node/1", name="Центральный государственный музей", arrive="10:00", leave="12:00", source_url=U + "1"),
        Stop(place_id="node/5", name="Медеу", arrive="13:00", leave="15:00", travel_mode="taxi", travel_min=30, source_url=U + "5"),
        Stop(place_id="node/2", name="Кафе Жибек", arrive="16:00", leave="17:00", travel_mode="taxi", travel_min=30, source_url=U + "2"),
    ])
    snow_up_high = {**dry_weather(SATURDAY),
                    "mountains": {"hourly": [{"hour": h, "temp_c": -8, "rain_probability": 85} for h in range(8, 23)]}}
    assert validate(plan, req(budget_kzt=None), corpus(), dry_weather(SATURDAY)).checks["weather"] is True
    r = validate(plan, req(budget_kzt=None), corpus(), snow_up_high)
    assert r.checks["weather"] is False and "Медеу" in " ".join(r.errors)
