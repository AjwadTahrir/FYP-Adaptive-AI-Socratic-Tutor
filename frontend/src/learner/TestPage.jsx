// Pre-, post- and delayed test. Items come without answer keys; no score is shown.
import { useEffect, useState } from "react";
import { store } from "../lib/store.js";
import { ErrorBox, Loading, useAction } from "../ui.jsx";

const INTRO = {
  pre: { title: "First test", text: "Before the tutoring session, please answer these 8 questions as well as you can. It is fine not to know the answers: just give your best guess. You will not see your score." },
  post: { title: "Second test", text: "The tutoring session is over. Please answer these 8 questions. Work on your own, without the tutor or other help." },
  delayed: { title: "Final test", text: "Welcome back! Please answer these 8 questions on your own, without looking anything up." },
};

export default function TestPage({ api, type, onDone }) {
  const draftKey = `test-draft-${type}`;
  const [items, setItems] = useState(null);
  const [answers, setAnswers] = useState(() => store.get(draftKey) || {});
  const [warned, setWarned] = useState(false);
  const load = useAction();
  const submit = useAction();

  useEffect(() => {
    load.run(async () => setItems((await api.test(type)).items));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [api, type]);

  function setAnswer(no, value) {
    const next = { ...answers, [no]: value };
    setAnswers(next);
    store.set(draftKey, next);
  }

  const unanswered = (items || []).filter((it) =>
    it.item_type === "write" ? !(answers[it.item_no] || "").trim() : !(answers[it.item_no] || []).length).length;

  async function send(e) {
    e.preventDefault();
    if (unanswered && !warned) { setWarned(true); return; }
    const body = {};
    for (const it of items) body[it.item_no] = answers[it.item_no] ?? (it.item_type === "write" ? "" : []);
    const ok = await submit.run(() => api.submitTest(type, body));
    if (ok) { store.remove(draftKey); onDone(); }
  }

  const intro = INTRO[type];
  return (
    <div className="page">
      <form className="card" onSubmit={send}>
        <h1>{intro.title}</h1>
        <p className="muted">{intro.text}</p>
        <p className="small muted">
          Patterns use Python <code>re</code> syntax and are checked with <code>re.search</code>, so a pattern can match
          anywhere in the string unless you use <code>^</code> and <code>$</code>.
        </p>
        <ErrorBox error={load.error} />
        {!items && !load.error && <Loading />}
        {items && items.map((it) => (
          <div className="item" key={it.item_no}>
            <div className="num">Question {it.item_no} of {items.length}</div>
            <p>{it.prompt}</p>
            {it.item_type === "write" ? (
              <input type="text" className="mono" placeholder="Your pattern" aria-label={`Answer to question ${it.item_no}`}
                     value={answers[it.item_no] || ""} onChange={(e) => setAnswer(it.item_no, e.target.value)}
                     autoComplete="off" spellCheck={false} />
            ) : (
              <div role="group" aria-label={`Options for question ${it.item_no}`}>
                {it.options.map((opt) => {
                  const sel = answers[it.item_no] || [];
                  return (
                    <label className="choice" key={opt}>
                      <input type="checkbox" checked={sel.includes(opt)}
                             onChange={(e) => setAnswer(it.item_no, e.target.checked ? [...sel, opt] : sel.filter((x) => x !== opt))} />
                      <span className="mono">"{opt}"</span>
                    </label>
                  );
                })}
              </div>
            )}
          </div>
        ))}
        {warned && unanswered > 0 && (
          <div className="notice warn">{unanswered} question(s) have no answer. Press Submit again to submit anyway.</div>
        )}
        <ErrorBox error={submit.error} />
        {items && <button className="primary" disabled={submit.busy}>{submit.busy ? "Submitting..." : "Submit answers"}</button>}
      </form>
    </div>
  );
}
