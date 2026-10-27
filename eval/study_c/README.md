# eval/study_c

Study C, faithfulness and usability (RQ3, RQ4).

## Done: part 1, the number check on injected errors (`checker_benchmark.py`, results in `checker_results.md/json`)
60 random households, template advice as the faithful text (17 numbers each), checked against a pool of about 29 valid numbers from the result object. No LLM involved.

| Result | Value |
|---|---|
| Faithful text wrongly rejected | 0 of 60 (95% CI 0 to 6%) |
| Invented sentence or number word caught | 100% (60 of 60 each) |
| Random wrong number caught | 99.7% (299 of 300) |
| 1%, 5%, 20% nudges caught | 94%, 94%, 90% |
| Decimal slips caught | 82% |
| Two valid numbers swapped caught | **0% (0 of 300)** |
| Legitimate rounding to nearest ten wrongly rejected (2% rule) | 58% (35 of 60); 0% with a 5% cap |
| Check latency per text | p50 0.14 ms |

Causes of misses (verified): small nudges that land on a round number the rounding rule accepts (119 -> 120); decimal slips that collide with another valid number (116 -> 12 matches "12 times"). Swaps cannot be caught because the check knows a number exists, not which claim it belongs to. Headline rule (2%) was declared before the run; the 5% cap is reported as a sensitivity variant and is the sensible next default, but changing it now would be post hoc.

## Not done yet
- Part 2, first-reply failure rate of a real LLM (how often DeepSeek's first advice fails the check, and how often retry or the template is needed): needs a DeepSeek API key. The harness is ready (`explainer.explain(result, llm)` records every attempt: `first_pass_ok`, unmatched numbers, latency).
- Part 3, the usability pilot (SUS, task time, 8 to 12 adults): needs ethics approval first.
