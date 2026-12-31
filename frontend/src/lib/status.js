// What a skill's row says about the learner's work. The label follows the tutor's estimate, which starts with the first
// answer; the fact follows the record of lessons and practice. A label that the record contradicts is left out.
const STATUS = { not_started: "Not started", practising: "Practising", ready: "Ready" };

/** One line of fact about a skill, from its record. */
export function fact(s) {
  if (s.solved) return `${s.solved} of ${s.problems} problems solved`;
  if (s.practice === "done") return "Practice finished, none solved";
  if (s.practice !== "none") return "Practice started";
  return s.lesson_done ? "Lesson read" : `Lesson, about ${s.minutes} minutes`;
}

/** The label beside the fact, or null when the two would disagree. */
export function label(s) {
  if (s.status === "not_started" && (s.lesson_done || s.practice !== "none")) return null;
  if (s.status === "practising" && s.practice === "done" && !s.solved) return null;
  return STATUS[s.status];
}
