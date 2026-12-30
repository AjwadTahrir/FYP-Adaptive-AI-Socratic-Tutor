// The catalogue. It lists the courses that the server has, and nothing that does not exist yet.
import { ArrowRight } from "lucide-react";
import { count } from "../ui.jsx";
import { Preview, SkillSign } from "./record.jsx";

export default function Courses({ courses, onOpen }) {
  return (
    <div className="page"><div className="container courses">
      <header className="learn-head"><h1>Courses</h1><p className="lead">Open a course to see its skills and where to start.</p></header>
      <ul>
        {courses.map((c) => (
          <li key={c.course} className="board">
            <div className="board-text">
              <h2>{c.title}</h2>
              <p>{c.summary}</p>
              <ul className="course-skills" aria-label={count(c.skills.length, "skill", true)}>{c.skills.map((s) => <li key={s.skill}><SkillSign skill={s.skill}>{s.name}</SkillSign></li>)}</ul>
              <a className="btn btn-board btn-lg" href="#/learn" onClick={() => onOpen(c.course)}>Open the skill map<span className="sr-only">: {c.title}</span><ArrowRight aria-hidden="true" /></a>
            </div>
            <Preview skill={c.skills[0].skill} />
          </li>
        ))}
      </ul>
    </div></div>
  );
}
