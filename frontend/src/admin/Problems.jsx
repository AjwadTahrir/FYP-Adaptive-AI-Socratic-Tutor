// Problems and test items. The backend validates every save: the reference
// solution must pass its own test strings, and predict items get their answer key
// computed from the pattern. Deleting is a soft delete (the problem turns inactive).
import { useEffect, useState } from "react";
import { ArrowLeft, Plus, Trash2 } from "lucide-react";
import { courseOfSkill } from "../courses/index.js";
import { Button, Check, Confirm, Empty, ErrorBox, Field, Loading, Notice, PageHead, Tag, useAction } from "../ui.jsx";

const EMPTY = {
  key: "", kind: "tutor", form: null, item_no: null, item_type: null, topic: "", title: "", prompt: "",
  reference_solution: "", tests: [{ text: "", match: true }, { text: "", match: false }], options: [], hints: [],
  difficulty: 1, sort_order: 0, active: true, skill: null, expected: [], examples: [], check_for_id: null,
};
const nameOf = (skills, code) => skills.find((s) => s.skill === code)?.name || code;
const KINDS = { practice: "Practice", check: "Check questions", test: "Test items", tutor: "Earlier design" };
const Answer = ({ skill, value }) => { const ui = courseOfSkill(skill); return <code className="rx is-bare"><ui.Answer value={value} /></code>; };
const LEADS = {
  practice: "Each skill has its own problems, given in this order. An edit saves a new version; answers already recorded keep theirs.",
  check: "One follows a practice problem that was solved with help. Learners get a single try and no tutor.",
  test: "Forms A, B and C take turns as first, second and last test. Keep them equally hard, and do not edit them once the study has started.",
  tutor: "Problems of the earlier three-condition design. They are kept for its records and are not given to anyone now.",
};

