"""FastAPI server:  uvicorn guide.app:app --reload  → http://127.0.0.1:8000

Endpoints
  POST /api/plan            → the whole result as JSON (simple, used by tests and scripts)
  POST /api/plan/stream     → NDJSON: one line per agent step, then {"type": "result", ...}
  GET  /manifest.webmanifest, /sw.js → PWA (installable on a phone)

  POST /api/shift           → move the whole day earlier/later and re-check it (no LLM call)
  POST /api/swap            → replace one stop with a similar place nearby (no LLM call)
  GET  /api/demo            → ready-made example plans (data/demo.json) for when the API is down

Public deployment: set GUIDE_ACCESS_CODE to require a code, and GUIDE_RATE_LIMIT (plans per
IP per hour, default 20) so a public link cannot spend the API key without limit.
GUIDE_BACKUP_MODELS (comma-separated) are tried in order when the main model's quota is used up.
Identical requests are answered from an in-memory cache for GUIDE_CACHE_HOURS (default 6).
"""

from __future__ import annotations

import hashlib
import json
import os
import queue
import threading
import time
from datetime import time as dt_time
from collections import Counter, defaultdict, deque
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import validator
from .agent import DEFAULT_MODEL, plan_day
from .models import Itinerary, TripRequest, hhmm_to_time, minutes
from .places import default_corpus
from .swap import swap
from .weather import get_weather

load_dotenv()
STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Almaty City Guide Agent")
app.mount("/static", StaticFiles(directory=STATIC), name="static")

_hits: dict[str, deque] = defaultdict(deque)
_cache: dict[str, tuple[float, dict]] = {}  # request hash → (time, result json)
CACHE_MAX = 100
DEMO = Path(__file__).parent.parent / "data" / "demo.json"


class Edit(BaseModel):
    itinerary: Itinerary
    stop_index: int  # 1-based
    wish: str = ""


class PlanBody(BaseModel):
    request: TripRequest
    critic: bool = False
    edit: Edit | None = None


class ShiftBody(BaseModel):
    request: TripRequest
    itinerary: Itinerary
    minutes: int  # + later, - earlier


class SwapBody(BaseModel):
    request: TripRequest
    itinerary: Itinerary
    stop_index: int  # 1-based
    skip: list[str] = []


@app.get("/")
def index() -> FileResponse:
    # no-cache: a phone must not keep an old page that no longer matches the current app.js
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/manifest.webmanifest")
def manifest() -> FileResponse:
    return FileResponse(STATIC / "manifest.webmanifest", media_type="application/manifest+json")


@app.get("/sw.js")
def service_worker() -> FileResponse:
    # served from the root so the worker's scope is the whole site
    return FileResponse(STATIC / "sw.js", media_type="text/javascript",
                        headers={"Cache-Control": "no-cache"})


@app.get("/api/config")
def config() -> dict:
    return {"access_code": bool(os.getenv("GUIDE_ACCESS_CODE"))}


def _guard(request: Request, code: str | None) -> None:
    need = os.getenv("GUIDE_ACCESS_CODE")
    if need and code != need:
        raise HTTPException(401, "Нужен код доступа / access code required.")
    limit = int(os.getenv("GUIDE_RATE_LIMIT", "20"))
    ip = request.client.host if request.client else "?"
    now, hits = time.time(), _hits[ip]
    while hits and now - hits[0] > 3600:
        hits.popleft()
    if len(hits) >= limit:
        raise HTTPException(429, "Слишком много запросов, попробуйте через час.")
    hits.append(now)


def _error(exc: Exception) -> tuple[int, str] | None:
    """Map API errors to an HTTP status and a short message. None = not an API error."""
    import anthropic

    from .gemini_client import GeminiError

    if isinstance(exc, anthropic.AuthenticationError):
        return 503, "ANTHROPIC_API_KEY is invalid. Check your .env file."
    if isinstance(exc, TypeError) and "authentication" in str(exc):  # SDK: no credentials
        return 503, "No ANTHROPIC_API_KEY. Copy .env.example to .env and add your key."
    if isinstance(exc, anthropic.RateLimitError):
        return 429, "Claude API rate limit reached. Try again in a minute."
    if isinstance(exc, GeminiError):
        if exc.status_code == 429 and "per day" in exc.message.lower():
            return 429, ("Дневной лимит бесплатного Gemini исчерпан. Попробуйте завтра или "
                         "используйте другую модель / ключ. (Daily free Gemini quota used up.)")
        code = 429 if exc.status_code == 429 else 503 if exc.status_code == 401 else 502
        return code, f"Gemini API error: {exc.message}"
    if isinstance(exc, anthropic.APIError):
        return 502, f"Claude API error: {exc}"
    return None


