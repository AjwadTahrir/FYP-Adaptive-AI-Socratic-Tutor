// Decision review. Raters see one sampled decision at a time, in a fixed shuffled
// order, without the condition, support level, policy version or any IDs, and rate
// whether the tutor's move suited the moment. The researcher can also draw the
// sample and see inter-rater agreement (Cohen's kappa).
import { useEffect, useState } from "react";
import { ErrorBox, Loading, RichText, useAction } from "../ui.jsx";

const RATING_LABELS = { appropriate: "Appropriate", partly_appropriate: "Partly appropriate", not_appropriate: "Not appropriate" };
const MODE_LABELS = { ask: "Ask (question the learner)", explain: "Explain (tell the learner)" };

export default function Review({ api, role }) {
  const [drawn, setDrawn] = useState(0);     // reload the rating panel after a new draw
  return (
    <div className="page wide stack">
      {role === "researcher" && <SampleAndKappa api={api} onDrawn={() => setDrawn((n) => n + 1)} />}
      <RateNext key={drawn} api={api} />
    </div>
  );
}

function RateNext({ api }) {
  const [item, setItem] = useState(null);
  const [rating, setRating] = useState("");
  const [criteria, setCriteria] = useState({});
  const [comment, setComment] = useState("");
  const load = useAction();
  const send = useAction();

  const next = () => load.run(async () => {
    const res = await api.nextReview();
    setItem(res);
    setRating(""); setCriteria({}); setComment("");
    window.scrollTo(0, 0);
  });
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { next(); }, [api]);

  const d = item?.decision;
  const complete = rating && item?.criteria.every((c) => criteria[c.key]);

  async function submit(e) {
    e.preventDefault();
    const ok = await send.run(() => api.rate(d.decision_id, { rating, criteria, comment: comment.trim() || null }));
    if (ok) next();
  }

  return (
    <div className="card">
      <div className="row">
        <h1 style={{ margin: 0 }}>Rate tutor decisions</h1>
        <span className="spacer" />
        {item && <span className="small muted">{item.progress.rated} of {item.progress.total} rated</span>}
      </div>
      {item && item.progress.total > 0 && (
        <progress value={item.progress.rated} max={item.progress.total} style={{ width: "100%" }}
                  aria-label="Rating progress" />
      )}
      <ErrorBox error={load.error} />
      {!item && !load.error && <Loading />}
      {item && !d && (
        <p>{item.progress.total ? "You have rated every decision in the sample. Thank you!" : "No sample has been drawn yet."}</p>
      )}
      {d && (
        <form onSubmit={submit}>
          <div className="review-grid">
            <div>
              {d.problem && (
                <section className="item">
                  <div className="num">Problem</div>
                  {d.problem.title && <strong>{d.problem.title}</strong>}
                  <p>{d.problem.prompt}</p>
                  <p className="small">Reference solution: <code>{d.problem.reference}</code></p>
                </section>
              )}
              <section className="item">
                <div className="num">Conversation before the decision{d.context.length >= 10 ? " (last 10 turns)" : ""}</div>
                <div className="chat compact">
                  {d.context.map((t, i) => <TurnBubble key={i} t={t} />)}
                  {d.learner_turn && <TurnBubble t={d.learner_turn} highlight />}
                </div>
              </section>
            </div>
            <div>
              <section className="item">
                <div className="num">What the system saw</div>
                <Signals s={d.signals} />
              </section>
              <section className="item">
                <div className="num">What the tutor did</div>
                <p><strong>{MODE_LABELS[d.decision.mode] || d.decision.mode}</strong>; move: <code>{d.decision.action}</code></p>
                <div className="bubble tutor"><RichText text={d.tutor_reply || "(no reply logged)"} /></div>
              </section>
            </div>
          </div>

          <fieldset className="field">
            <legend>Overall, was this move appropriate for the learner at this point?</legend>
            <div className="row">
              {item.ratings.map((r) => (
                <label className="choice inline" key={r}>
                  <input type="radio" name="rating" value={r} checked={rating === r} onChange={() => setRating(r)} />
                  <span>{RATING_LABELS[r] || r}</span>
                </label>
              ))}
            </div>
          </fieldset>
          {item.criteria.map((c) => (
            <fieldset className="field" key={c.key}>
              <legend>{c.text}</legend>
              <div className="row">
                {item.criterion_values.map((v) => (
                  <label className="choice inline" key={v}>
                    <input type="radio" name={`crit-${c.key}`} value={v} checked={criteria[c.key] === v}
                           onChange={() => setCriteria((x) => ({ ...x, [c.key]: v }))} />
                    <span>{v}</span>
                  </label>
                ))}
              </div>
            </fieldset>
          ))}
          <label className="field"><span>Comment (optional)</span>
            <textarea rows={2} value={comment} onChange={(e) => setComment(e.target.value)} maxLength={4000} /></label>
          <ErrorBox error={send.error} />
          <button className="primary" disabled={!complete || send.busy}>{send.busy ? "Saving..." : "Save and next"}</button>
        </form>
      )}
    </div>
  );
}

