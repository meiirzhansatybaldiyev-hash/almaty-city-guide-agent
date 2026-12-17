"""Weather for one day in Almaty: a forecast for the city and for the mountains, or climate averages.

Sources, in order: Open-Meteo (twice), then MET Norway (api.met.no) as a backup. Both are free and
need no key. A forecast is kept in memory for an hour, so one plan (agent, validator, the critic)
and the plans after it make one request, not many. If every source fails, monthly climate
averages are used and the note says why (e.g. "Open-Meteo: HTTP 429").

The mountains (Medeu, Shymbulak, Big Almaty Lake) are 1–2 km higher than the city and colder, so
the result has a second block, "mountains", measured at Shymbulak; the validator uses it for stops
in the mountain zone (geo.in_mountains).
"""

from __future__ import annotations

import time
from datetime import date, datetime, timedelta

import httpx

ALMATY = (43.238, 76.946)
MOUNTAINS = (43.128, 77.080)  # Shymbulak base, ~2200 m
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
MET_URL = "https://api.met.no/weatherapi/locationforecast/2.0/compact"
# api.met.no asks every client to identify itself (terms of service)
MET_HEADERS = {"User-Agent": "almaty-city-guide-agent/1.0 github.com/meiirzhansatybaldiyev-hash/almaty-city-guide-agent"}
FORECAST_DAYS = 16
MET_DAYS = 9
UTC_OFFSET = 5  # Almaty, all year
CACHE_SECONDS = 3600
DAY_HOURS = range(8, 23)

_cache: dict[str, tuple[float, dict]] = {}

# Rough monthly climate averages for Almaty (approximate, for planning only).
# (avg daytime high °C, typical chance of a rainy/snowy day %)
CLIMATE = {
    1: (0, 20), 2: (2, 25), 3: (9, 35), 4: (17, 40), 5: (22, 40), 6: (27, 30),
    7: (30, 20), 8: (29, 15), 9: (24, 15), 10: (16, 25), 11: (7, 25), 12: (1, 20),
}

# Approximate sunset in Almaty (local time, UTC+5), middle of each month. Forecasts use the exact time.
SUNSET = {1: "17:20", 2: "17:55", 3: "18:25", 4: "18:55", 5: "19:25", 6: "19:50",
          7: "19:45", 8: "19:15", 9: "18:25", 10: "17:35", 11: "16:55", 12: "16:45"}


def climate_average(day: date) -> dict:
    high, rain = CLIMATE[day.month]
    return {
        "date": day.isoformat(),
        "kind": "climate_average",
        "note": "Date is beyond the 16-day forecast; these are rough monthly averages.",
        "max_temp_c": high,
        "rain_probability_max": rain,
        "sunset": SUNSET[day.month],
        "hourly": [],
        "source_url": "https://en.wikipedia.org/wiki/Almaty#Climate",
    }


def _why(exc: Exception) -> str:
    if isinstance(exc, httpx.HTTPStatusError):
        return f"HTTP {exc.response.status_code}"
    return type(exc).__name__


def _summary(hourly: list[dict]) -> dict:
    temps = [x["temp_c"] for x in hourly]
    return {"max_temp_c": max(temps), "min_temp_c": min(temps),
            "rain_probability_max": max((x["rain_probability"] or 0) for x in hourly), "hourly": hourly}


def _open_meteo(day: date, client: httpx.Client) -> tuple[list, list, str | None]:
    params = {
        "latitude": f"{ALMATY[0]},{MOUNTAINS[0]}",
        "longitude": f"{ALMATY[1]},{MOUNTAINS[1]}",
        "hourly": "temperature_2m,precipitation_probability",
        "daily": "sunset",
        "timezone": "Asia/Almaty",
        "start_date": day.isoformat(),
        "end_date": day.isoformat(),
    }
    r = client.get(FORECAST_URL, params=params)
    r.raise_for_status()
    city, mountains = r.json()  # two locations → a list of two answers

    def hours(j: dict) -> list[dict]:
        h = j["hourly"]
        return [{"hour": int(t[11:13]), "temp_c": temp, "rain_probability": pp}
                for t, temp, pp in zip(h["time"], h["temperature_2m"], h["precipitation_probability"])
                if int(t[11:13]) in DAY_HOURS and temp is not None]

    sunset = (city.get("daily", {}).get("sunset") or [""])[0][11:16] or None
    return hours(city), hours(mountains), sunset


