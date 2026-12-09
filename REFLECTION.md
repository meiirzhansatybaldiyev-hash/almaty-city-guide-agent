# REFLECTION

> **Draft.** The shared part below was drafted by the coding agent (Claude Code) from
> `DECISIONS.md`, the eval results and the session logs, and only states what happened.
> Each member must read it, correct it, and write their own section at the end in their own words.

## What we delegated to the agent

Almost all of the code was written by Claude Code and checked by us:

- **Rewriting the prototype.** The first version was a Gemini notebook with 5 places hard-coded in
  the prompt. The agent turned it into a Python package: a tool-use loop (`guide/agent.py`), four
  tools, a FastAPI page with a map, and a CLI.
- **Data.** It wrote `scripts/fetch_places.py` (OpenStreetMap via Overpass, 969 places), an
  opening-hours parser and the weather client (Open-Meteo, with climate averages for far dates).
- **Checking and measuring.** It wrote the deterministic validator (9 criteria), 38 offline tests
  with a fake LLM client, and the eval: 12 cases, the agent against two single-call baselines,
  with token cost per plan.
- **Setup and docs.** It installed git, GitHub CLI and Python, and wrote the first drafts of README,
  PLAN, AGENTS.md and the entries in DECISIONS.md.

What we kept for ourselves: the choice of the idea, signing in to GitHub and paying for the API key,
and every decision that affects how the project is graded. Rubric changes had to be written in
DECISIONS with the reason (rule 6 in AGENTS.md).

## Where the agent failed and how we noticed

Each case is described in `DECISIONS.md` ("Agent mistake").

| what went wrong | how we noticed | lesson |
|---|---|---|
| The first place database had **none** of the famous landmarks (Medeu, Kok-Tobe, the Central Museum…), and the first Overpass query was malformed (HTTP 400). | A small script that searched for 11 must-have places. Tests passed: they only checked the code, not the data. | Check the data against what a local person expects, not just that the code runs. |
| Token usage showed `input_tokens: 16` for 7 model calls, which made the cost look ~1000× too low. | The number was impossible for a request that sends 5 tool schemas. | Sanity-check the numbers you report; with prompt caching most tokens sit in the cache fields. |
| Name matching for the baseline was made **too generous** ("Арбат" matched a restaurant called "Лагман на Арбате"). | We printed every name → place match instead of looking only at the final score. | After changing a matcher, read its matches one by one. |
| The validator said the agent missed "history" although it visited the Ascension Cathedral (OSM tags it two ways). | We read the failed case in the full eval. | A failure in an eval can be a bug in the grader, not in the model. |
| Smaller ones: venv creation failed on Windows (path too long), PowerShell broke quotes and Cyrillic output, the first git push hung on login. | Errors in the terminal. | Environment problems take real time; the README now has a Windows note. |

A pattern: the agent's code usually **ran**, and the tests passed. The mistakes were in *meaning*:
missing data, a wrong number, a matcher that was too lenient. We found them only by looking at real
outputs.

## What we would do differently

- **Start with the eval and the data check, not with the UI.** The first comparison with the
  baseline showed problems in our own validator, and that changed the rubric twice. Earlier would
  have been cheaper.
- **Never put a key in a notebook.** The Gemini key is still in the git history and has to be revoked.
- **Commit in small pieces from every member from the start**, not in a burst near the deadline.
- **Keep the grader separate from the agent.** Our agent fixes its plan using the same validator
  that grades it, so its 100 % partly means "passes our checks" (see `eval/REPORT.md`). A held-out
  check, or a short human rating of the plans, would be more convincing.
- Ask the agent to print samples of what it changed (matches, data rows), not only summaries.

## What we think of the tools (paid vs free, limits, quality)

- **Claude Code (paid)** did multi-file work well: it planned, ran the tests, read the errors and
  fixed them. It still needs supervision, as the table above shows. It also needs approval for
  installs and for anything done in our accounts.
- **Claude API (paid) for the product.** One full eval run (12 cases × 3 systems) cost about $4.
  An agent plan costs ≈ $0.17 and takes ~50 s; a single-call plan costs ≈ $0.06–0.09 and takes ~30 s.
  Prompt caching made the long place list cheap. Free OpenRouter models (≈ 50 requests/day) would
  not have been enough for even one eval run.
- **Free data sources** (OpenStreetMap, Open-Meteo) were enough, with limits. Overpass often answered
  502/504, so we needed retries and mirror servers. OSM has no ticket prices (ours are estimates),
  and many places have no opening hours.
- **Gemini (first prototype)** was quick to start in a notebook. But without tools it could only
  make up a plan, and that is exactly what our "knowledge" baseline measures (74 % vs 100 %).

---

## Personal reflections (each member writes their own, 1–2 paragraphs)

### Zhaksybai Daulet
_What did you do yourself, what did you hand to the agent, what surprised you, what did you learn?_

### Satybaldiyev Meyirzhan
_…_

### Amantaeva Aruzhan
_…_
