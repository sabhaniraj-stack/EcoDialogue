# eval/study_b

Study B, extraction (RQ2): does schema-constrained conversation capture the 19+ facts more completely and with fewer invented values than an unconstrained LLM and a form?

- `descriptions.json` 12 written lifestyle descriptions with gold answers (211 gold facts). Only facts the text states are gold; anything an extractor adds that the text does not say counts as INVENTED. **Extend to about 50 before the real run**; add varied wording, per-month distances and ambiguous cases.
- `metrics.py` scoring: correct / wrong / invented / missed per fact, precision, recall, F1 with a bootstrap interval over cases, follow-ups still needed.
- `run_study_b.py --source oracle|noisy|deepseek`.

## Status
| Run | Result | Meaning |
|---|---|---|
| oracle | F1 1.0, 211/211 correct, 1.92 follow-ups per case | scoring code is right; **1.92 is the floor**: people do not mention everything, so even perfect extraction leaves about two required questions |
| noisy (simulated 15% dropped, 10% corrupted, 10% invented) | F1 0.864, 10 wrong, 9 invented, 26 missed, 4.0 follow-ups | metrics respond to errors as expected; NOT a result about LLMs |
| deepseek | not run | needs `DEEPSEEK_API_KEY`; runs constrained and unconstrained on the same descriptions and model |

The form condition needs people (time, errors, SUS) and belongs to the pilot after ethics approval.
