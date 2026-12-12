# PLAN — Almaty City Guide Agent

Written before the code. Changes to the plan are recorded in `DECISIONS.md`.

## 1. Problem and user

A visitor (tourist, student from another city, business traveller with a free day) wants a
realistic **one-day plan for Almaty**: which places to visit, in what order, when to arrive,
how to get between them and how much it will cost. Generic "top 10" lists ignore
opening hours, weather, distances and budget, so the plan often fails in practice
(museum closed on Monday, a mountain trip in the rain, 40 minutes of taxi between every stop).

## 2. Product

A local web app. The user writes a request in free text (RU/EN/KZ), optionally fills a form
(date, start/end time, budget in KZT, interests, start point) and gets:

- a timeline of stops with arrival/leave times, travel mode and travel time between them;
- a map with the route;
- the estimated cost per stop and in total;
- the weather for that day and why the plan fits it;
- a source link for every place (OpenStreetMap / official site);
- warnings from an automatic checker (closed place, over budget, tight transfer).

## 3. The AI feature

An **LLM agent with tool use** (Claude API, manual agent loop). The model does not invent
places: it must call tools over our own data and services.

| Tool | What it does | Source |
|---|---|---|
| `get_weather(date)` | hourly temperature / rain probability, or a climate average if the date is too far | Open-Meteo (free, no key) |
| `search_places(...)` | search our corpus by category, keywords, distance, indoor-only | `data/places.json`, built from OpenStreetMap (Overpass API) + `data/curated.json` |
| `check_open(place_id, date, from, to)` | parses the OSM `opening_hours` string | own parser |
| `travel(from, to)` | distance, walking and taxi time, taxi cost estimate | haversine + city speed model |
| `submit_itinerary(...)` | final structured answer (strict JSON schema) | — |

After the agent submits, a **deterministic validator** re-checks the plan. If it finds hard
violations the agent gets them back once and can fix the plan (self-correction step).

**Second agent: the critic** (`guide/critic.py`, optional: `--critic`, or the checkbox in the UI).
Code can check hard rules but not quality. A second Claude agent with *read-only* tools
(`get_weather`, `search_places`, `check_open`, `travel`) reviews the accepted plan as a local
guide would: fit to the request, meal times, variety, pace, suitability for kids, missed
highlights. It returns a structured review (`submit_review`: approve/revise, score 1–10,
issues with suggestions). On "revise" with a major issue, the planner gets the review and
revises the plan once. The revision is kept only if the validator score does not drop.

```
request → planner agent (tools) → validator ─┬─ errors → planner fixes once
                                              └─ ok → critic agent (read-only tools)
                                                        ├─ approve → plan
                                                        └─ revise → planner revises → validator → keep if not worse
```

**Third agent: Plan B** (`guide/backup.py`, available after a plan is generated). The visitor
selects one stop and a reason: closure, rain, or cost. Python builds a shortlist from the
catalogue. It checks the entire visit slot, both adjacent transfers, the day's estimated
budget and the original plan's coverage of selected interests. Gemini receives the shortlist
and selects the option that fits the visitor's free-text request. Python verifies the
selected ID and returns a separate suggestion for the same time slot. A bundled example and the
CLI's saved-route mode allow the third agent to run independently from the planner.

## 4. Evaluation (how we measure that it works)

- `eval/cases.json`: 12+ fixed requests with machine-checkable constraints
  (date, time window, budget, interests, transport, special needs like "rain-proof" or "with kids").
- Rubric, checked automatically by `guide/validator.py`, each item 0/1:
  1. **Grounded** — every stop exists in the corpus (no hallucinated places);
  2. **Open** — every stop is open during the visit (unknown hours = reported separately);
  3. **Feasible timeline** — no overlaps, transfer gap ≥ estimated travel time;
  4. **Within time window**;
  5. **Within budget**;
  6. **Weather-aware** — no outdoor stop when rain probability > 50 %;
  7. **Covers interests** — at least one stop per requested interest;
  8. **Sourced** — every stop has a source URL;
  9. **Enough stops** — at least 3 stops (otherwise an empty plan would pass everything).
- **Baseline**: the same model in one call, no tools, asked for the same JSON.
  We report the rubric score of agent vs baseline per criterion.
- **Planner vs planner + critic**: the rubric cannot see quality, so a blind pairwise judge
  (`eval/judge.py`, a different model) compares the two plans for each case, in both orders;
  a win counts only if it holds in both orders.
- A small human check: 2 group members rate 5 plans each on usefulness 1–5.

## 5. Tech

Python 3.12, FastAPI + one static HTML page with Leaflet (OSM tiles), `anthropic` SDK,
`pydantic`, `httpx`, `pytest`. No database: the corpus is a JSON file built by a script.
Secrets only through `.env` (`ANTHROPIC_API_KEY`), never committed.

## 6. MVP (checkpoint) and stretch goals

MVP:
- corpus of ≥ 150 Almaty places with coordinates and opening hours;
- the 5 tools + agent loop + validator;
- the web page shows timeline + map;
- eval runs on all cases and prints a table.

Stretch:
1. Real routing (OSRM / public transport) instead of the speed model.
2. Multi-turn editing: "swap the museum for something outdoors".
3. Kazakh-language output.

## 7. Milestones

| Week | Goal |
|---|---|
| 1 | Corpus script, opening-hours parser, travel model, tests |
| 2 | Agent loop + tools, CLI `python -m guide "..."` works end to end |
| 3 | Web UI with map; validator + self-correction |
| 4 | Eval set, baseline, report; README from clean machine |
| 5 | Polish, REFLECTION.md, demo video, tag v1.0 |

## 8. Who does what (the team confirms the split)

| Area | Files | Member |
|---|---|---|
| Agent loop, prompts, tool schemas | `guide/agent.py`, `guide/tools.py`, `guide/baseline.py` | Zhaksybai Daulet |
| Data: corpus, curated prices, opening hours, travel model | `scripts/`, `data/`, `guide/places.py`, `guide/opening_hours.py`, `guide/geo.py`, `guide/weather.py` | Satybaldiyev Meyirzhan |
| Second agent (critic), pairwise judge | `guide/critic.py`, `eval/judge.py` | Satybaldiyev Meyirzhan |
| Web UI, validator, evaluation and report | `guide/app.py`, `guide/static/`, `guide/validator.py`, `eval/` | Amantaeva Aruzhan |
| Third agent (Plan B), UI and CLI integration | `guide/backup.py`, `guide/backup_gemini.py`, `guide/app.py`, `guide/static/`, `guide/__main__.py` | Amantaeva Aruzhan |

## 9. Risks

- Overpass API is rate-limited → the corpus is fetched once and committed.
- OSM has no prices → curated estimates by category, clearly marked as estimates.
- LLM cost → model is configurable (`GUIDE_MODEL`); eval can run on a cheaper model.
