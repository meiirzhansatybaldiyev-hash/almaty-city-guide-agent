# Evaluation report

Run: 2026-12-09, model `claude-opus-5-5`, effort `medium`, 12 cases from `eval/cases.json`,
one run per case. Raw results (git-ignored): `eval/results/20261209-235638.json`.
Reproduce: `python eval/run_eval.py` (≈ $4 at the prices in `run_eval.py`), or re-check saved
plans for free with `python eval/run_eval.py --rescore <file>`.

## What is compared

| system | what it gets | calls |
|---|---|---|
| **agent** | tools: weather, place search over the OSM corpus, opening-hours check, travel time/cost; validator feedback for one fix round | ~18 tool calls |
| **baseline** (knowledge) | the same model, one call, no tools, no data — like the team's first Gemini prototype | 1 |
| **baseline_places** | one call, no tools, but the *whole* place list (969 places with ids, hours, est. costs, indoor flag; the corpus at the time of the run — it has 1069 since sport places and universities were added on 2026-12-18, so the live site now searches more places than these runs did) in the prompt | 1 |

All three return the same JSON itinerary and are checked by the same deterministic validator
(`guide/validator.py`, 9 pass/fail criteria, see PLAN.md).

## Results

| criterion | agent | baseline | baseline_places |
|---|---|---|---|
| grounded (every stop exists in the place database) | 100% | 8% | 100% |
| open (open at the planned time, if hours are known) | 100% | 100% | 100% |
| feasible (enough time to travel between stops) | 100% | 58% | 33% |
| time_window | 100% | 100% | 100% |
| budget (stop costs + taxi ≤ budget, estimates) | 100% | 67% | 75% |
| weather (no outdoor stop at ≥ 50% rain) | 100% | 100% | 92% |
| interests (each interest covered) | 100% | 67% | 92% |
| sourced (every stop has a link) | 100% | 67% | 100% |
| enough_stops (≥ 3) | 100% | 100% | 100% |
| **overall** | **100%** | **74%** | **88%** |

**Re-checked on 2026-12-10 with the new validator** (more transport modes, see DECISIONS), same saved
plans, no new API calls (`--rescore`): agent unchanged at 100 % on every criterion; baseline 74 %
(feasible 58 → 50 %, budget 67 → 75 %); baseline_places 89 % (feasible 33 → 25 %, budget 75 → 92 %).
Why: each leg is now checked with the mode the plan says. Baselines often wrote "walk" for a long
leg: that is now too slow (feasible fails) but costs 0 ₸ (budget passes). Before, every long leg
was checked as a taxi. The Gemini critic numbers below did not change (81 % / 74 %).

| system | avg time per plan | est. cost per plan | 
|---|---|---|
| agent | 50 s | ≈ $0.17 |
| baseline | 32 s | ≈ $0.06 |
| baseline_places | 26 s | ≈ $0.09 |

## What this shows

- **Without data the model names places we can't verify.** 11 of 12 knowledge-baseline plans had at
  least one stop not in the database: streets ("Арбат"), squares, Kok-Tobe written loosely, vague
  stops ("кофейня рядом с парком"), and some links missing.
- **Data alone fixes grounding but not logistics.** With the place list the model always picks real
  places, but in 8 of 12 plans it allowed too little time between stops — e.g. 10 minutes on foot
  for 9.9 km in the walk-only case, 15 minutes for a 15.7 km taxi ride. Budget was exceeded in 3 of 12.
  This is what the `travel` tool and the validator loop add.
- The agent costs about 2–3× more per plan and takes ~50 s.

## Honest caveats

- **The agent sees the same validator it is graded by** (one fix round). Its 100% partly means
  "it learned to pass our checks". The checks are still real constraints (time, money, hours),
  but they are *our* model of reality: travel time is straight-line × 1.3 at fixed speeds,
  prices are curated estimates, not live prices.
- **"open" is only checked when OSM has hours.** On average 1.6 agent stops per plan had unknown
  hours (parks, the cathedral, Medeu) — the validator warns but does not fail them.
- **Small sample:** 12 hand-written cases, one run each, near dates (Dec 2026) plus one far date
  that uses climate averages. LLM output varies between runs; expect a few points of noise.
