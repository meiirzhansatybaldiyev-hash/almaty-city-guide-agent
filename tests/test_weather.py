from datetime import date

import httpx
import pytest

import guide.weather as W

DAY = date(2026, 12, 19)
TODAY = date(2026, 12, 18)


@pytest.fixture(autouse=True)
def _no_cache():
    W._cache.clear()


def _om(temp):
    hours = [f"2026-12-19T{h:02d}:00" for h in range(24)]
    return {"hourly": {"time": hours, "temperature_2m": [temp] * 24, "precipitation_probability": [20] * 24},
            "daily": {"sunset": ["2026-12-19T16:46"]}}


def _met(temp, mm):
    # hourly from 03:00 UTC (= 08:00 Almaty)
    series = [{"time": f"2026-12-19T{h:02d}:00:00Z",
               "data": {"instant": {"details": {"air_temperature": temp}},
                        "next_1_hours": {"details": {"precipitation_amount": mm}}}} for h in range(2, 19)]
    return {"properties": {"timeseries": series}}


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_open_meteo_city_and_mountains_in_one_request():
    calls = []

    def handler(req):
        calls.append(req.url.host)
        return httpx.Response(200, json=[_om(-1), _om(-9)])

    w = W.get_weather(DAY, TODAY, _client(handler))
    assert w["kind"] == "forecast" and w["source"] == "Open-Meteo" and w["sunset"] == "16:46"
    assert w["max_temp_c"] == -1 and w["mountains"]["max_temp_c"] == -9
    assert [x["hour"] for x in w["hourly"]] == list(range(8, 23))
    W.get_weather(DAY, TODAY, _client(handler))  # second call comes from the cache
    assert calls == ["api.open-meteo.com"]


def test_falls_back_to_met_norway_and_says_why():
    def handler(req):
        if req.url.host == "api.open-meteo.com":
            return httpx.Response(429, json={"reason": "limit"})
        assert "almaty-city-guide-agent" in req.headers["user-agent"]
        cold = float(req.url.params["lat"]) < 43.2
        return httpx.Response(200, json=_met(-10 if cold else 0, 0.6 if cold else 0))

    w = W.get_weather(DAY, TODAY, _client(handler))
    assert w["source"] == "MET Norway" and "Open-Meteo: HTTP 429" in w["note"]
    assert w["hourly"][0] == {"hour": 8, "temp_c": 0, "rain_probability": 10}
    assert w["mountains"]["min_temp_c"] == -10 and w["mountains"]["rain_probability_max"] == 80


def test_all_sources_down_gives_climate_with_reason():
    w = W.get_weather(DAY, TODAY, _client(lambda req: httpx.Response(503)))
    assert w["kind"] == "climate_average" and "HTTP 503" in w["note"]


def test_far_date_is_climate_without_requests():
    w = W.get_weather(date(2027, 3, 1), TODAY, _client(lambda req: 1 / 0))
    assert w["kind"] == "climate_average"


def test_mountain_stop_uses_mountain_rain():
    weather = {"kind": "forecast", "hourly": [{"hour": h, "temp_c": 0, "rain_probability": 0} for h in range(8, 23)],
               "mountains": {"hourly": [{"hour": h, "temp_c": -8, "rain_probability": 90} for h in range(8, 23)]}}
    assert W.rain_probability_at(weather, 12) == 0
    assert W.rain_probability_at(weather, 12, mountain=True) == 90
    assert W.rain_probability_at({"hourly": weather["hourly"]}, 12, mountain=True) == 0  # no mountain block