def _result_json(res) -> dict:
    return _with_places(res.to_dict(), res.itinerary)


def _with_places(out: dict, it: Itinerary) -> dict:
    corpus = default_corpus()
    stops = it.stops
    out["points"] = [  # coordinates for the map
        {"name": s.name, "lat": corpus[s.place_id].lat, "lon": corpus[s.place_id].lon}
        for s in stops if s.place_id in corpus
    ]
    # per-stop extras for the UI: coordinates, indoor flag, category
    out["places"] = [
        {"lat": p.lat, "lon": p.lon, "category": p.category, "indoor": p.indoor}
        if (p := corpus.get(s.place_id or "")) else None
        for s in stops
    ]
    return out


def models() -> list[str]:
    """Main model, then backups for when its daily quota is used up."""
    main = os.getenv("GUIDE_MODEL", DEFAULT_MODEL)
    backups = [m.strip() for m in os.getenv("GUIDE_BACKUP_MODELS", "").split(",") if m.strip()]
    return [main, *[m for m in backups if m != main]]


def _quota_or_overload(exc: Exception) -> bool:
    """Errors where another model may still work: quota used up, model overloaded or missing."""
    from .gemini_client import GeminiError

    status = getattr(exc, "status_code", None)
    return isinstance(exc, GeminiError) and status in (404, 429, 500, 503) or status in (429, 529)


def failure_summary(model: str, res) -> str:
    """One log line on why the agent gave no plan: model, turns and how often it called each tool."""
    calls = Counter(t["tool"] for t in res.trace)
    errors = sum(1 for t in res.trace if t.get("is_error"))
    tools = ", ".join(f"{name}×{n}" for name, n in calls.most_common()) or "no tool calls"
    return f"model={model} turns={res.turns} error={res.error!r} tools: {tools}; tool errors: {errors}"


def plan_with_backups(body: PlanBody, emit) -> dict:
    """Runs the agent; on quota/overload errors tries the next model. Returns result json."""
    names = models()
    for i, model in enumerate(names):
        try:
            res = plan_day(body.request, critic=body.critic, on_event=emit, edit=_edit_dict(body.edit),
                           model=model)
        except Exception as exc:  # noqa: BLE001
            if i + 1 < len(names) and _quota_or_overload(exc):
                emit({"stage": "backup", "model": names[i + 1]})
                continue
            raise
        if res.itinerary is None:
            print(f"no plan: {failure_summary(model, res)}", flush=True)  # read it in the Render log
            raise RuntimeError(res.error or "No plan")
        out = _result_json(res)
        out["model"] = model
        return out
    raise RuntimeError("No model")


