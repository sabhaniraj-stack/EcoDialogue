# frontend

React + Chart.js app (Vite). It builds its form from the API (`GET /questions`), so it works with no language-model key; with a key it also offers the chat box.

## Run
```
cd backend && uvicorn app.main:app --port 8000        (the API; warms the models up on start)
cd frontend && npm install && npm run dev              (http://localhost:5173, forwards /api/* to the API)
npm run build                                          (production bundle in dist/)
npm test                                               (13 tests)
```
Node.js 24 is installed at `C:\Program Files\nodejs` (add it to PATH in a new terminal). Try `http://localhost:5173/?example=form` (fills the form with an example household) or `?example=results` (runs it and shows the results).

## Screens
1. **Answer**: chat (if the server has a key) and the form (39 questions in three groups; the car questions appear only for car owners; required ones are marked). "Try an example household" fills it in.
2. **Check**: every answer listed; only confirmed answers are used.
3. **Results**: headline kg CO2e a month, advice with the "every number checked" badge, bar chart and table by source, ranked changes with effort and method, a what-if box (pick any answer, pick a new value), SHAP drivers of home energy, assumptions and what is not included, and a Speed section (server stages and browser round trips). "Start again and delete my data" deletes the session.

## Measured (production build, real Chrome; `python scripts/ui_check.py --prod`)
Bundle 296 KB JavaScript (100 KB gzipped) + 4 KB CSS. First paint about 80 ms, confirm click to results about 370 ms, 4 requests, 5 MB JS heap, about 2,000 DOM nodes. No sideways scrolling at 390 px or 1280 px, every control labelled, every chart has a text name, light and dark mode both pass. See `eval/screenshots/`.

- `src/` source, `public/` static files, `e2e/` the real-browser check
