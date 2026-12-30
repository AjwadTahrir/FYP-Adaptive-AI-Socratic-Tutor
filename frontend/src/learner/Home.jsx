// Home answers one question: what should I do next? The board holds the answer, the path shows where it sits.
import { useEffect, useState } from "react";
import { ArrowRight } from "lucide-react";
import { ErrorBox, Loading, count, useAction } from "../ui.jsx";
import { CoursePath, nextStep } from "./course.jsx";
import { Preview, ProblemSet, SkillSign } from "./record.jsx";

const STAGES = [["lesson", "Lessons"], ["pretest", "First test"], ["session", "Practice"], ["posttest", "Second test"], ["survey", "Questionnaire"], ["delayed", "Last test, a week later"]];

export default function Home({ api, me }) {
  const [map, setMap] = useState(null);
  const [work, setWork] = useState(null);
  const { error, run } = useAction();
  useEffect(() => { run(async () => { const [m, w] = await Promise.all([api.skills(), api.progress().catch(() => null)]); setWork(w); setMap(m); }); /* eslint-disable-line react-hooks/exhaustive-deps */ }, [api]);
  if (error) return <div className="page"><div className="measure"><ErrorBox error={error} /></div></div>;
  if (!map) return <div className="page"><div className="measure"><Loading text="Opening your course" /></div></div>;
  const next = nextStep(map);
  const begun = map.skills.some((s) => s.lesson_done || s.practice !== "none");
  const at = me.stage === "done" ? STAGES.length : STAGES.findIndex(([k]) => k === me.stage);

  return (
    <div className="home container">
      <header className="home-head">
        <h1>{begun ? "Welcome back" : "Welcome to Klass"}</h1>
        <p className="lead">Your course is {map.course.title}, in {count(map.skills.length, "skill")}.</p>
      </header>
      <section className="board home-board" aria-labelledby="next">
        <div className="board-text">
          {next.label && <p className="board-label">{next.label}</p>}
          <h2 id="next">{next.skill ? <SkillSign skill={next.skill}>{next.title}</SkillSign> : next.title}</h2>
          <p>{next.text}</p>
          {next.href ? <a className="btn btn-board btn-lg" href={next.href}>{next.action}<ArrowRight aria-hidden="true" /></a>
            : <a className="btn btn-board btn-lg" href="#/progress">See your progress</a>}
        </div>
        {next.skill && <Preview skill={next.skill} />}
      </section>
      <section className="home-path" aria-labelledby="path">
        <h2 id="path">Your path</h2>
        <CoursePath map={map} />
        <a href="#/learn">Open the full skill map</a>
      </section>
      {work?.skills.some((s) => s.items.length) && (
        <section className="home-work" aria-labelledby="work">
          <h2 id="work" className="sr-only">Your work so far</h2>
          <ul>{work.skills.map((s) => <li key={s.skill}><h3>{s.name}</h3><ProblemSet skill={s.skill} items={s.items} total={s.problems} /><p>{s.solved ? `${s.solved} of ${s.problems} solved` : s.items.length ? "Not solved yet" : "No problem tried yet"}</p></li>)}</ul>
        </section>)}
      {me.mode === "study" && at >= 0 && (
        <section className="home-study" aria-labelledby="study">
          <h2 id="study">The study</h2>
          <ol className="stages">{STAGES.map(([k, l], i) => <li key={k} className={i < at ? "is-done" : i === at ? "is-now" : ""} aria-current={i === at ? "step" : undefined}>{l}{i < at && <span className="sr-only">, done</span>}</li>)}</ol>
        </section>)}
    </div>
  );
}
