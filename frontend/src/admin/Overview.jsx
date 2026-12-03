// Study overview: recruitment per condition, the participant funnel, delayed-test
// attrition, and the data export.
import { useEffect, useState } from "react";
import { ErrorBox, Loading, useAction } from "../ui.jsx";

const CONDITIONS = ["adaptive", "socratic", "direct", "unassigned"];
const FUNNEL = [
  ["joined", "Joined"],
  ["pretest", "Pre-test done"],
  ["session1_completed", "Session 1 done"],
  ["delayed_due", "Delayed test open"],
  ["delayed_overdue", "Delayed overdue"],
  ["delayed_done", "Delayed test done"],
];
const STAGES = ["pretest", "session", "posttest", "survey", "waiting", "delayed", "done"];

export default function Overview({ api }) {
  const [data, setData] = useState(null);
  const load = useAction();
  const exp = useAction();
  const [exported, setExported] = useState(null);

  const refresh = () => load.run(async () => setData(await api.overview()));
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { refresh(); }, [api]);

  async function doExport() {
    setExported(null);
    const name = await exp.run(() => api.exportZip());
    if (name) setExported(name);
  }

  return (
    <div className="page wide stack">
      <div className="card">
        <div className="row">
          <h1 style={{ margin: 0 }}>Study overview</h1>
          <span className="spacer" />
          <button onClick={refresh} disabled={load.busy}>Refresh</button>
        </div>
        <ErrorBox error={load.error} />
        {!data && !load.error && <Loading />}
        {data && (
          <>
            <div className="stats">
              <Stat label="Participants" value={data.participants} />
              <Stat label="Sessions started" value={data.sessions_started} />
              <Stat label="Sessions completed" value={data.sessions_completed} />
              <Stat label="Delayed tests open" value={data.delayed_due} />
            </div>

            <h2>Funnel by condition</h2>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr><th scope="col">Step</th>{CONDITIONS.map((c) => <th scope="col" key={c} className="num">{c}</th>)}</tr>
                </thead>
                <tbody>
                  {FUNNEL.map(([k, label]) => (
                    <tr key={k}>
                      <th scope="row">{label}</th>
                      {CONDITIONS.map((c) => <td key={c} className="num">{data.funnel[c]?.[k] ?? 0}</td>)}
                    </tr>
                  ))}
                  <tr>
                    <th scope="row">Attrition</th>
                    {CONDITIONS.map((c) => {
                      const a = data.attrition[c] || { overdue: 0, of: 0 };
                      return <td key={c} className="num">{a.of ? `${a.overdue}/${a.of} (${Math.round((100 * a.overdue) / a.of)}%)` : "–"}</td>;
                    })}
                  </tr>
                </tbody>
              </table>
            </div>
            <p className="small muted">
              Attrition counts participants who finished session 1 and whose delayed test has been open for more
              than {data.attrition_grace_days} days without being taken.
            </p>

            <h2>Where participants are now</h2>
            <div className="table-wrap">
              <table>
                <thead><tr>{STAGES.map((s) => <th scope="col" key={s} className="num">{s}</th>)}</tr></thead>
                <tbody><tr>{STAGES.map((s) => <td key={s} className="num">{data.by_stage[s] || 0}</td>)}</tr></tbody>
              </table>
            </div>
          </>
        )}
      </div>

      <div className="card">
        <h2 style={{ marginTop: 0 }}>Export</h2>
        <p className="small muted">
          A zip with one CSV per table (participants, problems, policy versions, sessions, turns, signals, decisions,
          webcam windows, test attempts, survey responses, decision ratings) plus scores.csv. Login accounts are never exported; raters appear as role#id.
          The data is pseudonymous, not anonymous: store the zip securely.
        </p>
        <ErrorBox error={exp.error} />
        {exported && <div className="notice ok">Downloaded {exported}.</div>}
        <button className="primary" onClick={doExport} disabled={exp.busy}>{exp.busy ? "Preparing..." : "Download export (.zip)"}</button>
      </div>
    </div>
  );
}

function Stat({ label, value }) {
  return (
    <div className="stat">
      <div className="stat-value">{value}</div>
      <div className="small muted">{label}</div>
    </div>
  );
}
