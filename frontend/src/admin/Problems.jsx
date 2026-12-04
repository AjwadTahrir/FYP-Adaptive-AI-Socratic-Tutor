// Problems and test items. The backend validates every save: the reference
// solution must pass its own test strings, and predict items get their answer key
// computed from the pattern. Deleting is a soft delete (the problem turns inactive).
import { useEffect, useState } from "react";
import { ArrowLeft, Plus, Trash2 } from "lucide-react";
import { Button, Check, Confirm, Empty, ErrorBox, Field, Loading, Notice, PageHead, Tag, useAction } from "../ui.jsx";

const EMPTY = {
  key: "", kind: "tutor", form: null, item_no: null, item_type: null, topic: "", title: "", prompt: "",
  reference_solution: "", tests: [{ text: "", match: true }, { text: "", match: false }], options: [], hints: [],
  difficulty: 1, sort_order: 0, active: true,
};

export default function Problems({ api }) {
  const [kind, setKind] = useState("tutor");
  const [list, setList] = useState(null);
  const [editing, setEditing] = useState(null);   // null | problem (problem_id undefined = new)
  const load = useAction();

  const refresh = () => load.run(async () => setList(await api.problems(kind)));
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { setList(null); refresh(); }, [api, kind]);

  if (editing) {
    return <Editor api={api} initial={editing}
                   onClose={(changed) => { setEditing(null); if (changed) refresh(); }} />;
  }

  const newItem = () => setEditing({ ...EMPTY, kind, ...(kind === "test" ? { form: "A", item_no: 1, item_type: "write" } : {}) });
  return (
    <>
      <PageHead title="Problems" lead={kind === "tutor"
        ? "Tutoring problems are given in sort order, the same order in all three conditions. Editing them during data collection changes the study: freeze the set before the first participant."
        : "Test forms A, B and C are rotated across pre-, post- and delayed tests. Keep the forms parallel."}>
        <div className="segmented" role="group" aria-label="Problem kind">
          <button type="button" aria-pressed={kind === "tutor"} onClick={() => setKind("tutor")}>Tutoring</button>
          <button type="button" aria-pressed={kind === "test"} onClick={() => setKind("test")}>Test items</button>
        </div>
        <Button variant="primary" icon={Plus} onClick={newItem}>{kind === "tutor" ? "New problem" : "New test item"}</Button>
      </PageHead>
      <ErrorBox error={load.error} />
      <section className="panel">
        {!list && !load.error && <div className="panel-body"><Loading /></div>}
        {list && !list.length && <Empty title="No problems yet">Create the first one with the button above.</Empty>}
        {list && list.length > 0 && (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  {kind === "test" ? <><th scope="col">Form</th><th scope="col" className="num">No.</th><th scope="col">Type</th></>
                    : <th scope="col" className="num">Order</th>}
                  <th scope="col">Key</th><th scope="col">Title / prompt</th><th scope="col">Topic</th>
                  <th scope="col" className="num">Difficulty</th><th scope="col">Status</th><th scope="col"><span className="sr-only">Edit</span></th>
                </tr>
              </thead>
              <tbody>
                {list.map((p) => (
                  <tr key={p.problem_id} className={`is-clickable ${p.active ? "" : "is-muted"}`} onClick={() => setEditing(p)}>
                    {kind === "test" ? <><td>{p.form}</td><td className="num">{p.item_no}</td><td>{p.item_type}</td></>
                      : <td className="num">{p.sort_order}</td>}
                    <td><span className="mono">{p.key}</span></td>
                    <td className="clip" title={p.title || p.prompt}>{p.title || p.prompt}</td>
                    <td>{p.topic}</td>
                    <td className="num">{p.difficulty}</td>
                    <td>{p.active ? <Tag tone="success">Active</Tag> : <Tag>Inactive</Tag>}</td>
                    <td className="num"><button type="button" className="link-btn" onClick={(e) => { e.stopPropagation(); setEditing(p); }}
                                                aria-label={`Edit ${p.key}`}>Edit</button></td>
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

function Editor({ api, initial, onClose }) {
  const [id, setId] = useState(initial.problem_id);   // set after the first save of a new problem
  const isNew = id === undefined;
  const [p, setP] = useState(() => ({ ...EMPTY, ...initial, title: initial.title || "" }));
  const [hintsText, setHintsText] = useState((initial.hints || []).join("\n"));
  const [optionsText, setOptionsText] = useState((initial.options || []).join("\n"));
  const [saved, setSaved] = useState(null);           // last saved row, and what happened
  const [savedMsg, setSavedMsg] = useState("");
  const [confirmOff, setConfirmOff] = useState(false);
  const save = useAction();

  const set = (k, v) => setP((x) => ({ ...x, [k]: v }));
  const isTest = p.kind === "test";
  const isPredict = isTest && p.item_type === "predict";
  const lines = (t) => t.split("\n").map((s) => s.trim()).filter(Boolean);

  function setTest(i, field, value) {
    setP((x) => ({ ...x, tests: x.tests.map((t, j) => (j === i ? { ...t, [field]: value } : t)) }));
  }

  async function submit(e) {
    e.preventDefault();
    setSaved(null);
    const body = {
      key: p.key.trim(), kind: p.kind, topic: p.topic.trim(), title: p.title.trim() || null, prompt: p.prompt,
      reference_solution: p.reference_solution, hints: lines(hintsText),
      difficulty: Number(p.difficulty), sort_order: Number(p.sort_order), active: p.active,
      form: isTest ? p.form : null, item_no: isTest ? Number(p.item_no) : null, item_type: isTest ? p.item_type : null,
      tests: isPredict ? [] : p.tests.filter((t) => t.text !== ""),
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
            <Field label="Topic">
              {(a) => <input {...a} type="text" className="input" value={p.topic} onChange={(e) => set("topic", e.target.value)} required maxLength={64} />}
            </Field>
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

          <Field label="Prompt">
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
              <p className="field-hint" style={{ marginTop: -8 }}>Checked with <code>re.search</code>. Include strings that should match and strings that should not.</p>
              <div className="stack-sm">
                {p.tests.map((t, i) => (
                  <div className="test-row" key={i}>
                    <input type="text" className="input code input-sm" value={t.text} aria-label={`Test string ${i + 1}`}
                           onChange={(e) => setTest(i, "text", e.target.value)} spellCheck={false} autoComplete="off" />
                    <Check className="choice-inline" label="should match" checked={t.match} onChange={(e) => setTest(i, "match", e.target.checked)} />
                    <Button size="sm" variant="ghost" icon={Trash2} aria-label={`Remove test string ${i + 1}`}
                            onClick={() => setP((x) => ({ ...x, tests: x.tests.filter((_, j) => j !== i) }))} />
                  </div>
                ))}
              </div>
              <div><Button size="sm" icon={Plus} onClick={() => setP((x) => ({ ...x, tests: [...x.tests, { text: "", match: false }] }))}>Add test string</Button></div>
            </fieldset>
          )}

          {!isTest && (
            <Field label="Hints" hint="One per line, in order; given as context to the tutor.">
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
