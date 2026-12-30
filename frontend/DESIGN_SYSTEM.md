# Klass design

An interactive textbook, a place to write patterns, and a tutor at the side. Calm, close to print, and recognisable by two
devices: **the bracket** that groups part of a pattern, and **the problem set**, `( ● ◐ ○ )`, a skill's problems as discs
inside that skill's own symbols.

## Rules

1. **One loud surface for each screen.** The deep sage board carries the one thing to do or know: the next step, the end of a
   practice, the route of a decision. Never two.
2. **Colour has a meaning.** Neutral is content. Sage is progress and the main action. Bronze is teaching: a mark, a hint, a
   string that behaves differently. Red is only for errors of the system and for deleting.
3. **Each kind of work has its own room.** Home: next step and path. Lesson: text, examples, a lab. Practice: 60% desk, 40%
   tutor. Tests: one narrow column on warm paper. Inspector: ten numbered stages on one line. Do not make a grid of cards.
4. **Focus.** Lessons, practice and tests hide the navigation. Lessons and practice have one way back.
5. **The two versions of the tutor look the same.** The mark on a pattern appears only when the server sends an
   `annotation`. The kind of reply (`lib/reply.js`) comes only from visible words and the learner's own request. Never derive
   anything else from a reply.
6. **Facts about answers, never about people.** Discs show real outcomes. No points, streaks, percentages or confetti.
7. **A participant code is masked** except at the moment it is given out. No code is shown while somebody registers.
8. **Motion follows an action,** 150 to 250 ms. `prefers-reduced-motion` turns it off.

The logo is the author's own file, `public/klass.svg`: the name with a bronze full stop. Do not redraw or recolour it. The
tab icon uses the same K and stop. No other symbol stands for Klass.

## Tokens (`src/styles/tokens.css`)

| Role | Value |
|---|---|
| Canvas, surface, second surface | #F8F9F5, #FFFFFF, #EEF3EB |
| Sage highlight, soft sage, primary, deep | #DFE9DB, #ABC5A8, #496B57, #243F30 |
| Tutor note, bronze | #F5EBCF, #AD804B |
| Information, error | #E6EDF5, #F5E3DF |
| `--rx-*` | regular expression syntax only |
| `--chart` | #5A8A48, bars only |

Newsreader for titles, Geist for the interface, JetBrains Mono for patterns and codes. All are served by the site itself.

## Pieces

| Where | What |
|---|---|
| `src/courses/index.js` | what a course brings to the screens, and the lookup by course or skill |
| `src/courses/regex/ui.jsx` | the regular expressions course: `PatternEditor`, `MarkedPattern`, `Examples`, `LessonExample`, `Found`, `Preview` |
| `src/learner/record.jsx` | `SkillSign`, `ProblemSet`, `Dot`: a skill and the work on it, for any course |
| `src/ui.jsx` | `Button`, `Field`, `Option`, `Notice`, `Confirm`, `Empty`, `Loading`, `MaskedCode`, `Menu` |
| `src/learner/course.jsx` | the wording of the next step and `CoursePath` |
| `src/courses/regex/Lab.jsx` | the lesson controls for each skill. The first setting must equal the lesson's own pattern |
| `src/admin/labels.js` | names for the codes in the logs. A test compares this file with the server. Names of skills come from `GET /courses` |

Shared screens do not name a subject or a number of skills. They use the words and pieces of the course, and `count()` for
numbers. The study's own wording (information sheet, tests, plan) is the exception. The catalogue shows real courses only.

## Before a change is done

Look at it at 1920, 1440, 1280, 768 and 390 px. Use it with the keyboard only. Text needs a contrast of 4.5:1. One `h1`, a
label on every input, no sideways scrolling, targets of at least 24 px, and an empty, a loading and an error state.
