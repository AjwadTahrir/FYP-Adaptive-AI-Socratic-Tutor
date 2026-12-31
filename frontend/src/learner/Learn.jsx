// The complete skill map: every lesson and every practice, with what may be opened now.
import { useEffect, useState } from "react";
import { ErrorBox, Loading, count, useAction } from "../ui.jsx";
import { fact, label } from "../lib/status.js";
import { nextStep } from "./course.jsx";
import { Preview, SkillSign } from "./record.jsx";

export default function Learn({ api, me }) {
  const [map, setMap] = useState(null);
  const { error, run } = useAction();
  useEffect(() => { run(async () => setMap(await api.skills())); /* eslint-disable-line react-hooks/exhaustive-deps */ }, [api]);
  if (error) return <div className="page"><div className="measure"><ErrorBox error={error} /></div></div>;
  if (!map) return <div className="page"><div className="measure"><Loading text="Opening the skill map" /></div></div>;
  const study = me.mode === "study";
  const next = nextStep(map);
  const why = !study ? "Take them in order, or open the one you need."
    : me.stage === "lesson" ? "Read the lessons in order. Practice opens after the first test."
    : me.stage === "session" ? "Practise the skills in order. You can look at a lesson again at any time." : "The lessons stay open if you want to look something up.";
  return (
    <div className="page"><div className="container learn">
      <header className="learn-head"><h1>{count(map.skills.length, "skill", true)}, one path</h1><p className="lead">{why}</p></header>
      <ol className="skills">
        {map.skills.map((s) => {
          const isNext = map.next?.skill === s.skill;
          const canPractise = study ? isNext && map.next.kind === "practice" : s.lesson_done;
          const canRead = me.stage !== "lesson" || s.lesson_done || isNext;
          const main = isNext ? map.next.kind : null;
          return (
            <li key={s.skill} className={`skill is-${s.status} ${isNext ? "is-next" : ""}`} aria-current={isNext ? "step" : undefined}>
              <span className="skill-node" aria-hidden="true" />
              <div className="skill-about">
                <h2><SkillSign skill={s.skill} status={isNext ? "now" : s.status}>{s.name}</SkillSign></h2>
                <p>{s.summary}</p>
                <p className="skill-facts">{label(s) && <strong className={`state is-${s.status}`}>{label(s)}</strong>}<span>{fact(s)}</span></p>
                <div className="skill-links">
                  {canPractise && <a className={`btn ${main === "practice" ? "btn-primary" : ""}`} href={`#/practice/${s.skill}`}>{main === "practice" ? next.action : "Practise"}<span className="sr-only">: {s.name}</span></a>}
                  {canRead ? <a className={`btn ${main === "lesson" ? "btn-primary" : ""}`} href={`#/lesson/${s.skill}`}>{s.lesson_done ? "Read again" : "Read the lesson"}<span className="sr-only">: {s.name}</span></a>
                    : <span className="muted small">Opens after the lesson before it</span>}
                </div>
              </div>
              {canRead ? <Preview skill={s.skill} /> : <div className="preview is-closed" aria-hidden="true" />}
            </li>
          );
        })}
      </ol>
    </div></div>
  );
}
