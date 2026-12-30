// The regular expressions course: everything on the screens that is about patterns.
import Lab from "./Lab.jsx";
import { change } from "./regex.js";
import { Examples, LessonExample, MarkedPattern, Pattern, PatternEditor, Preview } from "./ui.jsx";

export const regex = {
  answer: "pattern",
  option: { yes: "match", no: "no match" },
  signs: { classes: ["[", "]"], quantifiers: ["{", "}"], anchors: ["^", "$"], groups: ["(", ")"] },
  testsNote: "Checked with re.search. Include strings that should match and strings that should not.",
  Answer: Pattern, MarkedAnswer: MarkedPattern, AnswerEditor: PatternEditor, Examples, LessonExample, Lab, Preview, change,
};
