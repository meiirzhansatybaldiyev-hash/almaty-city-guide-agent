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
- **Checking and measuring.** It wrote the deterministic validator (9 criteria), 51 offline tests
  with a fake LLM client, and the eval: 12 cases, the agent against two single-call baselines,
  with token cost per plan.
- **Setup and docs.** It installed git, GitHub CLI and Python, and wrote the first drafts of README,
  PLAN, AGENTS.md and the entries in DECISIONS.md.
- **The second agent.** It wrote the critic (`guide/critic.py`), a reviewer agent with read-only tools
  that sends the plan back for one revision, plus a blind pairwise judge for the eval. The critic
  went in through a pull request from Meyirzhan's account, with his agreement.
- **Switching providers.** When the Anthropic balance ran out, it wrote a small adapter
  (`guide/gemini_client.py`) so the same agents run on a free Gemini key without rewriting them.

What we kept for ourselves: the choice of the idea, signing in to GitHub and paying for the API key,
which provider to use, and every decision that affects how the project is graded. Rubric changes had to be written in
DECISIONS with the reason (rule 6 in AGENTS.md).

## Where the agent failed and how we noticed

Each case is described in `DECISIONS.md` ("Agent mistake").

| what went wrong | how we noticed | lesson |
|---|---|---|
| The first place database had **none** of the famous landmarks (Medeu, Kok-Tobe, the Central Museum…), and the first Overpass query was malformed (HTTP 400). | A small script that searched for 11 must-have places. Tests passed: they only checked the code, not the data. | Check the data against what a local person expects, not just that the code runs. |
| Token usage showed `input_tokens: 16` for 7 model calls, which made the cost look ~1000× too low. | The number was impossible for a request that sends 5 tool schemas. | Sanity-check the numbers you report; with prompt caching most tokens sit in the cache fields. |
| Name matching for the baseline was made **too generous** ("Арбат" matched a restaurant called "Лагман на Арбате"). | We printed every name → place match instead of looking only at the final score. | After changing a matcher, read its matches one by one. |
| The validator said the agent missed "history" although it visited the Ascension Cathedral (OSM tags it two ways). | We read the failed case in the full eval. | A failure in an eval can be a bug in the grader, not in the model. |
| In the critic eval the "planner + critic" mode was given **24 turns instead of 16** for the whole run, so it looked much better (98 % vs 81 %) for a reason that had nothing to do with the critic. | Reading the cases: the critic only reviews valid plans, yet the big differences were cases where the planner alone ran out of turns. | When you compare two systems, change one thing only. After the fix: 81 % vs 74 %, the difference is noise. |
| The report first said the critic's revision for the kids case "did not pass the validator". In fact the planner ran out of turns before submitting it. | Checking the saved run before committing the report. | Every sentence in a report should be checked against the data, including the agent's own summaries. |
| The log export filter looked only for keys starting with `AIza`; the old Gemini key starts with `AQ.`, so it got into `agent-logs/` and was pushed. | A check of the logs for the key before answering a question about revoking it. | Search for the actual secret, not for an assumed format. The key was already public in git history, so it must be revoked anyway. |
| The map on a phone opened at the wrong zoom and then ignored every command. | Testing the mobile layout in the browser: a zoom animation started while the map was hidden never finished. | Test the phone layout for real, not just a narrow desktop window. |
| The calm map tiles (CARTO) showed "API KEY REQUIRED". | A screenshot of the map. | Free services change their terms; check them before you rely on them. We switched to OSM tiles with a CSS filter. |
| A live Gemini run spent 10 of 16 turns searching for "Kazakh food" and gave no plan. | Watching the new live progress list. | The data used `cuisine=regional`; search now maps food words to it. The live step list made the problem visible at once. |
| Adding transport modes changed how the validator checks travel, so the baselines' feasible and budget scores moved (the agent stayed at 100 %). | Rescoring the saved results with `--rescore` (no API cost). | Re-run the eval after any change to the grader and write down what moved. |
| The new look broke the site for people who had opened it before: an old page from the cache ran with the new script. | A team member saw an error on a phone; a fresh tab worked. | Every release now has one version number in four places, and a test checks they match. |
| "No plan after 16 turns" came back on the live site, without the critic. | The Render log, after we added one line per failed run with the tools it used. | Gemini must now submit on its last two turns. A log line that says *why* is worth more than a stack trace. |
| A valid plan was thrown away when the critic hit the quota or a timeout. | A screenshot of the error right after the critic was turned on. | A second, optional agent must never break the first one's result. |
| "Failed to fetch" for a user: the agent deployed while that user's plan was running, and the restart cut it. | Comparing the time of the error with the deploy time in the Render log. | Look at the log before each deploy; the page now waits for a restart and offers "try again". |
| A shared link could run someone else's script on the site (XSS): a stop name went into the map tooltip as HTML. | A full check of the project before the defense, with a hand-made link. | Data in a link is user input. Tests had passed: they never tried a malicious plan. |
| The XSS fix itself broke shared links without a start point: `Number(null)` is 0, so the map opened on the whole world. | The next full check, two days later, in the live site. | A fix needs the same real check as new code. Our new test read the code as text and could not see it. |
| Smaller ones: venv creation failed on Windows (path too long), PowerShell broke quotes and Cyrillic output, the first git push hung on login. | Errors in the terminal. | Environment problems take real time; the README now has a Windows note. |

