# Report log

A running journal for the final report. One section per step, newest last. Each entry: what was built, why, how it was measured, the numbers, decisions and limits. Raw measurements are in `eval/benchmarks/history.jsonl`; this file explains them.

Conventions: timings are p50 (median) in milliseconds on one machine (Windows 11, 12 threads, 16 GB RAM, Python 3.14, scikit-learn 1.9.1, XGBoost 3.4.1); accuracy is on held-out test rows; "modelled estimate" always means not a measurement.

## Step A: chat schema, validator, feature builder (2026-10-27)

**What.** Replaced the synthetic 19-field schema with a real-data chat schema (`backend/app/schema.py`): 38 questions in plain English and metric units (18 required, 20 optional), one registry (`FIELDS`) that drives the Pydantic model, the follow-up questions and the mapping to survey variables. A validator (`services/validator.py`) with 15 cross-field rules (errors are cleared and re-asked, warnings need confirmation). A feature builder (`services/feature_builder.py`) that converts answers to the survey codes the models expect and to calculator inputs. The old schema moved to `backend/app/legacy/`.

**Why.** The proposal's constrained-conversation contribution (C1) needs every field the model uses to be collected in exact categories. Required fields were chosen from the SHAP top drivers of the two home-energy models (heating fuel, water heating fuel, floor area, TVs, fridges, washer loads, household size, bedrooms, windows, air conditioning, home type); optional fields are filled by the model with typical values and the result says so.

**Design decisions.**
- Lenient parsing of LLM output (`ExtractedProfile.from_llm`): keep valid fields, drop invalid or unknown ones and report them. One bad value costs one follow-up, not the whole answer. The count of rejected fields is the "invented or invalid values" metric for Study B.
- Deterministic follow-up questions (no LLM call), at most 3 per turn.
- Flights are asked as numbers of return flights (people know that, not kilometres). Distances per flight are stated assumptions: domestic 530 km, short-haul 1,500 km, long-haul 6,000 km one way, doubled for return.
- Waste is optional; if not given it is excluded and the result says so, rather than inventing a bag weight.
- Survey codes are checked against the official RECS codebook in a test, so a mapping typo cannot silently feed the model a wrong category.

**Measurements.**
| Item | Value |
|---|---|
| Questions | 38 (18 required, 20 optional) |
| Cross-field validator rules | 15 |
| Pydantic parse of a full profile | p50 0.004 ms |
| Lenient parse with 3 bad fields | p50 0.020 ms |
| Validate (15 rules) | p50 about 0.001 ms |
| Follow-up question selection | p50 0.003 ms |
| Answers to survey codes | p50 0.003 ms |
| Answers to calculator inputs | p50 0.006 ms |
| Whole deterministic chat layer | under 0.05 ms (models take about 29 ms; the LLM will dominate) |
| Tests | 44 -> 91 passed, 12 s |
| Code | 1,433 -> 1,874 lines |

**Limits.** The validator rules are judgement-based thresholds (for example under 8 m2 per bedroom, over 50,000 miles a year). They are not yet tuned against real user answers; the pilot should count how often warnings fire. Climate is fixed to the survey's "Marine" zone for all UK users.

## Step B: per-user SHAP, what-if scenarios, analysis pipeline (2026-10-27)

**What.** `services/scenario_engine.py`: SHAP drivers for one household (grouped back to the original questions, scaled by the UK factor so they add up to the number shown) and 13 ranked what-if scenarios. `services/pipeline.py`: one call (`analyse`) that validates, predicts, computes the footprint, explains and runs scenarios, with every stage timed inside the result object.

**Why.** Contribution C2: a per-person explanation plus feasible what-if changes, rather than a bare total (the gap the proposal found in PCCT). Scenarios are the answer to "which change would help most".

**Design decisions.**
- Three scenario methods, labelled in the output: *calculator* (car fuel, distance, flights, diet: deterministic), *model rerun* (insulation, draught-proofing, thermostat, tumble dryer: reruns the survey models, labelled "indicative" because it is an association between survey homes, not a controlled experiment), *assumption* (heat pump).
- Heat pump: the survey cannot say how efficient a heat pump is, so the scenario uses stated assumptions (all gas, LPG or oil use is heating and hot water; boiler efficiency 85%; heat pump seasonal efficiency 3.0). These are typical values, not measured or from DESNZ, and are shown in the scenario note. Change them in `scenario_engine.py` if better figures are found.
- Calculator-only scenarios reuse the cached home-model predictions. A test proves the models run only 5 times (1 baseline + 4 model-rerun scenarios) for 13 scenarios.
- Negligible (under 0.5 kg a month) and harmful scenarios are kept in `scenarios_not_ranked`, not hidden, so the report can quote them.

