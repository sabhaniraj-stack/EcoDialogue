import React, { useEffect, useRef } from "react";
import { Chart, BarController, BarElement, CategoryScale, LinearScale, Tooltip } from "chart.js";

Chart.register(BarController, BarElement, CategoryScale, LinearScale, Tooltip);

/** Split a long label into lines of about `n` characters so it is not clipped on narrow screens (Chart.js draws arrays as lines). */
export function wrapLabel(text, n = 22) {
  const lines = [];
  let line = "";
  for (const word of String(text).split(" ")) {
    if (line && (line + " " + word).length > n) {
      lines.push(line);
      line = word;
    } else {
      line = line ? `${line} ${word}` : word;
    }
  }
  if (line) lines.push(line);
  return lines.length > 1 ? lines : lines[0];
}

const css = (name, fallback) => getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback;

/** Horizontal bar chart. items: [{label, value, color?}]. Always paired with a text table for screen readers. */
export default function BarChart({ items, unit, ariaLabel }) {
  const ref = useRef(null);
  useEffect(() => {
    if (!ref.current || !items.length) return undefined;
    const ink = css("--ink", "#1c2b22");
    const chart = new Chart(ref.current, {
      type: "bar",
      data: {
        labels: items.map((i) => wrapLabel(i.label)),
        datasets: [{ data: items.map((i) => i.value), backgroundColor: items.map((i) => i.color || css("--accent", "#2f7d4f")), borderRadius: 4 }],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false }, tooltip: { callbacks: { label: (c) => `${c.parsed.x.toLocaleString()} ${unit}` } } },
        scales: {
          x: { ticks: { color: ink }, grid: { color: css("--line", "#d9e2dc") } },
          y: { ticks: { color: ink }, grid: { display: false } },
        },
      },
    });
    return () => chart.destroy();
  }, [items, unit]);
  return (
    <div className="chart" style={{ height: Math.max(120, items.length * 38 + 40) }}>
      <canvas ref={ref} role="img" aria-label={ariaLabel} />
    </div>
  );
}
