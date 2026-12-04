// Study overview: recruitment per condition, the participant funnel, delayed-test
// attrition, and the data export.
import { useEffect, useState } from "react";
import { Download, RefreshCw } from "lucide-react";
import { Button, ErrorBox, Loading, Notice, PageHead, useAction } from "../ui.jsx";
import BarList from "./BarList.jsx";

const CONDITIONS = ["adaptive", "socratic", "direct", "unassigned"];
const FUNNEL = [
  ["joined", "Joined"],
  ["pretest", "Pre-test done"],
  ["session1_completed", "Session 1 done"],
  ["delayed_due", "Delayed test open"],
  ["delayed_overdue", "Delayed overdue"],
  ["delayed_done", "Delayed test done"],
];
const STAGES = [
  ["pretest", "Pre-test"], ["session", "Tutoring"], ["posttest", "Post-test"], ["survey", "Questionnaire"],
  ["waiting", "Waiting 7 days"], ["delayed", "Delayed test"], ["done", "Done"],
];
const cap = (s) => s[0].toUpperCase() + s.slice(1);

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
    <>
      <PageHead title="Study overview" lead="Recruitment, progress through the study and the data export.">
        <Button icon={RefreshCw} onClick={refresh} busy={load.busy} busyText="Refreshing">Refresh</Button>
      </PageHead>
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

          <div className="charts">
            <section className="panel" aria-labelledby="h-cond">
              <div className="panel-body">
                <h2 id="h-cond">Participants by condition</h2>
                <p className="caption">Joined, by assigned condition. Unassigned have not finished the pre-test.</p>
                <BarList label="Participants by condition"
                         rows={CONDITIONS.map((c) => ({ key: c, label: cap(c), value: data.funnel[c]?.joined ?? 0 }))} />
              </div>
            </section>
            <section className="panel" aria-labelledby="h-stage">
              <div className="panel-body">
                <h2 id="h-stage">Where participants are now</h2>
                <p className="caption">Current stage of every participant, in study order.</p>
                <BarList label="Participants by current stage"
                         rows={STAGES.map(([k, l]) => ({ key: k, label: l, value: data.by_stage[k] || 0 }))} />
              </div>
            </section>
          </div>

          <section className="panel" aria-labelledby="h-funnel">
            <div className="panel-head"><h2 id="h-funnel">Funnel by condition</h2></div>
            <div className="table-wrap">
              <table className="table">
                <thead>
                  <tr><th scope="col">Step</th>{CONDITIONS.map((c) => <th scope="col" key={c} className="num">{cap(c)}</th>)}</tr>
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
            <div className="panel-foot">
              <p className="caption">
                Attrition counts participants who finished session 1 and whose delayed test has been open for more
                than {data.attrition_grace_days} days without being taken.
              </p>
            </div>
          </section>
        </>
      )}

      <section className="panel" aria-labelledby="h-export">
        <div className="panel-body stack">
          <div className="section-head">
            <h2 id="h-export">Export</h2>
          </div>
          <p className="caption">
            A zip with one CSV per table (participants, problems, policy versions, sessions, turns, signals, decisions,
            webcam windows, test attempts, survey responses, decision ratings) plus scores.csv. Login accounts are never exported; raters appear as role#id.
          </p>
          <Notice tone="warning">The data is pseudonymous, not anonymous: store the zip securely.</Notice>
          <ErrorBox error={exp.error} />
          {exported && <Notice tone="success" role="status">Downloaded {exported}.</Notice>}
          <div><Button variant="primary" icon={Download} onClick={doExport} busy={exp.busy} busyText="Preparing the export">Download export (.zip)</Button></div>
        </div>
      </section>
    </>
  );
}

function Stat({ label, value }) {
  return (
    <div className="stat">
      <div className="stat-value">{value}</div>
      <div className="stat-label">{label}</div>
    </div>
  );
}