def _met_hours(j: dict, day: date) -> list[dict]:
    """MET Norway gives temperature and precipitation amount (mm), hourly for ~2 days, then
    every 6 hours. Amounts become a rough chance: ≥0.5 mm/h → 80 %, ≥0.1 → 55 %, else 10 %."""
    series = j["properties"]["timeseries"]
    out: dict[int, dict] = {}
    for i, entry in enumerate(series):
        t = datetime.fromisoformat(entry["time"].replace("Z", "+00:00")) + timedelta(hours=UTC_OFFSET)
        nxt = (datetime.fromisoformat(series[i + 1]["time"].replace("Z", "+00:00")) + timedelta(hours=UTC_OFFSET)
               if i + 1 < len(series) else t + timedelta(hours=1))
        data = entry["data"]
        if "next_1_hours" in data:
            mm = data["next_1_hours"]["details"].get("precipitation_amount", 0)
        elif "next_6_hours" in data:
            mm = data["next_6_hours"]["details"].get("precipitation_amount", 0) / 6
        else:
            mm = 0
        prob = 80 if mm >= 0.5 else 55 if mm >= 0.1 else 10
        temp = data["instant"]["details"]["air_temperature"]
        step = t
        while step < nxt:  # fill the hours until the next entry
            if step.date() == day and step.hour in DAY_HOURS:
                out[step.hour] = {"hour": step.hour, "temp_c": temp, "rain_probability": prob}
            step += timedelta(hours=1)
    return [out[h] for h in sorted(out)]


def _met_norway(day: date, client: httpx.Client) -> tuple[list, list, str | None]:
    got = []
    for lat, lon in (ALMATY, MOUNTAINS):
        r = client.get(MET_URL, params={"lat": lat, "lon": lon}, headers=MET_HEADERS)
        r.raise_for_status()
        got.append(_met_hours(r.json(), day))
    return got[0], got[1], None


SOURCES = (("Open-Meteo", _open_meteo, "https://open-meteo.com/"),
           ("Open-Meteo", _open_meteo, "https://open-meteo.com/"),
           ("MET Norway", _met_norway, "https://api.met.no/"))


def get_weather(day: date, today: date | None = None, client: httpx.Client | None = None) -> dict:
    today = today or date.today()
    delta = (day - today).days
    if delta < 0 or delta >= FORECAST_DAYS:
        return climate_average(day)
    hit = _cache.get(day.isoformat())
    if hit and time.time() - hit[0] < CACHE_SECONDS:
        return hit[1]
    c = client or httpx.Client(timeout=12)
    errors = []
    for name, fetch, url in SOURCES:
        if fetch is _met_norway and delta >= MET_DAYS:
            continue
        try:
            city, mountains, sunset = fetch(day, c)
            if not city:
                raise ValueError("no hours for this date")
            break
        except (httpx.HTTPError, KeyError, ValueError, IndexError, TypeError) as exc:
            errors.append(f"{name}: {_why(exc)}")
    else:
        out = climate_average(day)
        out["note"] = f"Forecast unavailable ({'; '.join(errors)}); using climate averages."
        return out
    out = {"date": day.isoformat(), "kind": "forecast", **_summary(city),
           "sunset": sunset or SUNSET[day.month], "source": name, "source_url": url}
    if mountains:
        out["mountains"] = {"place": "Shymbulak (~2200 m)", **_summary(mountains)}
    if errors:
        out["note"] = f"Backup source used ({'; '.join(errors)})."
    _cache[day.isoformat()] = (time.time(), out)
    return out


def rain_probability_at(weather: dict, hour: int, mountain: bool = False) -> int:
    """Rain/snow chance at an hour; for a stop in the mountains the mountain forecast is used."""
    src = weather.get("mountains") if mountain and weather.get("mountains") else weather
    for x in src.get("hourly", []):
        if x["hour"] == hour:
            return x["rain_probability"] or 0
    return weather.get("rain_probability_max", 0) if weather.get("kind") == "climate_average" else 0
