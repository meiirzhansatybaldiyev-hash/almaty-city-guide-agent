# DECISIONS

Format: date — decision — why — (who). Add entries where the agent was wrong and how we noticed.


## 2026-11 — First prototype: Gemini notebook, n8n idea (history)
The proposal named an n8n AI Agent; the first working code was `notebooks/prototype_gemini.ipynb`:
one Gemini call with 5 places hard-coded in the prompt, no tools, no evaluation.
Problems: the model could not check hours/weather/distances itself, the data could not grow,
and an API key was hard-coded in the notebook and committed.

## 2026-12-09 — API key found in git history
The Gemini key was committed in `Untitled7.ipynb` (commit 1df554a). It was removed from the
current file (now read from `GEMINI_API_KEY`), and must be **revoked** in Google AI Studio,
because it stays visible in the history. Rule since then: keys only in `.env` (git-ignored).
Update 2026-12-13: the old key has been revoked, so the copy in the history no longer works.

## 2026-12-09 — Rewrite as a Python app with a tool-using agent
Replaced the single prompt with an agent loop + tools over real data (OSM corpus, Open-Meteo,
opening-hours parser, travel model), a validator and an eval against a no-tools baseline —
this is what the course means by a substantive AI feature.

## 2026-12-09 — Agentic coding tool: Claude Code (paid)
Claude Code plans, writes, runs and fixes code in the repository. Paid plan; chosen for strong
multi-file work. Free fallback if limits run out: OpenCode / Aider with an OpenRouter model.

## 2026-12-09 — LLM inside the product: Claude API, model configurable
Tool use quality matters more than anything else for this product (the agent has to call 4–5
tools in the right order and return strict JSON). Free OpenRouter models have a 50 requests/day
limit, which is not enough for the eval (12 cases × agent + baseline × several tool turns).
Default model `claude-opus-5-5`; `GUIDE_MODEL` env var switches it (e.g. `claude-haiku-5-5`
for cheap runs).

## 2026-12-09 — Manual agent loop, not a hosted agent framework
We own the loop in `guide/agent.py` (~100 lines): we can log every tool call for the UI and
the agent-logs, inject the validator feedback, cap the number of turns, and test it with a fake
client offline. A hosted agent (Managed Agents) would hide the loop we must explain at the defense.

## 2026-12-09 — Corpus from OpenStreetMap, fetched once and committed
Overpass API is free but rate-limited and sometimes slow. `scripts/fetch_places.py` builds
`data/places.json`; the app and tests only read the file. OSM data is ODbL — attribution in README.

## 2026-12-09 — Agent mistake: the first corpus missed every famous landmark
The first version of `scripts/fetch_places.py` (written by the coding agent) built a broken
Overpass query (bad brackets → HTTP 400). After the fix it fetched 934 places, but a manual check
for "Медеу, Кок-Тобе, Шымбулак, Central Museum, Kasteev, Green Bazaar, Zoo" found **none** of them.
How we noticed: a small script that searches the corpus for 11 must-have landmarks.
Causes: (1) the query asked only for OSM nodes and ways, but the museum, Panfilov park,
Botanical garden and Green Bazaar are *relations*; (2) the main `name` tag is often Kazakh, so
Russian searches failed; (3) Medeu is `leisure=sports_centre` and Shymbulak `landuse=winter_sports`.
Fix: query relations too, store `name:ru` / `name:kk` / local name and search all of them, add
`aerialway=station` and `leisure=ice_rink`, and a short `FORCED` list of landmark ids.
Result: 969 places, all 11 landmarks present. Also: curated price overrides are now limited by
category, so the cafe called "Медеу" no longer gets the ice rink's price.
Also added retries and mirror servers because Overpass often answers 502/504.

