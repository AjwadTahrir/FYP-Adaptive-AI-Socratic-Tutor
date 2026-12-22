// One-series horizontal bar chart in plain HTML (dataviz skill specs): bars at most 16px
// thick, 4px rounded data-end, square at the baseline, the value at the tip, a hover and
// focus tooltip on each bar, and the numbers also in the page's table, so nothing is
// shown by colour or hover alone.
import { useRef, useState } from "react";

export default function BarList({ rows, label }) {
  const [tip, setTip] = useState(null);
  const box = useRef(null);
  const max = Math.max(1, ...rows.map((r) => r.value));

  function show(e, r) {
    const host = box.current.getBoundingClientRect();
    const bar = e.currentTarget.querySelector(".barlist-bar").getBoundingClientRect();
    setTip({ text: `${r.label}: ${r.value}`, x: bar.right - host.left, y: bar.top - host.top });
  }

  return (
    <div className="barlist" ref={box} role="list" aria-label={label} onPointerLeave={() => setTip(null)}>
      {rows.map((r) => (
        <div key={r.key} role="listitem" style={{ display: "contents" }}>
          <span className="barlist-label">{r.label}</span>
          <span className="barlist-track" tabIndex={0} aria-label={`${r.label}: ${r.value}`}
                onPointerEnter={(e) => show(e, r)} onFocus={(e) => show(e, r)} onBlur={() => setTip(null)}>
            <span className={`barlist-bar ${r.value ? "" : "is-zero"}`} style={{ width: `${(85 * r.value) / max}%` }} />
            <span className="barlist-value" aria-hidden="true">{r.value}</span>
          </span>
        </div>
      ))}
      {tip && <div className="chart-tip" style={{ left: tip.x, top: tip.y }} aria-hidden="true">{tip.text}</div>}
    </div>
  );
}
