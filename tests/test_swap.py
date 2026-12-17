from datetime import date

from guide.models import Itinerary, TripRequest
from guide.places import Place
from guide.swap import rebuild, swap


def _p(pid, cat, lat, lon, hours="Mo-Su 09:00-22:00"):
    return Place(pid, pid, cat, lat, lon, hours, f"https://osm.org/{pid}", cost_kzt=1000, duration_min=60)


CORPUS = {p.id: p for p in [
    _p("a", "museum", 43.25, 76.94), _p("b", "cafe", 43.26, 76.95), _p("c", "park", 43.27, 76.96),
    _p("b2", "cafe", 43.261, 76.951), _p("b3", "cafe", 43.40, 77.20), _p("b4", "cafe", 43.2605, 76.9505, "Mo-Su 18:00-23:00"),
]}
REQ = TripRequest(text="x", date=date(2026, 12, 19), transport=["walk", "taxi"])


def _it():
    return Itinerary(title="t", summary="s", stops=[
        {"place_id": "a", "name": "a", "arrive": "10:00", "leave": "11:00", "source_url": "https://x"},
        {"place_id": "b", "name": "b", "arrive": "11:30", "leave": "12:30", "travel_mode": "walk", "source_url": "https://x"},
        {"place_id": "c", "name": "c", "arrive": "13:00", "leave": "14:00", "travel_mode": "walk", "source_url": "https://x"},
    ])


def test_swap_picks_close_open_place_of_same_category():
    it, report = swap(_it(), 1, REQ, CORPUS, {"hourly": []})
    # b4 is closer but closed at noon, b3 is far away
    assert it.stops[1].place_id == "b2" and report.ok
    assert it.stops[0] == _it().stops[0]


def test_swap_skip_and_no_candidates():
    it, _ = swap(_it(), 1, REQ, CORPUS, {"hourly": []}, skip={"b2"})
    assert it.stops[1].place_id in ("b3", "b4")
    assert swap(_it(), 0, REQ, CORPUS, {"hourly": []}) is None  # no other museum


def test_rebuild_moves_later_stops_when_travel_is_longer():
    it = rebuild(_it(), 1, CORPUS["b3"], REQ, CORPUS)  # far away: needs a taxi and more time
    assert it.stops[1].travel_mode == "taxi" and it.stops[1].arrive > "11:30"
    assert it.stops[2].arrive >= it.stops[1].leave


def test_swap_prefers_kid_places_on_a_kids_trip():
    corpus = {**CORPUS, "b5": Place("b5", "b5", "cafe", 43.30, 77.00, "Mo-Su 09:00-22:00", "https://osm.org/b5",
                                    kid_friendly=True)}
    it, _ = swap(_it(), 1, REQ.model_copy(update={"with_kids": True}), corpus, {"hourly": []})
    assert it.stops[1].place_id == "b5"
