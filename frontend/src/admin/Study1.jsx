// Study 1: two people name the misconception behind real wrong answers, without seeing what the engine said.
// The researcher settles the differences and compares the engine with the agreed labels.
import { useEffect, useState } from "react";
import { courseUi } from "../courses/index.js";
import { Button, Empty, ErrorBox, Field, Loading, PageHead, useAction } from "../ui.jsx";
import { num, pct } from "./labels.js";

export default function Study1({ api, role }) {
  const [round, setRound] = useState(0);
  const bump = () => setRound((x) => x + 1);
  return (
    <>
      <PageHead title="Label answers" lead="Which misconception explains this wrong answer? You see the problem and the answer, never the automatic diagnosis." />
      <Next key={round} api={api} onSaved={role === "researcher" ? bump : null} />
      {role === "researcher" && <Report key={`r${round}`} api={api} onChanged={bump} />}
    </>
  );
}

function Next({ api, onSaved }) {
  const [d, setD] = useState(null);
  const [label, setLabel] = useState("");
  const load = useAction();
  const save = useAction();
  const next = () => load.run(async () => { setD(await api.study(1, "next")); setLabel(""); });
  useEffect(() => { next(); /* eslint-disable-line react-hooks/exhaustive-deps */ }, [api]);
  if (load.error) return <ErrorBox error={load.error} />;
  if (!d) return <Loading />;
  if (!d.item) return <Empty title={d.progress.total ? "You have labelled every answer" : "No answers to label yet"}>{d.progress.total ? `${d.progress.total} of ${d.progress.total} done.` : "The researcher first draws a sample of recorded wrong answers."}</Empty>;
  const it = d.item, { MarkedAnswer } = courseUi(d.course);
  async function submit(e) {
    e.preventDefault();
    if (await save.run(() => api.study(1, `items/${it.item_id}/label`, { label }))) { if (onSaved) onSaved(); else next(); }
  }
  return (
    <form className="blind" onSubmit={submit}>
      <div className="stack">
        <p className="muted small">Answer {d.progress.rated + 1} of {d.progress.total}</p>
        <h2 className="section-title">{it.prompt}</h2>
        <MarkedAnswer value={it.pattern} />
        {it.message && <blockquote>{it.message}</blockquote>}
        <ul className="test-list">{it.failing.map((f) => <li key={f.text}><code>{f.text || "(empty)"}</code> should {f.should_match ? "match, but does not" : "not match, but does"}</li>)}</ul>
      </div>
      <fieldset className="group"><legend>Misconception</legend>
        <div className="label-list">
          {d.labels.map((m) => <label key={m.code} className={label === m.code ? "is-on" : ""}><input type="radio" name="label" value={m.code} checked={label === m.code} onChange={() => setLabel(m.code)} />
            <span><strong>{m.name}</strong><span className="small">{m.description} Example: <code>{m.example}</code> when the task is {m.example_task}.</span></span></label>)}
          <label className={label === "unknown" ? "is-on" : ""}><input type="radio" name="label" value="unknown" checked={label === "unknown"} onChange={() => setLabel("unknown")} />
            <span><strong>Unknown</strong><span className="small">None of these fits, or several fit equally well.</span></span></label>
        </div>
        <ErrorBox error={save.error} />
        <div><Button type="submit" variant="primary" disabled={!label} busy={save.busy} busyText="Saving">Save and go to the next</Button></div>
      </fieldset>
    </form>
  );
}