export default function Problems({ api, role, id, skills }) {
  const [kind, setKind] = useState("practice");
  const [list, setList] = useState(null);
  const [editing, setEditing] = useState(null);   // null | problem (problem_id undefined = new)
  const load = useAction();

  const refresh = () => load.run(async () => setList(await api.problems(kind)));
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { setList(null); refresh(); }, [api, kind]);

  // #/admin/problems/12 opens that problem (linked from the class view)
  useEffect(() => { if (id) load.run(async () => {
    const p = (await api.problems()).find((x) => String(x.problem_id) === id);
    if (p) { setKind(p.kind); setEditing(p); }
  }); /* eslint-disable-line react-hooks/exhaustive-deps */ }, [api, id]);

  if (editing) {
    return <Editor api={api} skills={skills} initial={editing}
                   onClose={(changed) => { setEditing(null); if (id) window.location.hash = "/admin/problems"; if (changed) refresh(); }} />;
  }

  const klass = kind === "practice" || kind === "check";
  const newItem = () => setEditing({ ...EMPTY, kind, skill: skills[0].skill, ...(kind === "test" ? { form: "A", item_no: 1, item_type: "write" } : {}) });
  return (
    <>
      <PageHead title="Problem bank" lead={LEADS[kind]}>
        {kind !== "tutor" && <Button variant="primary" icon={Plus} onClick={newItem}>{{ practice: "New problem", check: "New check question", test: "New test item" }[kind]}</Button>}
      </PageHead>
      <div className="segmented" role="group" aria-label="Kind">
        {Object.entries(KINDS).filter(([k]) => role === "researcher" || k === "practice" || k === "check").map(([k, l]) => (
          <button key={k} type="button" aria-pressed={kind === k} onClick={() => setKind(k)}>{l}</button>))}
      </div>
      <ErrorBox error={load.error} />
      <section className="panel">
        {!list && !load.error && <div className="panel-body"><Loading /></div>}
        {list && !list.length && <Empty title="No problems yet">Create the first one with the button above.</Empty>}
        {list && list.length > 0 && (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  {kind === "test" ? <><th scope="col">Form</th><th scope="col" className="num">No.</th><th scope="col">Type</th></> : <th scope="col">{klass ? "Skill" : "Topic"}</th>}
                  <th scope="col">Key</th><th scope="col">{kind === "test" ? "Question" : "Title"}</th>
                  <th scope="col">Reference solution</th><th scope="col" className="num">Difficulty</th><th scope="col">Status</th>
                </tr>
              </thead>
              <tbody>
                {list.map((p) => (
                  <tr key={p.problem_id} className={`is-clickable ${p.active ? "" : "is-muted"}`} onClick={() => setEditing(p)}>
                    {kind === "test" ? <><td>{p.form}</td><td className="num">{p.item_no}</td><td>{p.item_type}</td></> : <td>{klass ? nameOf(skills, p.skill) : p.topic}</td>}
                    <td><span className="mono">{p.key}</span></td>
                    <td className="clip" title={p.prompt}><button type="button" className="link-btn" onClick={(e) => { e.stopPropagation(); setEditing(p); }}>{p.title || p.prompt}</button></td>
                    <td className="clip"><Answer skill={p.skill} value={p.reference_solution} /></td>
                    <td className="num">{p.difficulty}</td>
                    <td>{p.active ? "Active" : <Tag>Inactive</Tag>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}

function Editor({ api, skills, initial, onClose }) {
  const [id, setId] = useState(initial.problem_id);   // set after the first save of a new problem
  const isNew = id === undefined;
  const [p, setP] = useState(() => ({ ...EMPTY, ...initial, title: initial.title || "" }));
  const [hintsText, setHintsText] = useState((initial.hints || []).join("\n"));
  const [optionsText, setOptionsText] = useState((initial.options || []).join("\n"));
  const [saved, setSaved] = useState(null);           // last saved row, and what happened
  const [savedMsg, setSavedMsg] = useState("");
  const [confirmOff, setConfirmOff] = useState(false);
  const save = useAction();
  const klass = p.kind === "practice" || p.kind === "check";
  const [codes, setCodes] = useState([]);
  const [parents, setParents] = useState([]);
  const extra = useAction();
  useEffect(() => { if (klass) extra.run(async () => {
    setCodes((await api.classView()).misconceptions);
    if (p.kind === "check") setParents(await api.problems("practice"));
  }); /* eslint-disable-line react-hooks/exhaustive-deps */ }, [api, klass, p.kind]);
  const toggle = (k, v) => set(k, p[k].includes(v) ? p[k].filter((x) => x !== v) : [...p[k], v]);

  const set = (k, v) => setP((x) => ({ ...x, [k]: v }));
  const isTest = p.kind === "test";
  const ui = courseOfSkill(p.skill);
  const isPredict = isTest && p.item_type === "predict";
  const lines = (t) => t.split("\n").map((s) => s.trim()).filter(Boolean);

  function setTest(i, field, value) {
    setP((x) => ({ ...x, tests: x.tests.map((t, j) => (j === i ? { ...t, [field]: value } : t)) }));
  }

  async function submit(e) {
    e.preventDefault();
    setSaved(null);
    const body = {
      key: p.key.trim(), kind: p.kind, topic: klass ? nameOf(skills, p.skill) : p.topic.trim(), title: p.title.trim() || null, prompt: p.prompt,
      reference_solution: p.reference_solution, hints: lines(hintsText),
      difficulty: Number(p.difficulty), sort_order: Number(p.sort_order), active: p.active,
      form: isTest ? p.form : null, item_no: isTest ? Number(p.item_no) : null, item_type: isTest ? p.item_type : null,
      tests: isPredict ? [] : p.tests.filter((t) => t.text !== ""),
      ...(klass && { skill: p.skill, expected: p.expected, examples: p.examples.filter((x) => p.tests.some((t) => t.text === x)),
                     check_for_id: p.kind === "check" ? Number(p.check_for_id) || null : null }),
      options: isPredict ? optionsText.split("\n").filter((s) => s !== "") : [],
    };
    const res = await save.run(() => (isNew ? api.createProblem(body) : api.updateProblem(id, body)));
    if (res) {
      setP({ ...res, title: res.title || "" });
      setId(res.problem_id);
      setSaved(res);
      setSavedMsg(isPredict ? "Saved. The answer key was computed from the pattern." : "Saved. The reference solution passes its tests.");
    }
  }

  async function deactivate() {
    setConfirmOff(false);
    const res = await save.run(() => api.deactivateProblem(id));
    if (res) { setP({ ...res, title: res.title || "" }); setSaved(res); setSavedMsg("The problem is now inactive."); }
  }

  return (
    <>
      <div><Button variant="ghost" size="sm" icon={ArrowLeft} onClick={() => onClose(true)}>Back to list</Button></div>
      <PageHead title={isNew ? (isTest ? "New test item" : "New problem") : `Edit ${p.key}`}
                lead={isNew ? "Saving checks that the reference solution passes its own test strings." : undefined}>
        {!isNew && (p.active ? <Tag tone="success">Active</Tag> : <Tag>Inactive</Tag>)}
      </PageHead>
      <form className="panel" onSubmit={submit}>
        <div className="panel-body stack-lg">
          <div className="grid2">
            <Field label="Key" hint="Unique, for example P13.">
              {(a) => <input {...a} type="text" className="input code" value={p.key} onChange={(e) => set("key", e.target.value)} required maxLength={32} />}
            </Field>
            {klass ? (
              <Field label="Skill">{(a) => <select {...a} className="select" value={p.skill} onChange={(e) => set("skill", e.target.value)}>
                {skills.map((s) => <option key={s.skill} value={s.skill}>{s.name}</option>)}</select>}</Field>
            ) : (
              <Field label="Topic">
                {(a) => <input {...a} type="text" className="input" value={p.topic} onChange={(e) => set("topic", e.target.value)} required maxLength={64} />}
              </Field>
            )}
          </div>

          {isTest ? (
            <div className="grid3">
              <Field label="Form">
                {(a) => <select {...a} className="select" value={p.form || "A"} onChange={(e) => set("form", e.target.value)}>
                  {["A", "B", "C"].map((f) => <option key={f}>{f}</option>)}</select>}
              </Field>
              <Field label="Item number">
                {(a) => <input {...a} type="number" className="input" min={1} value={p.item_no ?? 1} onChange={(e) => set("item_no", e.target.value)} required />}
              </Field>
              <Field label="Item type">
                {(a) => <select {...a} className="select" value={p.item_type || "write"} onChange={(e) => set("item_type", e.target.value)}>
                  <option value="write">write a pattern</option><option value="predict">predict matches</option></select>}
              </Field>
            </div>
          ) : (
            <Field label="Title" hint="Shown to the learner.">
              {(a) => <input {...a} type="text" className="input" value={p.title} onChange={(e) => set("title", e.target.value)} maxLength={128} />}
            </Field>
          )}

          {p.kind === "check" && (
            <Field label="Follows the practice problem">{(a) => <select {...a} className="select" value={p.check_for_id || ""} onChange={(e) => set("check_for_id", e.target.value)} required>
              <option value="" disabled>Choose a problem</option>{parents.filter((x) => x.skill === p.skill).map((x) => <option key={x.problem_id} value={x.problem_id}>{x.title} ({x.key})</option>)}</select>}</Field>
          )}

          <Field label="Task">
            {(a) => <textarea {...a} className="textarea" rows={3} value={p.prompt} onChange={(e) => set("prompt", e.target.value)} required maxLength={2000} />}
          </Field>

          <Field label={isPredict ? "Pattern the learner reads" : "Reference solution"}>
            {(a) => <input {...a} type="text" className="input code" value={p.reference_solution} onChange={(e) => set("reference_solution", e.target.value)}
                           required maxLength={256} spellCheck={false} autoComplete="off" />}
          </Field>

          {isPredict ? (
            <div className="stack-sm">
              <Field label="Options" hint="One string per line; the learner ticks those the pattern matches.">
                {(a) => <textarea {...a} rows={5} className="textarea code" value={optionsText} onChange={(e) => setOptionsText(e.target.value)} />}
              </Field>
              {saved?.key_matches && (
                <p className="small">Answer key (computed): {saved.key_matches.length
                  ? saved.key_matches.map((k) => <code key={k} style={{ marginRight: 6 }}>"{k}"</code>) : "no option matches"}</p>
              )}
            </div>
          ) : (
            <fieldset className="group">
              <legend>Test strings</legend>
              <p className="field-hint" style={{ marginTop: -8 }}>{ui.testsNote}</p>
              <div className="stack-sm">
                {p.tests.map((t, i) => (
                  <div className="test-row" key={i}>
                    <input type="text" className="input code input-sm" value={t.text} aria-label={`Test string ${i + 1}`}
                           onChange={(e) => setTest(i, "text", e.target.value)} spellCheck={false} autoComplete="off" />
                    <Check className="choice-inline" label="should match" checked={t.match} onChange={(e) => setTest(i, "match", e.target.checked)} />
                    {klass && <Check className="choice-inline" label="shown as example" checked={p.examples.includes(t.text) && t.text !== ""} disabled={!t.text}
                                     onChange={() => toggle("examples", t.text)} />}
                    <Button size="sm" variant="ghost" icon={Trash2} aria-label={`Remove test string ${i + 1}`}
                            onClick={() => setP((x) => ({ ...x, tests: x.tests.filter((_, j) => j !== i) }))} />
                  </div>
                ))}
              </div>
              <div><Button size="sm" icon={Plus} onClick={() => setP((x) => ({ ...x, tests: [...x.tests, { text: "", match: false }] }))}>Add test string</Button></div>
            </fieldset>
          )}

          {klass && <Coverage api={api} skill={p.skill} reference={p.reference_solution} tests={p.tests}
                              onAdd={(t) => setP((x) => ({ ...x, tests: [...x.tests.filter((y) => y.text !== ""), t] }))} />}
          {klass && (
            <fieldset className="group">
              <legend>Mistakes this problem can bring out</legend>
              <ErrorBox error={extra.error} />
              <div className="check-columns">{codes.map((m) => <Check key={m.code} className="choice-inline" label={m.name} checked={p.expected.includes(m.code)} onChange={() => toggle("expected", m.code)} />)}</div>
            </fieldset>
          )}

          {!isTest && (
            <Field label="Hints" hint="One per line. The first one is used when the language model gives no usable reply.">
              {(a) => <textarea {...a} className="textarea" rows={3} value={hintsText} onChange={(e) => setHintsText(e.target.value)} />}
            </Field>
          )}

          <div className="grid3" style={{ alignItems: "end" }}>
            <Field label="Difficulty" tag="1 (easy) to 5">
              {(a) => <input {...a} type="number" className="input" min={1} max={5} value={p.difficulty} onChange={(e) => set("difficulty", e.target.value)} />}
            </Field>
            {!isTest && <Field label="Sort order">
              {(a) => <input {...a} type="number" className="input" value={p.sort_order} onChange={(e) => set("sort_order", e.target.value)} />}
            </Field>}
            <Check label="Active" checked={p.active} onChange={(e) => set("active", e.target.checked)} className="choice" />
          </div>
        </div>
        <div className="panel-foot" style={{ flexDirection: "column", alignItems: "stretch" }}>
          <ErrorBox error={save.error} title="Not saved" />
          {saved && savedMsg && <Notice tone="success" role="status">{savedMsg}</Notice>}
          <div className="row">
            <Button type="submit" variant="primary" busy={save.busy} busyText="Checking">Save</Button>
            <span className="spacer" />
            {!isNew && p.active && (confirmOff ? (
              <Confirm text="Make this problem inactive?" confirmLabel="Deactivate" onConfirm={deactivate} onCancel={() => setConfirmOff(false)} danger />
            ) : <Button variant="ghost" size="sm" onClick={() => setConfirmOff(true)}>Deactivate</Button>)}
          </div>
        </div>
      </form>
    </>
  );
}

/** Would these strings catch the usual wrong answers? Runs on the server and saves nothing. */
function Coverage({ api, skill, reference, tests, onAdd }) {
  const [r, setR] = useState(null);
  const run = useAction();
  const filled = tests.filter((t) => t.text !== "");
  const check = () => run.run(async () => setR(await api.checkStrings({ skill, reference_solution: reference, tests: filled })));
  const missed = (r?.patterns || []).filter((x) => !x.rejected);
  return (
    <div className="coverage">
      <div className="row"><Button size="sm" busy={run.busy} busyText="Trying" disabled={!reference || !filled.length} onClick={check}>Try typical wrong answers</Button>
        <span className="caption">Checks that the strings accept the reference solution and reject patterns that contain a known mistake.</span></div>
      <ErrorBox error={run.error} />
      {r && <div role="status" className="stack-sm">
        {r.error && <p className="text-error">The reference solution cannot run: {r.error}</p>}
        {!r.error && !r.reference_ok && <p className="text-error">The reference solution gets these strings wrong: {r.failing.map((f) => <code key={f.text}>{f.text || "(empty)"}</code>)}</p>}
        {r.reference_ok && <p>{missed.length ? <strong>{missed.length} of {r.patterns.length} wrong patterns would be accepted.</strong> : `The strings reject all ${r.patterns.length} wrong patterns.`}</p>}
        {r.patterns.length > 0 && <table className="table is-plain"><thead><tr><th scope="col">Wrong pattern</th><th scope="col">Mistake</th><th scope="col">Result</th></tr></thead>
          <tbody>{[...missed, ...r.patterns.filter((x) => x.rejected)].map((x) => <tr key={x.code + x.pattern}><td><Answer skill={skill} value={x.pattern} /></td><td>{x.name}</td>
            <td>{x.rejected ? "rejected" : <span className="row-tight"><strong>accepted</strong>{x.suggestion && <Button size="sm" onClick={() => { onAdd({ text: x.suggestion.text ?? x.suggestion, match: x.suggestion.match ?? false }); setR(null); }}>Add “{x.suggestion.text ?? x.suggestion}”</Button>}</span>}</td></tr>)}</tbody></table>}
      </div>}
    </div>
  );
}
