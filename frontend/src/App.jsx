import React, { useEffect, useState } from "react";
import { api } from "./api.js";
import { EXAMPLE } from "./example.js";
import QuestionForm from "./components/QuestionForm.jsx";
import Results from "./components/Results.jsx";

function Chat({ enabled, onProfile, sessionId, setSessionId, setBusy, busy, setError }) {
  const [text, setText] = useState("");
  const [log, setLog] = useState([]);
  if (!enabled) {
    return <p className="note">Chat needs a language-model key on the server. You can still answer with the form below.</p>;
  }
  const send = async (e) => {
    e.preventDefault();
    if (!text.trim()) return;
    const mine = text;
    setText("");
    setBusy(true);
    setError("");
    setLog((l) => [...l, { who: "you", text: mine }]);
    try {
      const r = await api.chat(sessionId, mine);
      setSessionId(r.session_id);
      setLog((l) => [...l, { who: "bot", text: r.reply || "Thanks." }]);
      onProfile(r);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="chat">
      <div className="log" aria-live="polite">
        {log.length === 0 && <p className="note">Describe your home and lifestyle in your own words, for example: "We live in a 3-bed semi, gas heating, two of us, I drive a diesel about 8,000 miles a year."</p>}
        {log.map((m, i) => <p key={i} className={m.who}><strong>{m.who === "you" ? "You" : "EcoDialogue"}:</strong> {m.text}</p>)}
      </div>
      <form onSubmit={send}>
        <label htmlFor="chat-input" className="sr">Your message</label>
        <textarea id="chat-input" rows={3} value={text} onChange={(e) => setText(e.target.value)} placeholder="Tell us about your home, travel and food" />
        <button type="submit" disabled={busy || !text.trim()}>Send</button>
      </form>
    </div>
  );
}

export default function App() {
  const [health, setHealth] = useState(null);
  const [questions, setQuestions] = useState([]);
  const [answers, setAnswers] = useState({});
  const [sessionId, setSessionId] = useState(null);
  const [feedback, setFeedback] = useState(null);
  const [step, setStep] = useState("answer");
  const [result, setResult] = useState(null);
  const [advice, setAdvice] = useState(null);
  const [whatIf, setWhatIf] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([api.health(), api.questions()])
      .then(([h, q]) => { setHealth(h); setQuestions(q); })
      .catch(() => setError("Cannot reach the EcoDialogue server. Start it with: uvicorn app.main:app --port 8000 (in the backend folder)."));
  }, []);

  // /?example=form fills the form with an example household; /?example=results also runs it, for demos and screenshots
  useEffect(() => {
    const ex = new URLSearchParams(window.location.search).get("example");
    if (!ex || questions.length === 0) return;
    setAnswers(EXAMPLE);
    if (ex !== "results") return;
    (async () => {
      setBusy(true);
      try {
        const p = await api.profile(null, EXAMPLE);
        setSessionId(p.session_id);
        const r = await api.confirm(p.session_id);
        setResult(r.result);
        setAdvice(r.advice);
        setStep("results");
      } catch (err) {
        setError(err.message);
      } finally {
        setBusy(false);
      }
    })();
  }, [questions.length]);

  // every question is sent; a blank one goes as null so the server forgets any earlier value
  const clean = () => Object.fromEntries(questions.map((q) => [q.field, answers[q.field] === "" ? null : answers[q.field] ?? null]));
  const takeProfile = (r) => {
    setAnswers((a) => ({ ...a, ...r.profile }));
    setFeedback(r);
    if (r.complete) setStep("confirm");
  };

  const submitForm = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const r = await api.profile(sessionId, clean());
      setSessionId(r.session_id);
      takeProfile(r);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const confirm = async () => {
    setBusy(true);
    setError("");
    try {
      const r = await api.confirm(sessionId);
      setResult(r.result);
      setAdvice(r.advice);
      setWhatIf(null);
      setStep("results");
      window.scrollTo({ top: 0 });
    } catch (err) {
      setError(err.status === 422 && err.detail?.missing ? `Still needed: ${err.detail.missing.join(", ")}` : err.message);
    } finally {
      setBusy(false);
    }
  };

  const tryChange = async (changes) => {
    setBusy(true);
    setError("");
    try {
      setWhatIf(await api.scenario(sessionId, changes));
    } catch (err) {
      setError(err.status === 422 ? "That change could not be used. Check the value." : err.message);
    } finally {
      setBusy(false);
    }
  };

  const restart = async () => {
    if (sessionId) api.deleteSession(sessionId).catch(() => {});
    setAnswers({}); setSessionId(null); setFeedback(null); setResult(null); setAdvice(null); setWhatIf(null); setStep("answer"); setError("");
  };

  const label = (f) => questions.find((q) => q.field === f)?.question || f;

  return (
    <main>
      <header>
        <h1>EcoDialogue</h1>
        <p>Estimate your carbon footprint, see what drives it, and what would help most. Results are modelled estimates, not measurements.</p>
      </header>

      {error && <p className="alert" role="alert">{error}</p>}

      {step === "answer" && (
        <>
          <section>
            <h2>Tell us in your own words</h2>
            <Chat enabled={!!health?.llm_configured} onProfile={takeProfile} sessionId={sessionId} setSessionId={setSessionId} setBusy={setBusy} busy={busy} setError={setError} />
          </section>
          <form onSubmit={submitForm}>
            <h2>Or answer the questions</h2>
            <p className="note">Questions marked required are needed. The rest are optional and make the estimate more personal.</p>
            <button type="button" className="secondary" onClick={() => setAnswers(EXAMPLE)}>Try an example household</button>
            <QuestionForm questions={questions} answers={answers} onChange={(f, v) => setAnswers((a) => ({ ...a, [f]: v }))} missing={feedback?.missing_required || []} />
            {feedback && (
              <div className="feedback" role="status" aria-live="polite">
                <p>{feedback.reply}</p>
                {feedback.issues?.length > 0 && <ul>{feedback.issues.map((i) => <li key={i.code} className={i.severity}>{i.message}</li>)}</ul>}
              </div>
            )}
            <button type="submit" disabled={busy || questions.length === 0}>{busy ? "Checking..." : "Check my answers"}</button>
          </form>
        </>
      )}

      {step === "confirm" && (
        <section>
          <h2>Please check your answers</h2>
          <p>Only answers you confirm are used. You can go back and change any of them.</p>
          {feedback?.issues?.length > 0 && (
            <div className="feedback" role="alert">
              <p>Some answers look unusual. Check them before you confirm.</p>
              <ul>{feedback.issues.map((i) => <li key={i.code} className={i.severity}>{i.message}</li>)}</ul>
            </div>
          )}
          <table>
            <caption className="sr">Your answers</caption>
            <tbody>
              {Object.entries(answers).filter(([, v]) => v !== undefined && v !== "").map(([k, v]) => (
                <tr key={k}><th scope="row">{label(k)}</th><td>{typeof v === "boolean" ? (v ? "yes" : "no") : String(v)}</td></tr>
              ))}
            </tbody>
          </table>
          <div className="actions">
            <button type="button" className="secondary" onClick={() => setStep("answer")}>Change answers</button>
            <button type="button" onClick={confirm} disabled={busy}>{busy ? "Calculating..." : "Confirm and calculate"}</button>
          </div>
        </section>
      )}

      {step === "results" && result && advice && (
        <>
          <Results result={result} advice={advice} questions={questions} onWhatIf={tryChange} whatIf={whatIf} busy={busy} />
          <div className="actions">
            <button type="button" className="secondary" onClick={() => setStep("answer")}>Change answers</button>
            <button type="button" className="secondary" onClick={restart}>Start again and delete my data</button>
          </div>
        </>
      )}

      <footer>
        <p>Research prototype for personal reflection, not for official carbon reporting. No names are stored; you can delete your session at any time.</p>
      </footer>
    </main>
  );
}
