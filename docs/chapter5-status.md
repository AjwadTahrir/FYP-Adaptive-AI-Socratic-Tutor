# Implementation status for Chapter 5

For revising the report: each requirement of Section 4.1, what exists, and where the evidence is.
"Built" means implemented and covered by an automated test or a check in the browser. It does not mean evaluated with
people: **no study, pilot or usability test has taken place, and no participant data exists.**

## Functional requirements

| Module | Status | Evidence and remarks |
|---|---|---|
| 1 Registration and consent (FR1-1 to FR1-7) | Built | `test_klass_flow.py`, `test_api_learner.py`. The [bracketed] ethics contacts in the information sheet must still be filled in |
| 2 Skill map and lessons (FR2-1 to FR2-6) | Built | Four lessons. Suggestions from mastery only outside the study; fixed order A to D in the study |
| 3 Practice session (FR3-1 to FR3-7) | Built | Hint, "I'm stuck", the question after every three turns, skip, end practice, time limit |
| 4 Answer checking (FR4-1 to FR4-5) | Built | `test_checker.py` |
| 5 Misconception diagnosis (FR5-1 to FR5-6) | Built | `test_course_content.py`. Eight misconceptions, limits on edits and time |
| 6 Learner model (FR6-1 to FR6-6) | Built | `test_klass_units.py`; `test_klass_scenario.py` reproduces Table 4.47 through the real interface |
| 7 Tutoring policy (FR7-1 to FR7-8) | Built | `test_klass_units.py`, `test_klass_scenario.py` |
| 8 AI tutor replies (FR8-1 to FR8-8) | Built, not tried with a live model | `test_verify.py`, `test_llm_client.py`. All runs so far used the offline mock model |
| 9 Check questions (FR9-1 to FR9-4) | Built | Twelve check questions, one for each practice problem |
| 10 Tests and questionnaire (FR10-1 to FR10-7) | Built, content missing | The 12 engagement items (UES-SF) are placeholders: the official wording must be inserted |
| 11 Staff accounts (FR11-1 to FR11-5) | Built | Role test for each staff page; lock after five failed logins |
| 12 Lecturer view (FR12-1 to FR12-5) | Built | Groups under five are hidden: `test_class_view_hides_small_groups` |
| 13 Problem management (FR13-1 to FR13-5) | Built | Includes the check against typical wrong patterns |
| 14 Study management (FR14-1 to FR14-4) | Built | Blocks of six; balance shown in the study overview |
| 15 Policy versions and replay (FR15-1 to FR15-5) | Built | Replay with and without the diagnosis |
| 16 Decision review (FR16-1 to FR16-5) | Built | "Label answers" (Study 1) and "Rate interventions" (Study 2); both hide everything that could bias a rater |
| 17 Data export (FR17-1, FR17-2) | Built | `test_export` |

## Non-functional requirements

| ID | Status |
|---|---|
| NFR01 to NFR03 Privacy | Met by design and tests. NFR02 should be confirmed by inspecting real requests once a provider is chosen |
| NFR04 HTTPS | Open: depends on deployment |
| NFR05, NFR06 Security | Built and tested |
| NFR07 Reply within 5 seconds for 95% of turns | **Not measured**: needs the live model |
| NFR08 Diagnosis under 1 second | The slowest diagnosis on 20 synthetic learners took under 0.1 second on the development laptop |
| NFR09 Policy under 100 ms | A single function without input or output; not timed separately |
| NFR10, NFR11 Reliability | Built and tested with a failing model and an unusable pattern |
| NFR12 SUS of at least 68 | **Not measured**: needs the study |
| NFR13 Neutral wording | Reply checks and labels built; expert review open |
| NFR14 Accessibility | Every screen checked in the browser for text contrast, labels, heading order and sideways scrolling; keyboard order checked on the practice screen. No screen reader test yet |
| NFR15 Chrome and Edge | Checked in Edge only |
| NFR16 to NFR18 | Met. A second course has not been tried |
| NFR19 Ethics approval | **Open** |

## Figures for the chapter

`docs/screenshots/` holds 20 screens **from before the redesign of 30 December 2026**. The current ones are in
`docs/redesign/after/`: use those for the report. All of them show synthetic learners; say so in the captions.

| Screenshot | Replaces or shows |
|---|---|
| `study-home-1440`, `home-390` | Skill map |
| `lesson-1440` | Lesson with explained examples and a pattern to change |
| `practice-targeted-1440`, `practice-targeted-390` | Practice with a targeted question and the bracket on the learner's own pattern |
| `checkin-1440` | The question after every three turns |
| `check-1440` | Check question without the tutor |
| `trace-1440` | Decision inspector, version with diagnosis |
| `trace-struggle-1440` | Decision inspector, struggle-only version: diagnosis recorded, not used |
| `class-1440`, `problem-edit-1440` | Lecturer view and problem editor |
| `overview-1440`, `policy-1440` | Study overview, policy versions and replay |
| `label-1440`, `rate-1440` | Study 1 and Study 2 review |

## Limitations worth stating

- The learner model parameters are set by hand, not estimated from data.
- The accuracy of the diagnosis is unknown until Study 1 is done. The tests only show that it finds mistakes that were
  put into patterns on purpose.
- The check questions, lessons and practice problems have not been reviewed by a teaching expert yet.
