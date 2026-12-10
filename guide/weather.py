"""Weather for one day in Almaty: Open-Meteo forecast, or a climate average for far dates."""

from __future__ import annotations

from datetime import date

import httpx

ALMATY = (43.238, 76.946)
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
FORECAST_DAYS = 16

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


def get_weather(day: date, today: date | None = None, client: httpx.Client | None = None) -> dict:
    today = today or date.today()
    delta = (day - today).days
    if delta < 0 or delta >= FORECAST_DAYS:
        return climate_average(day)
    params = {
        "latitude": ALMATY[0],
        "longitude": ALMATY[1],
        "hourly": "temperature_2m,precipitation_probability,weathercode",
        "daily": "sunset",
        "timezone": "Asia/Almaty",
        "start_date": day.isoformat(),
        "end_date": day.isoformat(),
    }
    try:
        c = client or httpx.Client(timeout=15)
        r = c.get(FORECAST_URL, params=params)
        r.raise_for_status()
        j = r.json()
        h = j["hourly"]
        sunset = (j.get("daily", {}).get("sunset") or [""])[0][11:16] or SUNSET[day.month]
    except (httpx.HTTPError, KeyError) as exc:
        out = climate_average(day)
        out["note"] = f"Forecast unavailable ({type(exc).__name__}); using climate averages."
        return out
    hourly = [
        {"hour": int(t[11:13]), "temp_c": temp, "rain_probability": pp}
        for t, temp, pp in zip(h["time"], h["temperature_2m"], h["precipitation_probability"])
    ]
    day_hours = [x for x in hourly if 8 <= x["hour"] <= 22]
    return {
        "date": day.isoformat(),
        "kind": "forecast",
        "max_temp_c": max(x["temp_c"] for x in day_hours),
        "min_temp_c": min(x["temp_c"] for x in day_hours),
        "rain_probability_max": max((x["rain_probability"] or 0) for x in day_hours),
        "sunset": sunset,
        "hourly": day_hours,
        "source_url": "https://open-meteo.com/",
    }


def rain_probability_at(weather: dict, hour: int) -> int:
    for x in weather.get("hourly", []):
        if x["hour"] == hour:
            return x["rain_probability"] or 0
    return weather.get("rain_probability_max", 0) if weather.get("kind") == "climate_average" else 0