**Measurements** (one typical 2-person UK home, 40 runs).
| Stage | p50 (ms) | p95 (ms) |
|---|---|---|
| validate | 0.01 | 0.01 |
| models + footprint | 28.7 | 30.3 |
| SHAP drivers (2 models) | 60.1 | 62.2 |
| 13 scenarios (4 rerun the models) | 116.1 | 121.2 |
| **whole analysis** | **204.6** | **210.5** |
Other: SHAP explainers take 175 ms to build once (cold start); result object 9.5 KB; 13 scenarios defined, all 13 apply to this home, 8 ranked; tests 91 -> 102; code 1,874 -> 2,130 lines.

**Accuracy checks (tests).** SHAP is additive: typical home + sum of effects = prediction within 1 kWh. Calculator scenarios match hand calculation exactly: one fewer long-haul return flight = 12,000 km x 0.15282 / 12 = 152.82 kg CO2e a month; omnivore (medium) to vegan = (5.63 - 2.89) x 365 / 12 = 83.35 kg a month.

**Findings worth quoting.**
- For the demo home (582 kg CO2e a month), the biggest single changes are flights (one fewer long-haul return flight saves 26%), an electric car (20%), going vegan (14%) and a heat pump (9%, assumption-based). The survey models find small effects from insulation, draught-proofing, the thermostat and a tumble dryer (about 1.4 to 2.6 kg a month each). Respondent-reported insulation is a weak signal, so treat these as indicative.
- Top electricity drivers for this home: no air conditioning, gas heating, house type, gas water heating, floor area (all lowering use compared with a typical US survey home).

**Limits.** SHAP shows what the model learned from US survey homes, not cause and effect. The home-energy models explain only part of the variation (R2 0.52 and 0.69), so scenario effects from model reruns are approximate. The first call after start-up is slow (about 2 s including library imports and the SHAP build).

## Step C: advice writer, LLM wrapper, number checker (2026-10-27)

**What.** `services/explainer.py`: `build_display` (every number the advice may quote, rounded once in code), `explain_template` (deterministic advice), `explain` (LLM wrapper: shows the LLM only `llm_view`, checks its text, retries up to 2 times with feedback naming the wrong numbers, falls back to the template, never crashes if the LLM fails, records every attempt). `services/faithfulness.py`: the number check.

**Why.** Contribution C3. The proposal's argument: language models make arithmetic mistakes (Kadlcik et al. 2023) and Explingo checks narratives with a second LLM; here a program checks every number against the result the writer was given.

**The rule.** Every number in the text must match a number in the result (numeric values and numbers written inside its text such as "2026" or "12 times"), within rounding: exact to the digits written, or for round numbers of 100 or more (such as 2,700) within half the last place and 2% of the value. Spelled-out numbers ("two", "half") are rejected unless the same word is in the result's own text. Chemical names (CO2e, m2), ordinals (1st) and the idiom "double-check" are ignored.

**Bug found by a property test.** The template's own sentence "please double-check them" was rejected because "double" is a number word (a false positive on faithful text, found on 30 random households). Fixed by treating "double-check" as an idiom; now 0 of 60 faithful texts are rejected.

**Measurements.**
| Item | Value |
|---|---|
| Template advice | 171 words, 17 numbers, pool of 29 valid numbers |
| What the LLM would see | 3.0 KB of JSON |
| Build display numbers | p50 0.014 ms |
| Write template advice | p50 0.008 ms |
| Extract valid numbers | p50 0.143 ms |
| Number check | p50 0.128 ms |
| Whole `explain` with a fake LLM | p50 0.31 ms |
| Tests | 102 -> 127 passed |
| Code | 2,130 -> 2,452 lines |
Run-to-run noise on timings, measured by repeating the benchmark with no code change: about 5% (batch throughput up to 15%).

