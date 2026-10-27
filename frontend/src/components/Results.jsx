import React, { useMemo, useState } from "react";
import BarChart from "./Charts.jsx";
import { parseValue } from "./QuestionForm.jsx";
import { clientTimings, median } from "../api.js";

const NAMES = {
  home_electricity: "Home electricity", home_fuel: "Home heating and cooking fuel", car: "Car", flights: "Flights",
  transit: "Public transport and taxis", waste: "Household waste", diet: "Food",
};
const fmt = (n) => Number(n).toLocaleString(undefined, { maximumFractionDigits: 0 });

function Section({ title, children, open = false }) {
  return (
    <details open={open}>
      <summary>{title}</summary>
      {children}
    </details>
  );
}

export default function Results({ result, advice, questions, onWhatIf, whatIf, busy }) {
  const changeable = questions.filter((x) => x.field !== "distance_unit");
  const [field, setField] = useState("car_fuel");
  const [value, setValue] = useState("");
  const chosen = changeable.find((x) => x.field === field) || changeable[0];
  const fp = result.footprint;
  const cats = useMemo(
    () => Object.entries(fp.breakdown).filter(([, v]) => v.kg_co2e_month > 0).sort((a, b) => b[1].kg_co2e_month - a[1].kg_co2e_month),
    [fp]
  );
  const drivers = (key) => result.drivers[key].drivers.map((d) => ({ label: `${d.factor} (${d.direction})`, value: Math.round(d.effect_kwh_year), color: d.effect_kwh_year > 0 ? "#b5532b" : "#2f7d4f" }));
  const t = result.timings_ms;
  const checkOk = advice.attempts[advice.attempts.length - 1].ok && !advice.template_failed_check;

  return (
    <div className="results">
      <section className="hero" aria-live="polite">
        <p className="eyebrow">Your estimated footprint</p>
        <p className="big">
          {fmt(fp.kg_co2e_month)} <span>kg CO2e per month</span>
        </p>
        <p>
          About {(fp.kg_co2e_year / 1000).toFixed(1)} tonnes a year. This is a <strong>modelled estimate</strong>, not a measurement.
        </p>
      </section>

      <section>
        <h2>Advice</h2>
        <p className="advice">{advice.text}</p>
        <p className="badge-row">
          <span className={`badge ${checkOk ? "ok" : "bad"}`}>{checkOk ? "Every number checked against your result" : "Number check failed"}</span>
          <span className="badge">Written by {advice.source === "llm" ? "the language model" : "a template"}</span>
        </p>
      </section>

      <section>
        <h2>Where it comes from</h2>
        <BarChart ariaLabel="Footprint by source, kg CO2e per month" unit="kg CO2e per month" items={cats.map(([k, v]) => ({ label: NAMES[k], value: v.kg_co2e_month }))} />
        <table>
          <caption className="sr">Footprint by source</caption>
          <thead>
            <tr><th>Source</th><th>kg CO2e / month</th><th>of which upstream</th></tr>
          </thead>
          <tbody>
            {cats.map(([k, v]) => (
              <tr key={k}><td>{NAMES[k]}</td><td>{fmt(v.kg_co2e_month)}</td><td>{fmt(v.upstream_kg_co2e_month)}</td></tr>
            ))}
          </tbody>
        </table>
      </section>

      <section>
        <h2>What would help most</h2>
        {result.scenarios.length === 0 && <p>No change makes a noticeable difference for your answers.</p>}
        <ol className="scenarios">
          {result.scenarios.map((s) => (
            <li key={s.id}>
              <strong>{s.title}</strong>
              <span className="save">saves {fmt(s.saving_kg_co2e_month)} kg a month ({fmt(s.saving_percent_of_total)}%)</span>
              <small>Effort: {s.effort}. Method: {s.method}.{s.note ? ` ${s.note}` : ""}</small>
            </li>
          ))}
        </ol>
        {result.scenarios_not_ranked.length > 0 && (
          <Section title={`${result.scenarios_not_ranked.length} smaller or uncertain changes`}>
            <ul>
              {result.scenarios_not_ranked.map((s) => (
                <li key={s.id}>{s.title}: {s.saving_kg_co2e_month} kg a month. {s.note}</li>
              ))}
            </ul>
          </Section>
        )}
        <form className="whatif" onSubmit={(e) => { e.preventDefault(); onWhatIf({ [field]: parseValue(chosen, value) }); }}>
          <h3>Try your own change</h3>
          <label>
            Answer to change
            <select value={field} onChange={(e) => { setField(e.target.value); setValue(""); }}>
              {changeable.map((x) => <option key={x.field} value={x.field}>{x.question}</option>)}
            </select>
          </label>
          <label>
            New value
            {chosen.type === "choice" || chosen.type === "yes_no" ? (
              <select value={value} onChange={(e) => setValue(e.target.value)}>
                <option value="">Choose</option>
                {(chosen.type === "yes_no" ? ["yes", "no"] : chosen.choices).map((o) => <option key={o} value={o}>{o}</option>)}
              </select>
            ) : (
              <input type="number" value={value} min={chosen.min ?? undefined} max={chosen.max ?? undefined} step="any" onChange={(e) => setValue(e.target.value)} />
            )}
          </label>
          <button type="submit" disabled={busy || value === ""}>Compare</button>
          {whatIf && (
            <p role="status">
              New total {fmt(whatIf.new_kg_co2e_month)} kg a month, a change of {whatIf.change_kg_co2e_month > 0 ? "+" : ""}{fmt(whatIf.change_kg_co2e_month)} kg.
            </p>
          )}
        </form>
      </section>

      <section>
        <h2>What drives your home energy</h2>
        <p>Compared with a typical survey home. These are patterns the model learned, not cause and effect.</p>
        <h3>Electricity ({fmt(result.drivers.electricity.predicted_kwh_year)} kWh a year; typical home {fmt(result.drivers.electricity.typical_home_kwh_year)})</h3>
        <BarChart ariaLabel="Drivers of electricity use, kWh per year" unit="kWh a year" items={drivers("electricity")} />
        <h3>Gas, LPG or oil ({fmt(result.drivers.other_fuel.predicted_kwh_year)} kWh a year; typical home {fmt(result.drivers.other_fuel.typical_home_kwh_year)})</h3>
        <BarChart ariaLabel="Drivers of fuel use, kWh per year" unit="kWh a year" items={drivers("other_fuel")} />
      </section>

      <section>
        <Section title="Assumptions and what is not included">
          <ul>{fp.assumptions.map((a) => <li key={a}>{a}</li>)}</ul>
          <p>Not included: {fp.not_modelled.join(", ")}.</p>
          {result.notes.length > 0 && <ul>{result.notes.map((n) => <li key={n}>{n}</li>)}</ul>}
        </Section>
        <Section title="Speed">
          <table>
            <caption className="sr">Time taken by each stage</caption>
            <thead><tr><th>Stage (server)</th><th>ms</th></tr></thead>
            <tbody>{Object.entries(t).map(([k, v]) => <tr key={k}><td>{k.replace(/_/g, " ")}</td><td>{v}</td></tr>)}</tbody>
          </table>
          <p>
            Round trips measured in this browser: {clientTimings.length} calls, median {median(clientTimings.map((c) => c.ms))} ms.
          </p>
          <small>Models: {Object.values(result.versions.models).join(", ")}. Factors: {result.versions.factor_set}.</small>
        </Section>
      </section>
    </div>
  );
}
