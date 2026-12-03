// Questionnaire (screen 8): SUS, UES-SF, trust/privacy (1-5) and open questions.
import { useEffect, useState } from "react";
import { store } from "../lib/store.js";
import { ErrorBox, Loading, useAction } from "../ui.jsx";

const SECTIONS = [
  { key: "SUS", title: "Using the system" },
  { key: "UES", title: "Your experience" },
  { key: "TRUST", title: "Trust and privacy" },
];
const DRAFT = "survey-draft";

export default function Survey({ api, onDone }) {
  const [items, setItems] = useState(null);
  const [values, setValues] = useState(() => store.get(DRAFT) || {});
  const [tried, setTried] = useState(false);
  const load = useAction();
  const submit = useAction();

  useEffect(() => {
    load.run(async () => setItems(await api.surveyItems()));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [api]);

  const set = (inst, no, v) => {
    const next = { ...values, [`${inst}:${no}`]: v };
    setValues(next);
    store.set(DRAFT, next);
  };
  const missing = items
    ? SECTIONS.flatMap((s) => items[s.key].filter((it) => !values[`${s.key}:${it.item_no}`]).map((it) => `${s.key}:${it.item_no}`))
    : [];

  async function send(e) {
    e.preventDefault();
    setTried(true);
    if (missing.length) return;
    const responses = Object.entries(values)
      .filter(([, v]) => String(v).trim())
      .map(([k, v]) => { const [instrument, no] = k.split(":"); return { instrument, item_no: Number(no), value: String(v) }; });
    const ok = await submit.run(() => api.submitSurvey(responses));
    if (ok) { store.remove(DRAFT); onDone(); }
  }

  if (load.error) return <div className="page"><ErrorBox error={load.error} /></div>;
  if (!items) return <div className="page"><Loading /></div>;
  const labels = items.scale.labels;

  return (
    <div className="page">
      <form className="card" onSubmit={send}>
        <h1>Questionnaire</h1>
        <p className="muted">Please tell us about your experience with the tutor. There are no right or wrong answers.</p>
        {SECTIONS.map((s) => (
          <section key={s.key}>
            <h2>{s.title}</h2>
            {items[s.key].map((it) => {
              const k = `${s.key}:${it.item_no}`;
              const miss = tried && !values[k];
              return (
                <div className="item" key={k} style={miss ? { color: "var(--error)" } : undefined}>
                  <p style={{ marginBottom: 4 }}>{it.text}</p>
                  <div className="likert" role="radiogroup" aria-label={it.text}>
                    {labels.map((lbl, i) => {
                      const v = String(i + 1);
                      return (
                        <label key={v} className={values[k] === v ? "on" : ""}>
                          <input type="radio" name={k} value={v} checked={values[k] === v} onChange={() => set(s.key, it.item_no, v)} />
                          <span className="lbl">{lbl}</span>
                        </label>
                      );
                    })}
                  </div>
                </div>
              );
            })}
          </section>
        ))}
        <h2>In your own words (optional)</h2>
        {items.OPEN.map((it) => (
          <label className="field" key={it.item_no}>
            <span style={{ fontWeight: 400 }}>{it.text}</span>
            <textarea rows={3} maxLength={2000} value={values[`OPEN:${it.item_no}`] || ""}
                      onChange={(e) => set("OPEN", it.item_no, e.target.value)} />
          </label>
        ))}
        {tried && missing.length > 0 && (
          <div className="notice warn">Please answer every rated question ({missing.length} left, marked in red).</div>
        )}
        <ErrorBox error={submit.error} />
        <button className="primary" disabled={submit.busy}>{submit.busy ? "Submitting..." : "Submit questionnaire"}</button>
      </form>
    </div>
  );
}