**Checker evaluation** (`eval/study_c`, injected errors, 60 households, 17 numbers per text): faithful text never rejected (0 of 60); invented sentences and number words caught 100%; random wrong numbers 99.7%; 1% to 20% nudges 90 to 94%; decimal slips 82%; **swapping two valid numbers 0%**. Legitimate rounding to the nearest ten was rejected 58% of the time under the strict 2% rule and 0% under a 5% cap (detection unchanged). The headline rule was declared before the run and is not changed because of the result; the 5% cap is reported as a variant and recommended as the next default (a post hoc choice, to be flagged).

**Limits for the write-up.** Numerical consistency only: it does not judge whether advice is sensible. It cannot detect swapped valid numbers; the template binds numbers to claims, so only an LLM writer can swap them. Detection of a wrong number depends on the pool size (about 29 numbers). The real LLM's first-reply failure rate is not measured yet (needs the DeepSeek key).

## Step D: LLM extractor, API, database SQL, Study B harness (2026-10-27)

**What.**
- `services/extractor.py`: prompt generated from the Pydantic model (so it cannot drift), 2 worked examples, known answers passed in, robust JSON parsing (bare, fenced, wrapped in prose), merge with correction reporting, `DeepSeekClient` (logs requested and reported model version, latency, tokens per call).
- API wired end to end: `/chat`, `/profile` (form path), `/confirm`, `/scenario`, `/questions`, `/metrics`, `/health`, `DELETE /session/{id}`; sessions in memory; every response and every HTTP response carries timings.
- `database/migrations/0001_init.sql`: 8 tables, RLS everywhere, no personal-data columns, cascade deletion.
- Study B: 12 described households with gold answers, scoring code, runner with oracle / noisy / deepseek sources.

**Why.** O2 and C1 (constrained conversation feeding the model), O6 (prototype), deletion on request and logging of model versions (proposal section 3.3 and 3.4), and Studies B and C need the extraction and advice attempts logged per call.

**Design decisions.**
- The `/profile` form path is both the "standard form" baseline plumbing and the way to demo with no LLM key.
- An LLM failure never fails a request: extraction records the error and asks the next question; advice falls back to the template.
- Prompt and schema share one source of truth; a test checks every field appears in the prompt.
- No Supabase project yet, so sessions live in memory and the SQL is checked but not run.

**Measurements** (in-process client, no network, LLM replaced by an instant fake).
| Endpoint | p50 (ms) | p95 (ms) |
|---|---|---|
| GET /health | 3.3 | 4.6 |
| POST /profile (full form) | 3.6 | 5.1 |
| POST /chat (instant fake LLM) | 6.2 | 7.9 |
| POST /scenario | 32.9 | 38.0 |
| **POST /confirm (full analysis + advice)** | **142.2** | **159.6** |
Stages of one /confirm: models and footprint 30.4 ms, SHAP drivers 51.1, scenarios 51.3, advice 0.8, other under 0.1. Response 11.4 KB. Scenario time depends on the answers: a household that answered the optional insulation, draught, thermostat and dryer questions triggers 4 extra model reruns (116 ms instead of 51 ms in the Step B benchmark). Extraction prompt 925 words (5,465 characters) sent with every message: build 1.5 ms, parse 0.003 ms. Tests 127 -> 164. Code 2,452 -> 2,802 lines (test lines 849).

**Not measured (needs a DeepSeek key).** Real LLM latency, token cost, extraction accuracy (Study B), first-reply advice failure rate (Study C part 2), model version reported by the API. The client follows DeepSeek's OpenAI-style chat API but has never called the live service, and the model id is configuration (`DEEPSEEK_MODEL`).

**Limits.** Sessions are lost on restart. The 12 Study B descriptions were written by the developer, so they match the schema's vocabulary more closely than real users will: extend and vary them. The form baseline is not automated.

## D2 found: US EPA fuel economy data (2026-10-27)

The proposal's D2 ("EV vs ICE Vehicle Specs 2015 to 2026", source to be documented) could not be found by title. Its figures match the public US EPA fuel economy file (fueleconomy.gov) filtered to model years 2015 to 2026: 63 makes (exact), 15,455 vehicles (proposal 15,301), 3,098 model names (proposal 3,079), EV tailpipe CO2 zero for all 1,373 EVs, CO2 vs 1/MPG correlation 0.9976 for plain petrol cars (proposal 0.998), and the 33.7 kWh per gallon-equivalent method within 0.6% of the EPA's own electricity figure. Identified as a near match, not a proven identical copy. Full audit: `docs/data_audit_d2.md`. Model B and the vehicle engine are now unblocked.

