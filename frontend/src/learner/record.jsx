// A skill and the learner's work on it. The course gives only the symbols around them.
import { courseOfSkill } from "../courses/index.js";

const signs = (skill) => courseOfSkill(skill).signs[skill] || ["", ""];

/** A skill written inside its own symbols. */
export function SkillSign({ skill, children, status }) {
  const [a, b] = signs(skill);
  return (
    <span className={`sign is-${status || "plain"}`}>
      <span className="sign-mark" aria-hidden="true">{a}</span>
      <span className="sign-name">{children}</span>
      <span className="sign-mark" aria-hidden="true">{b}</span>
    </span>
  );
}

/** A small piece of the lesson of a skill. */
export function Preview({ skill }) {
  const ui = courseOfSkill(skill);
  return <ui.Preview skill={skill} />;
}

export const OUTCOMES = { alone: "Solved on your own", checked: "Solved with help, then passed a check alone", helped: "Solved with help", tried: "Tried, not solved", none: "Not tried" };
export const outcomeOf = (i) => (i.alone ? (i.after_help ? "checked" : "alone") : i.solved ? "helped" : "tried");

/** One problem as a disc: full, full with a ring, half or empty. The words always stand beside it. */
export function Dot({ kind }) {
  return (
    <svg className={`dot is-${kind}`} viewBox="0 0 24 24" aria-hidden="true">
      {kind === "checked" && <circle cx="12" cy="12" r="11" fill="none" strokeWidth="1.5" />}
      <circle className="dot-ring" cx="12" cy="12" r="7.500" fill="none" strokeWidth="2" strokeDasharray={kind === "none" ? "2.400 2.300" : undefined} />
      {(kind === "alone" || kind === "checked") && <circle className="dot-fill" cx="12" cy="12" r="7.500" />}
      {kind === "helped" && <path className="dot-fill" d="M12 4.500a7.500 7.500 0 0 0 0 15z" />}
    </svg>
  );
}

/** The problems of a skill, held inside the skill's own symbols. */
export function ProblemSet({ skill, items = [], total = 0, large }) {
  const kinds = [...items.map(outcomeOf), ...Array(Math.max(0, total - items.length)).fill("none")];
  const [a, b] = signs(skill);
  const n = (k) => kinds.filter((x) => x === k).length;
  const words = Object.entries(OUTCOMES).filter(([k]) => n(k)).map(([k, l]) => `${n(k)} ${l.toLowerCase()}`).join(", ");
  return (
    <span className={`problem-set ${large ? "is-large" : ""}`} role="img" aria-label={words || "No problems"}>
      <span className="sign-mark">{a}</span>{kinds.map((k, i) => <Dot key={i} kind={k} />)}<span className="sign-mark">{b}</span>
    </span>
  );
}
