# Redesign, 30 December 2026

Screens before (`before/`) and after (`after/`), at 1440 and 390 px. Every screen was also captured at 1920, 1280 and 768;
a selection is in `after/other-widths/`, and states reached by real clicks are in `after/interactions/`. All learners shown
are synthetic. Demo numbers must never be reported.

## What was wrong before

- Every screen had the same weight: thin lines on one pale colour, and no clear first thing to look at.
- The entry page gave most of its space to the timetable. Joining and coming back looked alike.
- The skill map was a list, and progress was text. Finishing a practice led to an almost empty page.
- The tutor's questions, hints and explanations looked the same.
- A lesson had one pattern to edit and no controls.
- The participant code stood in the header at all times, even an earlier learner's during a new registration.
- Staff pages were one flat menu, and the inspector was a long text.
- On phones, many links were smaller than 24 px.

## What changed

| Screen | Now |
|---|---|
| Entry | Letters with "klass" bracketed, joining and coming back apart, study code and class code explained, timetable reduced |
| Registration | Information beside the consent boxes, year as buttons, the code as a ticket |
| Home and Learn | One next step with a pattern, the path of four skills, problem sets from real outcomes |
| Lessons | Labs: ranges for classes, a count from 0 to 6 for quantifiers, the two ends for anchors, brackets on or off for groups; "Reset pattern" |
| Practice | 60/40; should be against your pattern; bronze rows for differences; three kinds of tutor reply; history; Enter and Ctrl+Enter |
| End of practice, progress, waiting | Summary from the record, the problem set, what comes next; date of the last test |
| Staff | Four groups in the menu by role, a participants page, figures and system check, denser tables |
| Decision inspector | A summary line and ten stages that fold: answer, strings, signals, score, misconception, repair, learner model, policy table, draft, delivered reply |

Navigation: Home, Learn, Progress (at the bottom on phones). Lessons, practice and tests are in focus mode. Withdrawal and
the masked code are in "Study options".

Questions for the author: `docs/report-sync.md`, "Consistency review". Rules: `frontend/DESIGN_SYSTEM.md`.
