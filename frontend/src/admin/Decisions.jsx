// Decision log and inspector. The inspector follows one decision through ten stages, in the order in which the system
// worked: from what the learner sent to what the learner read. It shows logged values only and works nothing out again.
import { useEffect, useState } from "react";
import { ArrowLeft, ArrowRight, Check, X } from "lucide-react";
import { courseUi } from "../courses/index.js";
import { Button, Empty, ErrorBox, Loading, PageHead, RichText, Tag, useAction } from "../ui.jsx";
import { ACTIONS, CONDITIONS, KINDS, LEVELS, STATUSES, num, when } from "./labels.js";

const WHY_LEVEL = {
  threshold: "as the score suggests", hold: "kept from the turn before, because a change needs the same suggestion twice",
  override: "set by a rule that overrides the score (two wrong answers in a row, or “I'm stuck”)",
};
const START = { search: "", condition: "", skill: "", action: "", status: "", sort: "newest", page: 1 };

export default function Decisions({ api, id, skills }) {
  const [q, setQ] = useState(START);              // kept while a decision is open, so Back returns to the same list
  return id ? <Inspector key={id} api={api} id={id} /> : <Log api={api} q={q} setQ={setQ} skills={skills} />;
}

function Pick({ label, value, options, onChange }) {
  return (
    <label className="filter"><span>{label}</span>
      <select className="select input-sm" value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">All</option>{Object.entries(options).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
      </select></label>
  );
}

function Log({ api, q, setQ, skills }) {
  const [data, setData] = useState(null);
  const [typed, setTyped] = useState(q.search);
  const load = useAction();
  const set = (k, v) => setQ((x) => ({ ...x, [k]: v, page: k === "page" ? v : 1 }));
  useEffect(() => { load.run(async () => setData(await api.decisions(q))); /* eslint-disable-line react-hooks/exhaustive-deps */ }, [api, q]);
  useEffect(() => { if (typed === q.search) return undefined; const t = setTimeout(() => set("search", typed), 300); return () => clearTimeout(t); });  
  const pages = data ? Math.max(1, Math.ceil(data.total / data.size)) : 1;
  return (
    <>
      <PageHead title="Decision inspector" lead="Every reply the tutor gave, and why. Open one to follow it from the answer to the text." />
      <div className="filters" role="search">
        <label className="filter is-wide"><span>Learner code or pattern</span>
          <input className="input input-sm code" value={typed} onChange={(e) => setTyped(e.target.value)} /></label>
        <Pick label="Tutor version" value={q.condition} options={CONDITIONS} onChange={(v) => set("condition", v)} />
        <Pick label="Skill" value={q.skill} options={Object.fromEntries(skills.map((s) => [s.skill, s.name]))} onChange={(v) => set("skill", v)} />
        <Pick label="Action" value={q.action} options={ACTIONS} onChange={(v) => set("action", v)} />
        <Pick label="Reply" value={q.status} options={STATUSES} onChange={(v) => set("status", v)} />
        <label className="filter"><span>Order</span><select className="select input-sm" value={q.sort} onChange={(e) => set("sort", e.target.value)}>
          <option value="newest">Newest first</option><option value="oldest">Oldest first</option></select></label>
      </div>
      <ErrorBox error={load.error} />
      {!data && !load.error && <Loading />}
      {data && !data.items.length && (
        <Empty title={data.total || q.search || q.condition || q.skill || q.action || q.status ? "No decision fits these filters" : "No decisions yet"}>
          {q.search || q.condition || q.skill || q.action || q.status ? <Button size="sm" onClick={() => { setTyped(""); setQ(START); }}>Clear the filters</Button> : "They appear here as soon as someone practises."}
        </Empty>
      )}
      {data && data.items.length > 0 && (
        <>
          <div className="table-wrap is-open">
            <table className="table is-dense">
              <thead><tr><th scope="col" className="num">No.</th><th scope="col">Learner</th><th scope="col">Tutor version</th><th scope="col">Problem</th><th scope="col">Learner sent</th>
                <th scope="col">Diagnosis</th><th scope="col">Action</th><th scope="col">When</th></tr></thead>
              <tbody>{data.items.map((d) => (
                <tr key={d.decision_id} className="is-clickable" onClick={() => { window.location.hash = `/admin/decisions/${d.decision_id}`; }}>
                  <td className="num"><a href={`#/admin/decisions/${d.decision_id}`} aria-label={`Open decision ${d.decision_id}`}>{d.decision_id}</a></td>
                  <td className="mono">{d.participant_id}</td><td>{CONDITIONS[d.condition]}</td><td>{d.problem}</td>
                  <td className="clip">{d.pattern ? <code className="rx">{d.pattern}</code> : <span className="muted">{KINDS[d.kind]}</span>}</td>
                  <td>{d.diagnosis ? <span className="mono xs">{d.diagnosis}</span> : <span className="muted">–</span>}</td>
                  <td>{ACTIONS[d.action] || d.action}{d.status === "fallback" && <> <Tag tone="warning">fallback</Tag></>}</td><td className="nowrap">{when(d.at)}</td>
                </tr>))}</tbody>
            </table>
          </div>
          <nav className="pager" aria-label="Pages">
            <span>{(data.page - 1) * data.size + 1} to {Math.min(data.total, data.page * data.size)} of {data.total}</span>
            <Button size="sm" disabled={data.page <= 1} onClick={() => set("page", data.page - 1)}>Previous</Button>
            <Button size="sm" disabled={data.page >= pages} onClick={() => set("page", data.page + 1)}>Next</Button>
          </nav>
        </>
      )}
    </>
  );
}

