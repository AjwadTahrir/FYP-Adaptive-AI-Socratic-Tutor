// What the skill map says, in one place for Home, Learn and the end of a practice.
import { Check } from "lucide-react";
import { count } from "../ui.jsx";
import { SkillSign } from "./record.jsx";

export const STATUS = { not_started: "Not started", practising: "Practising", ready: "Ready" };

/** The next step: {title, text, href, action, skill, kind}. The server chooses it; this only words it. */
export function nextStep(map) {
  const n = map.next;
  const s = map.skills.find((x) => x.skill === n?.skill);
  const read = map.skills.filter((x) => x.lesson_done).length;
  if (!n) return { title: "You are ready in every skill", text: "Open any lesson or practice again whenever you like." };
  if (n.kind === "lesson") {
    return { ...n, title: s.name, label: `Lesson ${map.skills.indexOf(s) + 1} of ${map.skills.length}, about ${s.minutes} minutes`, href: `#/lesson/${n.skill}`, action: "Read the lesson",
             text: n.reason || (read ? s.summary : `${count(map.skills.length, "short lesson", true)} ${map.skills.length === 1 ? "comes" : "come"} first, with everything you will need.`) };
  }
  if (n.kind === "practice") {
    return { ...n, title: s.name, label: n.resume ? "You left a problem open here" : `Practice, ${s.problems} problems with a tutor beside you`, href: `#/practice/${n.skill}`,
             action: n.resume ? "Continue practising" : "Start practising", text: n.reason || s.summary };
  }
  return { title: "You have finished every part", text: "Thank you for taking part. The lessons stay open if you want to look something up." };
}

/** One line of fact about a skill, from its record. */
export function fact(s) {
  if (s.solved) return `${s.solved} of ${s.problems} problems solved`;
  if (s.practice === "done") return "Practice finished, none solved";
  if (s.practice !== "none") return "Practice started";
  return s.lesson_done ? "Lesson read" : `Lesson, about ${s.minutes} minutes`;
}

/** The skills as stops on one line. */
export function CoursePath({ map }) {
  return (
    <ol className="path">
      {map.skills.map((s) => {
        const now = map.next?.skill === s.skill;
        const done = s.status === "ready" || s.practice === "done" || (map.next?.kind === "lesson" && s.lesson_done);
        return (
          <li key={s.skill} className={now ? "is-now" : done ? "is-done" : ""} aria-current={now ? "step" : undefined}>
            <span className="path-node" aria-hidden="true">{done && !now && <Check />}</span>
            <span className="path-name"><SkillSign skill={s.skill} status={now ? "now" : s.status}>{s.name}</SkillSign></span>
            <span className="path-fact">{now ? "You are here. " : ""}{fact(s)}</span>
          </li>
        );
      })}
    </ol>
  );
}
