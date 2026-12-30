// What the learner has done so far, in facts. No score, no estimate.
import { useEffect, useState } from "react";
import { Dot, OUTCOMES, ProblemSet, outcomeOf } from "../regex-ui.jsx";
import { ErrorBox, Loading, useAction } from "../ui.jsx";

export default function Progress({ api }) {
  const [data, setData] = useState(null);
  const { error, run } = useAction();
  useEffect(() => { run(async () => setData(await api.progress())); /* eslint-disable-line react-hooks/exhaustive-deps */ }, [api]);
  if (error) return <div className="page"><div className="measure"><ErrorBox error={error} /></div></div>;
  if (!data) return <div className="page"><div className="measure"><Loading text="Collecting your work" /></div></div>;
  const all = data.skills.flatMap((s) => s.items.map(outcomeOf));
  const n = (...k) => all.filter((x) => k.includes(x)).length;
  const ideas = data.ideas || [];
  return (
    <div className="page"><div className="container record">
      <header className="record-head">
        <h1>Your work so far</h1>
        <p className="lead">{all.length ? "What you solved, and whether you had help with it." : "Every problem you try will be kept here, inside the symbols of its skill."}</p>
        {all.length > 0 && (
          <dl className="tally">
            <div><dd>{n("alone", "checked")}</dd><dt>solved on your own or proved in a check</dt></div>
            <div><dd>{n("helped")}</dd><dt>solved with help</dt></div>
            <div><dd>{n("tried")}</dd><dt>tried, not solved</dt></div>
          </dl>)}
      </header>
      <ul className="record-skills">
        {data.skills.map((s) => (
          <li key={s.skill} className={s.items.length ? "" : "is-empty"}>
            <div className="record-sign"><h2>{s.name}</h2><ProblemSet skill={s.skill} items={s.items} total={s.problems} /></div>
            {s.items.length ? (
              <ul className="record-items">{s.items.map((i) => <li key={i.title}><Dot kind={outcomeOf(i)} /><span>{i.title}</span><span className="muted">{OUTCOMES[outcomeOf(i)]}</span></li>)}</ul>
            ) : <p className="muted">{s.lesson_done ? "Lesson read. No problem tried yet." : "Not started yet."}</p>}
          </li>
        ))}
      </ul>
      {ideas.length > 0 && (
        <section className="record-ideas" aria-labelledby="ideas">
          <h2 id="ideas" className="section-title">Ideas you have worked on</h2>
          <ul>
            {ideas.map((i) => (
              <li key={i.idea}><span>{i.idea}</span>
                {i.settled ? <span className="is-alone">Solved without help</span> : <a href={`#/lesson/${i.skill}`}>Look at the lesson again</a>}</li>
            ))}
          </ul>
        </section>
      )}
      {!all.length && <div><a className="btn btn-primary" href="#/study">See what comes next</a></div>}
    </div></div>
  );
}