function TurnBubble({ t, highlight }) {
  if (t.role === "tutor") return <div className="bubble tutor"><RichText text={t.message} /></div>;
  const label = { hint: "Asked for a hint", skip: "Skipped the problem", checkin: "Check-in" }[t.kind];
  return (
    <div className={`bubble learner${highlight ? " highlight" : ""}`}>
      {highlight && <div className="small muted">Learner turn being decided on</div>}
      {label && <div className="small muted">{label}</div>}
      {t.pattern && <div><span className="pattern">{t.pattern}</span>
        {t.is_correct != null && <span className={`feedback ${t.is_correct ? "pass" : "fail"}`} style={{ marginLeft: 8 }}>
          {t.is_correct ? "correct" : "not yet correct"}</span>}</div>}
      {t.message && <div>{t.message}</div>}
    </div>
  );
}

function Signals({ s }) {
  if (!s) return <p className="muted small">No signals logged.</p>;
  const rows = [
    ["Errors (e)", s.e], ["Hints (h)", s.h], ["Response time (t)", s.t], ["Webcam confusion (c)", s.c],
    ["Struggle score S", s.struggle_score], ["Behaviour", s.behaviour], ["Consecutive errors", s.consecutive_errors],
    ["Self-report", s.self_report], ["Reasoning quality", s.reasoning_level],
  ];
  return (
    <table className="kv">
      <tbody>
        {rows.map(([k, v]) => (
          <tr key={k}><th scope="row">{k}</th><td className="num">{v == null ? "–" : typeof v === "number" ? Number(v.toFixed(3)) : v}</td></tr>
        ))}
      </tbody>
    </table>
  );
}

function SampleAndKappa({ api, onDrawn }) {
  const [n, setN] = useState("");
  const [seed, setSeed] = useState("");
  const [drawn, setDrawn] = useState(null);
  const [kappa, setKappa] = useState(null);
  const draw = useAction();
  const k = useAction();

  const loadKappa = () => k.run(async () => setKappa(await api.kappa()));
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { loadKappa(); }, [api]);

  async function submit(e) {
    e.preventDefault();
    setDrawn(null);
    const res = await draw.run(() => api.drawSample({ n: n ? Number(n) : null, seed: seed === "" ? null : Number(seed) }));
    if (res) { setDrawn(res); onDrawn(); }
  }

  return (
    <div className="card">
      <h2 style={{ marginTop: 0 }}>Review sample</h2>
      <p className="small muted">
        Adds randomly chosen decisions (not yet in the sample) to the review sample. Leave the size empty to use the
        configured default. A seed makes the draw reproducible.
      </p>
      <form className="row" onSubmit={submit}>
        <label className="field inline"><span>Size</span>
          <input type="number" min={1} max={10000} value={n} onChange={(e) => setN(e.target.value)} placeholder="default" /></label>
        <label className="field inline"><span>Seed</span>
          <input type="number" value={seed} onChange={(e) => setSeed(e.target.value)} placeholder="random" /></label>
        <button disabled={draw.busy}>{draw.busy ? "Drawing..." : "Draw sample"}</button>
      </form>
      <ErrorBox error={draw.error} />
      {drawn && <div className="notice ok">Added {drawn.added} decisions; the sample now has {drawn.sample_size}.</div>}

      <div className="row" style={{ marginTop: 16 }}>
        <h2 style={{ margin: 0 }}>Inter-rater agreement</h2>
        <span className="spacer" />
        <button onClick={loadKappa} disabled={k.busy}>Refresh</button>
      </div>
      <ErrorBox error={k.error} />
      {kappa && !kappa.pairs.length && <p className="small muted">Needs ratings from at least two raters.</p>}
      {kappa && kappa.pairs.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th scope="col">Raters</th><th scope="col">Measure</th><th scope="col" className="num">n</th>
                <th scope="col" className="num">Cohen's κ</th><th scope="col" className="num">% agreement</th></tr>
            </thead>
            <tbody>
              {kappa.pairs.flatMap((p) => [["overall rating", p.rating], ...Object.entries(p.criteria)].map(([name, a], i) => (
                <tr key={`${p.raters.join()}-${name}`}>
                  <td>{i === 0 ? p.raters.join(" vs ") : ""}</td>
                  <td>{name}</td>
                  <td className="num">{a.n}</td>
                  <td className="num">{a.kappa == null ? "–" : a.kappa.toFixed(3)}</td>
                  <td className="num">{a.percent_agreement == null ? "–" : `${(100 * a.percent_agreement).toFixed(1)}%`}</td>
                </tr>
              )))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
