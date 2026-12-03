// Problems and test items. The backend validates every save: the reference
// solution must pass its own test strings, and predict items get their answer key
// computed from the pattern. Deleting is a soft delete (the problem turns inactive).
import { useEffect, useState } from "react";
import { ErrorBox, Loading, useAction } from "../ui.jsx";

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

  return (
    <div className="page wide">
      <div className="card">
        <div className="row">
          <h1 style={{ margin: 0 }}>Problems</h1>
          <span className="spacer" />
          <div className="segmented" role="group" aria-label="Problem kind">
            <button className={kind === "tutor" ? "on" : ""} aria-pressed={kind === "tutor"} onClick={() => setKind("tutor")}>Tutoring</button>
            <button className={kind === "test" ? "on" : ""} aria-pressed={kind === "test"} onClick={() => setKind("test")}>Test items</button>
          </div>
          <button className="primary" onClick={() => setEditing({ ...EMPTY, kind, ...(kind === "test" ? { form: "A", item_no: 1, item_type: "write" } : {}) })}>
            New
          </button>
        </div>
        <p className="small muted">
          {kind === "tutor"
            ? "Tutoring problems are given in sort order, the same order in all three conditions. Editing them during data collection changes the study: freeze the set before the first participant."
            : "Test forms A, B and C are rotated across pre-, post- and delayed tests. Keep the forms parallel."}
        </p>
        <ErrorBox error={load.error} />
        {!list && !load.error && <Loading />}
        {list && (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  {kind === "test" ? <><th scope="col">Form</th><th scope="col" className="num">No.</th><th scope="col">Type</th></>
                    : <th scope="col" className="num">Order</th>}
                  <th scope="col">Key</th><th scope="col">Title / prompt</th><th scope="col">Topic</th>
                  <th scope="col" className="num">Diff.</th><th scope="col">Status</th><th scope="col"><span className="sr-only">Edit</span></th>
                </tr>
              </thead>
              <tbody>
                {list.map((p) => (
                  <tr key={p.problem_id} className={p.active ? "" : "inactive"}>
                    {kind === "test" ? <><td>{p.form}</td><td className="num">{p.item_no}</td><td>{p.item_type}</td></>
                      : <td className="num">{p.sort_order}</td>}
                    <td className="mono">{p.key}</td>
                    <td className="clip">{p.title || p.prompt}</td>
                    <td>{p.topic}</td>
                    <td className="num">{p.difficulty}</td>
                    <td>{p.active ? "active" : "inactive"}</td>
                    <td><button className="link" onClick={() => setEditing(p)}>Edit</button></td>
                  </tr>
                ))}
                {!list.length && <tr><td colSpan={8} className="muted">None yet.</td></tr>}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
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
    <div className="page">
      <form className="card" onSubmit={submit}>
        <div className="row">
          <h1 style={{ margin: 0 }}>{isNew ? "New problem" : `Edit ${p.key}`}</h1>
          <span className="spacer" />
          <button type="button" onClick={() => onClose(true)}>Back to list</button>
        </div>

        <div className="grid2">
          <label className="field"><span>Key (unique)</span>
            <input type="text" className="mono" value={p.key} onChange={(e) => set("key", e.target.value)} required maxLength={32} /></label>
          <label className="field"><span>Topic</span>
            <input type="text" value={p.topic} onChange={(e) => set("topic", e.target.value)} required maxLength={64} /></label>
        </div>

        {isTest ? (
          <div className="grid3">
            <label className="field"><span>Form</span>
              <select value={p.form || "A"} onChange={(e) => set("form", e.target.value)}>
                {["A", "B", "C"].map((f) => <option key={f}>{f}</option>)}</select></label>
            <label className="field"><span>Item number</span>
              <input type="number" min={1} value={p.item_no ?? 1} onChange={(e) => set("item_no", e.target.value)} required /></label>
            <label className="field"><span>Item type</span>
              <select value={p.item_type || "write"} onChange={(e) => set("item_type", e.target.value)}>
                <option value="write">write a pattern</option><option value="predict">predict matches</option></select></label>
          </div>
        ) : (
          <label className="field"><span>Title (shown to the learner)</span>
            <input type="text" value={p.title} onChange={(e) => set("title", e.target.value)} maxLength={128} /></label>
        )}

        <label className="field"><span>Prompt</span>
          <textarea rows={3} value={p.prompt} onChange={(e) => set("prompt", e.target.value)} required maxLength={2000} /></label>

        <label className="field"><span>{isPredict ? "Pattern the learner reads" : "Reference solution"}</span>
          <input type="text" className="mono" value={p.reference_solution} onChange={(e) => set("reference_solution", e.target.value)}
                 required maxLength={256} spellCheck={false} autoComplete="off" /></label>

        {isPredict ? (
          <>
            <label className="field"><span>Options (one string per line; the learner ticks those the pattern matches)</span>
              <textarea rows={5} className="mono" value={optionsText} onChange={(e) => setOptionsText(e.target.value)} /></label>
            {saved?.key_matches && (
              <p className="small">Answer key (computed): {saved.key_matches.length
                ? saved.key_matches.map((k) => <code key={k} style={{ marginRight: 6 }}>"{k}"</code>) : "no option matches"}</p>
            )}
          </>
        ) : (
          <fieldset className="field">
            <legend>Test strings (checked with re.search; include strings that should match and ones that should not)</legend>
            {p.tests.map((t, i) => (
              <div className="row test-row" key={i}>
                <input type="text" className="mono" value={t.text} aria-label={`Test string ${i + 1}`}
                       onChange={(e) => setTest(i, "text", e.target.value)} spellCheck={false} autoComplete="off" />
                <label className="choice inline">
                  <input type="checkbox" checked={t.match} onChange={(e) => setTest(i, "match", e.target.checked)} />
                  <span>should match</span>
                </label>
                <button type="button" className="link small" onClick={() => setP((x) => ({ ...x, tests: x.tests.filter((_, j) => j !== i) }))}>Remove</button>
              </div>
            ))}
            <button type="button" className="small" onClick={() => setP((x) => ({ ...x, tests: [...x.tests, { text: "", match: false }] }))}>Add test string</button>
          </fieldset>
        )}

        {!isTest && (
          <label className="field"><span>Hints (one per line, in order; given as context to the tutor)</span>
            <textarea rows={3} value={hintsText} onChange={(e) => setHintsText(e.target.value)} /></label>
        )}

        <div className="grid3">
          <label className="field"><span>Difficulty (1–5)</span>
            <input type="number" min={1} max={5} value={p.difficulty} onChange={(e) => set("difficulty", e.target.value)} /></label>
          {!isTest && <label className="field"><span>Sort order</span>
            <input type="number" value={p.sort_order} onChange={(e) => set("sort_order", e.target.value)} /></label>}
          <label className="choice" style={{ alignSelf: "end" }}>
            <input type="checkbox" checked={p.active} onChange={(e) => set("active", e.target.checked)} /><span>Active</span></label>
        </div>

        <ErrorBox error={save.error} />
        {saved && savedMsg && <div className="notice ok">{savedMsg}</div>}
        <div className="row">
          <button className="primary" disabled={save.busy}>{save.busy ? "Checking..." : "Save"}</button>
          <span className="spacer" />
          {!isNew && p.active && (confirmOff ? (
            <span className="row small">Make this problem inactive?
              <button type="button" onClick={deactivate}>Yes</button>
              <button type="button" onClick={() => setConfirmOff(false)}>No</button></span>
          ) : <button type="button" className="link small" onClick={() => setConfirmOff(true)}>Deactivate</button>)}
        </div>
      </form>
    </div>
  );
}
