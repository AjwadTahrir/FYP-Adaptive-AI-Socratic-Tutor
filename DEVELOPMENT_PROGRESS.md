# Klass: development progress

Last updated 30 December 2026. Branch `klass-platform`. Committed locally, not pushed.

## State

| Phase | State |
|---|---|
| 1 Audit and design foundation | Done |
| 2 The `ha` problem from end to end in both versions of the tutor | Done, reproduces Table 4.47 of the report |
| 3 Learner platform | Done |
| 4 Lecturer and research platform | Done |
| 5 Quality and verification | Done, except the points under "Left to do" |
| 6 Redesign of every learner and staff screen | Done, see `docs/redesign/README.md` |

Requirement by requirement: `docs/chapter5-status.md`. Decisions where the report leaves room: `docs/report-sync.md`.
Design rules: `frontend/DESIGN_SYSTEM.md`.

## Last test run (30 December 2026)

| Check | Result |
|---|---|
| Backend tests | 259 passed, 1 skipped (PostgreSQL, run separately), after the redesign |
| PostgreSQL 17, throwaway container | 1 passed before the redesign, not repeated: the database did not change |
| Frontend tests | 18 passed |
| Lint (ESLint) | 0 errors, 1 warning in the old webcam developer page |
| Production build | Passes |
| Earlier ML tests | 11 passed before the redesign, not repeated |
| Browser (Edge), 1920, 1440, 1280, 768 and 390 px wide | 36 screens and states at every width. No failure in text contrast, labels, headings, sideways scrolling or console |
| Clicking through in the browser, 1440 and 390 px | 10 flows pass: joining with an old code stored, four labs, practice to its end, inspector, participants, two staff roles |
| Type check | None: the project is plain JavaScript and Python without a type checker |

Two old tests were changed on purpose. One read the source of the removed tutor screen and now compares the staff labels
with the server's codes. One lists the fields of the participant table and now includes the new ones.

## Left to do

**First: eight open questions on the study protocol** in `docs/report-sync.md`, "Consistency review". The most important:
Study 2 rates replies, while Section 3.6.2 of the report describes rating decisions.

Needs a decision or material from the author:
1. Official wording of the 12 UES-SF items (`backend/app/content.py`).
2. Ethics contacts in the information sheet (`frontend/src/learner/studyText.js`), and approval before anyone joins.
3. A language model provider and key. Then measure reply times (NFR07) and read a sample of real replies.
4. Review of lessons, problems and misconceptions by the teaching collaborator.
5. `SKILL_MINUTES=10` is an assumption: check it in the pilot.

Work that can follow:
6. Deployment with HTTPS (nothing has been deployed).
7. Checks in Chrome and with a screen reader.
8. The analysis script for the study (paired comparison of the two versions, retention).
9. Study 1 and Study 2 with real raters. The screens are ready.

## Continue here

`README.md` has the commands. For looking at staff screens, make a database with `backend/scripts/demo_data.py`; never use
the study database for trials. The three-condition code (`services/tutor.py`, `policy/engine.py`, admin pages "Earlier
design") stays until its records are no longer needed.
