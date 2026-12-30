// The independent check: the same idea, a new problem, nobody in the margin.
import { useEffect, useRef, useState } from "react";
import { courseUi } from "../courses/index.js";
import { Button, ErrorBox, Loading, useAction } from "../ui.jsx";

export default function CheckQuestion({ api, sessionId, onContinue, onFinished }) {
  const [data, setData] = useState(null);
  const problem = data?.problem;
  const [pattern, setPattern] = useState("");
  const [result, setResult] = useState(null);
  const load = useAction();
  const send = useAction();
  const shownAt = useRef(0);
  const title = useRef(null);
  const done = useRef(null);
  useEffect(() => { load.run(async () => { setData(await api.check(sessionId)); shownAt.current = Date.now(); }); /* eslint-disable-line react-hooks/exhaustive-deps */ }, [api, sessionId]);
  useEffect(() => { if (problem) title.current?.focus(); }, [problem]);
  useEffect(() => { if (result?.accepted) done.current?.focus(); }, [result]);

  async function submit() {
    if (!pattern.trim() || send.busy || result?.accepted) return;
    const out = await send.run(() => api.submitCheck(sessionId, { pattern, client_shown_at: shownAt.current, client_submitted_at: Date.now() }));
    if (out) setResult(out);
  }
  if (load.error) return <div className="page"><div className="measure stack"><ErrorBox error={load.error} /><div><Button onClick={onContinue}>Back to practice</Button></div></div></div>;
  if (!problem) return <div className="solo"><div className="solo-inner"><Loading text="Preparing the question" /></div></div>;
  const ui = courseUi(data.course);
  const fb = result?.feedback;
  return (
    <div className="solo">
      <div className="solo-inner">
        <h1 ref={title} tabIndex={-1}>Now try one on your own.</h1>
        <p className="solo-why">Same idea, new problem, no hints. You can submit once, so read it through before you send it.</p>
        <section aria-label="Check question">
          <p className="desk-prompt">{problem.prompt}</p>
          <ui.Examples rows={problem.examples} results={fb?.examples} />
          <form className="desk-form" onSubmit={(e) => { e.preventDefault(); submit(); }}>
            <ui.AnswerEditor label={`Your ${ui.answer}`} value={pattern} onChange={setPattern} onSubmit={submit} disabled={result?.accepted}
                           invalid={fb && !fb.valid} describedBy="check-result" />
            <div id="check-result" role="status">{fb && !fb.valid && <p className="solo-fix">{fb.text}. This did not count, so you can correct it.</p>}</div>
            <ErrorBox error={send.error} />
            {!result?.accepted && <div><Button type="submit" variant="primary" disabled={!pattern.trim()} busy={send.busy} busyText="Checking">Submit my answer</Button></div>}
          </form>
        </section>
        {result?.accepted && (
          <section className="solo-result" ref={done} tabIndex={-1} aria-label="Result">
            <h2>{fb.correct ? "You solved this one without help." : "This one is not there yet."}</h2>
            <p>{fb.correct ? fb.text : `${fb.text} ${result.session_over ? "The lesson is a good place to look at the idea again." : "The next problem gives you more practice."}`}</p>
            <Button variant="primary" onClick={result.session_over ? onFinished : onContinue}>{result.session_over ? "Finish this skill" : "Go to the next problem"}</Button>
          </section>
        )}
      </div>
    </div>
  );
}
