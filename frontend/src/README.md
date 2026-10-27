# frontend/src

- `App.jsx` the three steps (answer, check, results), chat, session handling, error messages, the `?example=` links
- `api.js` the API client; records the browser-measured time of every call
- `example.js` the example household
- `components/` form, charts, results
- `fixtures/` real API responses used by the tests (regenerate with `python scripts/make_frontend_fixtures.py`)
- `styles.css` light and dark themes (follows the system setting), mobile first, visible focus rings
- `app.test.jsx` 13 tests: question helpers, form, results, the whole flow with the API mocked, server-down and refused-request messages, chart label wrapping
