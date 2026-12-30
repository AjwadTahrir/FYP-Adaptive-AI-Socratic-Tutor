// One lesson: a page to read, with the symbols explained in the examples beside the text.
import { useEffect, useState } from "react";
import { ArrowRight, Check, X } from "lucide-react";
import { go } from "../lib/router.js";
import { compile } from "../lib/regex.js";
import { Found, MarkedPattern, SkillSign } from "../regex-ui.jsx";
import Lab from "./Lab.jsx";
import { Button, ErrorBox, Loading, Option, RichText, useAction } from "../ui.jsx";

function Example({ ex }) {
  const { find } = compile(ex.pattern);
  return (
    <div className="lesson-example">
      <MarkedPattern value={ex.pattern} start={ex.reach?.[0]} end={ex.reach?.[1]} />
      <p>{ex.means}</p>
      <dl>
        <div><dt>Finds a match in</dt><dd>{ex.match.map((s) => <Found key={s} text={s} at={find?.(s)} />)}</dd></div>
        <div><dt>Finds none in</dt><dd>{ex.nomatch.map((s) => <Found key={s} text={s} />)}</dd></div>
      </dl>
    </div>
  );
}

function Exercise({ ex, checked, onCheck }) {
  const [picked, setPicked] = useState([]);
  const right = ex.options.every((o) => picked.includes(o) === ex.key.includes(o));
  return (
    <section className="lesson-exercise" aria-labelledby="exercise">
      <h2 id="exercise">Check yourself</h2>
      <p id="exercise-q"><RichText text={ex.question} /></p>
      <div className="q-options" role="group" aria-labelledby="exercise-q">
        {ex.options.map((o) => {
          const yes = ex.key.includes(o);
          return (
            <Option key={o} type="checkbox" className={checked ? (picked.includes(o) === yes ? "is-right" : "is-wrong") : ""} checked={picked.includes(o)} disabled={checked}
                    onChange={(e) => setPicked(e.target.checked ? [...picked, o] : picked.filter((x) => x !== o))}
                    label={<>{o}{checked && <span className="answer">{picked.includes(o) === yes ? <Check aria-hidden="true" /> : <X aria-hidden="true" />}{yes ? "match" : "no match"}<span className="sr-only">{picked.includes(o) === yes ? ", you were right" : ", you chose the opposite"}</span></span>}</>} />
          );
        })}
      </div>
      {checked
        ? <div className={`exercise-result ${right ? "is-right" : ""}`} role="status"><strong>{right ? "That is right." : "Compare your choices with the answers above."}</strong> <RichText text={ex.reason} /></div>
        : <Button variant="primary" disabled={!picked.length} onClick={onCheck}>Check my answer</Button>}
    </section>
  );
}

export default function Lesson({ api, skill, mode, onDone }) {
  const [lesson, setLesson] = useState(null);
  const [checked, setChecked] = useState(false);
  const load = useAction();
  const save = useAction();
  useEffect(() => { load.run(async () => setLesson(await api.lesson(skill))); /* eslint-disable-line react-hooks/exhaustive-deps */ }, [api, skill]);
  if (load.error) return <div className="page"><div className="measure stack"><ErrorBox error={load.error} /><div><a className="btn" href="#/learn">Back to the skill map</a></div></div></div>;
  if (!lesson) return <div className="page"><div className="measure"><Loading text="Opening the lesson" /></div></div>;

  async function finish() {
    const ok = await save.run(() => api.completeLesson(skill));
    if (!ok) return;
    await onDone();
    if (mode === "open") return go(`/practice/${skill}`);
    const map = await api.skills().catch(() => null);
    go(map?.next?.kind === "lesson" ? `/lesson/${map.next.skill}` : "/study");
  }
  const last = lesson.number === lesson.of;
  return (
    <article className="lesson">
      <header className="lesson-head">
        <p className="lesson-pos"><span className="desk-steps" aria-hidden="true">{Array.from({ length: lesson.of }, (_, i) => <i key={i} className={i < lesson.number - 1 ? "is-done" : i === lesson.number - 1 ? "is-now" : ""} />)}</span>Lesson {lesson.number} of {lesson.of}, about {lesson.minutes} minutes</p>
        <h1><SkillSign skill={skill} status="now">{lesson.name}</SkillSign></h1>
        <p className="lead">{lesson.objective}</p>
      </header>
      {lesson.sections.map((s) => (
        <section key={s.heading} className="lesson-section">
          <div className="lesson-text">
            <h2>{s.heading}</h2>
            {s.text.map((t) => <p key={t}><RichText text={t} /></p>)}
          </div>
          {s.examples.length > 0 && <div className="lesson-side">{s.examples.map((ex) => <Example key={ex.pattern} ex={ex} />)}</div>}
        </section>
      ))}
      <Lab key={skill} skill={skill} play={lesson.play} />
      <Exercise ex={lesson.exercise} checked={checked} onCheck={() => setChecked(true)} />
      <footer className="lesson-foot">
        <ErrorBox error={save.error} />
        <div className="row">
          {lesson.done && mode !== "open"
            ? <a className="btn btn-primary" href="#/learn">Back to the skill map</a>
            : <Button variant="primary" disabled={!checked && !lesson.done} busy={save.busy} busyText="Saving" onClick={finish}>
                {mode === "open" ? "Start practising" : last ? "Finish the lessons" : "Go to the next lesson"}<ArrowRight aria-hidden="true" />
              </Button>}
          {!checked && !lesson.done && <span className="muted small">Answer “Check yourself” first.</span>}
        </div>
      </footer>
    </article>
  );
}
