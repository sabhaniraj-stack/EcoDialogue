import React from "react";
import { render, screen, within, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi, beforeEach } from "vitest";

import questions from "./fixtures/questions.json";
import profileComplete from "./fixtures/profile_complete.json";
import confirm from "./fixtures/confirm.json";
import scenario from "./fixtures/scenario.json";

// Chart.js needs a real canvas; the tests check the data the charts are given and the text tables beside them.
vi.mock("chart.js", () => {
  class Chart {
    static register() {}
    destroy() {}
  }
  return { Chart, BarController: {}, BarElement: {}, CategoryScale: {}, LinearScale: {}, Tooltip: {} };
});

import App from "./App.jsx";
import QuestionForm, { isVisible, parseValue } from "./components/QuestionForm.jsx";
import Results from "./components/Results.jsx";

const json = (data, status = 200) => Promise.resolve({ ok: status < 400, status, json: () => Promise.resolve(data) });

import { wrapLabel } from "./components/Charts.jsx";

describe("chart labels", () => {
  it("wraps long labels onto several lines and leaves short ones alone", () => {
    expect(wrapLabel("Flights")).toBe("Flights");
    expect(wrapLabel("Climate zone (assumed) (lowers)")).toEqual(["Climate zone (assumed)", "(lowers)"]);
    expect(wrapLabel("Home heating and cooking fuel").every((l) => l.length <= 22)).toBe(true);
  });
});

describe("question helpers", () => {
  const q = (f) => questions.find((x) => x.field === f);
  it("parses values by question type", () => {
    expect(parseValue(q("bedrooms"), "3")).toBe(3);
    expect(parseValue(q("has_air_conditioning"), "yes")).toBe(true);
    expect(parseValue(q("has_air_conditioning"), "no")).toBe(false);
    expect(parseValue(q("main_heating_fuel"), "mains gas")).toBe("mains gas");
    expect(parseValue(q("bedrooms"), "")).toBeUndefined();
  });
  it("shows car questions only for car owners and the unit only once a distance is given", () => {
    expect(isVisible(q("car_fuel"), {})).toBe(false);
    expect(isVisible(q("car_fuel"), { owns_car: true })).toBe(true);
    expect(isVisible(q("distance_unit"), {})).toBe(false);
    expect(isVisible(q("distance_unit"), { rail_distance_per_year: 100 })).toBe(true);
  });
  it("has 39 questions from the API fixture, 18 required", () => {
    expect(questions).toHaveLength(39);
    expect(questions.filter((x) => x.required)).toHaveLength(18);
  });
});

describe("QuestionForm", () => {
  it("renders labelled controls and reports parsed changes", async () => {
    const onChange = vi.fn();
    render(<QuestionForm questions={questions} answers={{}} onChange={onChange} missing={["home_type"]} />);
    const select = screen.getByLabelText(/What type of home do you live in/i);
    await userEvent.selectOptions(select, "detached house");
    expect(onChange).toHaveBeenCalledWith("home_type", "detached house");
    await userEvent.type(screen.getByLabelText(/How many bedrooms/i), "3");
    expect(onChange).toHaveBeenLastCalledWith("bedrooms", 3);
    expect(screen.queryByLabelText(/What fuel does your car use/i)).toBeNull();
  });
  it("reveals the car questions when the user owns a car", () => {
    render(<QuestionForm questions={questions} answers={{ owns_car: true }} onChange={() => {}} />);
    expect(screen.getByLabelText(/What fuel does your car use/i)).toBeInTheDocument();
  });
  it("marks required fields and groups them under headings", () => {
    render(<QuestionForm questions={questions} answers={{}} onChange={() => {}} />);
    expect(screen.getByText("Your home")).toBeInTheDocument();
    expect(screen.getByText("Getting around")).toBeInTheDocument();
    expect(screen.getAllByText("required").length).toBeGreaterThanOrEqual(14);
  });
});

