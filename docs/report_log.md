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