function Report({ api, onChanged }) {
  const [r, setR] = useState(null);
  const [n, setN] = useState(50);
  const load = useAction();
  const act = useAction();
  useEffect(() => { load.run(async () => setR(await api.study(1, "report"))); /* eslint-disable-line react-hooks/exhaustive-deps */ }, [api]);
  const post = async (path, body = {}) => { if (await act.run(() => api.study(1, path, body))) onChanged(); };
  if (load.error) return <ErrorBox error={load.error} />;
  if (!r) return <Loading />;
  const name = (c) => r.names[c] || "Unknown";
  const rows = [["Diagnosis engine", r.engine], ["Language model alone", r.llm], [`Always “${name(r.majority?.label)}”`, r.majority]].filter(([, x]) => x);
  return (
    <section className="report" aria-labelledby="h-r1">
      <h2 id="h-r1" className="section-title">Result</h2>
      <p>{r.items} answers in the sample, {r.double_labelled} labelled by two people, {r.agreed} with a final label. Agreement between the raters: Cohen's kappa {num(r.kappa)}.</p>
      <ErrorBox error={act.error} />
      <div className="row">
        <Field label="Answers to add">{(a) => <input {...a} type="number" min={1} max={500} className="input input-sm" style={{ width: 96 }} value={n} onChange={(e) => setN(e.target.value)} />}</Field>
        <Button onClick={() => post("collect", { n: +n })} disabled={act.busy}>Draw a random sample</Button>
        {r.items > 0 && <Button onClick={() => post("llm-labels")} disabled={act.busy}>Label with the language model</Button>}
      </div>
      {r.disputes.length > 0 && <div className="stack-sm"><h3>The raters differ on {r.disputes.length}</h3>
        <div className="table-wrap is-open"><table className="table"><thead><tr><th scope="col">Problem</th><th scope="col">Answer</th><th scope="col">Labels given</th><th scope="col">Agreed label</th></tr></thead>
          <tbody>{r.disputes.map((d) => <tr key={d.item_id}><td>{d.prompt}</td><td><code>{d.pattern}</code></td><td>{d.labels.map(name).join(" / ")}</td>
            <td><select className="select input-sm" aria-label={`Agreed label for ${d.pattern}`} value="" onChange={(e) => post(`items/${d.item_id}/agreed`, { label: e.target.value })}>
              <option value="" disabled>Choose after discussion</option>{[...Object.keys(r.names), "unknown"].map((c) => <option key={c} value={c}>{name(c)}</option>)}</select></td></tr>)}</tbody></table></div></div>}
      {rows.length > 0 && <>
        <table className="table is-plain"><thead><tr><th scope="col">Compared with the agreed labels</th><th scope="col" className="num">Macro F1</th><th scope="col" className="num">Accuracy</th><th scope="col" className="num">Gives a name</th><th scope="col" className="num">Named correctly</th></tr></thead>
          <tbody>{rows.map(([l, x]) => <tr key={l}><th scope="row">{l}</th><td className="num">{num(x.macro_f1)}</td><td className="num">{pct(x.accuracy)}</td><td className="num">{pct(x.coverage)}</td><td className="num">{pct(x.named_agreement)}</td></tr>)}</tbody></table>
        <p className="small">The plan asks for {pct(r.gate)} named correctly before the engine is used in the main study.{r.llm_missing > 0 && ` The language model has not labelled ${r.llm_missing} answers yet.`}</p>
        <details><summary>Per misconception</summary>
          <table className="table is-plain"><thead><tr><th scope="col">Misconception</th><th scope="col" className="num">Answers</th><th scope="col" className="num">Precision</th><th scope="col" className="num">Recall</th><th scope="col" className="num">F1</th></tr></thead>
            <tbody>{Object.entries(r.engine.per_code).map(([c, x]) => <tr key={c}><th scope="row">{name(c)}</th><td className="num">{x.support}</td><td className="num">{num(x.precision)}</td><td className="num">{num(x.recall)}</td><td className="num">{num(x.f1)}</td></tr>)}</tbody></table>
          <h3 style={{ marginTop: 16 }}>Where the engine and the raters differ</h3>
          <ul className="plain-list">{r.engine.confusion.filter((x) => x.truth !== x.predicted).map((x) => <li key={x.truth + x.predicted}>{x.n} times the raters said {name(x.truth)} and the engine {name(x.predicted)}</li>)}{r.engine.confusion.every((x) => x.truth === x.predicted) && <li>Nowhere.</li>}</ul></details>
      </>}
    </section>
  );
}