## 2026-12-10 — Agent mistake: the critic mode got more turns, which looked like a critic win
First Gemini eval: planner alone 81 %, planner + critic 98 % on the rubric. Reading the cases
showed this was not the critic's doing: the critic only runs after a *valid* plan, and the two
big differences were cases where the planner alone ran out of its 16 turns ("No plan"), while in
critic mode the coding agent had raised the limit to 24 turns for the whole run (walk-only used
all 24). Fix: the same 16 turns before the review in both modes; 8 extra turns only after the
critic asks for a revision. Test added. The critic mode was rerun with the fix.
Lesson: when comparing two systems, change one thing only.

## 2026-12-10 — Gemini adapter so the eval can run on a free key
The Anthropic balance ran out before the critic eval, and a top-up did not arrive in time. We
did not reuse the old Gemini key from the notebook (it is public in git history and must be
revoked); a team member created a new key, stored only in `.env` as `GEMINI_API_KEY`.
Instead of rewriting the agents we added `guide/gemini_client.py`: it accepts the same calls as
the Anthropic SDK (`messages.create` with system, tools, tool results, JSON schema output) and
translates them to the Gemini REST API with httpx (no new dependency). Gemini 3 requires its
"thought signatures" to be sent back with function calls, so the adapter keeps the raw parts.
It retries 429/503 with the delay Gemini suggests. `GUIDE_MODEL=gemini-…` switches everything.
Model: `gemini-3.5-flash-lite` (the free tier rejected 2.5-flash and Pro). Judge:
`gemini-3-flash-preview`, a different model from the planner.
Caveat: results on Gemini are not directly comparable with the Claude results in REPORT.md.

## 2026-12-10 — Second agent: a critic that reviews quality (Satybaldiyev Meyirzhan)
The validator only checks hard rules, and the planner already passes them in every eval case, so
the score can no longer show improvements. What it cannot see is quality: in a real run the planner
put lunch at the Green Bazaar and then another lunch 15 minutes later, and sent the user up
Kok-Tobe after sunset (≈ 16:50 in December).
Decision: a second agent, `guide/critic.py`. It gets the plan, the request and the validator
report, uses read-only tools (`get_weather`, `search_places`, `check_open`, `travel`, no
submit_itinerary) and ends with `submit_review` (approve/revise, score 1–10, issues with
suggestions). The planner revises once when there is a major issue. Safety rule: the revision is
kept only if the validator score does not drop; otherwise the first plan stays.
Why not a "multi-agent framework": two manual loops (~120 lines) are easy to test with the fake
client and to explain. Why read-only tools: the critic must not change the plan itself — one
agent writes, the other reviews, as in a code review.
Measuring it: the rubric can't, so `eval/judge.py` is a blind pairwise judge (a different model,
Sonnet, so the planner model does not judge its own work; both orders; a win counts only if
it holds in both). Cost: the first real run cost ≈ $0.31 (critic ≈ $0.07 + the planner's
revision round) against ≈ $0.17 average for the planner alone — the critic is opt-in.
The first full critic eval stopped at case 1: the API balance ran out. `run_eval.py` now
saves after every case and stops cleanly on API errors, so a rerun with `--add-to` continues.

## 2026-12-18 — The free server falls asleep: wait for it, wake it early (Daulet)

Another error report with nothing in the app log: the page had been open for more than 15 minutes,
the free Render instance went to sleep, and the next request got Render's own 503 "waking up" page
instead of our JSON. Now plan, swap and shift requests that get a 502-504 page that is not ours
show "the server is waking up" and ask again every 5 s for up to 90 s. Nothing reached the app,
so this spends no Gemini quota; our own JSON errors are never retried this way. The page also
wakes the server with one cheap request when the user returns to the tab or clicks into the form
after 10 idle minutes. A paid instance that never sleeps would remove the cause; for the defense
we open the site a minute before the demo.

## 2026-12-18 — "Failed to fetch": say what happened, retry when it is free (Daulet)

