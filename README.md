# Almaty City Guide Agent

An AI agent that plans **one realistic day in Almaty**: it checks the weather, searches a
database of real places (OpenStreetMap), checks opening hours, estimates travel time and cost,
and returns a timeline with a map, a budget and a source link for every stop.
A deterministic validator re-checks every plan; the agent gets one chance to fix what it finds.

Final project, Narxoz University — course CSS4007, section CSS4007-ENG-5.

**Live demo:** https://almaty-city-guide-agent.onrender.com — installable on a phone (PWA).
Planning needs an access code (ask the team). The free server sleeps when idle: the first
visit can take about a minute.
See `PLAN.md` for the plan and `DECISIONS.md` for decisions.

## Team

| Member | Student ID |
|---|---|
| Satybaldiyev Meyirzhan | S23068506 |
| Zhaksybai Daulet | S23068893 |
| Amantaeva Aruzhan | S23069975 |

The first prototype (Gemini, places hard-coded in the prompt) is kept in
`notebooks/prototype_gemini.ipynb` for history.

## What it does

- Input: free-text request (RU / KZ / EN) + date, time window, budget (KZT), interests, allowed
  transport (walk, bus, metro, scooter, own car, taxi), with kids, start point (geolocation or a
  point on the map). The plan comes back in the chosen language.
- The agent (Claude or Gemini, tool use) calls `get_weather`, `search_places`, `check_open`, `travel`,
  then `submit_itinerary`.
- Optional second agent, the **critic** (`--critic` / "Второе мнение" checkbox): reviews the plan
  like a local guide (meal times, variety, pace, fit to the request) with read-only tools; the
  planner revises once if the critic finds a major issue.
- Output: ordered stops with arrive/leave time, travel mode/time, estimated cost, reason and source;
  total cost; weather note; warnings from the validator; the list of tool calls.

## Setup (clean machine)

