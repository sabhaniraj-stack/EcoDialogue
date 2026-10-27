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
