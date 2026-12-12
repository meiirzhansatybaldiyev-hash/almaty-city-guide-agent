"""FastAPI server:  uvicorn guide.app:app --reload  → http://127.0.0.1:8000

Endpoints
  POST /api/plan            → the whole result as JSON (simple, used by tests and scripts)
  POST /api/plan/stream     → NDJSON: one line per agent step, then {"type": "result", ...}
  GET  /manifest.webmanifest, /sw.js → PWA (installable on a phone)

Public deployment: set GUIDE_ACCESS_CODE to require a code, and GUIDE_RATE_LIMIT (plans per
IP per hour, default 20) so a public link cannot spend the API key without limit.
"""

from __future__ import annotations

import json
import os
import queue
import threading
import time
from collections import defaultdict, deque
from dataclasses import asdict
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .agent import AgentResult, plan_day
from .backup import BackupRequest, find_backup
from .models import Itinerary, TripRequest
from .places import DATA, default_corpus
from .validator import validate

load_dotenv()
STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Almaty City Guide Agent")
app.mount("/static", StaticFiles(directory=STATIC), name="static")

_hits: dict[str, deque] = defaultdict(deque)


class Edit(BaseModel):
    itinerary: Itinerary
    stop_index: int  # 1-based
    wish: str = ""


class PlanBody(BaseModel):
    request: TripRequest
    critic: bool = False
    edit: Edit | None = None


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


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
    out = res.to_dict()
    corpus = default_corpus()
    stops = res.itinerary.stops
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


def _edit_dict(edit: Edit | None) -> dict | None:
    return edit.model_dump() if edit else None


@app.get("/api/backup/example")
def api_backup_example() -> dict:
    """Load a fixed route for trying Plan B independently from the planner."""
    spec = BackupRequest.model_validate_json((DATA / "backup_example.json").read_bytes())
    report = validate(spec.itinerary, spec.request, default_corpus(), {})
    return {
        "request": spec.request.model_dump(mode="json"),
        "stop_index": spec.stop_index,
        "reason": spec.reason,
        "plan": _result_json(AgentResult(spec.itinerary, report)),
    }


@app.post("/api/backup")
def api_backup(spec: BackupRequest, request: Request,
               x_access_code: str | None = Header(None)) -> dict:
    """Find a verified replacement for one stop in a previously generated plan."""
    _guard(request, x_access_code)
    result = find_backup(spec)
    if result.status == "invalid_plan":
        raise HTTPException(422, "Use a stop from a plan with catalogue IDs and valid times.")
    return asdict(result)


@app.post("/api/plan")
def api_plan(req: TripRequest, request: Request, critic: bool = False,
             x_access_code: str | None = Header(None)) -> dict:
    """POST /api/plan?critic=true runs the second (critic) agent after the planner."""
    _guard(request, x_access_code)
    try:
        res = plan_day(req, critic=critic)
    except Exception as exc:  # noqa: BLE001 — mapped below, re-raised if unknown
        mapped = _error(exc)
        if not mapped:
            raise
        raise HTTPException(*mapped)
    if res.itinerary is None:
        raise HTTPException(502, res.error or "No plan")
    return _result_json(res)


@app.post("/api/plan/stream")
def api_plan_stream(body: PlanBody, request: Request,
                    x_access_code: str | None = Header(None)) -> StreamingResponse:
    """Runs the agent in a thread and streams its steps as NDJSON lines."""
    _guard(request, x_access_code)
    q: queue.Queue = queue.Queue()

    def work() -> None:
        try:
            res = plan_day(body.request, critic=body.critic, on_event=lambda e: q.put({"type": "step", **e}),
                           edit=_edit_dict(body.edit))
            if res.itinerary is None:
                q.put({"type": "error", "status": 502, "detail": res.error or "No plan"})
            else:
                q.put({"type": "result", **_result_json(res)})
        except Exception as exc:  # noqa: BLE001
            status, detail = _error(exc) or (500, f"{type(exc).__name__}: {exc}")
            q.put({"type": "error", "status": status, "detail": detail})
        q.put(None)

    threading.Thread(target=work, daemon=True).start()

    def lines():
        while (item := q.get()) is not None:
            yield json.dumps(item, ensure_ascii=False, default=str) + "\n"

    return StreamingResponse(lines(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
