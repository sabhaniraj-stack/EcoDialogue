# Study C part 1: the number check on injected errors

60 random households; the template advice is the faithful text (17.1 numbers per text). Each text is checked against a pool of about 29 valid numbers (range 26 to 32) taken from the result object. Check latency per text: p50 0.138 ms, p95 0.315 ms. No LLM involved.

Headline rule: a rounded round number (such as 2,700) must be within 2% of the true value. Variant: 5%.

## False positives (faithful text wrongly rejected)

| Text | rule | n | flagged | rate | 95% CI |
|---|---|---|---|---|---|
| faithful | 2% | 60 | 0 | 0.0 | [0, 0.06] |
| legit_rounding | 2% | 60 | 35 | 0.583 | [0.457, 0.699] |
| faithful | 5% | 60 | 0 | 0.0 | [0, 0.06] |
| legit_rounding | 5% | 60 | 0 | 0.0 | [0, 0.06] |

## Detection of injected errors (headline 2% rule; the 5% variant in brackets)

| Error type | n | caught | detection rate | 95% CI | 5% variant rate |
|---|---|---|---|---|---|
| nudge_1pct | 154 | 145 | 0.942 | [0.893, 0.969] | 0.942 |
| nudge_5pct | 273 | 256 | 0.938 | [0.903, 0.961] | 0.938 |
| nudge_20pct | 292 | 264 | 0.904 | [0.865, 0.933] | 0.904 |
| decimal_slip | 300 | 246 | 0.82 | [0.773, 0.859] | 0.81 |
| random_number | 300 | 299 | 0.997 | [0.981, 0.999] | 0.997 |
| invented_sentence | 60 | 60 | 1.0 | [0.94, 1.0] | 1.0 |
| number_word | 60 | 60 | 1.0 | [0.94, 1.0] | 1.0 |
| swap_two_valid | 300 | 0 | 0.0 | [0, 0.013] | 0.0 |

## Reading
- Inventions (a new number in a new sentence, a number word) and random numbers are caught almost always; text that was not changed is never rejected.
- Misses on small nudges (1% to 20%) are changes that land on a round number the rounding rule accepts (for example 119 changed to 120); checked on the 1% misses: all were of this kind. The rule cannot tell such an error from legitimate rounding.
- Misses on decimal slips are chance collisions: the wrong number equals another number in the pool (for example 116 changed to 12, which matches the '12 times' in the assumptions; checked on 35 misses: 22 matched other display numbers, 13 matched numbers inside the assumption and note texts). Detection therefore depends on the pool size above.
- Swapping two valid numbers is never caught: the check confirms a number exists in the result, not that it belongs to that claim. The template binds each number to its claim, so swaps can only come from an LLM writer. This is the main limit of contribution C3 and should be stated in the write-up.
- Rounding: the 2% rule is strict on purpose (the LLM is told not to round at all) and rejects many nearest-ten roundings of three-digit numbers; the 5% variant accepts them at no measurable cost in detection of larger errors. The headline rule was declared before this run and is not changed because of it.