A user saw "Error: Failed to fetch". The Render log showed why: a plan was still running when a
new deploy restarted the server, which cut the connection. The same happens when the free instance
wakes up or the internet drops. Now a network error says so in plain words with a "Try again"
button, and if the server sent nothing yet (so no model call was made) the page retries once by
itself after 3 s. A drop in the middle of a run is not retried automatically, because that would
spend the daily Gemini quota again. Lesson for us: deploy only when nobody is waiting for a plan
(check the Render log for a recent `POST /api/plan/stream`).
Update: it happened again during the next deploy: the request came in the ~30 s while Render
swapped the old server for the new one, and the single retry after 3 s was too early. Now a
request that fails before reaching the server is repeated every 3 s for up to 30 s.

## 2026-12-18 — "No plan after 16 turns" again: the last turns may only submit (Aruzhan, Meyirzhan)

On the live site a plan without the critic failed with "No plan after 16 turns": Gemini kept
searching and checking until the limit, and the text warning 3 turns before the end did not stop
it. The Gemini adapter now supports `tool_choice` (Meyirzhan), and on the last 2 turns without a
plan the agent allows only `submit_itinerary` (Aruzhan). If that plan breaks a rule, the validator
report shows it instead of the user getting no plan at all. Claude is not forced, because a forced
tool call does not work together with thinking. A run that still ends without a plan now writes
one line to the server log (model, turns, calls per tool), so the cause can be read on Render.
Tests: 4 new.

## 2026-12-18 — The critic may fail; the plan must not (Aruzhan)

With "second opinion" on, a request makes about twice as many model calls. On the server the main
Gemini model allows only 20 requests a day and can be slow, so the critic sometimes hit the quota or
a timeout. That error was not caught, and the user got an error instead of a plan that had already
passed all validator checks. Now an error in the critic, or in the planner's revision after the
review, keeps the last valid plan, records `critic_error`, and the page says the critic could not
answer. Errors without the critic still fail as before (there is no plan to keep). Stream errors
are now printed to the server log, so the next failure can be read on Render. Tests: 3 new.

## 2026-12-18 — Weather that works on the server, and for the mountains
On Render every plan showed "≈1° (monthly average)": Open-Meteo answered the server with an HTTP
error (`Forecast unavailable (HTTPStatusError)`), while on our laptops it worked. Changes in
`guide/weather.py`: the forecast is kept in memory for an hour (one request per date instead of
one per tool call / validator / shift); Open-Meteo is tried twice, then MET Norway (api.met.no,
free, no key, asks for an identifying User-Agent) as a backup; the note says which source failed
and with which HTTP code. Second inaccuracy: one point in the city centre was used for the whole
day, but Shymbulak is ~1.5 km higher. The same request now also gets the forecast at Shymbulak
("mountains"); stops south of 43.185° (`geo.in_mountains`) are checked against it.
MET gives precipitation in mm, not a chance: ≥0.5 mm/h → 80 %, ≥0.1 → 55 %, else 10 % (rough).

## 2026-12-18 — Precise start point
A single `getCurrentPosition` often returns the first, coarse Wi-Fi/cell fix. Now the page
watches the position for up to 8 s and keeps the most precise fix (stops early at ±30 m), shows
the accuracy circle, lets the user drag the pin or tap the map ("On the map"), and refuses
points more than 40 km from the centre (then the start is the centre, and the page says why).
Update: the page now looks for the user on open, without a click. It does not ask again after
a "no" (remembered in localStorage; the 📍 button still asks), skips shared-plan links and sites
the browser already blocks, and a point picked by hand wins over a search still running.
Update (Aruzhan, Meyirzhan): "geolocation is not found automatically" — it was found, but the
hint sat inside the folded "More settings" and the map is folded until a plan exists, so nothing
showed it. The summary line under "More settings" now ends with the start point ("📍 from you ±25
m" / "📍 from the centre"), and a blocked site says so and how to allow it, instead of silently
starting in the centre.
Update (Daulet): the team asked that the page asks on every visit, so the "do not ask again after a
no" memory is gone. A site the browser itself blocks still cannot show the prompt (browsers do not
let a page override that); there the page says how to allow it.

