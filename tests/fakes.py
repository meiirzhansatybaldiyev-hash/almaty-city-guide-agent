"""Offline fakes: a tiny corpus and a scripted Claude client."""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace

from guide.places import Place

MONDAY = date(2026, 12, 14)
SATURDAY = date(2026, 12, 19)


def corpus() -> dict[str, Place]:
    rows = [
        Place("node/1", "Центральный государственный музей", "museum", 43.2380, 76.9500,
              "Tu-Su 10:00-18:00; Mo off", "https://www.openstreetmap.org/node/1",
              cost_kzt=1500, duration_min=120, indoor=True),
        Place("node/2", "Кафе Жибек", "restaurant", 43.2395, 76.9530,
              "Mo-Su 11:00-23:00", "https://www.openstreetmap.org/node/2",
              cost_kzt=7000, duration_min=75, indoor=True),
        Place("node/3", "Парк 28 гвардейцев-панфиловцев", "park", 43.2587, 76.9535,
              "24/7", "https://www.openstreetmap.org/node/3", cost_kzt=0, duration_min=45),
        Place("node/4", "Кок-Тобе", "attraction", 43.2330, 76.9760, "Mo-Su 11:00-00:00",
              "https://www.openstreetmap.org/node/4", cost_kzt=6000, duration_min=120),
        Place("node/5", "Медеу", "attraction", 43.1573, 77.0590, None,
              "https://www.openstreetmap.org/node/5", cost_kzt=3000, duration_min=120),
    ]
    return {p.id: p for p in rows}


def dry_weather(day: date) -> dict:
    return {"date": day.isoformat(), "kind": "forecast", "rain_probability_max": 10,
            "hourly": [{"hour": h, "temp_c": 5, "rain_probability": 10} for h in range(8, 23)]}


def rainy_afternoon(day: date) -> dict:
    return {"date": day.isoformat(), "kind": "forecast", "rain_probability_max": 90,
            "hourly": [{"hour": h, "temp_c": 5, "rain_probability": 90 if h >= 14 else 10}
                       for h in range(8, 23)]}


def tool_use(id_: str, name: str, inp: dict):
    return SimpleNamespace(type="tool_use", id=id_, name=name, input=inp)


def text(t: str):
    return SimpleNamespace(type="text", text=t)


def response(*blocks, stop_reason: str = "tool_use"):
    return SimpleNamespace(content=list(blocks), stop_reason=stop_reason,
                           usage=SimpleNamespace(input_tokens=100, output_tokens=50))


class FakeClient:
    """Returns scripted responses in order and records every request."""

    def __init__(self, responses: list):
        self._responses = list(responses)
        self.requests: list[dict] = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        # copy: the agent mutates the list after the call
        self.requests.append({**kwargs, "messages": list(kwargs["messages"])})
        r = self._responses.pop(0)
        if isinstance(r, Exception):  # scripted failure: quota, timeout
            raise r
        return r