## Step E: Supabase layer, D2 identified, frontend, start-up warm-up (2026-10-27)

**What.**
- Supabase: the user ran `0001_init.sql`; verified live that all 8 tables exist, the anon key sees no user data and is refused every write (HTTP 401, error 42501: row-level security works). Wrote the persistence layer (`db/store.py`), the seed SQL for the 109 emission factors, `check_supabase.py`, a Storage upload with hash verification, and an `eval_runs` sync. **Blocked:** the service-role key supplied was rejected ("Invalid API key"); decoded locally, its payload names no project or role (179 characters against 208 for the anon key), so it was mistyped. Nothing that needs it has been run live.
- D2 identified as the US EPA fuel economy data (`docs/data_audit_d2.md`).
- React frontend: form built from the API, optional chat, confirmation, results with charts, ranked changes, what-if, drivers, assumptions, a Speed section; example household link; tests; production build.
- Start-up warm-up: the first analysis after a server start took 2,221 ms (SHAP explainers, library loading); the server now warms up on start and the first call takes 244 ms.

**Why.** Section 3.4 of the proposal (React, FastAPI, Supabase with row-level security and deletion on request); usability needs a UI; the first-user delay would have shown up in the pilot.

**Design decisions.**
- Database writes run as background tasks and never fail a request; the key is only ever sent to the Supabase URL and never appears in a response, a log, a stored row or a commit.
- Tests, benchmarks and the browser check set `ECODIALOGUE_PERSIST=0`: they must never write to the real database. (The first run of the new benchmark did attempt writes with the bad key; it failed harmlessly, and the benchmark now switches persistence off.)
- Frontend renders from `GET /questions` (type, choices, ranges), so the form cannot drift from the schema; no key is needed to use the app.
- A text table accompanies every chart; light and dark themes follow the system; focus rings are always visible.

**Measurements.**
| Item | Value |
|---|---|
| First `/confirm` after server start | 2,221 ms -> 244 ms with warm-up (9 times faster); warm 217 ms through the proxy |
| `/profile`, `/scenario` through the proxy | 24 ms, 32 ms |
| Production bundle | 296 KB JS (100 KB gzipped) + 4 KB CSS; built in 2.3 s |
| Real Chrome, production build, 4 runs (phone and desktop, light and dark) | 0 failures; first paint 64 to 164 ms; confirm click to results 294 to 469 ms; 4 requests, 110 KB first load; JS heap about 5 MB; about 2,000 DOM nodes |
| Layout and accessibility | no sideways scrolling at 390 px or 1280 px; 0 unlabelled controls; every chart named; 1 h1; no console errors |
| Tests | 164 -> 175 backend (about 30 s), 13 frontend (4 s) |
| Code | 2,802 -> 3,502 Python lines (plus the frontend) |

**Problems found and fixed on the way (worth a sentence in the report).** Long dropdown options made the form overflow on a phone (grid and fieldset children did not shrink); fixed with `min-width: 0` and caught by the real-browser check, which the jsdom unit tests cannot see. A long chart label was clipped; labels now wrap. A missing favicon produced a console 404. The shell tool corrupted backslashes in inline commands three times (regexes, a `\n` in a Windows path); a scan for control characters now follows every patch.

**Not measured / caveats.**
- Timings in the latest benchmark are 13 to 23% slower than the previous record (single-row prediction 14.4 -> 16 to 18 ms, batch throughput down) with unchanged prediction code. The machine was 35% busy with other work (OneDrive and Windows Defender after thousands of files were installed into `frontend/node_modules` inside a synced folder). Compare benchmark records only from an idle machine; the earlier ±5% noise figure was measured on a quiet one. Recommend keeping the project outside OneDrive, or excluding `node_modules`.
- Persistence, Storage upload and the eval sync have run only against fakes (and the anon-key checks above), not with a working service key. The database round trip, cascade deletion and write latency are therefore unmeasured.
- The frontend has not been tested with a real screen reader, on a real phone, or by real users. Only automated checks in Chrome.
