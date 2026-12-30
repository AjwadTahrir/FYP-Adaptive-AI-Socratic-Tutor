// Pre-, post- and delayed test. Items come without answer keys; no score is shown.
import { useEffect, useRef, useState } from "react";
import { store } from "../lib/store.js";
import { courseUi } from "../courses/index.js";
import { Button, ErrorBox, Loading, Notice, Option, PageHead, useAction } from "../ui.jsx";

const { AnswerEditor } = courseUi();          // the tests belong to the study, and so to its course
const INTRO = {
  pre: { title: "First test", text: "Eight questions about the four lessons. If you are not sure, give your best guess. There is no tutor here and you will not see a score." },
  post: { title: "Second test", text: "Practice is over. Eight new questions, on your own and without looking anything up." },
  delayed: { title: "Last test", text: "Welcome back. Eight questions, on your own and without looking anything up. This is the final part." },
};

export default function TestPage({ api, type, onDone }) {
  const draftKey = `test-draft-${type}`;
  const [items, setItems] = useState(null);
  const [answers, setAnswers] = useState(() => store.get(draftKey) || {});
  const [warned, setWarned] = useState(false);
  const load = useAction();
  const submit = useAction();
  const warnRef = useRef(null);

  useEffect(() => {
    load.run(async () => setItems((await api.test(type)).items));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [api, type]);

  function setAnswer(no, value) {
    const next = { ...answers, [no]: value };
    setAnswers(next);
    store.set(draftKey, next);
  }

  const isAnswered = (it) => (it.item_type === "write" ? Boolean((answers[it.item_no] || "").trim()) : (answers[it.item_no] || []).length > 0);
  const answered = (items || []).filter(isAnswered).length;
  const unanswered = (items || []).length - answered;

  async function send(e) {
    e.preventDefault();
    if (unanswered && !warned) { setWarned(true); requestAnimationFrame(() => warnRef.current?.focus()); return; }
    const body = {};
    for (const it of items) body[it.item_no] = answers[it.item_no] ?? (it.item_type === "write" ? "" : []);
    const ok = await submit.run(() => api.submitTest(type, body));
    if (ok) { store.remove(draftKey); onDone(); }
  }

  const intro = INTRO[type];
  return (
    <>
      {items && (
        <div className="assess-bar">
          <div className="measure assess-bar-inner" style={{ maxWidth: 820 }}>
            <span className="assess-bar-count">{intro.title}</span>
            <div className="progress" role="progressbar" aria-label="Questions answered" aria-valuemin={0}
                 aria-valuemax={items.length} aria-valuenow={answered}>
              <span style={{ width: `${(100 * answered) / items.length}%` }} />
            </div>
            <span className="assess-bar-count">{answered} of {items.length} answered</span>
          </div>
        </div>
      )}
      <div className="page"><div className="measure" style={{ maxWidth: 820 }}>
        <div className="assess-intro">
          <PageHead title={intro.title} lead={intro.text} />
          <Notice tone="neutral" className="assess-note">
            Patterns use Python <code>re</code> syntax and are checked with <code>re.search</code>, so a pattern can match
            anywhere in the string unless you use <code>^</code> and <code>$</code>.
          </Notice>
        </div>
        <ErrorBox error={load.error} />
        {!items && !load.error && <Loading text="Loading the questions..." />}
        {items && (
          <form onSubmit={send} noValidate>
            <ol className="questions">
              {items.map((it) => {
                const done = isAnswered(it);
                const missing = warned && !done;
                return (
                  <li key={it.item_no} className={`question ${done ? "is-done" : ""} ${missing ? "is-missing" : ""}`} id={`q-${it.item_no}`}>
                    <span className="q-num" aria-hidden="true">{it.item_no}</span>
                    <div className="q-body">
                      <p className="q-prompt" id={`q-${it.item_no}-prompt`}>
                        <span className="sr-only">Question {it.item_no} of {items.length}. </span>
                        <PromptText text={it.prompt} />
                      </p>
                      {it.item_type === "write" ? (
                        <>
                          <AnswerEditor large={false} label="Your pattern" describedBy={`q-${it.item_no}-prompt`}
                                         value={answers[it.item_no] || ""} onChange={(v) => setAnswer(it.item_no, v)} />
                        </>
                      ) : (
                        <>
                          <div className="q-options" role="group" aria-labelledby={`q-${it.item_no}-prompt`}>
                            {it.options.map((opt) => {
                              const sel = answers[it.item_no] || [];
                              return (
                                <Option key={opt} type="checkbox" label={`"${opt}"`} checked={sel.includes(opt)}
                                        onChange={(e) => setAnswer(it.item_no, e.target.checked ? [...sel, opt] : sel.filter((x) => x !== opt))} />
                              );
                            })}
                          </div>
                        </>
                      )}
                    </div>
                  </li>
                );
              })}
            </ol>
            <div className="submit-bar">
              {warned && unanswered > 0 && (
                <div ref={warnRef} tabIndex={-1}>
                  <Notice tone="warning" role="alert">
                    {unanswered === 1 ? "One question has" : `${unanswered} questions have`} no answer. Submit again to send the test as it is.
                  </Notice>
                </div>
              )}
              <ErrorBox error={submit.error} />
              <div className="row">
                <span className="muted small">You will not see your score. Answers are saved in this browser until you submit.</span>
                <Button type="submit" variant="primary" busy={submit.busy} busyText="Submitting">Submit answers</Button>
              </div>
            </div>
          </form>
        )}
      </div></div>
    </>
  );
}

// Patterns inside a prompt ("the pattern [aeiou]\d match?") are shown in the code face.
function PromptText({ text }) {
  const m = /^(Which of these strings does the pattern )(.+)( match\? Select all that match\.)$/.exec(text);
  if (!m) return text;
  return <>{m[1]}<code>{m[2]}</code>{m[3]}</>;
}
