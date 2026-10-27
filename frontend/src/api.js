// Thin client for the EcoDialogue API. Every call records how long the round trip took in the browser,
// so the page can show client-measured latency next to the server's own stage timings.

export const clientTimings = [];

async function call(method, path, body) {
  const t0 = performance.now();
  const res = await fetch(`/api${path}`, {
    method,
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  const ms = Math.round((performance.now() - t0) * 10) / 10;
  clientTimings.push({ call: `${method} ${path}`, ms, status: res.status, at: new Date().toISOString() });
  let data = null;
  try {
    data = await res.json();
  } catch {
    /* empty body */
  }
  if (!res.ok) {
    const err = new Error(typeof data?.detail === "string" ? data.detail : "The server could not do that.");
    err.status = res.status;
    err.detail = data?.detail;
    throw err;
  }
  return data;
}

export const api = {
  health: () => call("GET", "/health"),
  questions: () => call("GET", "/questions"),
  profile: (session_id, answers) => call("POST", "/profile", { session_id, answers }),
  chat: (session_id, message) => call("POST", "/chat", { session_id, message }),
  confirm: (session_id, region = "uk") => call("POST", "/confirm", { session_id, region }),
  scenario: (session_id, changes) => call("POST", "/scenario", { session_id, changes }),
  deleteSession: (session_id) => call("DELETE", `/session/${session_id}`),
  metrics: () => call("GET", "/metrics"),
};

export function median(xs) {
  if (!xs.length) return null;
  const s = [...xs].sort((a, b) => a - b);
  const m = Math.floor(s.length / 2);
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}