## 2026-12-18 — Sport and universities (Daulet); rubric: two new interests
`scripts/fetch_places.py --only sport,university` adds OSM fitness centres, sports centres,
pools and stadiums (83, category `sport`) and universities (17, category `university`) to
`places.json` without touching the other 969 places (checked: identical), so the eval and the
demo plans stay comparable. `amenity=university` in Almaty also tags research institutes, a
military institute and an internet café, so only names with "университет / university / академ"
(and КазГАСА, КИМЭП, Нархоз) are kept, one entry per university. Estimates in `curated.json`:
a workout ≈ 3000 KZT / 90 min indoors (stadiums 2000, outdoors); a university is a 30-min look
from the outside (buildings need a pass, the prompt says so). Rubric change (rule 6): interests
`sport` → {sport} and `universities` → {university}; old interests are unchanged.
Schools were not added: a school is not a place a visitor can go to, and the agent should not
send strangers to children's schools.

## 2026-12-17 — Agent mistake: the new look broke the site for returning visitors
After the redesign the site "did not work" for the user, while it worked for the coding agent
(it had cleared its cache before checking). Cause: a browser kept the old `index.html`, which asks
for `/static/app.js` without a version; the server gave it the new script, which looked for
elements the old page does not have and stopped on the first one. Fixes: `/` is sent with
`Cache-Control: no-cache`; the service worker revalidates pages and code instead of taking a
copy from the HTTP cache; and `app.js` checks for the new layout first: on an old page it loads
`/?fresh=…` once instead of failing. Tested by opening the old page with the new script.
Lesson: check a front-end change as a returning visitor too, not only with an empty cache.
Update 2026-12-18 (Aruzhan): it happened again after the "clear saved plans" button, because the
check looked for one element (the bottom bar) that the previous page also had. Now the page and
the script carry one version number (`<meta name="app-version">` = `APP_VERSION` = the `?v=` of
the links); any mismatch reloads the current page once. A test keeps the three numbers equal.

## 2026-12-17 — New look for the defense: hero, two-step form, timeline, phone layout
The page opened with a long form, so it was not clear at a glance what the app does. Now:
a hero block ("One day in Almaty — a route in a minute") with four quick-start cards; the form
shows only the wish, date and times, the rest is under "More settings" with a one-line summary of
what is chosen; the plan is a timeline (time | rail coloured by transport mode | card) with a
stats line (stops, hours, total). Colours moved from sage-green to an Almaty palette (Alatau
blue, snow background, green for passed checks); icons redrawn in the same colours (Pillow,
used once on a dev machine, not a dependency). On a phone: the map sits above the plan, the
"Make a plan" button sticks to the bottom of the form, and a bottom bar (edit, map, calendar,
share) appears once there is a plan. CSS/JS links carry `?v=` so phones and the service worker
pick up the new files. Only `static/` changed; server, agent and validator are untouched.

## 2026-12-17 — Quick swap of one stop without the LLM
"🔄 Replace" asks the agent again: good for a wish ("a plov café"), but it costs a Gemini call and
up to a minute. "🔀 Similar" (`POST /api/swap`, `guide/swap.py`) is deterministic: candidates are
places of the same category not yet in the plan (kid places first on a trip with kids, known hours
first), ranked by the detour between the previous and the next stop. For each one the timeline
from that stop on is rebuilt with our travel estimates (later stops only move later), and the
validator picks: the first plan with no errors wins, otherwise the best score. The browser keeps
the places already swapped away, so every click gives a new one. Checked on the 4 demo plans:
all 13 stops can be swapped and every result still passes 100 % of the checks.
Limit: it only knows categories, not taste, so a restaurant becomes another restaurant nearby.