Requirements: Python 3.12+, an Anthropic API key (https://console.anthropic.com → API keys).

```
git clone <this repo>
cd almaty-guide
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
copy .env.example .env          # Windows  (cp .env.example .env on macOS / Linux)
```

Put your key into `.env` (`ANTHROPIC_API_KEY=...`). `.env` is git-ignored — never commit it.
Without a key the web page opens but planning answers "No ANTHROPIC_API_KEY".

Windows note: if `python -m venv .venv` fails inside `ensurepip`, the project folder path is too
long (over 260 characters). Clone into a short path such as `C:\dev\almaty-guide`.

## Run

Web app:

```
uvicorn guide.app:app --reload
```

Open http://127.0.0.1:8000.

What the page can do: a start point from precise geolocation or picked on the map, sport and
university stops, weather for the city and the mountains (Open-Meteo, backup MET Norway),
a start screen with quick-start cards, a short form with "more settings",
the plan as a timeline, a phone layout with a bottom bar, transport choice (walk, bus, metro, scooter, own car,
taxi), "I'm here now" start point, live list of the agent's steps, weather / sunset chips,
numbered map with a colour per transport mode, 2GIS / route / taxi links per stop, "replace this
stop" (by the agent, with a wish) or "similar place" (instant, no LLM), "shift the day an hour earlier / later" (re-checked without the LLM), "add to calendar"
(.ics), route links to 2GIS, saved plans (with "clear"), share link (also to Telegram), dark theme, RU / KZ / EN.
The "more settings" line shows the chosen start point ("📍 from you ±25 m", "📍 from the chosen
point", "📍 from the centre").

**Install on a phone (PWA).** Open the site over HTTPS (or `localhost`) in Chrome (Android) →
menu → "Add to home screen" / "Install app"; on iPhone Safari → Share → "Add to Home Screen".
It opens full-screen with its own icon; saved plans and shared links work offline.

**Public deployment.** Set `GUIDE_ACCESS_CODE` (users must type it) and `GUIDE_RATE_LIMIT`
(plans per IP per hour, default 20) so a public link cannot spend your API key without limit.
`GUIDE_BACKUP_MODELS` (e.g. `gemini-3.1-flash-lite`) are tried when the main model's daily quota is
used up; identical requests are served from a cache for `GUIDE_CACHE_HOURS` (default 6). If no
model can answer, the site offers a ready example plan from `data/demo.json`
(`python scripts/make_demo.py` remakes them).
Any host that runs `uvicorn guide.app:app --host 0.0.0.0 --port $PORT` works.

**If something goes wrong on the live site** (free Render plan):

| What you see | Why | What to do |
|---|---|---|
| "Сервер просыпается…" for up to a minute | the free instance sleeps after 15 idle minutes | wait; the page asks again by itself (no model call is spent) |
| "Сервер не ответил, пробую ещё раз…" | a deploy is swapping the server, or the network dropped | wait up to 30 s; then press "↻ Повторить" |
| "Связь с сервером прервалась" with "↻ Повторить" | the connection broke in the middle of a plan | press "↻ Повторить" (this spends one more model run) |
| "Критик не успел ответить…" above the plan | the critic hit the model's quota or timeout | the plan itself passed every check; try the critic later |
| "📍 из центра (геолокация запрещена)" | the browser blocks location for the site | allow it with the icon left of the address, or pick the start on the map |
| Error "429" / "quota" | the Gemini daily quota is used up | the backup model is tried; otherwise "Показать готовый пример" |

The page asks for the location on every visit. A run that still ends without a plan writes one
line to the Render log (`no plan: model=… turns=… tools: …`), and stream errors start with
`plan error`. Before a deploy, check the log for a running `POST /api/plan/stream`: a deploy cuts it.
Open the site a minute before a demo so the free server is awake.

Command line:

```
python -m guide "Музеи и казахская кухня, бюджет небольшой" --budget 15000 --interests museums,food
python -m guide "Один день, горы и вкусная еда" --budget 30000 --interests mountains,food --critic
python -m guide "Музеи без такси" --transport walk,bus,metro --lang en
```

## Tests (offline, no API key needed)

```
python -m pytest -q
```

## Evaluation of the AI feature

```
python eval/run_eval.py --limit 3      # quick run
python eval/run_eval.py                # all 12 cases: agent, agent + critic, two no-tools baselines
python eval/judge.py eval/results/<file>.json agent agent_critic   # blind pairwise quality judge
```

Each plan is scored by `guide/validator.py` on 9 criteria (grounded, open, feasible, time window,
budget, weather, interests, sourced, enough stops). The baselines are the same model in a single
call without tools (with and without our place list). Quality that code cannot check is compared
by a blind pairwise judge. Results go to `eval/results/` and a table is printed.
Latest results: [`eval/REPORT.md`](eval/REPORT.md).

Cost note: one agent plan is ~6–12 model calls. Set `GUIDE_MODEL=claude-haiku-5-5` in `.env` for
cheap development runs.

**Free option: Gemini.** Put `GEMINI_API_KEY=...` (from aistudio.google.com) and
`GUIDE_MODEL=gemini-3.5-flash-lite` in `.env`. `guide/gemini_client.py` translates the same agent
calls to the Gemini API, so everything (app, CLI, critic, eval) runs unchanged. The free tier has
per-minute and per-day limits; the client waits and retries on per-minute limits. Results on a
small free model are weaker than on Claude (see `eval/REPORT.md`).

## Data

- Places: © OpenStreetMap contributors, ODbL — fetched with `python scripts/fetch_places.py`
  into `data/places.json` (committed, so the app runs offline from Overpass).
- Prices and visit durations: `data/curated.json`, hand-written **estimates**, not official prices.
- Weather: Open-Meteo (https://open-meteo.com), free, no key; backup MET Norway (https://api.met.no), free, no key.

## Libraries

anthropic, FastAPI, Uvicorn, Pydantic, httpx, python-dotenv, pytest; Leaflet for the map (CDN).

## Repository map

| Path | What |
|---|---|
| `guide/agent.py` | Agent loop (Claude tool use) + self-correction |
| `guide/critic.py` | Second agent: critic that reviews the plan (read-only tools) |
| `guide/tools.py` | Tool schemas and their implementation |
| `guide/validator.py` | 9 rubric checks, shared by app and eval |
| `guide/baseline.py` | No-tools baseline |
| `guide/gemini_client.py` | Gemini adapter: the same agent calls on Google Gemini (used by the live site) |
| `guide/swap.py` | "Similar place": swap one stop for a nearby one without the LLM |
| `guide/places.py`, `guide/opening_hours.py`, `guide/geo.py`, `guide/weather.py` | Tool implementations: place search, opening hours, travel time and cost, weather |
| `data/` | Places (OSM), metro, hand-written price estimates, example plans |
| `scripts/` | Build the data: places, metro, example plans, app icons |
| `guide/app.py`, `guide/static/` | Web app |
| `eval/` | Test cases and evaluation script |
| `tests/` | Unit tests (offline, no API key) |
| `PLAN.md`, `AGENTS.md`, `DECISIONS.md`, `REFLECTION.md`, `agent-logs/` | Course deliverables |
