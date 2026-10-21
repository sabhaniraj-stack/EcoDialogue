# backend/app/api

HTTP endpoints. Currently skeletons that return 501 (not implemented).

- `chat.py` POST /chat: user message in, follow-up question or fields to confirm out
- `confirm.py` POST /confirm: user confirms fields, then Model A runs (rejects incomplete profiles with 422)
- `scenario.py` POST /scenario: rerun the model on a feasible change