## 2026-12-13 — Reliability for the defense: backup model, cache, demo plans (Aruzhan)
The live site runs on Gemini's free tier, and on 2026-12-12 its daily quota ran out during our
own testing. A defense must not depend on that, so:
- **Backup models** (`GUIDE_BACKUP_MODELS`, comma list): when the main model answers 429 (quota),
  503 (overloaded) or 404, the same request is re-run on the next model, and the UI shows the step
  "switching to …". Each Gemini model has its own free quota. Checked live: main
  `gemini-3.5-flash` was used up, the plan was made by `gemini-3.1-flash-lite`.
- **Cache**: an identical request (same text, date, times, budget, interests, transport, language,
  critic flag) is answered from memory for 6 h (`GUIDE_CACHE_HOURS`). A demo that presses the same
  button twice costs one plan. In memory only: a restart (Render sleeps) clears it; that is fine.
  Edits ("replace stop") are never cached.
- **Demo plans** (`data/demo.json`, made by `scripts/make_demo.py`): one real, validator-clean agent
  plan per quick-start button. Shown only after an error, behind a button, and labelled as an
  example made in advance for its date — never passed off as a live answer. Made with
  `gemini-3.1-flash-lite` because the Claude key had no credit left.

## 2026-12-13 — Rubric change: hand-checked kid places count for "kids" (Aruzhan)
The demo plan "with kids" failed 3 of 3 times in December: the agent (sensibly) avoided outdoor
theme parks at −10 °C and chose indoor museums, but "kids" was covered only by zoo / theme_park /
park, so the validator said "No stop for interest: kids". Change: a stop whose place is marked
`kid_friendly` in `data/curated.json` also covers "kids". Added two indoor places we are sure of:
Дельфинарий and Музей Мороженого. We did not mark other kids' centres indoor: OSM has no data
on them and we did not want to guess. After the change the demo plan passed on the first try.
New eval case `kids-indoor-cafe` (the live bug); see `eval/REPORT.md`.

## 2026-12-13 — Shift the day and calendar export (Aruzhan)
"An hour earlier / later" moves every stop and the day window and re-runs the validator on the
server (`POST /api/shift`): opening hours, sunset and weather are checked for the new times without
an LLM call, so it is free and needs no access code. "Add to calendar" builds an `.ics` file in the
browser (no server, no account): one event per stop, times in UTC (Almaty is UTC+5 all year), a
2GIS link in the description.

## 2026-12-13 — "No plan after 16 turns" on the live site
A request with children failed on Gemini 3.5 flash-lite: `kid_friendly=true` hid every place not
tagged for kids (only 15 of 969), so every cafe or mall search returned 0 and the agent spent all
16 turns searching. Fixes: `kid_friendly` now only ranks kid places first and hides nothing; an
empty search returns a hint to loosen the filters; 3 turns before the limit the agent is told to
submit with what it has. Checked live: the kids request went from 2 of 2 failures to 3 of 3 plans.
Test: `test_kid_friendly_ranks_but_keeps_cafes`.

## 2026-12-13 — Route links to 2GIS
2GIS is the map most people in Almaty use, so each leg of a plan now has a "route in 2GIS" link
and the plan has "Whole day in 2GIS". Links only (no 2GIS API key, nothing paid): drawing real
street routes on our own map would need a 2GIS Routing API key, which is trial-only for free.
The URL format is not documented, so it was checked by hand on 2gis.kz:
`/almaty/directions/tab/<car|bus|pedestrian>/points/lon,lat|lon,lat`. The car tab accepts
stopovers (used for the whole day); the public-transport tab (bus + metro) and the walking tab
use two points (one leg). Scooter legs open the walking tab.

## 2026-12-10 — More travel modes: bus, metro, scooter, own car (Meyirzhan)
The form now lets the user tick any of walk / bus / metro / scooter / own car / taxi (it was
"walk + taxi" or "walk only"). Still a speed model, no routing engine — every time and price
is an ESTIMATE (see geo.py for the numbers):
- **metro**: the one real line, 11 stations in order, from the OSM route relation
  (`scripts/fetch_metro.py` → `data/metro.json`). Offered only when both ends are ≤ 1.2 km from a
  station: walk + wait + 2.5 min per station + walk.
