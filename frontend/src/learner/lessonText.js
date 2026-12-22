// All wording of the lesson page, kept apart from the layout so it can be reviewed on its own.
// The lesson is the same for every participant: nothing here may depend on condition or score.
// Text between `backticks` is shown as code. The example tables are in lessonExamples.json,
// which backend/tests/test_lesson.py also reads to check every string against its pattern.
import EXAMPLES from "./lessonExamples.json";

export const LESSON_TITLE = "A short introduction to regular expressions";
export const LESSON_LEAD = "Read this before you start practising. It takes about 5 minutes. You will not be tested on this page itself.";

export const LESSON_COLUMNS = { pattern: "Pattern", matches: "Matches", not_matches: "Does not match" };

export const LESSON_SECTIONS = [
  {
    heading: "What is a regular expression?",
    body: "A regular expression, or regex, is a pattern that describes text. You can use one to check whether a string contains what you are looking for. Ordinary letters match themselves, and a pattern can match anywhere in the string.",
    examples: EXAMPLES.what,
  },
  {
    heading: "Character classes: which characters are allowed",
    body: "Square brackets match one character from a set. A dash gives a range. `\\w` is a shortcut for a letter, a digit or an underscore.",
    examples: EXAMPLES.classes,
  },
  {
    heading: "Quantifiers: how many times",
    body: "A quantifier says how often the item just before it repeats: `*` is zero or more, `+` is one or more, `?` is zero or one, and `{2,4}` is two to four.",
    examples: EXAMPLES.quantifiers,
  },
  {
    heading: "Anchors: where the match must be",
    body: "`^` means the start of the string and `$` means the end. Using both means the whole string must fit the pattern.",
    examples: EXAMPLES.anchors,
  },
  {
    heading: "Groups: treating several characters as one",
    body: "Round brackets group characters, so a quantifier applies to the whole group. Inside a group, `|` means \"or\".",
    examples: EXAMPLES.groups,
  },
  {
    heading: "Escaping: when you mean the symbol itself",
    body: "Some symbols have a special meaning. A plain `.` matches any single character. Put a backslash before a symbol to match the symbol itself.",
    examples: EXAMPLES.escaping,
  },
];

export const LESSON_CLOSING = "You do not need to memorise this. Try each problem, explain your thinking, and ask for a hint if you need one.";
export const LESSON_BUTTON = "Start practising with the tutor";
export const LESSON_BUTTON_BUSY = "Starting";
