"""FastAPI server:  uvicorn guide.app:app --reload  → http://127.0.0.1:8000"""

from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .agent import plan_day
from .models import TripRequest
from .places import default_corpus

load_dotenv()
STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Almaty City Guide Agent")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.post("/api/plan")
def api_plan(req: TripRequest, critic: bool = False) -> dict:
    """POST /api/plan?critic=true runs the second (critic) agent after the planner."""
    import anthropic

    from .gemini_client import GeminiError

    try:
        res = plan_day(req, critic=critic)
    except anthropic.AuthenticationError:
        raise HTTPException(503, "ANTHROPIC_API_KEY is invalid. Check your .env file.")
    except TypeError as exc:  # the SDK raises TypeError when no credentials are configured
        if "authentication" not in str(exc):
            raise
        raise HTTPException(503, "No ANTHROPIC_API_KEY. Copy .env.example to .env and add your key.")
    except anthropic.RateLimitError:
        raise HTTPException(429, "Claude API rate limit reached. Try again in a minute.")
    except GeminiError as exc:
        code = 429 if exc.status_code == 429 else 503 if exc.status_code == 401 else 502
        raise HTTPException(code, f"Gemini API error: {exc.message}")
    except anthropic.APIError as exc:
        raise HTTPException(502, f"Claude API error: {exc}")
    if res.itinerary is None:
        raise HTTPException(502, res.error or "No plan")
    out = res.to_dict()
    corpus = default_corpus()
    # coordinates for the map
    out["points"] = [
        {"name": s.name, "lat": corpus[s.place_id].lat, "lon": corpus[s.place_id].lon}
        for s in res.itinerary.stops if s.place_id in corpus
    ]
    return out
