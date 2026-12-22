// Policy versions: create (from an existing one), freeze, activate, and replay the
// logged signals through a version to see how many decisions would change.
// A version is immutable once frozen; only a frozen version can be activated, and
// exactly one is active. The policy engine itself is not editable here.
import { useEffect, useState } from "react";
import { CopyPlus, Lock, Play, Power } from "lucide-react";
import { Button, Check, Confirm, ErrorBox, Field, Loading, PageHead, Tag, useAction } from "../ui.jsx";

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
    <>
      <PageHead title="Policy versions"
                lead="Only the adaptive condition uses these settings; the socratic and direct conditions ignore them.">
        {current && !draft && <Button icon={CopyPlus} onClick={() => setDraft(fromVersion(current))}>New version from v{current.version_id}</Button>}
      </PageHead>

      <section className="panel">
        <div className="panel-body stack-sm">
          <h2>How a decision is made</h2>
          <p className="caption">
            Struggle score <span className="formula">S = (w<sub>e</sub>·e + w<sub>h</sub>·h + w<sub>t</sub>·t + w<sub>c</sub>·c) / Σw over the available signals</span>{" "}
            (the webcam weight is capped at 0.1). S below the lower threshold suggests independent, from lower to upper guided,
            above upper explain; the two-turn rule and the overrides still apply.
          </p>
        </div>
      </section>

      <ErrorBox error={load.error} />
      <section className="panel" aria-labelledby="h-versions">
        <div className="panel-head"><h2 id="h-versions">Versions</h2><span className="caption">Select a version to see it, replay it or activate it.</span></div>
        {!list && !load.error && <div className="panel-body"><Loading /></div>}
        {list && (
          <div className="table-wrap">
            <table className="table">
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
                  <tr key={v.version_id} className={`is-clickable ${v.version_id === selected ? "is-selected" : ""}`}
                      onClick={() => setSelected(v.version_id)} aria-selected={v.version_id === selected}>
                    <th scope="row">
                      <button type="button" className="link-btn" onClick={(e) => { e.stopPropagation(); setSelected(v.version_id); }}
                              aria-pressed={v.version_id === selected}>v{v.version_id}</button>
                    </th>
                    {SIGNALS.map(([k]) => <td key={k} className="num">{fmt(v.weights[k])}</td>)}
                    <td className="num">{fmt(v.lower)}</td><td className="num">{fmt(v.upper)}</td>
                    <td><Status v={v} /></td>
                    <td className="clip" title={v.notes || ""}>{v.notes || <span className="muted">–</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {draft && <NewVersion api={api} draft={draft} setDraft={setDraft}
                            onCreated={(v) => { setDraft(null); refresh(v.version_id); }} />}
      {current && !draft && <VersionDetail key={current.version_id} api={api} v={current} onChanged={() => refresh(current.version_id)} />}
    </>
  );
}

function Status({ v }) {
  return (
    <span className="row-tight">
      {v.active && <Tag tone="success" icon={Power}>Active</Tag>}
      {v.frozen ? <Tag icon={Lock}>Frozen</Tag> : <Tag tone="warning">Draft</Tag>}
    </span>
  );
}

// The weights as small bars and the thresholds on the 0-1 scale of S.
function PolicyPicture({ weights, lower, upper }) {
  const total = SIGNALS.reduce((a, [k]) => a + Number(weights[k] || 0), 0) || 1;
  const lo = Math.min(1, Math.max(0, Number(lower)));
  const hi = Math.min(1, Math.max(lo, Number(upper)));
  return (
    <div className="grid2" style={{ gap: "var(--s-8)" }}>
      <div>
        <h3 className="muted" style={{ marginBottom: 10 }}>Weights (share of S)</h3>
        <div className="weights">
          {SIGNALS.map(([k, label]) => {
            const w = Number(weights[k] || 0);
            return (
              <div className="weight" key={k} title={label}>
                <span className="k">{k}</span>
                <span className="track" aria-hidden="true"><span style={{ width: `${(100 * w) / total}%` }} /></span>
                <span className="v">{fmt(w)}</span>
                <span className="sr-only">{label}: weight {fmt(w)}</span>
              </div>
            );
          })}
        </div>
      </div>
      <div>
        <h3 className="muted" style={{ marginBottom: 2 }}>Thresholds on S</h3>
        <div className="thresholds" aria-hidden="true">
          <div className="thresholds-bar">
            <span className="z1" style={{ width: `${lo * 100}%` }} />
            <span className="z2" style={{ width: `${(hi - lo) * 100}%` }} />
            <span className="z3" style={{ width: `${(1 - hi) * 100}%` }} />
          </div>
          <div className="thresholds-labels">
            <span style={{ left: 0, transform: "none" }}>0</span>
            <span style={{ left: `${lo * 100}%` }}>{fmt(lo)}</span>
            <span style={{ left: `${hi * 100}%` }}>{fmt(hi)}</span>
            <span style={{ left: "100%", transform: "translateX(-100%)" }}>1</span>
          </div>
        </div>
        <div className="zones">
          <span><i style={{ background: "#DDE5D8" }} />Independent: S &lt; {fmt(lo)}</span>
          <span><i style={{ background: "#B6C6AE" }} />Guided</span>
          <span><i style={{ background: "#8BA27F" }} />Explain: S &gt; {fmt(hi)}</span>
        </div>
      </div>
    </div>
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
    <section className="panel" aria-labelledby="h-detail">
      <div className="panel-head">
        <h2 id="h-detail" className="section-title">Version {v.version_id}</h2>
        <Status v={v} />
        <span className="spacer" />
        <span className="caption">Created {v.created_at ? new Date(v.created_at).toLocaleString() : "–"}</span>
      </div>
      <div className="panel-body stack-lg">
        <PolicyPicture weights={v.weights} lower={v.lower} upper={v.upper} />
        {v.notes && <p className="small"><span className="muted">Notes: </span>{v.notes}</p>}
        <div className="stack-sm">
          <ErrorBox error={act.error} />
          <div className="row">
            {!v.frozen && <Button icon={Lock} onClick={freeze} busy={act.busy}>Freeze (cannot be undone)</Button>}
            {v.frozen && !v.active && (confirm ? (
              <Confirm text={`Make v${v.version_id} the live policy for all new adaptive turns?`} confirmLabel="Yes, activate"
                       onConfirm={activate} onCancel={() => setConfirm(false)} busy={act.busy} />
            ) : <Button variant="primary" icon={Power} onClick={() => setConfirm(true)}>Activate</Button>)}
            {v.active && <span className="caption">This is the live policy.</span>}
            {!v.frozen && <span className="caption">Freeze a version before it can be activated.</span>}
          </div>
        </div>
      </div>

      <div className="panel-foot" style={{ display: "block" }}>
        <div className="stack">
          <div>
            <h3>Replay logged signals</h3>
            <p className="caption" style={{ marginTop: 4 }}>
              Runs this version over every logged turn of the chosen conditions and counts how many decisions would differ
              from what was logged. Nothing is saved and no learner sees anything.
            </p>
          </div>
          <form className="row" onSubmit={runReplay}>
            {["adaptive", "socratic", "direct"].map((c) => (
              <Check key={c} className="choice-inline" label={c} checked={conds.includes(c)} onChange={() => toggle(c)} />
            ))}
            <Check className="choice-inline" label="without the webcam signal" checked={dropWebcam} onChange={(e) => setDropWebcam(e.target.checked)} />
            <span className="spacer" />
            <Button type="submit" icon={Play} disabled={!conds.length} busy={replay.busy} busyText="Replaying">Replay</Button>
          </form>
          <ErrorBox error={replay.error} />
          {result && <ReplayResult r={result} />}
        </div>
      </div>
    </section>
  );
}

function ReplayResult({ r }) {
  return (
    <div className="stack" aria-live="polite">
      <div className="stats">
        <div className="stat"><div className="stat-value">{r.sessions}</div><div className="stat-label">Sessions</div></div>
        <div className="stat"><div className="stat-value">{r.decisions}</div><div className="stat-label">Decisions</div></div>
        <div className="stat"><div className="stat-value">{r.changed_share == null ? "–" : `${(100 * r.changed_share).toFixed(1)}%`}</div>
          <div className="stat-label">Would change ({r.changed.any})</div></div>
      </div>
      <p className="small">
        Changed support level: {r.changed.support_level}, mode: {r.changed.mode}, action: {r.changed.action}
        {r.drop_webcam && ". Webcam signal removed"}.
      </p>
      {r.examples.length > 0 && (
        <div className="panel table-wrap">
          <table className="table">
            <thead>
              <tr><th scope="col" className="num">Decision</th><th scope="col" className="num">Session</th><th scope="col">Logged</th>
                <th scope="col">Replayed</th><th scope="col" className="num">S</th></tr>
            </thead>
            <tbody>
              {r.examples.map((x) => (
                <tr key={x.decision_id}>
                  <td className="num">{x.decision_id}</td><td className="num">{x.session_id}</td>
                  <td><Move m={x.old} /></td>
                  <td><Move m={x.new} /></td>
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

function Move({ m }) {
  return <span className="row-tight"><Tag>{m.level}</Tag><Tag tone={m.mode === "explain" ? "accent" : undefined}>{m.mode}</Tag><span className="mono xs">{m.action}</span></span>;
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
    <form className="panel" onSubmit={submit} aria-labelledby="h-new">
      <div className="panel-head">
        <h2 id="h-new" className="section-title">New policy version</h2>
        <span className="caption">Starts as a draft. Replay it against the pilot data, then freeze and activate it.</span>
      </div>
      <div className="panel-body stack-lg">
        <div className="grid4">
          {SIGNALS.map(([k, label]) => (
            <Field key={k} label={<>w<sub>{k}</sub> <span className="field-tag">{label}</span></>} hint={k === "c" ? "At most 0.1." : undefined}>
              {(a) => <input {...a} type="number" className="input" step="0.01" min={0} max={k === "c" ? 0.1 : undefined} value={draft.weights[k]}
                             onChange={(e) => setW(k, e.target.value)} required />}
            </Field>
          ))}
        </div>
        <div className="grid4">
          <Field label="Lower threshold">
            {(a) => <input {...a} type="number" className="input" step="0.01" min={0} max={1} value={draft.lower} onChange={(e) => set("lower", e.target.value)} required />}
          </Field>
          <Field label="Upper threshold">
            {(a) => <input {...a} type="number" className="input" step="0.01" min={0} max={1} value={draft.upper} onChange={(e) => set("upper", e.target.value)} required />}
          </Field>
        </div>
        <PolicyPicture weights={draft.weights} lower={draft.lower} upper={draft.upper} />
        <Field label="Notes" hint="Why this version.">
          {(a) => <textarea {...a} className="textarea" rows={2} value={draft.notes} onChange={(e) => set("notes", e.target.value)} maxLength={2000} />}
        </Field>
      </div>
      <div className="panel-foot" style={{ flexDirection: "column", alignItems: "stretch" }}>
        <ErrorBox error={create.error} title="Not created" />
        <div className="row">
          <Button type="submit" variant="primary" busy={create.busy} busyText="Creating">Create draft</Button>
          <Button variant="ghost" onClick={() => setDraft(null)}>Cancel</Button>
        </div>
      </div>
    </form>
  );
}

function fromVersion(v) {
  return { weights: { ...v.weights }, lower: v.lower, upper: v.upper, notes: "" };
}

function fmt(x) {
  return x == null || x === "" || Number.isNaN(Number(x)) ? "–" : String(Number(Number(x).toFixed(3)));
}