- **bus**: no open route data for Almaty, so 16 km/h + 8 min wait + 6 min walking to stops, one fare.
  The tool output says "route not checked".
- **scooter**: only April–October (rental scooters are off in winter) and ≤ 6 km.
- **own car**: taxi speed + 5 min parking; fuel + parking as cost.
- Recommended mode = walk if ≤ 1.5 km, else the lowest "minutes + cost/100" among allowed modes.
The validator now checks each leg with the mode the plan says, and rejects a mode the user did not
allow or that is not available (no metro there, scooter in December). The budget uses that mode's
cost. Old `transport: "any" | "walk"` values still work ("any" = walk, bus, metro, taxi), so the
eval cases did not change. `with_kids` stays in the model for old cases, but the form no longer
has it: the "for kids" interest does that job.

Rubric effect (rescored the saved results, no API calls): the agent stays at 100 %; the baselines'
"feasible" drops a little and "budget" rises, because a long leg they call "walk" is now checked as a
walk (too slow, but free) instead of as a taxi. Overall: baseline 74 % (same), baseline_places
88 → 89 %. Numbers in eval/REPORT.md.

## 2026-12-10 — Cuisine synonyms in search_places
A live Gemini run spent 10 of its 16 turns searching "казах", "plov", "чайхана"… and ran out of
turns. Cause: in Almaty OSM data local food is mostly `cuisine=regional`, so those words matched
1–2 places. `search_places` now expands a few food words (казах/kazakh/қазақ, плов/plov, бешбармак,
узбек, чайхана, кофе, пицца) to cuisine tags. Not a rubric change: the validator is untouched.

## 2026-12-10 — App: live progress, replace a stop, PWA (Meyirzhan)
- `POST /api/plan/stream` sends one NDJSON line per tool call, so the page shows what the agent is
  doing ("Смотрю погоду… Ищу места: museum…"). NDJSON over a plain POST instead of SSE: EventSource
  cannot POST a body. The agent runs in a thread; `plan_day(on_event=...)` is the only hook.