describe("Results", () => {
  const { result, advice } = confirm;
  it("shows the total, the checked-advice badge, ranked changes and the speed table", () => {
    const { container } = render(<Results result={result} advice={advice} questions={questions} onWhatIf={() => {}} whatIf={null} busy={false} />);
    expect(container.querySelector(".big")).toHaveTextContent(`${Math.round(result.footprint.kg_co2e_month).toLocaleString()} kg CO2e per month`);
    expect(screen.getAllByText(/modelled estimate/i).length).toBeGreaterThanOrEqual(2);   // in the headline and in the advice
    expect(screen.getByText("Every number checked against your result")).toBeInTheDocument();
    expect(screen.getByText(advice.text)).toBeInTheDocument();
    expect(screen.getByText(result.scenarios[0].title)).toBeInTheDocument();
    expect(screen.getAllByRole("listitem").length).toBeGreaterThan(5);
    expect(screen.getByRole("table", { name: "Footprint by source" })).toBeInTheDocument();
  });
  it("sends the chosen what-if change", async () => {
    const onWhatIf = vi.fn();
    render(<Results result={result} advice={advice} questions={questions} onWhatIf={onWhatIf} whatIf={scenario} busy={false} />);
    await userEvent.selectOptions(screen.getByLabelText(/Answer to change/i), "diet");
    await userEvent.selectOptions(screen.getByLabelText(/New value/i), "vegan");
    await userEvent.click(screen.getByRole("button", { name: "Compare" }));
    expect(onWhatIf).toHaveBeenCalledWith({ diet: "vegan" });
    expect(screen.getByRole("status")).toHaveTextContent(/New total/);
  });
  it("flags a failed number check", () => {
    const bad = { ...advice, template_failed_check: true };
    render(<Results result={result} advice={bad} questions={questions} onWhatIf={() => {}} whatIf={null} busy={false} />);
    expect(screen.getByText("Number check failed")).toBeInTheDocument();
  });
});

describe("App flow", () => {
  beforeEach(() => {
    global.fetch = vi.fn((url, opts = {}) => {
      const method = opts.method || "GET";
      if (url === "/api/health") return json({ status: "ok", llm_configured: false, sessions: 0 });
      if (url === "/api/questions") return json(questions);
      if (url === "/api/profile" && method === "POST") return json(profileComplete);
      if (url === "/api/confirm" && method === "POST") return json(confirm);
      if (url.startsWith("/api/session/")) return json({ deleted: true });
      return json({ detail: "unexpected " + url }, 500);
    });
    window.scrollTo = vi.fn();
  });

  it("goes from the form, to confirmation, to results, and can start again", async () => {
    render(<App />);
    await screen.findByText("Or answer the questions");
    expect(screen.getByText(/Chat needs a language-model key/)).toBeInTheDocument();     // no key: form only
    await userEvent.click(screen.getByRole("button", { name: "Check my answers" }));
    await screen.findByText("Please check your answers");
    await userEvent.click(screen.getByRole("button", { name: "Confirm and calculate" }));
    await screen.findByText("Your estimated footprint");
    expect(screen.getByText("Every number checked against your result")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /Start again and delete my data/ }));
    await screen.findByText("Or answer the questions");
    expect(global.fetch.mock.calls.some(([u, o]) => u.startsWith("/api/session/") && o.method === "DELETE")).toBe(true);
  });

  it("sends a blank answer as null, so the server forgets the old value", async () => {
    render(<App />);
    await screen.findByText("Or answer the questions");
    await userEvent.click(screen.getByRole("button", { name: "Check my answers" }));
    await screen.findByText("Please check your answers");
    const [, opts] = global.fetch.mock.calls.find(([u]) => u === "/api/profile");
    expect(JSON.parse(opts.body).answers.insulation).toBeNull();
  });

  it("shows warnings on the confirmation screen", async () => {
    const warned = { ...profileComplete, issues: [{ code: "car_distance_tiny", severity: "warning", fields: [], message: "Did you mean per week?" }] };
    const base = global.fetch;
    global.fetch = vi.fn((url, opts) => (url === "/api/profile" ? json(warned) : base(url, opts)));
    render(<App />);
    await screen.findByText("Or answer the questions");
    await userEvent.click(screen.getByRole("button", { name: "Check my answers" }));
    await screen.findByText("Please check your answers");
    expect(screen.getByText("Did you mean per week?")).toBeInTheDocument();
  });

  it("shows a clear message when the server is down", async () => {
    global.fetch = vi.fn(() => Promise.reject(new Error("network")));
    render(<App />);
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent(/Cannot reach the EcoDialogue server/));
  });

  it("shows the server's message when a request is refused", async () => {
    render(<App />);
    await screen.findByText("Or answer the questions");
    global.fetch = vi.fn((url) => (url === "/api/profile" ? json({ detail: "boom" }, 500) : json({})));
    await userEvent.click(screen.getByRole("button", { name: "Check my answers" }));
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("boom"));
  });
});
