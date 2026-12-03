// Policy versions: create (from an existing one), freeze, activate, and replay the
// logged signals through a version to see how many decisions would change.
// A version is immutable once frozen; only a frozen version can be activated, and
// exactly one is active. The policy engine itself is not editable here.
import { useEffect, useState } from "react";
import { ErrorBox, Loading, useAction } from "../ui.jsx";

const SIGNALS = [
  ["e", "errors"], ["h", "hints"], ["t", "response time"], ["c", "webcam confusion"],
];

export default function Policies({ api }) {
  const [list, setList] = useState(null);
  const [selected, setSelected] = useState(null);
  const [draft, setDraft] = useState(null);       // new-version form, or null
  const load = useAction();

  const refresh = (keep) => load.run(async () => {
    const rows = await api.policies();
    setList(rows);
    const want = keep ?? selected;
    setSelected(rows.find((r) => r.version_id === want) ? want : (rows.find((r) => r.active) || rows[0])?.version_id ?? null);
  });
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { refresh(); }, [api]);

  const current = list?.find((r) => r.version_id === selected);

  return (
    <div className="page wide stack">
      <div className="card">
        <div className="row">
          <h1 style={{ margin: 0 }}>Policy versions</h1>
          <span className="spacer" />
          {current && !draft && <button onClick={() => setDraft(fromVersion(current))}>New version from v{current.version_id}</button>}
        </div>
        <p className="small muted">
          Struggle score S is the weighted average of the available signals (the webcam weight is capped at 0.1).
          S below the lower threshold suggests independent, from lower to upper guided, above upper explain; the
          two-turn rule and the overrides still apply. The socratic and direct conditions ignore these settings.
        </p>
        <ErrorBox error={load.error} />
        {!list && !load.error && <Loading />}
        {list && (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th scope="col">Version</th>
                  {SIGNALS.map(([k]) => <th scope="col" key={k} className="num">w<sub>{k}</sub></th>)}
                  <th scope="col" className="num">Lower</th><th scope="col" className="num">Upper</th>
                  <th scope="col">Status</th><th scope="col">Notes</th>
                </tr>
              </thead>
              <tbody>
                {list.map((v) => (
                  <tr key={v.version_id} className={v.version_id === selected ? "selected" : ""}
                      onClick={() => setSelected(v.version_id)} style={{ cursor: "pointer" }}>
                    <th scope="row"><button className="link" onClick={() => setSelected(v.version_id)}>v{v.version_id}</button></th>
                    {SIGNALS.map(([k]) => <td key={k} className="num">{fmt(v.weights[k])}</td>)}
                    <td className="num">{fmt(v.lower)}</td><td className="num">{fmt(v.upper)}</td>
                    <td><Status v={v} /></td>
                    <td className="clip">{v.notes}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {draft && <NewVersion api={api} draft={draft} setDraft={setDraft}
                            onCreated={(v) => { setDraft(null); refresh(v.version_id); }} />}
      {current && !draft && <VersionDetail key={current.version_id} api={api} v={current} onChanged={() => refresh(current.version_id)} />}
    </div>
  );
}

function Status({ v }) {
  return (
    <span className="row small" style={{ gap: 4 }}>
      {v.active && <span className="tag ok">active</span>}
      {v.frozen ? <span className="tag">frozen</span> : <span className="tag warn">draft</span>}
    </span>
  );
}

function VersionDetail({ api, v, onChanged }) {
  const [confirm, setConfirm] = useState(false);
  const [conds, setConds] = useState(["adaptive"]);
  const [dropWebcam, setDropWebcam] = useState(false);
  const [result, setResult] = useState(null);
  const act = useAction();
  const replay = useAction();

  async function freeze() {
    if (await act.run(() => api.freezePolicy(v.version_id))) onChanged();
  }
  async function activate() {
    setConfirm(false);
    if (await act.run(() => api.activatePolicy(v.version_id))) onChanged();
  }
  async function runReplay(e) {
    e.preventDefault();
    setResult(null);
    const res = await replay.run(() => api.replayPolicy(v.version_id, { conditions: conds, drop_webcam: dropWebcam }));
    if (res) setResult(res);
  }
  const toggle = (c) => setConds((x) => (x.includes(c) ? x.filter((y) => y !== c) : [...x, c]));

  return (
    <div className="card">
      <h2 style={{ marginTop: 0 }}>Version {v.version_id}</h2>
      <p className="small muted">Created {v.created_at ? new Date(v.created_at).toLocaleString() : "–"}.</p>
      <ErrorBox error={act.error} />
      <div className="row">
        {!v.frozen && <button onClick={freeze} disabled={act.busy}>Freeze (cannot be undone)</button>}
        {v.frozen && !v.active && (confirm ? (
          <span className="row small">Make v{v.version_id} the live policy for all new adaptive turns?
            <button className="primary" onClick={activate} disabled={act.busy}>Yes, activate</button>
            <button onClick={() => setConfirm(false)}>No</button></span>
        ) : <button className="primary" onClick={() => setConfirm(true)}>Activate</button>)}
        {v.active && <span className="small muted">This is the live policy.</span>}
        {!v.frozen && <span className="small muted">Freeze a version before it can be activated.</span>}
      </div>

      <h3>Replay logged signals</h3>
      <p className="small muted">
        Runs this version over every logged turn of the chosen conditions and counts how many decisions would differ
        from what was logged. Nothing is saved and no learner sees anything.
      </p>
      <form onSubmit={runReplay}>
        <div className="row">
          {["adaptive", "socratic", "direct"].map((c) => (
            <label className="choice inline" key={c}>
              <input type="checkbox" checked={conds.includes(c)} onChange={() => toggle(c)} /><span>{c}</span>
            </label>
          ))}
          <label className="choice inline">
            <input type="checkbox" checked={dropWebcam} onChange={(e) => setDropWebcam(e.target.checked)} />
            <span>without the webcam signal</span>
          </label>
          <button disabled={replay.busy || !conds.length}>{replay.busy ? "Replaying..." : "Replay"}</button>
        </div>
      </form>
      <ErrorBox error={replay.error} />
      {result && <ReplayResult r={result} />}
    </div>
  );
}

function ReplayResult({ r }) {
  return (
    <div className="stack" style={{ marginTop: 12 }}>
      <div className="stats">
        <div className="stat"><div className="stat-value">{r.sessions}</div><div className="small muted">sessions</div></div>
        <div className="stat"><div className="stat-value">{r.decisions}</div><div className="small muted">decisions</div></div>
        <div className="stat"><div className="stat-value">{r.changed_share == null ? "–" : `${(100 * r.changed_share).toFixed(1)}%`}</div>
          <div className="small muted">changed ({r.changed.any})</div></div>
      </div>
      <p className="small">
        Changed support level: {r.changed.support_level} · mode: {r.changed.mode} · action: {r.changed.action}
        {r.drop_webcam && " · webcam signal removed"}
      </p>
      {r.examples.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th scope="col" className="num">Decision</th><th scope="col" className="num">Session</th><th scope="col">Logged</th>
                <th scope="col">Replayed</th><th scope="col" className="num">S</th></tr>
            </thead>
            <tbody>
              {r.examples.map((x) => (
                <tr key={x.decision_id}>
                  <td className="num">{x.decision_id}</td><td className="num">{x.session_id}</td>
                  <td>{x.old.level} · {x.old.mode} · {x.old.action}</td>
                  <td>{x.new.level} · {x.new.mode} · {x.new.action}</td>
                  <td className="num">{fmt(x.new.struggle_score)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function NewVersion({ api, draft, setDraft, onCreated }) {
  const create = useAction();
  const set = (k, val) => setDraft((d) => ({ ...d, [k]: val }));
  const setW = (k, val) => setDraft((d) => ({ ...d, weights: { ...d.weights, [k]: val } }));

  async function submit(e) {
    e.preventDefault();
    const body = {
      weights: Object.fromEntries(SIGNALS.map(([k]) => [k, Number(draft.weights[k] || 0)])),
      lower: Number(draft.lower), upper: Number(draft.upper), notes: draft.notes.trim() || null,
    };
    const res = await create.run(() => api.createPolicy(body));
    if (res) onCreated(res);
  }

  return (
    <form className="card" onSubmit={submit}>
      <h2 style={{ marginTop: 0 }}>New policy version</h2>
      <p className="small muted">Starts as a draft. Replay it against the pilot data, then freeze and activate it.</p>
      <div className="grid4">
        {SIGNALS.map(([k, label]) => (
          <label className="field" key={k}><span>w<sub>{k}</sub> ({label})</span>
            <input type="number" step="0.01" min={0} max={k === "c" ? 0.1 : undefined} value={draft.weights[k]}
                   onChange={(e) => setW(k, e.target.value)} required /></label>
        ))}
      </div>
      <div className="grid4">
        <label className="field"><span>Lower threshold</span>
          <input type="number" step="0.01" min={0} max={1} value={draft.lower} onChange={(e) => set("lower", e.target.value)} required /></label>
        <label className="field"><span>Upper threshold</span>
          <input type="number" step="0.01" min={0} max={1} value={draft.upper} onChange={(e) => set("upper", e.target.value)} required /></label>
      </div>
      <label className="field"><span>Notes (why this version)</span>
        <textarea rows={2} value={draft.notes} onChange={(e) => set("notes", e.target.value)} maxLength={2000} /></label>
      <ErrorBox error={create.error} />
      <div className="row">
        <button className="primary" disabled={create.busy}>{create.busy ? "Creating..." : "Create draft"}</button>
        <button type="button" onClick={() => setDraft(null)}>Cancel</button>
      </div>
    </form>
  );
}

function fromVersion(v) {
  return { weights: { ...v.weights }, lower: v.lower, upper: v.upper, notes: "" };
}

function fmt(x) {
  return x == null ? "–" : String(Number(Number(x).toFixed(3)));
}
