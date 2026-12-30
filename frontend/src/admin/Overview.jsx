// Study overview: stages, allocation balance, system health, the participant list (withdrawals) and the export.
// The funnel of the earlier three-condition design is shown only when such records exist.
import { useEffect, useState } from "react";
import { Download, RefreshCw, Search, UserMinus } from "lucide-react";
import { Button, Confirm, Empty, ErrorBox, Loading, Notice, PageHead, useAction } from "../ui.jsx";
import BarList from "./BarList.jsx";
import { SKILLS } from "./labels.js";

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
  ["lesson", "Lessons"], ["pretest", "First test"], ["session", "Practice"], ["posttest", "Second test"], ["survey", "Questionnaire"],
  ["waiting", "Waiting 7 days"], ["delayed", "Last test open"], ["done", "Done"],
];
const cap = (s) => s[0].toUpperCase() + s.slice(1);
const shortDate = (iso) => new Date(iso).toLocaleString(undefined, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

export default function Overview({ api }) {
  const [data, setData] = useState(null);
  const [old, setOld] = useState(null);
  const load = useAction();
  const exp = useAction();
  const [exported, setExported] = useState(null);

  const refresh = () => load.run(async () => {
    const [now, before] = await Promise.all([api.klassOverview(), api.overview()]);
    setData(now);
    setOld(CONDITIONS.some((c) => c !== "unassigned" && before.funnel[c]?.joined) ? before : null);
  });
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { refresh(); }, [api]);

  async function doExport() {
    setExported(null);
    const name = await exp.run(() => api.exportZip());
    if (name) setExported(name);
  }

  return (
    <>
      <PageHead title="Study overview" lead="Where the study stands, whether the two versions are balanced, and the data export.">
        <Button icon={RefreshCw} onClick={refresh} busy={load.busy} busyText="Refreshing">Refresh</Button>
      </PageHead>
      <ErrorBox error={load.error} />
      {!data && !load.error && <Loading />}
      {data && <KlassSummary d={data} />}
      {old && (
        <details className="earlier-design">
          <summary>Earlier design with three conditions</summary>
          <EarlierFunnel data={old} />
        </details>
      )}

      <section className="panel" aria-labelledby="h-export">
        <div className="panel-body stack">
          <div className="section-head">
            <h2 id="h-export">Export</h2>
          </div>
          <p className="caption">
            A zip with one CSV per table, the test scores and a README that explains every file. Login accounts are never exported;
            raters appear as a role and a number. Every row carries the study part, so class use can be left out of the analysis.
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

function KlassSummary({ d }) {
  const L = Object.values(SKILLS);
  const replies = d.replies.ok + d.replies.regenerated + d.replies.fallback;
  const share = (n, of) => (of ? `${n} of ${of} (${Math.round((100 * n) / of)}%)` : "none yet");
  const facts = [
    [d.study_learners, "in the study", "/admin/participants"], [d.session1_completed, "finished the first day"],
    [d.delayed_due, "can take the last test now"], [d.delayed_overdue, `more than ${d.grace_days} days late for it`],
  ];
  return (
    <>
      <dl className="figures">
        {facts.map(([n, l, to]) => <div key={l}><dd>{n}</dd><dt>{to ? <a href={`#${to}`}>{l}</a> : l}</dt></div>)}
        <div className="is-apart"><dd>{d.open_learners}</dd><dt>use a class code, outside the study</dt></div>
      </dl>
      <div className="overview-grid">
        <section aria-labelledby="h-stage">
          <h2 id="h-stage" className="section-title">Where study participants are now</h2>
          <BarList label="Study participants by stage" rows={STAGES.map(([k, l]) => ({ key: k, label: l, value: d.stages[k] || 0 }))} />
        </section>
        <section aria-labelledby="h-alloc">
          <h2 id="h-alloc" className="section-title">Allocation</h2>
          <p className="caption">Each participant practises two skills with diagnosis and two without. The six pairs are given out in random blocks of six.</p>
          <table className="table is-plain">
            <thead><tr><th scope="col">Skill</th><th scope="col" className="num">With diagnosis</th><th scope="col" className="num">Struggle only</th></tr></thead>
            <tbody>{Object.entries(d.per_skill).map(([k, v], i) => <tr key={k}><th scope="row">{k}. {L[i]}</th><td className="num">{v.diagnosis}</td><td className="num">{v.struggle}</td></tr>)}</tbody>
          </table>
          <p className="caption">Pairs used: {Object.entries(d.allocations).map(([k, v]) => `${k} ${v}`).join(", ")}</p>
        </section>
        <section aria-labelledby="h-health">
          <h2 id="h-health" className="section-title">System check</h2>
          <dl className="pairs">
            <dt>Wrong answers without a diagnosis</dt><dd>{share(d.diagnoses.unknown, d.diagnoses.total)}</dd>
            <dt>Slowest diagnosis</dt><dd>{d.diagnoses.slowest_ms == null ? "–" : `${d.diagnoses.slowest_ms} ms`}</dd>
            <dt>Replies that needed a second draft</dt><dd>{share(d.replies.regenerated, replies)}</dd>
            <dt>Replies that used the fallback text</dt><dd>{share(d.replies.fallback, replies)}</dd>
          </dl>
        </section>
      </div>
    </>
  );
}

function EarlierFunnel({ data }) {
  return (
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
  );
}

/** Everyone who has joined. Also the place to withdraw a person who asks by email: it deletes every linked row. */
export function ParticipantsPage({ api }) {
  const [rows, setRows] = useState(null);
  const [query, setQuery] = useState("");
  const [part, setPart] = useState("study");
  const [stage, setStage] = useState("");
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
    if (ok) { setDone(id); await reload(); }
  }

  const partOf = (r) => (r.design !== "klass" ? "earlier" : r.mode === "open" ? "class" : "study");
  const q = query.trim().toUpperCase();
  const all = rows || [];
  // A code is searched for everywhere, so that nobody is missed because of the chosen part.
  const shown = all.filter((r) => (q ? r.participant_id.includes(q) : partOf(r) === part && (!stage || part !== "study" || r.stage === stage)));
  const PARTS = [["study", "Study"], ["class", "Class"], ...(all.some((r) => partOf(r) === "earlier") ? [["earlier", "Earlier design"]] : [])];
  return (
    <>
      <PageHead title="Participants" lead="Codes only: Klass knows no names. To withdraw someone who writes to you, find their code here." />
      <div className="filters">
        <div className="segmented" role="group" aria-label="Part">{PARTS.map(([k, l]) => <button key={k} type="button" aria-pressed={!q && part === k} onClick={() => { setPart(k); setQuery(""); }}>{l} {rows && all.filter((r) => partOf(r) === k).length}</button>)}</div>
        <label className="filter"><span>Stage</span><select className="select input-sm" value={stage} disabled={part !== "study" || !!q} onChange={(e) => setStage(e.target.value)}>
          <option value="">All</option>{STAGES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>
        <label className="filter is-wide"><span>Find a code in every part</span><span className="with-icon"><Search aria-hidden="true" /><input className="input input-sm code" value={query} onChange={(e) => setQuery(e.target.value)} /></span></label>
      </div>
      <ErrorBox error={load.error || del.error} />
      {done && <Notice tone="success" role="status">Withdrew {done}: all of their data has been deleted.</Notice>}
      {!rows && !load.error && <Loading />}
      {rows && !shown.length && <Empty title={q ? `No code contains “${q}”` : stage && part === "study" ? "Nobody is at this stage" : "Nobody here yet"}>
        {q ? "Check the code with the person who wrote to you." : "People appear as soon as they have joined with a code."}</Empty>}
      {shown.length > 0 && (
        <div className="table-wrap is-open">
          <table className="table is-dense">
            <thead>
              <tr><th scope="col">Code</th><th scope="col">Part</th><th scope="col">Stage</th><th scope="col">Skills with diagnosis</th>
                <th scope="col">Joined</th><th scope="col">Last test opens</th><th scope="col" aria-label="Actions" /></tr>
            </thead>
            <tbody>
              {shown.map((r) => {
                const at = STAGES.findIndex(([k]) => k === r.stage);
                return (
                  <tr key={r.participant_id}>
                    <th scope="row" className="mono">{r.participant_id}</th>
                    <td>{partOf(r) === "earlier" ? `Earlier design${r.condition ? `, ${r.condition}` : ""}` : partOf(r) === "class" ? "Class" : "Study"}</td>
                    <td>{at >= 0 ? <span className="stage-cell"><span className="stage-bar" aria-hidden="true">{STAGES.map(([k], i) => <i key={k} className={i < at || r.stage === "done" ? "is-done" : i === at ? "is-now" : ""} />)}</span>{stageLabel[r.stage]}</span> : <span className="muted">{r.stage === "open" ? "Own pace" : r.stage}</span>}</td>
                    <td>{r.skill_allocation ? <span className="mono">{r.skill_allocation}</span> : <span className="muted">{r.mode === "open" ? "All" : "–"}</span>}</td>
                    <td className="nowrap">{r.joined_at ? shortDate(r.joined_at) : "–"}</td>
                    <td className="nowrap">{r.delayed_opens_at ? shortDate(r.delayed_opens_at) : "–"}</td>
                    <td className="num">
                      {confirming === r.participant_id
                        ? <Confirm danger text={`Delete all data for ${r.participant_id}?`} confirmLabel="Withdraw"
                                   busy={del.busy} onConfirm={() => withdraw(r.participant_id)} onCancel={() => setConfirming(null)} />
                        : <Button size="sm" variant="ghost" icon={UserMinus} aria-label={`Withdraw ${r.participant_id}`}
                                  onClick={() => { setDone(null); setConfirming(r.participant_id); }}>Withdraw</Button>}
                    </td>
                  </tr>);
              })}
            </tbody>
          </table>
        </div>
      )}
      <p className="caption">Withdrawing deletes every record linked to the code for good, including from later exports.</p>
    </>
  );
}
