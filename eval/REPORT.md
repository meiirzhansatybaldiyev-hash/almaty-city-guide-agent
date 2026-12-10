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
| **baseline_places** | one call, no tools, but the *whole* place list (969 places with ids, hours, est. costs, indoor flag) in the prompt | 1 |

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

## Second agent: planner + critic (in progress)

`guide/critic.py` adds a reviewer agent (see PLAN.md §3, DECISIONS.md). The 9-criterion rubric
cannot measure what it improves, so it is compared with the planner alone by a blind pairwise
judge (`eval/judge.py`).

First real run (one case, "one day, mountains and good food", 30 000 KZT):

| | planner alone | planner + critic |
|---|---|---|
| stops | Medeu → Panfilov park → Green Bazaar → Daredzhani → Kok-Tobe | Medeu → Panfilov park → Green Bazaar → Kok-Tobe → Daredzhani |
| validator | 100 % | 100 % |
| critic | — | 6/10, "revise": lunch at the bazaar and a second lunch 15 min later, no dinner; Kok-Tobe after sunset |

The planner swapped the last two stops: Kok-Tobe before sunset, then dinner. Cost of this run:
≈ $0.31 in total, of which the critic itself ≈ 17 k tokens / ≈ $0.07; the rest is the planner,
including its revision round (the planner alone averaged ≈ $0.17 per plan in the eval above).

**Pending:** the full 12-case run (`python eval/run_eval.py --only agent_critic --add-to <results>`
then `python eval/judge.py <results> agent agent_critic`) stopped at the first case because the API
credit ran out. The table will be added after the rerun.
