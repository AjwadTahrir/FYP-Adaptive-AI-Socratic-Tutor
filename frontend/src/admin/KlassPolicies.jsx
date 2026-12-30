// Versions of the tutor's rules. A version holds the two thresholds, whether a diagnosis may be used, and the
// parameters of the learner model. A frozen version never changes, so every decision can be traced to its rules.
import { useEffect, useState } from "react";
import { CopyPlus, Lock, Play, Power } from "lucide-react";
import { Button, Check, Confirm, ErrorBox, Field, Loading, PageHead, Tag, useAction } from "../ui.jsx";
import { ACTIONS, CONDITIONS, LEVELS, num } from "./labels.js";
import Policies from "./Policies.jsx";

const BKT = [["initial", "Known at the start"], ["slip", "Slip"], ["guess", "Guess"], ["guess_helped", "Guess after help"], ["learn", "Learned per answer"], ["ready", "“Ready” from"]];
const DEFAULTS = { initial: 0.3, slip: 0.1, guess: 0.2, guess_helped: 0.6, learn: 0.1, ready: 0.8 };
const bktOf = (v) => ({ ...DEFAULTS, ...(v.bkt || {}) });

export default function KlassPolicies({ api }) {
  const [all, setAll] = useState(null);
  const [picked, setPicked] = useState(null);
  const [draft, setDraft] = useState(null);
  const [earlier, setEarlier] = useState(false);
  const load = useAction();
  const refresh = (keep) => load.run(async () => {
    const rows = (await api.policies()).filter((v) => v.design === "klass");
    setAll(rows);
    setPicked(keep ?? (rows.find((v) => v.active) || rows[0])?.version_id);
  });
  useEffect(() => { refresh(); /* eslint-disable-line react-hooks/exhaustive-deps */ }, [api]);
  const v = all?.find((x) => x.version_id === picked);
  if (earlier) return <><div><Button size="sm" onClick={() => setEarlier(false)}>Back to the Klass policy</Button></div><Policies api={api} /></>;
  return (
    <>
      <PageHead title="Tutor policies" lead="The rules that choose how much help to give and what kind. The language model only words the result.">
        {v && !draft && <Button icon={CopyPlus} onClick={() => setDraft({ lower: v.lower, upper: v.upper, uses_diagnosis: v.uses_diagnosis, bkt: bktOf(v), notes: "" })}>New version from {v.version_id}</Button>}
      </PageHead>
      <ErrorBox error={load.error} />
      {!all && !load.error && <Loading />}
      {all && (
        <div className="table-wrap is-open"><table className="table">
          <thead><tr><th scope="col">Version</th><th scope="col">Thresholds</th><th scope="col">Diagnosis</th>{BKT.map(([k, l]) => <th key={k} scope="col" className="num">{l}</th>)}<th scope="col">State</th></tr></thead>
          <tbody>{all.map((x) => (
            <tr key={x.version_id} className={`is-clickable ${x.version_id === picked ? "is-selected" : ""}`} onClick={() => setPicked(x.version_id)}>
              <th scope="row"><button type="button" className="link-btn" aria-pressed={x.version_id === picked}>{x.version_id}</button></th>
              <td>{num(x.lower)} and {num(x.upper)}</td><td>{x.uses_diagnosis ? "used" : "never used"}</td>
              {BKT.map(([k]) => <td key={k} className="num">{num(bktOf(x)[k])}</td>)}
              <td>{x.active ? <Tag tone="success" icon={Power}>In use</Tag> : x.frozen ? <Tag icon={Lock}>Frozen</Tag> : <Tag tone="warning">Draft</Tag>}</td>
            </tr>))}</tbody>
        </table></div>)}
      {draft && <NewVersion api={api} draft={draft} setDraft={setDraft} onCreated={(x) => { setDraft(null); refresh(x.version_id); }} />}
      {v && !draft && <Version key={v.version_id} api={api} v={v} onChanged={() => refresh(v.version_id)} />}
      <p className="caption">Records of the earlier three-condition design keep their own rules. <button type="button" className="link-btn" onClick={() => setEarlier(true)}>Show the earlier versions</button></p>
    </>
  );
}

