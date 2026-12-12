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

- Input: free-text request (RU / EN) + date, time window, budget (KZT), interests, walking-only, with kids.
- The agent (Claude, tool use) calls `get_weather`, `search_places`, `check_open`, `travel`,
  then `submit_itinerary`.
- Optional second agent, the **critic** (`--critic` / "Второе мнение" checkbox): reviews the plan
  like a local guide (meal times, variety, pace, fit to the request) with read-only tools; the
  planner revises once if the critic finds a major issue.
- Optional third agent, **Plan B** (Gemini): suggests a replacement for one stop if it closes, you want
  to go indoors, or you need to spend less. It keeps the original time slot and shows the
  substitute's source, estimated cost and travel times to and from it.
- Output: ordered stops with arrive/leave time, travel mode/time, estimated cost, reason and source;
  total cost; weather note; warnings from the validator; the list of tool calls.

## Setup (clean machine)

Requirements: Python 3.12+. The planner and critic support Claude and Gemini. Plan B uses Gemini.

```
git clone https://github.com/meiirzhansatybaldiyev-hash/almaty-city-guide-agent.git
cd almaty-city-guide-agent
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
copy .env.example .env          # Windows  (cp .env.example .env on macOS / Linux)
```

For the planner and critic, set `ANTHROPIC_API_KEY` in the git-ignored `.env` for Claude,
or set `GEMINI_API_KEY` and `GUIDE_MODEL=gemini-3.5-flash-lite` for Gemini.
For Plan B, set `GEMINI_API_KEY` from [Google AI Studio](https://aistudio.google.com/api-keys)
in the server environment or the git-ignored `.env`. Plan B uses `gemini-3.5-flash-lite`
by default and shares the planner's key when the planner uses Gemini. Set
`GUIDE_BACKUP_MODEL` to use another Gemini model with structured output support.

Windows note: if `python -m venv .venv` fails inside `ensurepip`, the project folder path is too
long (over 260 characters). Clone into a short path such as `C:\dev\almaty-guide`.

## Run

Web app:

```
uvicorn guide.app:app --reload
```

Open http://127.0.0.1:8000.

Generate a route or click **Открыть пример для «Плана Б»** to load the included itinerary.
Choose the stop and reason under **План Б**, then click
**Подобрать замену**. The agent uses OpenStreetMap opening hours and the project's travel and
cost estimates. Check the source before visiting because opening hours can change.
What the page can do: quick-start presets, transport choice (walk, bus, metro, scooter, own car,
taxi), "I'm here now" start point, live list of the agent's steps, weather / sunset chips,
numbered map with a colour per transport mode, 2GIS / route / taxi links per stop, "replace this
stop", saved plans, share link (also to Telegram), dark theme, RU / KZ / EN.

**Install on a phone (PWA).** Open the site over HTTPS (or `localhost`) in Chrome (Android) →
menu → "Add to home screen" / "Install app"; on iPhone Safari → Share → "Add to Home Screen".
It opens full-screen with its own icon; saved plans and shared links work offline.

**Public deployment.** Set `GUIDE_ACCESS_CODE` (users must type it) and `GUIDE_RATE_LIMIT`
(plans per IP per hour, default 20) so a public link cannot spend your API key without limit.
Any host that runs `uvicorn guide.app:app --host 0.0.0.0 --port $PORT` works.

Command line:

```
python -m guide "Музеи и казахская кухня, бюджет небольшой" --budget 15000 --interests museums,food
python -m guide "Один день, горы и вкусная еда" --budget 30000 --interests mountains,food --critic
python -m guide "Музей, прогулка и обед" --budget 20000 --backup-stop 2 --backup-reason rain
python -m guide --backup-input data/backup_example.json --json
python -m guide "Музеи без такси" --transport walk,bus,metro --lang en
```

`--backup-stop` starts at 1. `--backup-reason` accepts `rain`, `closed` (the default), or `budget`.
Use `--backup-input` to run Plan B directly on a saved route. The file uses the same fields as
`POST /api/backup` (`request`, `itinerary`, `stop_index`, and `reason`). With `--json`, the
response includes the checked candidate IDs and the Gemini selection. If no candidate fits,
the original itinerary remains available.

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
calls for the planner, critic and evaluation to the Gemini API. The free tier has
per-minute and per-day limits; the client waits and retries on per-minute limits. Results on a
small free model are weaker than on Claude (see `eval/REPORT.md`).

## Data

- Places: © OpenStreetMap contributors, ODbL — fetched with `python scripts/fetch_places.py`
  into `data/places.json` (committed, so the app runs offline from Overpass).
- Prices and visit durations: `data/curated.json`, hand-written **estimates**, not official prices.
- Weather: Open-Meteo (https://open-meteo.com), free, no key.

## Libraries

anthropic, FastAPI, Uvicorn, Pydantic, httpx, python-dotenv, pytest; Leaflet for the map (CDN).

## Repository map

| Path | What |
|---|---|
| `guide/agent.py` | Agent loop (Claude tool use) + self-correction |
| `guide/critic.py` | Second agent: critic that reviews the plan (read-only tools) |
| `guide/backup.py` | Third agent: checks and picks a replacement for one stop |
| `guide/backup_gemini.py` | Structured candidate selection with Gemini |
| `guide/tools.py` | Tool schemas and their implementation |
| `guide/validator.py` | 9 rubric checks, shared by app and eval |
| `guide/baseline.py` | No-tools baseline |
| `guide/app.py`, `guide/static/` | Web app |
| `eval/` | Test cases and evaluation script |
| `tests/` | Unit tests (offline) |
| `PLAN.md`, `AGENTS.md`, `DECISIONS.md`, `REFLECTION.md`, `agent-logs/` | Course deliverables |