def cache_key(body: PlanBody) -> str | None:
    if body.edit:  # edits depend on the user's wish and the old plan: not worth caching
        return None
    raw = json.dumps([body.request.model_dump(mode="json"), body.critic], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def cache_get(key: str | None) -> dict | None:
    hit = _cache.get(key) if key else None
    if hit and time.time() - hit[0] < float(os.getenv("GUIDE_CACHE_HOURS", "6")) * 3600:
        return hit[1]
    return None


def cache_put(key: str | None, result: dict) -> None:
    if not key:
        return
    if len(_cache) >= CACHE_MAX:
        _cache.pop(min(_cache, key=lambda k: _cache[k][0]))
    _cache[key] = (time.time(), result)


def _edit_dict(edit: Edit | None) -> dict | None:
    return edit.model_dump() if edit else None


@app.post("/api/plan")
def api_plan(req: TripRequest, request: Request, critic: bool = False,
             x_access_code: str | None = Header(None)) -> dict:
    """POST /api/plan?critic=true runs the second (critic) agent after the planner."""
    _guard(request, x_access_code)
    body = PlanBody(request=req, critic=critic)
    key = cache_key(body)
    if (hit := cache_get(key)) is not None:
        return {**hit, "cached": True}
    try:
        out = plan_with_backups(body, lambda e: None)
    except RuntimeError as exc:
        raise HTTPException(502, str(exc))
    except Exception as exc:  # noqa: BLE001 — mapped below, re-raised if unknown
        mapped = _error(exc)
        if not mapped:
            raise
        raise HTTPException(*mapped)
    cache_put(key, out)
    return out


@app.post("/api/plan/stream")
def api_plan_stream(body: PlanBody, request: Request,
                    x_access_code: str | None = Header(None)) -> StreamingResponse:
    """Runs the agent in a thread and streams its steps as NDJSON lines."""
    _guard(request, x_access_code)
    q: queue.Queue = queue.Queue()
    key = cache_key(body)

    def work() -> None:
        if (hit := cache_get(key)) is not None:
            q.put({"type": "step", "stage": "cached"})
            q.put({"type": "result", **hit, "cached": True})
            q.put(None)
            return
        try:
            out = plan_with_backups(body, lambda e: q.put({"type": "step", **e}))
            cache_put(key, out)
            q.put({"type": "result", **out})
        except RuntimeError as exc:
            print(f"plan error (critic={body.critic}): {exc}", flush=True)  # visible in the Render log
            q.put({"type": "error", "status": 502, "detail": str(exc)})
        except Exception as exc:  # noqa: BLE001
            status, detail = _error(exc) or (500, f"{type(exc).__name__}: {exc}")
            print(f"plan error (critic={body.critic}): {status} {detail}", flush=True)
            q.put({"type": "error", "status": status, "detail": detail})
        q.put(None)

    threading.Thread(target=work, daemon=True).start()

    def lines():
        while (item := q.get()) is not None:
            yield json.dumps(item, ensure_ascii=False, default=str) + "\n"

    return StreamingResponse(lines(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.get("/api/demo")
def demo() -> list:
    """Example plans made in advance (scripts/make_demo.py), shown when the live agent can't run."""
    return json.loads(DEMO.read_text(encoding="utf-8")) if DEMO.exists() else []


def _shift(hhmm: str | dt_time, delta: int) -> str:
    m = (minutes(hhmm) if isinstance(hhmm, dt_time) else minutes(hhmm_to_time(hhmm))) + delta
    if not 0 <= m < 24 * 60:
        raise HTTPException(400, "Сдвиг выходит за пределы дня / shift leaves the day.")
    return f"{m // 60:02d}:{m % 60:02d}"


@app.post("/api/shift")
def api_shift(body: ShiftBody) -> dict:
    """Moves every stop (and the day window) by N minutes and re-runs the validator.
    No LLM call, so no access code: opening hours and weather are checked again for the new times."""
    if abs(body.minutes) > 6 * 60:
        raise HTTPException(400, "Too big a shift.")
    req = body.request.model_copy(update={
        "start_time": hhmm_to_time(_shift(body.request.start_time, body.minutes)),
        "end_time": hhmm_to_time(_shift(body.request.end_time, body.minutes))})
    stops = [s.model_copy(update={"arrive": _shift(s.arrive, body.minutes), "leave": _shift(s.leave, body.minutes)})
             for s in body.itinerary.stops]
    it = body.itinerary.model_copy(update={"stops": stops})
    weather = _weather_or_empty(req.date)
    report = validator.validate(it, req, default_corpus(), weather)
    out = {"itinerary": it.model_dump(), "report": report.to_dict(), "weather": weather}
    return {**_with_places(out, it), "request": req.model_dump(mode="json")}


def _weather_or_empty(day) -> dict:
    try:
        return get_weather(day)
    except Exception:  # noqa: BLE001 — weather is optional for the re-check
        return {"hourly": []}


@app.post("/api/swap")
def api_swap(body: SwapBody) -> dict:
    """Replaces one stop with a similar place nearby (guide/swap.py) and re-checks the plan.
    No LLM call, so no access code. `skip` = place ids the user already swapped away."""
    n = len(body.itinerary.stops)
    if not 1 <= body.stop_index <= n:
        raise HTTPException(400, "Bad stop_index.")
    weather = _weather_or_empty(body.request.date)
    found = swap(body.itinerary, body.stop_index - 1, body.request, default_corpus(), weather,
                 set(body.skip))
    if found is None:
        raise HTTPException(404, "Похожих мест не нашлось / no similar place found.")
    it, report = found
    out = {"itinerary": it.model_dump(), "report": report.to_dict(), "weather": weather}
    return {**_with_places(out, it), "request": body.request.model_dump(mode="json")}