function Version({ api, v, onChanged }) {
  const [ask, setAsk] = useState(null);
  const [use, setUse] = useState(v.uses_diagnosis);
  const [r, setR] = useState(null);
  const [more, setMore] = useState(false);
  const act = useAction();
  const rep = useAction();
  const go = async (fn) => { setAsk(null); if (await act.run(() => fn(v.version_id))) onChanged(); };
  return (
    <div className="policy-grid">
      <section className="stack" aria-labelledby="h-rules">
        <h2 id="h-rules" className="section-title">Version {v.version_id}</h2>
        {v.notes && <p>{v.notes}</p>}
        <p className="sum">S = (e + h + t) / n</p>
        <p className="small">e is errors, h is hints, t is response time, and n is how many of them are available.</p>
        <table className="table is-plain">
          <thead><tr><th scope="col">Misconception</th><th scope="col">Independent or guided</th><th scope="col">Explain</th></tr></thead>
          <tbody>
            <tr><th scope="row">New</th><td>Targeted question</td><td>Targeted explanation</td></tr>
            <tr><th scope="row">Repeated</th><td>Specific hint</td><td>Worked example</td></tr>
            <tr><th scope="row">Returned</th><td>Worked example</td><td>Worked example</td></tr>
            <tr><th scope="row">None in use</th><td>Guiding question or general hint</td><td>General explanation</td></tr>
          </tbody>
        </table>
        <ErrorBox error={act.error} />
        <div className="row">
          {ask ? <Confirm text={ask === "freeze" ? "Freeze this version? It can never be edited again." : "Use this version for every new practice session?"} confirmLabel={ask === "freeze" ? "Freeze" : "Use it"}
                          onConfirm={() => go(ask === "freeze" ? api.freezePolicy : api.activatePolicy)} onCancel={() => setAsk(null)} busy={act.busy} />
            : !v.frozen ? <Button icon={Lock} onClick={() => setAsk("freeze")}>Freeze</Button>
              : !v.active ? <Button variant="primary" icon={Power} onClick={() => setAsk("activate")}>Use this version</Button>
                : <span className="caption">New sessions use this version. Open sessions keep the one they started with.</span>}
        </div>
      </section>
      <section className="stack" aria-labelledby="h-replay">
        <h2 id="h-replay" className="section-title">Replay the log</h2>
        <p className="small">Runs this version over every recorded turn and counts where it would have acted differently. Nothing is saved.</p>
        <Check label="Use the recorded diagnoses" checked={use} disabled={!v.uses_diagnosis} onChange={(e) => { setUse(e.target.checked); setR(null); }} />
        <div><Button icon={Play} busy={rep.busy} busyText="Replaying" onClick={async () => { const x = await rep.run(() => api.replayKlass(v.version_id, use)); if (x) setR(x); }}>Replay</Button></div>
        <ErrorBox error={rep.error} />
        {r && <div className="stack" role="status">
          {r.decisions ? <p>Of {r.decisions} decisions in {r.sessions} sessions, <strong>{r.action_changes}</strong> would have a different action and <strong>{r.level_changes}</strong> a different level.</p> : <p>There is nothing to replay yet.</p>}
          {r.examples.length > 0 && <div className="table-wrap is-open"><table className="table">
            <thead><tr><th scope="col" className="num">No.</th><th scope="col">Recorded</th><th scope="col">This version</th></tr></thead>
            <tbody>{(more ? r.examples : r.examples.slice(0, 8)).map((x) => <tr key={x.decision_id}><td className="num"><a href={`#/admin/decisions/${x.decision_id}`} title={CONDITIONS[x.condition]}>{x.decision_id}</a></td>
              {[x.old, x.new].map((m, i) => <td key={i}>{ACTIONS[m.action] || m.action}<br /><span className="muted small">{LEVELS[m.level]}</span></td>)}</tr>)}</tbody></table></div>}
          {!more && r.examples.length > 8 && <div><Button size="sm" onClick={() => setMore(true)}>Show {r.examples.length - 8} more</Button></div>}
        </div>}
      </section>
    </div>
  );
}

function NewVersion({ api, draft, setDraft, onCreated }) {
  const save = useAction();
  const set = (k, x) => setDraft((d) => ({ ...d, [k]: x }));
  const n = (label, value, on) => <Field key={label} label={label}>{(a) => <input {...a} type="number" className="input" step="0.01" min={0} max={1} value={value} onChange={(e) => on(e.target.value)} required />}</Field>;
  async function submit(e) {
    e.preventDefault();
    const res = await save.run(() => api.createKlassPolicy({ lower: +draft.lower, upper: +draft.upper, uses_diagnosis: draft.uses_diagnosis,
      bkt: Object.fromEntries(Object.entries(draft.bkt).map(([k, x]) => [k, +x])), notes: draft.notes.trim() || null }));
    if (res) onCreated(res);
  }
  return (
    <form className="stack-lg new-version" onSubmit={submit} aria-labelledby="h-new">
      <h2 id="h-new" className="section-title">New version</h2>
      <div className="grid4">{n("Lower threshold", draft.lower, (x) => set("lower", x))}{n("Upper threshold", draft.upper, (x) => set("upper", x))}</div>
      <Check label="Diagnoses may be used" checked={draft.uses_diagnosis} onChange={(e) => set("uses_diagnosis", e.target.checked)} />
      <fieldset className="group"><legend>Learner model</legend>
        <p className="field-hint">Set by hand, not estimated from data. Slip and either guess value must add up to less than 1.</p>
        <div className="grid3">{BKT.map(([k, l]) => n(l, draft.bkt[k], (x) => set("bkt", { ...draft.bkt, [k]: x })))}</div></fieldset>
      <Field label="Why this version">{(a) => <textarea {...a} className="textarea" rows={2} maxLength={2000} value={draft.notes} onChange={(e) => set("notes", e.target.value)} />}</Field>
      <ErrorBox error={save.error} title="Not saved" />
      <div className="row"><Button type="submit" variant="primary" busy={save.busy} busyText="Saving">Save as draft</Button><Button variant="ghost" onClick={() => setDraft(null)}>Cancel</Button></div>
    </form>
  );
}
