// Questionnaire (screen 8): SUS, UES-SF, trust/privacy (1-5) and open questions.
import { useEffect, useState } from "react";
import { AlertCircle } from "lucide-react";
import { store } from "../lib/store.js";
import { Button, ErrorBox, Field, Loading, Notice, PageHead, useAction } from "../ui.jsx";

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
  const rated = items ? SECTIONS.flatMap((s) => items[s.key].map((it) => `${s.key}:${it.item_no}`)) : [];
  const missing = rated.filter((k) => !values[k]);

  async function send(e) {
    e.preventDefault();
    setTried(true);
    if (missing.length) {
      document.getElementById(`s-${missing[0].replace(":", "-")}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
      return;
    }
    const responses = Object.entries(values)
      .filter(([, v]) => String(v).trim())
      .map(([k, v]) => { const [instrument, no] = k.split(":"); return { instrument, item_no: Number(no), value: String(v) }; });
    const ok = await submit.run(() => api.submitSurvey(responses));
    if (ok) { store.remove(DRAFT); onDone(); }
  }

  if (load.error) return <div className="page"><div className="measure"><ErrorBox error={load.error} /></div></div>;
  if (!items) return <div className="page"><div className="measure"><Loading text="Loading the questionnaire..." /></div></div>;
  const labels = items.scale.labels;
  const done = rated.length - missing.length;

  return (
    <>
      <div className="assess-bar">
        <div className="measure assess-bar-inner" style={{ maxWidth: 880 }}>
          <span className="assess-bar-count">Questionnaire</span>
          <div className="progress" role="progressbar" aria-label="Rated questions answered" aria-valuemin={0}
               aria-valuemax={rated.length} aria-valuenow={done}>
            <span style={{ width: `${(100 * done) / rated.length}%` }} />
          </div>
          <span className="assess-bar-count">{done} of {rated.length} answered</span>
        </div>
      </div>
      <div className="page"><div className="measure" style={{ maxWidth: 880 }}>
        <PageHead title="Questionnaire" lead="Please tell us about your experience with the tutor. There are no right or wrong answers." />
        <form onSubmit={send} noValidate>
          {SECTIONS.map((s) => (
            <section className="survey-section" key={s.key} aria-labelledby={`sec-${s.key}`}>
              <h2 id={`sec-${s.key}`}>{s.title}</h2>
              <div className="panel"><div className="panel-body" style={{ paddingTop: 4, paddingBottom: 4 }}>
                {items[s.key].map((it) => {
                  const k = `${s.key}:${it.item_no}`;
                  const miss = tried && !values[k];
                  const qid = `s-${s.key}-${it.item_no}`;
                  return (
                    <div className={`likert-item ${miss ? "is-missing" : ""}`} key={k} id={qid}>
                      <p className="likert-q" id={`${qid}-q`}>
                        {miss && <AlertCircle className="missing-mark" aria-hidden="true" />}
                        <span>{it.text}{miss && <span className="sr-only"> (not answered yet)</span>}</span>
                      </p>
                      <div>
                        <fieldset className="likert" aria-labelledby={`${qid}-q`}>
                          {labels.map((lbl, i) => {
                            const v = String(i + 1);
                            return (
                              <label key={v} title={lbl}>
                                <input type="radio" name={k} value={v} checked={values[k] === v} onChange={() => set(s.key, it.item_no, v)}
                                       aria-label={`${v}: ${lbl}`} />
                                <span className="v" aria-hidden="true">{v}</span>
                                <span className="lbl" aria-hidden="true">{lbl}</span>
                              </label>
                            );
                          })}
                        </fieldset>
                        <div className="likert-ends" aria-hidden="true"><span>{labels[0]}</span><span>{labels[labels.length - 1]}</span></div>
                      </div>
                    </div>
                  );
                })}
              </div></div>
            </section>
          ))}

          <section className="survey-section">
            <h2>In your own words <span className="field-tag" style={{ fontFamily: "var(--font-ui)", fontSize: "var(--text-sm)" }}>Optional</span></h2>
            <div className="panel"><div className="panel-body stack">
              {items.OPEN.map((it) => (
                <Field key={it.item_no} label={it.text}>
                  {(a) => <textarea {...a} className="textarea" rows={3} maxLength={2000} value={values[`OPEN:${it.item_no}`] || ""}
                                    onChange={(e) => set("OPEN", it.item_no, e.target.value)} />}
                </Field>
              ))}
            </div></div>
          </section>

          <div className="submit-bar">
            {tried && missing.length > 0 && (
              <Notice tone="warning" role="alert">Please answer every rated question ({missing.length} left, marked in red).</Notice>
            )}
            <ErrorBox error={submit.error} />
            <div className="row">
              <span className="muted small">{done} of {rated.length} rated questions answered.</span>
              <Button type="submit" variant="primary" busy={submit.busy} busyText="Submitting">Submit questionnaire</Button>
            </div>
          </div>
        </form>
      </div></div>
    </>
  );
}
