// Study overview: recruitment per condition, the participant funnel, delayed-test
// attrition, the participant list (withdrawals), and the data export.
import { useEffect, useState } from "react";
import { Download, RefreshCw, Search, UserMinus } from "lucide-react";
import { Button, Confirm, ErrorBox, Loading, Notice, PageHead, Tag, useAction } from "../ui.jsx";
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
  ["pretest", "Pre-test"], ["lesson", "Lesson"], ["session", "Tutoring"], ["posttest", "Post-test"], ["survey", "Questionnaire"],
  ["waiting", "Waiting 7 days"], ["delayed", "Delayed test"], ["done", "Done"],
];
const cap = (s) => s[0].toUpperCase() + s.slice(1);
const shortDate = (iso) => new Date(iso).toLocaleString(undefined, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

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

      <Participants api={api} onChanged={refresh} />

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

// Participant list, mainly for withdrawals: a participant who emails their code can be
// removed here. Deleting removes every linked row and cannot be undone.
function Participants({ api, onChanged }) {
  const [rows, setRows] = useState(null);
  const [query, setQuery] = useState("");
  const [confirming, setConfirming] = useState(null);
  const [done, setDone] = useState(null);
  const load = useAction();
  const del = useAction();
  const stageLabel = Object.fromEntries(STAGES);

  const reload = () => load.run(async () => setRows(await api.participants()));
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { reload(); }, [api]);

  async function withdraw(id) {
    const ok = await del.run(() => api.withdrawParticipant(id));
    setConfirming(null);
    if (ok) {
      setDone(id);
      await reload();
      onChanged();
    }
  }

  const q = query.trim().toUpperCase();
  const shown = rows ? rows.filter((r) => !q || r.participant_id.includes(q)) : [];

  return (
    <section className="panel" aria-labelledby="h-participants">
      <div className="panel-head" style={{ justifyContent: "space-between" }}>
        <h2 id="h-participants">Participants</h2>
        <label className="row-tight" style={{ minWidth: 0 }}>
          <Search aria-hidden="true" width={16} height={16} />
          <span className="sr-only">Find a participant code</span>
          <input className="input input-sm code" placeholder="Find a code" value={query}
                 onChange={(e) => setQuery(e.target.value)} style={{ width: 160 }} />
        </label>
      </div>
      <div className="panel-body stack-sm" style={{ paddingBottom: 0 }}>
        <p className="caption">
          To withdraw someone who asks by email, find their code and choose Withdraw. Every record linked to the code
          is deleted for good, including from future exports.
        </p>
        <ErrorBox error={load.error || del.error} />
        {done && <Notice tone="success" role="status">Withdrew {done}: all of their data has been deleted.</Notice>}
      </div>
      {!rows && !load.error && <div className="panel-body"><Loading /></div>}
      {rows && (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr><th scope="col">Code</th><th scope="col">Condition</th><th scope="col">Stage</th>
                <th scope="col">Joined</th><th scope="col">Delayed test opens</th><th scope="col" aria-label="Actions" /></tr>
            </thead>
            <tbody>
              {shown.map((r) => (
                <tr key={r.participant_id}>
                  <th scope="row" className="mono">{r.participant_id}</th>
                  <td>{r.condition ? cap(r.condition) : <span className="muted">Not yet</span>}</td>
                  <td><Tag>{stageLabel[r.stage] || r.stage}</Tag></td>
                  <td>{r.joined_at ? shortDate(r.joined_at) : "–"}</td>
                  <td>{r.delayed_opens_at ? shortDate(r.delayed_opens_at) : "–"}</td>
                  <td className="num">
                    {confirming === r.participant_id
                      ? <Confirm danger text={`Delete all data for ${r.participant_id}?`} confirmLabel="Withdraw"
                                 busy={del.busy} onConfirm={() => withdraw(r.participant_id)} onCancel={() => setConfirming(null)} />
                      : <Button size="sm" variant="ghost" icon={UserMinus}
                                onClick={() => { setDone(null); setConfirming(r.participant_id); }}>Withdraw</Button>}
                  </td>
                </tr>
              ))}
              {shown.length === 0 && (
                <tr><td colSpan={6} className="muted">{rows.length ? `No code contains "${q}".` : "Nobody has joined yet."}</td></tr>
              )}
            </tbody>
          </table>
        </div>
      )}
    </section>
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
