// What a course brings to the screens, found by the course (or skill) that the server names. The names of courses and
// skills, and how many there are, always come from the server.
//
// A course is an object with
//   answer      what the learner writes, in lower case ("pattern")
//   option      {yes, no}: the two sides of a "tick all that apply" exercise
//   signs       {skill code: [before, after]}: the symbols a skill is written in
//   testsNote   a line for staff about how the test strings are checked
//   Answer {value, pair}, MarkedAnswer {value, start, end, note}, AnswerEditor, Examples {rows, results},
//   LessonExample {ex}, Lab {skill, play}, Preview {skill}
//   change(from, to)   the parts of a repair, for the decision inspector
import { regex } from "./regex/index.js";

const COURSES = { regex };
const STUDY_COURSE = "regex";          // the study tests and the records of the earlier design name no course

export function courseUi(course) {
  const ui = COURSES[course || STUDY_COURSE];
  if (!ui) throw new Error(`No screens for the course ${course}`);
  return ui;
}

export const courseOfSkill = (skill) => Object.values(COURSES).find((c) => skill in c.signs) || courseUi();