- **Rubric changes during this eval** (all in DECISIONS.md): fuzzy name matching so the knowledge
  baseline isn't punished for spelling; the Ascension Cathedral now counts as history, not
  "attraction" (this moved the agent's `interests` from 92% to 100% on rescoring the same plans).
- Not measured: whether a real person would enjoy the plan. A small human rating by the team
  would be the next step.

## Second agent: planner + critic

`guide/critic.py` adds a reviewer agent (see PLAN.md §3, DECISIONS.md). The 9-criterion rubric
cannot measure what it improves, so we look at what the critic did and use a blind pairwise judge
(`eval/judge.py`).

### Claude Opus 5.5 — one case
"One day, mountains and good food", 30 000 KZT:

| | planner alone | planner + critic |
|---|---|---|
| stops | Medeu → Panfilov park → Green Bazaar → Daredzhani → Kok-Tobe | Medeu → Panfilov park → Green Bazaar → Kok-Tobe → Daredzhani |
| validator | 100 % | 100 % |
| critic | — | 6/10, "revise": lunch at the bazaar and a second lunch 15 min later, no dinner; Kok-Tobe after sunset |

The planner swapped the last two stops: Kok-Tobe before sunset, then dinner. Cost of this run:
≈ $0.31 in total, of which the critic itself ≈ 17 k tokens / ≈ $0.07; the rest is the planner,
including its revision round (the planner alone averaged ≈ $0.17 per plan in the eval above).
The full 12-case run on Claude could not be done: the API balance ran out (see DECISIONS.md).

### Gemini 3.5 Flash-Lite (free tier) — all 12 cases
Run on Google's free tier through `guide/gemini_client.py`, same cases, dates and weather as above.
Raw results (git-ignored): `eval/results/gemini-final.json`.

| | planner alone | planner + critic |
|---|---|---|
| rubric, overall | 81 % | 74 % |
| cases with no plan at all (planner ran out of 16 turns) | 2 | 3 |
| avg time / tool calls / tokens per plan | 47 s / 15 / 38 k | 76 s / 21 / 55 k |
| plans the critic reviewed (only valid plans are reviewed) | — | 8 of 12 |
| critic verdicts | — | 6 approve, 2 revise |
| revisions kept (validator score did not drop) | — | 1 |

**The rubric difference is not the critic's effect.** It comes entirely from "no plan" cases, i.e.
the small model sometimes fails to finish planning in 16 turns. That happens *before* the critic
runs, so it is run-to-run noise. (A first run showed 81 % vs 98 % because the critic mode had been
given 24 turns instead of 16; we fixed that and reran — DECISIONS.md, "Agent mistake".)

What the critic actually did:
- **kids** — "revise": two museums in a row for children aged 6 and 9. The planner kept searching for
  alternatives and used up its 8 revision turns without submitting, so the original plan was kept.
- **nature-full-day** — "revise": the day ended at 15:45 although the user asked until 20:00. The planner
  added Kok-Tobe in the evening; revision kept.
- Six plans approved with scores 8–9/10. With the small model the critic is lenient.

**Blind pairwise judge** (both orders; a win counts only if it holds in both):

| comparison | result |
|---|---|
| planner alone vs planner + critic, 8 cases where both produced a plan | critic 4, alone 2, ties 2 |
| before vs after the critic's revision, same run — nature-full-day (Gemini) | after wins in both orders |
| before vs after — mountains and food (Claude) | tie: the judge picked the plan in position B both times |

### Conclusion and caveats
- The critic finds real problems a rule check can't: double lunch, sunset timing, a too-short day,
  a tiring day for children. When it asks for a revision and the revision is kept, the judge
  prefers the revised plan or calls a tie.
- The effect is small and the sample is tiny: 2 revisions out of 8 reviewed plans on Gemini,
  1 on Claude. 4–2 in the pairwise test is not statistically meaningful.
- The critic makes a plan ~60 % slower and ~45 % more tokens, so it is **opt-in** ("Второе мнение").
- Judge caveats: the free tier allowed only 20 requests/day for `gemini-3-flash` and the other model
  was overloaded (503), so the final judge is the same model as the planner. It does not know which
  plan is which, but it may share the planner's taste. We also saw position bias (B, B), which is
  why each pair is judged in both orders.
- Gemini Flash-Lite results are not comparable with the Claude results above: a much smaller model.


## Update 2026-12-13 — kids in winter (Gemini 3.1 Flash-Lite)
A live user got "No plan after 16 turns" for a request with children: `kid_friendly` search hid every
cafe and mall. After the fix (see `DECISIONS.md`) we added the case `kids-indoor-cafe` and re-ran it
with the old `kids` case, agent vs baseline, on `gemini-3.1-flash-lite`
(`eval/results/20261213-010732.json`):

| case | agent | baseline |
|---|---|---|
| kids-indoor-cafe | plan, all 9 checks pass (2 museums incl. Музей Мороженого, a café) | invented places |
| kids | plan, fails "interests": three museums and a restaurant, nothing for children | invented places |

Overall on these two cases: agent 94 %, baseline 72 %. The agent no longer runs out of turns, but a
small model still sometimes forgets the children; the validator catches that and says so in the UI.
Two cases on one run: an illustration, not a measurement. The 12-case tables above are unchanged.
