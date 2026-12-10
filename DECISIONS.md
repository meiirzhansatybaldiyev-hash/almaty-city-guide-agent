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