A pattern: the agent's code usually **ran**, and the tests passed. The mistakes were in *meaning*:
missing data, a wrong number, a matcher that was too lenient. We found them only by looking at real
outputs. In the last week the pattern was the same on the live site: the tests were green while real
users got errors from caching, deploy timing and a crafted link.

## What we would do differently

- **Start with the eval and the data check, not with the UI.** The first comparison with the
  baseline showed problems in our own validator, and that changed the rubric twice. Earlier would
  have been cheaper.
- **Never put a key in a notebook.** The old Gemini key is still in the git history; it has been
  revoked (by 2026-12-13), so it no longer works, but rewriting history would need the whole team.
- **Commit in small pieces from every member from the start**, not in a burst near the deadline.
- **Keep the grader separate from the agent.** Our agent fixes its plan using the same validator
  that grades it, so its 100 % partly means "passes our checks" (see `eval/REPORT.md`). A held-out
  check, or a short human rating of the plans, would be more convincing.
- Ask the agent to print samples of what it changed (matches, data rows), not only summaries.
- **Keep a little money in reserve for the eval, or plan for a free fallback from the start.** The
  Anthropic balance ran out in the middle of the critic eval, and a top-up did not arrive in time.
  Because the eval saves after every case, nothing paid for was lost.
- **Free API tiers are fine for development, not for a demo.** On the free Gemini tier the daily
  limit ran out on two models in one evening of testing, so the live site could not be checked
  end to end the same day. For a public demo we added an access code and a rate limit.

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
- **Gemini free tier (critic eval).** It was enough to run all 12 cases, but with real limits: one
  model allowed only 20 requests per day, another was overloaded (HTTP 503), and the small
  Flash-Lite model sometimes did not finish a plan in 16 turns. Results on it are weaker and are not
  comparable with the Claude results. Writing an adapter was faster than rewriting the agents,
  because the agents only depend on the shape of the API calls.
- **The critic itself** finds problems a rule check can't: two lunches in a row, a sunset view after
  sunset, a day that ends at 15:45 when the user asked until 20:00. But it changed only 1 of 8
  reviewed plans on Gemini and makes a plan ~60 % slower, so it is an option, not the default.
- **Gemini (first prototype)** was quick to start in a notebook. But without tools it could only
  make up a plan, and that is exactly what our "knowledge" baseline measures (74 % vs 100 %).

---

## Personal reflections (each member writes their own, 1–2 paragraphs)

### Zhaksybai Daulet
_(Drafted with Claude Code from our session log — `agent-logs/` — and checked by me.)_

