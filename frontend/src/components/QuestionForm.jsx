import React from "react";

export const GROUPS = [
  ["home", "Your home"],
  ["transport", "Getting around"],
  ["lifestyle", "Food and waste"],
];
const DISTANCE_FIELDS = ["car_distance_per_year", "rail_distance_per_year", "bus_distance_per_year", "taxi_distance_per_year"];

export function isVisible(q, answers) {
  if (q.only_if === "owns_car") return answers.owns_car === true;
  if (q.field === "distance_unit") return DISTANCE_FIELDS.some((f) => answers[f] !== undefined && answers[f] !== "");
  return true;
}

export function parseValue(q, raw) {
  if (raw === "" || raw === undefined) return undefined;
  if (q.type === "yes_no") return raw === "yes";
  if (q.type === "number" || q.type === "whole_number") return Number(raw);
  return raw;
}

function toRaw(q, value) {
  if (value === undefined) return "";
  if (q.type === "yes_no") return value ? "yes" : "no";
  return String(value);
}

function Field({ q, value, onChange, missing }) {
  const id = `f-${q.field}`;
  const common = { id, "aria-describedby": `${id}-help`, "aria-invalid": missing || undefined };
  let control;
  if (q.type === "choice" || q.type === "yes_no") {
    const options = q.type === "yes_no" ? ["yes", "no"] : q.choices;
    control = (
      <select {...common} value={toRaw(q, value)} onChange={(e) => onChange(parseValue(q, e.target.value))}>
        <option value="">Not answered</option>
        {options.map((o) => (
          <option key={o} value={o}>
            {o}
          </option>
        ))}
      </select>
    );
  } else {
    control = (
      <input
        {...common}
        type="number"
        inputMode="decimal"
        min={q.min ?? undefined}
        max={q.max ?? undefined}
        step={q.type === "whole_number" ? 1 : "any"}
        value={toRaw(q, value)}
        onChange={(e) => onChange(parseValue(q, e.target.value))}
      />
    );
  }
  return (
    <div className={`field${missing ? " missing" : ""}`}>
      <label htmlFor={id}>
        {q.question}
        {q.required && <span className="req"> required</span>}
      </label>
      {control}
      <small id={`${id}-help`}>{q.min != null && q.max != null ? `Between ${q.min} and ${q.max}` : " "}</small>
    </div>
  );
}

export default function QuestionForm({ questions, answers, onChange, missing = [] }) {
  return (
    <div className="form">
      {GROUPS.map(([g, title]) => {
        const qs = questions.filter((q) => q.group === g && isVisible(q, answers));
        if (!qs.length) return null;
        return (
          <fieldset key={g}>
            <legend>{title}</legend>
            {qs.map((q) => (
              <Field key={q.field} q={q} value={answers[q.field]} missing={missing.includes(q.field)} onChange={(v) => onChange(q.field, v)} />
            ))}
          </fieldset>
        );
      })}
    </div>
  );
}