/** One stage: a number, a title and its result stay visible; the working can be folded away. */
function Stage({ no, id, title, result, tone, children }) {
  return (
    <li className={`stage ${tone ? `is-${tone}` : ""}`} id={`stage-${id}`}>
      <span className="stage-no" aria-hidden="true">{no}</span>
      <details open><summary><h2>{title}</h2><span className="stage-result">{result}</span></summary><div className="stage-body">{children}</div></details>
    </li>
  );
}

/** The score on its scale, with the two thresholds of this policy version. */
function Scale({ score, lower, upper }) {
  return (
    <div className="scale" role="img" aria-label={`Score ${num(score)}. Below ${num(lower)} is independent, above ${num(upper)} is explain, between them is guided.`}>
      <div className="scale-zones"><span style={{ width: `${lower * 100}%` }}>Independent</span><span style={{ width: `${(upper - lower) * 100}%` }}>Guided</span><span style={{ width: `${(1 - upper) * 100}%` }}>Explain</span></div>
      <b style={{ left: `${Math.min(1, score) * 100}%` }}>{num(score)}</b>
      <div className="scale-ends"><span style={{ left: 0 }}>0</span><span style={{ left: `${lower * 100}%` }}>{num(lower)}</span><span style={{ left: `${upper * 100}%` }}>{num(upper)}</span><span style={{ left: "100%" }}>1</span></div>
    </div>
  );
}

const Meter = ({ value }) => <span className="meter" aria-hidden="true">{value != null && <i style={{ width: `${Math.min(1, value) * 100}%` }} />}</span>;

/** The learner's answer and its repair, with only the changed characters marked. */
function Repair({ from, to, change }) {
  const parts = change(from, to);
  return (
    <div className="repair">
      <div><span>The learner wrote</span><code>{parts.filter((x) => x.op !== "in").map((x, i) => (x.op === "out" ? <del key={i}>{x.text}</del> : x.text))}</code></div>
      <div><span>Smallest repair</span><code>{parts.filter((x) => x.op !== "out").map((x, i) => (x.op === "in" ? <ins key={i}>{x.text}</ins> : x.text))}</code></div>
    </div>
  );
}

// The policy table of the report (Table 3.2). The cell in use is found from the logged target, status and level.
const RULES = [
  ["new", "New", "Targeted question", "Targeted explanation"], ["repeated", "Repeated", "Specific hint", "Worked example"],
  ["returned", "Returned", "Worked example", "Worked example"], [null, "None in use", "Guiding question or general hint", "General explanation"],
];
const TABLED = ["guiding_question", "general_hint", "general_explanation", "targeted_question", "specific_hint", "targeted_explanation", "worked_example"];
function RuleTable({ p }) {
  const row = p.target ? p.target_status : null, explain = p.level === "explain";
  return (
    <table className="table rules">
      <thead><tr><th scope="col">Misconception</th><th scope="col">Independent or guided</th><th scope="col">Explain</th></tr></thead>
      <tbody>{RULES.map(([k, l, a, b]) => <tr key={l}><th scope="row">{l}</th>{[a, b].map((x, i) => { const on = k === row && explain === !!i; return <td key={i} className={on ? "is-used" : ""}>{x}{on && <span className="sr-only"> (used here)</span>}</td>; })}</tr>)}</tbody>
    </table>
  );
}

