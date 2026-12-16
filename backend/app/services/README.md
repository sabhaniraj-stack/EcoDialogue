# backend/app/services

One module per pipeline step.

| File | Status | Pipeline step |
|---|---|---|
| `emissions.py` | **done, tested** | CO2 calculator: kWh, miles and answers -> kg CO2e per month with direct/upstream split, assumptions and not-modelled list |
| `predictor.py` | **done, tested** | step 5: loads the trained real-data models; predicts home kWh and vehicle miles from survey-coded inputs |
| `extractor.py` | placeholder | step 2: DeepSeek V4 Flash extraction (words only) |
| `validator.py` | placeholder | step 3: units, ranges, follow-up questions |
| `feature_builder.py` | placeholder | step 4: map chat answers to survey codes |
| `scenario_engine.py` | placeholder | step 6: SHAP drivers and what-if reruns |
| `vehicle_engine.py` | placeholder | C4: car lookup and Model B (needs dataset D2) |
| `explainer.py` | placeholder | step 8: grounded advice from the result object only |
| `faithfulness.py` | placeholder | step 9: every number in the advice must match the result |

## How the calculator works (`emissions.py`)
`monthly_footprint(FootprintInputs(...))` returns the verified result object: total and breakdown (home electricity, home fuel, car, flights, transit, waste, diet), each split into direct and upstream (well-to-tank and grid losses), the inputs, the factor set, assumptions, and what is not modelled.
- Home energy and household waste are per household and are divided by household size.
- Electric cars are costed as kWh per mile x UK grid factor (never zero); this agrees with DESNZ's own published electric-car factor within 2% (tested).
- Plug-in hybrids = petrol tailpipe + electricity. Their fuel upstream uses petrol's well-to-tank ratio because DESNZ's row mixes fuel and electricity.
- Annual / 12 = monthly. Yearly = 12 x monthly, not a forecast.
- Not modelled: shopping and goods, clothes, digital use, home construction and car manufacture, wood (biogenic), water.

`predictor.predict_home(profile, region="uk")` scales the US-trained home-energy models to typical UK use with the factors in `data/uk_calibration.json`; `region="us"` gives the raw output. Both raw values are always returned.

## Chat layer (done, tested)
- `validator.py` 15 cross-field rules (`validate`), clearing of error fields (`apply_errors`), follow-up questions (`follow_up`, `optional_questions`), list of assumed values (`assumed_values`)
- `feature_builder.py` answers -> survey codes (`to_home_profile`) and -> calculator inputs (`to_footprint_inputs`), with every assumption returned as a note; flight distance assumptions live here

## Explanations and scenarios (done, tested)
- `scenario_engine.py` `explain_home` (per-household SHAP drivers in kWh a year, grouped to original questions, additive, UK-scaled) and `run_scenarios` (13 scenarios: calculator, model rerun, assumption). Heat pump assumptions are constants at the top of the file.
- `pipeline.py` `analyse(profile)` returns the verified result object with per-stage timings; `compute(...)` is the footprint for one profile with an optional home-prediction cache.

## Advice (done, tested)
- `explainer.py` `build_display`, `llm_view` (all the LLM may see), `explain_template`, `explain` (LLM with retry and template fallback, full attempt log)
- `faithfulness.py` `check(text, result)`: every number must match the result; rule and idiom handling documented in the file. `ROUNDED_NUMBER_CAP` is 0.02.

## LLM extraction (done, tested with fakes; live call untested)
- `extractor.py` prompt generated from the model, `parse_json`, `merge`, `extract` (never raises), `DeepSeekClient` (needs a key).
- `sessions.py` in-memory session store (stand-in for Supabase); `metrics.py` per-endpoint latency recorder behind GET /metrics.