- "Replace this stop": the same planner with an `edit` block in the first message (the old plan,
  which stop, the user's wish). Same tools, same validator — no second code path.
- `lang` (ru / kk / en) goes to the planner and the critic; the UI is translated in `app.js`.
- Sunset time added to `get_weather` (Open-Meteo `daily=sunset`, monthly table for far dates).
- PWA: `manifest.webmanifest`, `sw.js` (app shell offline, API never cached), icons drawn by
  `scripts/make_icons.py` in pure Python — no Pillow dependency for three PNGs.
- Map: CARTO tiles now need an API key, so we use standard OSM tiles with a CSS filter for the calm
  look (and inverted for the dark theme). Tiles are not cached by our service worker (OSM policy).
- Public deployment guard: `GUIDE_ACCESS_CODE` (optional code) and `GUIDE_RATE_LIMIT` (plans per IP
  per hour, default 20), so a shared link cannot spend the API key without limit.
- Sharing: the plan is compressed into the URL hash (`#z=…`), no server storage, nothing personal
  leaves the phone except what the user shares. Saved plans live in `localStorage` only.

## 2026-12-10 — Second baseline: the place list in the prompt
The first baseline (model knowledge only) loses mostly on "grounded", which a skeptic could call
unfair: it never saw our data. So we added `baseline_places`: one call, no tools, but all 969
places with ids, hours, est. costs and indoor flag in the (cached) system prompt. Result: grounded
100 %, but feasible 33 % — it underestimates travel time. This isolates what the tools add beyond
the data. Cost ≈ $0.09 per plan thanks to prompt caching.

## 2026-12-10 — Rubric change: Ascension Cathedral counts as history
The full eval showed the agent failing "history" in the tiny-budget case although it visited the
Ascension Cathedral: OSM tags it both `tourism=attraction` and `amenity=place_of_worship`, and the
first selector won. `place_of_worship` now comes first; refetch changed only this one place's
category. Rescoring the same saved plans moved agent "interests" 92 % → 100 %.

## 2026-12-10 — Agent mistake: a fuzzy-match rule that was too generous
While loosening name matching, the agent (Claude Code) added a "rare word" rule (one distinctive
shared word was enough). Auditing every baseline name → place match showed false positives
("Арбат (пешеходная улица…)" → restaurant "Лагман на Арбате", "Улица Жибек Жолы…" → a mall,
"Coffeedelia" → "Coffeeroom"). We removed the rule and stopped stemming Latin words (brand names).
Lesson: after changing a matcher, print every match it makes, not only the score.

## 2026-12-10 — Rubric change: fair name matching for the baseline
First 2-case eval: agent 100 %, baseline 61 %, with baseline "grounded" = 0 %. Reading the baseline
plans showed real places written differently ("Центральный государственный музей Республики
Казахстан" vs OSM "…музей Казахстана", "Navat (обед, казахская кухня)" vs "Navat"). Exact matching
punished the baseline for spelling, and also zeroed its "open" and "interests" checks.
Change: `validator.resolve` falls back to word-stem overlap (first 5 letters, comments in brackets
dropped; ≥ 75 % of the OSM name's stems and ≥ 60 % of the stop's stems must match). The 50 %
threshold matched "Дом-музей Мухтара Ауэзова" to a *monument* of Auezov, so it was raised to 60 %.
Tests cover both. Same 2 cases rescored without new API calls (`--rescore`): baseline 61 % → 78 %,
agent stays 100 %. The agent always sends ids, so the change only affects the baseline.

## 2026-12-10 — Agent mistake: token usage looked 1000× too small
The first real plan reported `input_tokens: 16` for 7 model calls. The coding agent's loop summed
only `input_tokens`, which with prompt caching counts just the uncached part; the cached system
prompt + tools are in `cache_read_input_tokens` / `cache_creation_input_tokens`. How we noticed:
the number was impossible for a request that sends 5 tool schemas. Fix: sum all four usage
fields; the eval turns them into a USD estimate per plan (prices in `eval/run_eval.py`).

## 2026-12-09 — Prices are curated estimates
OSM has no ticket prices. `data/curated.json` has default cost by category and overrides for
well-known places, marked as estimates. The UI says "≈" and "check before you go".

## 2026-12-09 — Travel model instead of a routing engine (MVP)
Haversine distance × 1.3 detour factor; walking 4.5 km/h, taxi 25 km/h average + 5 min pickup;
taxi cost = base + per-km estimate. Good enough to catch impossible plans; OSRM is a stretch goal.

## 2026-12-09 — Validator is deterministic and shared by the app and the eval
One source of truth for "is this plan valid". The agent gets the validator's hard errors back
once and may fix the plan (self-correction).

## 2026-12-18 — Shared links are untrusted input (XSS fix)

A share link (`#z=` / `#p=`) carries the whole plan, and anyone can write one by hand. The project
check found that a stop name went unescaped into the Leaflet map tooltip (Leaflet treats it as HTML),
so a crafted link could run script on the site and read the access code saved in `localStorage`.
Fix: the tooltip text is escaped, and `render()` first calls `cleanPlan()`: numbers and coordinates
are forced to numbers, an unknown travel mode becomes "start", and a source link must be `http(s)`
(no `javascript:`). Texts were already escaped with `esc()`. Checked with a link carrying five
different injections: none ran; the demo plans, swap and shift work as before. A test guards it.

## 2026-12-20 — Validate trip inputs and align map lookup with itinerary checks (Codex)

Reject negative budgets, non-increasing day windows and invalid HH:MM stop times
during model validation. A shift with 10:65 previously raised HTTP 500 and 34:00
wrapped to 10:00. Use the validator's place resolver for map data so stops matched
by name also receive coordinates. The evaluation criteria are unchanged.