My part in the plan was the agent loop, prompts, tool schemas and the baseline. In practice I worked
as the person who directs and supervises the coding agent, in one long session that is now in
`agent-logs/`. I wrote almost none of the code myself. I gave the task (the course requirements
and our idea), made the decisions the agent was not allowed to make, and did the steps that need
my own accounts. The decisions: install git, GitHub CLI and Python; use the paid Claude API
instead of free models; and use our existing team repository. At first the agent started to set
up a new separate repository, and I stopped it. My own steps: signing in to GitHub, approving the
login code, buying the API key and putting it into `.env` myself, so the key never went through
the chat. When I asked "is that all?", the agent listed what was still missing for the course
(REFLECTION, agent-logs, commits from every member, revoking the old Gemini key).

What surprised me is that the agent's code almost always *ran* and the tests passed, but it was
still wrong in places that only show up when you look at real output. The place database had no
famous landmarks at all. The cost looked a thousand times too small. The name matching was so
loose that it counted a street as a restaurant. It also changed our own rubric twice, and each
time it had to explain why in DECISIONS. So my lesson is that "the tests are green" is not the
same as "it works": with an agent the work shifts from writing code to checking results and
making decisions. The other lesson is about money and time. The tools cost real money (about $4
for one full eval), and setting up the environment on Windows took longer than writing the agent.
Next time I would start the evaluation earlier and split the work into smaller commits with the
team from the beginning, instead of one big session near the deadline.

### Satybaldiyev Meyirzhan
_(Drafted with Claude Code from our session log — `agent-logs/` — and git history, and checked by me.)_

I own the team repository, and in the plan my part was the data and the second agent. Two of my
pull requests changed the product the most. The first (#1) added the critic: a second agent that
reads the finished plan like a local guide, with read-only tools, and can ask the planner to fix it
once. It finds things our rule-based validator can't see, like two lunches in one day, a viewpoint
after sunset or a day that is too tiring for children. The second (#2) turned "walk or taxi" into
six ways to travel: walking, bus, metro, scooter, own car and taxi. The metro uses the real line
from OpenStreetMap with its 11 stations, scooters are only offered from April to October, and the
validator checks every leg with the transport the user allowed. The same pull request gave the app
its calm look, live steps while the agent works, "replace this stop" and install-on-phone.

My main lesson is about honest measurement. In the first eval the planner with the critic scored
98 % against 81 % without it, and it looked like a big win. When we read the cases, the difference
came from the coding agent giving the critic mode more turns, not from the critic. After making the
limits equal, the real effect was small: the critic asked for a revision in 2 plans out of 8, and
it made a plan about 60 % slower. So we kept it, but as an optional "second opinion". The second
lesson is that real requests find problems that tests don't: the search for Kazakh food used ten
turns and failed, because in the map data local food is tagged "regional". Next time I would
compare systems by changing only one thing at a time, and try real requests on the first day.

### Amantaeva Aruzhan
_(Drafted with Claude Code from our session log — `agent-logs/` — and git history, and checked by me.)_

In the plan my part was the web interface, the validator and the evaluation. My main contribution
at the end was pull request #4, which made the site reliable for the defense. On 12 December the
free Gemini quota ran out while we were testing, and the live site showed only errors. A demo can't
depend on that, so now the site switches to a backup model when the main one is out of quota,
answers the same request again from a cache without spending the quota, and, if no model can answer
at all, offers a ready example plan that is clearly labelled as an example made in advance. I also
added two things a real visitor needs: "shift the day by an hour", which moves all stops and checks
the opening hours again on the server without calling the model, and "add to calendar", which saves
the plan as a calendar file with a 2GIS link for every stop.

What surprised me most is that the bug we found was in our own rule, not in the model. While making
the example plans, the "with kids" button failed three times in a row. The agent did the sensible
thing for −10 °C and chose indoor museums, but our validator only counted a zoo or a park as a place
for children, so it rejected every winter plan. We changed the rule, added two indoor places we
were sure about (the dolphinarium and the ice-cream museum) and did not mark other places we had no
data on. Because this is a change to the rubric, we wrote the reason in DECISIONS and added a new
eval case. My lessons: a check can be wrong too, so a failing plan is worth reading before blaming
the agent; and a working demo depends on things outside the code, like free API limits and a free
server that falls asleep. Next time I would test the live site on real requests much earlier, not
a week before the defense. The old Gemini key that was committed to the repository in November has
been revoked, so the copy that stays in the git history no longer works.
