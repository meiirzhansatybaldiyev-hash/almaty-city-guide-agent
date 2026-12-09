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
def api_plan(req: TripRequest) -> dict:
    res = plan_day(req)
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