function Inspector({ api, id }) {
  const [t, setT] = useState(null);
  const [all, setAll] = useState(0);                 // odd: folded, even: open; remounts the stages
  const load = useAction();
  useEffect(() => { load.run(async () => setT(await api.trace(id))); window.scrollTo(0, 0); /* eslint-disable-line react-hooks/exhaustive-deps */ }, [api, id]);
  const back = <a className="btn btn-ghost btn-sm" href="#/admin/decisions"><ArrowLeft aria-hidden="true" />All decisions</a>;
  if (load.error) return <div className="stack"><div>{back}</div><ErrorBox error={load.error} /></div>;
  if (!t) return <Loading text="Collecting the trace" />;
  const { learner: l, signals: s, diagnosis: dx, policy: p, generation: g } = t;
  const ui = courseUi(t.course);
  const parts = s ? [["Errors", "e", s.errors], ["Hints", "h", s.hints], ["Response time", "t", s.time]] : [];
  const have = parts.filter(([, , v]) => v != null);
  const model = t.learner_model;
  const p0 = model.find((e) => e.p_before != null);
  const passed = l.tests.filter((x) => x.as_expected).length;
  const action = ACTIONS[p.action] || p.action;
  const blind = t.session.condition === "struggle";
  const rejected = g.drafts.filter((d) => d.issues?.length).length;
  const none = (text) => <p className="muted">{text}</p>;

  const stages = [
    { id: "submission", title: "Learner submission", result: KINDS[l.kind] || l.kind, body: <>
      <p>{t.problem.prompt}</p>
      {l.latest_pattern ? <ui.MarkedAnswer value={l.latest_pattern} /> : none(`No ${ui.answer} was submitted yet.`)}
      {!l.pattern && l.latest_pattern && <p className="caption">The learner sent no new {ui.answer} here. This is the latest one.</p>}
      {l.message && <blockquote>{l.message}</blockquote>}</> },
    { id: "correctness", title: "Correctness", tone: l.is_correct === false ? "off" : null, result: l.tests.length ? `${passed} of ${l.tests.length} strings as asked` : "Nothing to check",
      body: l.tests.length ? <>
        <ul className="test-grid">{l.tests.map((x) => <li key={x.text} className={x.as_expected ? "" : "is-off"}>{x.as_expected ? <Check aria-hidden="true" /> : <X aria-hidden="true" />}<code>{x.text || "(empty)"}</code><span>should {x.should_match ? "match" : "not match"}{x.as_expected ? "" : ", but does the opposite"}</span></li>)}</ul>
        <p className="caption">Reference solution <code>{t.problem.reference}</code>{t.problem.revision_then !== t.problem.revision_now && ` (the problem has been edited since: version ${t.problem.revision_then} then, ${t.problem.revision_now} now, so these results may differ from what the learner saw)`}</p></> : none(`No ${ui.answer} to run against the test strings.`) },
    { id: "signals", title: "Interaction signals", result: s ? `${s.consecutive_errors ?? 0} wrong in a row${s.stuck ? ", said “I'm stuck”" : ""}` : "None recorded",
      body: s ? <dl className="signals">{parts.map(([n, k, v]) => <div key={k}><dt><code>{k}</code>{n}</dt><Meter value={v} /><dd>{v == null ? "missing" : num(v)}</dd></div>)}</dl> : none("This turn carries no signals.") },
    { id: "score", title: "Struggle score", result: s ? `S = ${num(s.score)}` : "Not calculated",
      body: s ? <><p className="sum">S = ({have.map(([, k]) => k).join(" + ")}) / {have.length} = ({have.map(([, , v]) => num(v)).join(" + ")}) / {have.length} = <strong>{num(s.score)}</strong></p>
        {have.length < 3 && <p className="caption">A missing signal is left out and the others are averaged.</p>}
        {p.lower != null && s.score != null && <Scale score={s.score} lower={p.lower} upper={p.upper} />}</> : none("There is no score without signals.") },
    { id: "candidate", title: "Candidate misconception", result: !dx ? "None" : dx.name || "Unknown", body: !dx ? none(l.is_correct ? "A correct answer is not diagnosed." : "There was no wrong answer to diagnose.") : <>
      {!dx.from_this_answer && <p className="caption">Carried over from the latest wrong answer on this problem.</p>}
      {dx.name ? <p>Every smallest repair carries the same label, <strong>{dx.name}</strong>. That is the rule for naming a misconception.</p> : <p>{dx.reason === "no_repair" ? `No small change makes the ${ui.answer} pass, so no misconception is named.` : `No misconception is named: ${dx.reason}.`}</p>}
      <p className={`use ${dx.used_by_policy ? "is-used" : ""}`}>{dx.used_by_policy ? "The policy used this diagnosis." : blind ? "Recorded for the analysis only. The struggle-only version never receives it." : "The policy did not need it for this action."}</p></> },
    { id: "repair", title: "Repair evidence", result: !dx ? "None" : dx.repair ? `${dx.level} ${dx.level === 1 ? "edit" : "edits"}, ${dx.edits_tried} candidates tried` : `${dx.edits_tried ?? 0} candidates tried`, body: !dx ? none("There is no repair to show.") : <>
      {dx.repair && l.latest_pattern && <Repair from={l.latest_pattern} to={dx.repair} change={ui.change} />}
      {dx.working?.length > 1 && <p className="small">All {dx.working.length} smallest repairs: {dx.working.map(([code, fix], i) => <span key={i}>{i > 0 && ", "}<code>{fix}</code> ({code})</span>)}</p>}
      <p className="caption">Engine {dx.engine_version}{dx.time_ms != null && `, ${dx.time_ms} ms`}</p></> },
    { id: "model", title: "Learner model update", result: p0 ? `${num(p0.p_before, 3)} to ${num(p0.p_after, 3)}` : "Skill estimate unchanged", body: <>
      {p0 && <><div className="shift" role="img" aria-label={`Estimate from ${num(p0.p_before, 3)} to ${num(p0.p_after, 3)} on a scale from 0 to 1`}><i className="is-before" style={{ left: `${p0.p_before * 100}%` }} /><i className="is-after" style={{ left: `${p0.p_after * 100}%` }} /><span style={{ left: `${Math.min(p0.p_before, p0.p_after) * 100}%`, width: `${Math.abs(p0.p_after - p0.p_before) * 100}%` }} /></div>
        <p>The estimate that the learner has this skill{l.help_used ? ", with help used on this problem" : ""}. The ring is before, the disc after. It does not influence the action.</p></>}
      {model.filter((e) => e.misconception).map((e, i) => <p key={i}>{e.misconception}: {e.kind === "helped" ? <>targeted help recorded, status <strong>{e.status_after}</strong></> : e.status_before === e.status_after ? <>seen again, still <strong>{e.status_after}</strong></> : <>{e.status_before || "not seen before"}, now <strong>{e.status_after}</strong></>}.</p>)}
      {!model.length && none("This turn is no evidence about the skill.")}</> },
    { id: "policy", title: "Policy selection", result: action, tone: "key", body: <>
      <p>{p.suggested && <>The score suggests {LEVELS[p.suggested]?.toLowerCase()}. </>}Level used: <strong>{LEVELS[p.level] || p.level}</strong>{WHY_LEVEL[p.level_reason] && <>, {WHY_LEVEL[p.level_reason]}</>}.</p>
      <p>Action: <strong>{action}</strong>{p.basis && <>, because {p.basis}</>}.</p>
      {TABLED.includes(p.action) && <RuleTable p={p} />}
      <p className="caption">Policy version {p.version_id}, thresholds {num(p.lower)} and {num(p.upper)}{blind && ". This version of the tutor always uses the last row"}</p></> },
    { id: "response", title: "Generated response", result: g.status === "fixed" ? "Fixed text" : g.drafts.length ? `${g.drafts.length} ${g.drafts.length === 1 ? "draft" : "drafts"}` : "None", body: <>
      {g.drafts.length > 0 ? <ol className="drafts">{g.drafts.map((d, i) => <li key={i}><blockquote><RichText text={d.text} /></blockquote></li>)}</ol> : none(g.status === "fixed" ? "The same text in both versions. No language model was used." : "No draft was stored.")}
      {g.status !== "fixed" && <p className="caption">Model {g.model || "none"}{g.latency_ms != null && `, ${g.latency_ms} ms`}</p>}</> },
    { id: "delivered", title: "Validation and delivered response", result: STATUSES[g.status] || g.status, tone: g.status === "fallback" ? "off" : "key", body: <>
      {g.drafts.length > 0 && <ul className="checks">{g.drafts.map((d, i) => <li key={i} className={d.issues?.length ? "is-off" : ""}>{d.issues?.length ? <X aria-hidden="true" /> : <Check aria-hidden="true" />}Draft {i + 1}: {d.issues?.length ? `rejected, ${d.issues.join(", ")}` : "passed every check"}</li>)}</ul>}
      {rejected > 0 && rejected === g.drafts.length && <p className="caption">No draft passed, so the prepared text was sent.</p>}
      {g.delivered ? <div className="delivered"><p className="small muted">What the learner read</p><p><RichText text={g.delivered} /></p>
        {g.annotation && <ui.MarkedAnswer value={g.annotation.pattern} start={g.annotation.start} end={g.annotation.end} note={g.annotation.note} />}</div> : none("No text was sent.")}</> },
  ];
  const jump = (sid) => { const el = document.getElementById(`stage-${sid}`); el?.querySelector("details")?.setAttribute("open", ""); el?.scrollIntoView({ block: "start", behavior: "smooth" }); el?.querySelector("summary")?.focus({ preventScroll: true }); };
  return (
    <>
      <div className="row">{back}<span className="spacer" />
        {t.previous && <a className="btn btn-sm" href={`#/admin/decisions/${t.previous}`}><ArrowLeft aria-hidden="true" />Previous in session</a>}
        {t.next && <a className="btn btn-sm" href={`#/admin/decisions/${t.next}`}>Next in session<ArrowRight aria-hidden="true" /></a>}</div>
      <PageHead title={`Decision ${t.decision_id}: ${action.toLowerCase()}`}
                lead={`${t.problem.title}, learner ${t.session.participant_id}, ${CONDITIONS[t.session.condition].toLowerCase()} version. Decision ${t.position} of ${t.of} in this session, ${when(t.session.at)}.`} />
      <div className="board route" role="group" aria-label="The decision in short">
        <div><span>The learner sent</span><strong>{l.latest_pattern ? <code>{l.latest_pattern}</code> : KINDS[l.kind]}</strong></div>
        <div><span>Struggle score</span><strong>{s ? num(s.score) : "–"}</strong></div>
        <div className={dx && !dx.used_by_policy ? "is-unused" : ""}><span>Diagnosis{dx && !dx.used_by_policy ? ", not used" : ""}</span><strong>{!dx ? "None" : dx.name || "Unknown"}</strong></div>
        <div><span>Level</span><strong>{LEVELS[p.level] || p.level}</strong></div>
        <div className="is-end"><span>The tutor chose</span><strong>{action}</strong></div>
      </div>
      <div className="inspector">
        <nav className="stage-index" aria-label="Stages">
          <ol>{stages.map((x) => <li key={x.id}><button type="button" onClick={() => jump(x.id)}>{x.title}</button></li>)}</ol>
          <Button size="sm" variant="ghost" onClick={() => setAll(all + 1)}>{all % 2 ? "Unfold every stage" : "Fold every stage"}</Button>
        </nav>
        <ol className="trace" ref={(el) => { if (el && el.dataset.all !== String(all)) { el.dataset.all = all; el.querySelectorAll(".stage > details").forEach((d) => { d.open = all % 2 === 0; }); } }}>
          {stages.map((x, i) => <Stage key={x.id} no={i + 1} id={x.id} title={x.title} result={x.result} tone={x.tone}>{x.body}</Stage>)}
        </ol>
      </div>
    </>
  );
}
