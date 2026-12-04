// Decision review. Raters see one sampled decision at a time, in a fixed shuffled
// order, without the condition, support level, policy version or any IDs, and rate
// whether the tutor's move suited the moment. The researcher can also draw the
// sample and see inter-rater agreement (Cohen's kappa).
import { useEffect, useState } from "react";
import { ClipboardCheck, Dices, RefreshCw } from "lucide-react";
import { Button, Empty, ErrorBox, Field, Loading, Notice, PageHead, RichText, Tag, useAction } from "../ui.jsx";

const RATING_LABELS = { appropriate: "Appropriate", partly_appropriate: "Partly appropriate", not_appropriate: "Not appropriate" };
const MODE_LABELS = { ask: "Ask (question the learner)", explain: "Explain (tell the learner)" };

export default function Review({ api, role }) {
  const [drawn, setDrawn] = useState(0);     // reload the rating panel after a new draw
  return (
    <>
      <PageHead title="Decision review" lead="Rate whether each tutor move suited the learner at that point. Conditions and policy details are hidden." />
      <RateNext key={drawn} api={api} />
      {role === "researcher" && <SampleAndKappa api={api} onDrawn={() => setDrawn((n) => n + 1)} />}
    </>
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
  const answered = (rating ? 1 : 0) + (item?.criteria.filter((c) => criteria[c.key]).length || 0);
  const needed = 1 + (item?.criteria.length || 0);

  async function submit(e) {
    e.preventDefault();
    const ok = await send.run(() => api.rate(d.decision_id, { rating, criteria, comment: comment.trim() || null }));
    if (ok) next();
  }

  const progress = item?.progress;
  return (
    <section className="stack" aria-labelledby="h-rate">
      <div className="section-head">
        <h2 id="h-rate" className="section-title">Rate the next decision</h2>
        <span className="spacer" />
        {progress && progress.total > 0 && (
          <span className="row-tight caption">
            <span className="progress" style={{ width: 140 }} role="progressbar" aria-label="Rating progress"
                  aria-valuemin={0} aria-valuemax={progress.total} aria-valuenow={progress.rated}>
              <span style={{ width: `${(100 * progress.rated) / progress.total}%` }} />
            </span>
            {progress.rated} of {progress.total} rated
          </span>
        )}
      </div>
      <ErrorBox error={load.error} />
      {!item && !load.error && <div className="panel"><div className="panel-body"><Loading /></div></div>}
      {item && !d && (
        <div className="panel">
          <Empty icon={ClipboardCheck} title={progress.total ? "Every decision in the sample is rated" : "No sample yet"}>
            {progress.total ? "Thank you! New decisions appear here when the sample grows." : "The researcher draws the review sample below."}
          </Empty>
        </div>
      )}
      {d && (
        <form onSubmit={submit} className="stack">
          <div className="review-grid">
            <div className="panel"><div className="panel-body">
              {d.problem && (
                <div className="review-block">
                  <h3>Problem</h3>
                  {d.problem.title && <p style={{ fontWeight: 560 }}>{d.problem.title}</p>}
                  <p className="small" style={{ marginTop: 4 }}>{d.problem.prompt}</p>
                  <p className="small" style={{ marginTop: 8 }}><span className="muted">Reference solution </span><code>{d.problem.reference}</code></p>
                </div>
              )}
              <div className="review-block">
                <h3>Conversation before the decision{d.context.length >= 10 ? " (last 10 turns)" : ""}</h3>
                <div className="mini-transcript">
                  {d.context.map((t, i) => <MiniTurn key={i} t={t} />)}
                  {d.learner_turn && <MiniTurn t={d.learner_turn} decided />}
                </div>
              </div>
            </div></div>

            <div className="stack">
              <div className="panel"><div className="panel-body">
                <div className="review-block">
                  <h3>What the tutor did</h3>
                  <div className="decision-line">
                    <Tag tone={d.decision.mode === "explain" ? "accent" : undefined}>{MODE_LABELS[d.decision.mode] || d.decision.mode}</Tag>
                    <span className="muted">move</span><code>{d.decision.action}</code>
                  </div>
                  <div className="reply-quote"><RichText text={d.tutor_reply || "(no reply logged)"} /></div>
                </div>
                <div className="review-block">
                  <h3>What the system saw</h3>
                  <Signals s={d.signals} />
                </div>
              </div></div>
            </div>
          </div>

          <div className="panel">
            <div className="panel-body">
              <div className="rating-row">
                <fieldset>
                  <legend><strong>Overall, was this move appropriate for the learner at this point?</strong></legend>
                  <div className="choice-seg large">
                    {item.ratings.map((r) => (
                      <label key={r}>
                        <input type="radio" name="rating" value={r} checked={rating === r} onChange={() => setRating(r)} />
                        {RATING_LABELS[r] || r}
                      </label>
                    ))}
                  </div>
                </fieldset>
              </div>
              {item.criteria.map((c) => (
                <div className="rating-row" key={c.key}>
                  <fieldset>
                    <legend>{c.text}</legend>
                    <div className="choice-seg">
                      {item.criterion_values.map((v) => (
                        <label key={v}>
                          <input type="radio" name={`crit-${c.key}`} value={v} checked={criteria[c.key] === v}
                                 onChange={() => setCriteria((x) => ({ ...x, [c.key]: v }))} />
                          {v}
                        </label>
                      ))}
                    </div>
                  </fieldset>
                </div>
              ))}
              <div style={{ marginTop: "var(--s-4)" }}>
                <Field label="Comment" tag="Optional">
                  {(a) => <textarea {...a} className="textarea" rows={2} value={comment} onChange={(e) => setComment(e.target.value)} maxLength={4000} />}
                </Field>
              </div>
            </div>
            <div className="panel-foot" style={{ flexDirection: "column", alignItems: "stretch" }}>
              <ErrorBox error={send.error} title="Not saved" />
              <div className="row">
                <span className="caption">{answered} of {needed} answers given</span>
                <span className="spacer" />
                <Button type="submit" variant="primary" disabled={!complete} busy={send.busy} busyText="Saving">Save and next</Button>
              </div>
            </div>
          </div>
        </form>
      )}
    </section>
  );
}

function MiniTurn({ t, decided }) {
  if (t.role === "tutor") {
    return <div className="mini-turn tutor"><span className="who">Tutor</span><span className="what"><RichText text={t.message} /></span></div>;
  }
  const label = { hint: "Asked for a hint", skip: "Skipped the problem", checkin: "Check-in" }[t.kind];
  return (
    <div className={`mini-turn ${decided ? "is-decided" : ""}`}>
      <span className="who">Learner</span>
      <span className="what stack-sm" style={{ gap: 4 }}>
        {decided && <span className="caption" style={{ fontWeight: 560 }}>The turn being decided on</span>}
        {label && <span className="note">{label}</span>}
        {t.pattern && (
          <span className="row-tight">
            <code>{t.pattern}</code>
            {t.is_correct != null && <Tag tone={t.is_correct ? "success" : "warning"}>{t.is_correct ? "correct" : "not yet correct"}</Tag>}
          </span>
        )}
        {t.message && <span>{t.message}</span>}
      </span>
    </div>
  );
}

function Signals({ s }) {
  if (!s) return <p className="caption">No signals logged.</p>;
  const rows = [
    ["Errors (e)", s.e], ["Hints (h)", s.h], ["Response time (t)", s.t], ["Webcam confusion (c)", s.c],
    ["Struggle score S", s.struggle_score], ["Behaviour", s.behaviour], ["Consecutive errors", s.consecutive_errors],
    ["Self-report", s.self_report], ["Reasoning quality", s.reasoning_level],
  ];
  return (
    <table className="kv">
      <tbody>
        {rows.map(([k, v]) => (
          <tr key={k}><th scope="row">{k}</th><td>{v == null ? "–" : typeof v === "number" ? Number(v.toFixed(3)) : v}</td></tr>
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
    <div className="review-tools">
      <section className="panel" aria-labelledby="h-sample">
        <div className="panel-body stack">
          <div>
            <h2 id="h-sample">Review sample</h2>
            <p className="caption" style={{ marginTop: 4 }}>
              Adds randomly chosen decisions (not yet in the sample) to the review sample. Leave the size empty to use the
              configured default. A seed makes the draw reproducible.
            </p>
          </div>
          <form className="stack" onSubmit={submit}>
            <div className="grid2">
              <Field label="Size">
                {(a) => <input {...a} type="number" className="input" min={1} max={10000} value={n} onChange={(e) => setN(e.target.value)} placeholder="default" />}
              </Field>
              <Field label="Seed">
                {(a) => <input {...a} type="number" className="input" value={seed} onChange={(e) => setSeed(e.target.value)} placeholder="random" />}
              </Field>
            </div>
            <div><Button type="submit" icon={Dices} busy={draw.busy} busyText="Drawing">Draw sample</Button></div>
          </form>
          <ErrorBox error={draw.error} />
          {drawn && <Notice tone="success" role="status">Added {drawn.added} decisions; the sample now has {drawn.sample_size}.</Notice>}
        </div>
      </section>

      <section className="panel" aria-labelledby="h-kappa">
        <div className="panel-head">
          <h2 id="h-kappa">Inter-rater agreement</h2>
          <span className="spacer" />
          <Button size="sm" variant="ghost" icon={RefreshCw} onClick={loadKappa} busy={k.busy}>Refresh</Button>
        </div>
        <ErrorBox error={k.error} />
        {!kappa && !k.error && <div className="panel-body"><Loading /></div>}
        {kappa && !kappa.pairs.length && <Empty title="No agreement yet">Needs ratings from at least two raters.</Empty>}
        {kappa && kappa.pairs.length > 0 && (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr><th scope="col">Raters</th><th scope="col">Measure</th><th scope="col" className="num">n</th>
                  <th scope="col" className="num">Cohen's κ</th><th scope="col" className="num">Agreement</th></tr>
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
      </section>
    </div>
  );
}
