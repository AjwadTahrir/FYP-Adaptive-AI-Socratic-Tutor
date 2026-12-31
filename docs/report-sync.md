# Report sync

Differences between the code and the report that the report needs to pick up.

## Schema: columns beyond Table 4.29

| Table | Column | Purpose | Added |
| --- | --- | --- | --- |
| signals | consecutive_errors | trailing incorrect attempts on the problem (override input) | before step 1 |
| signals | behaviour | Table 3.2 row the turn was classified as | before step 1 |
| signals | new_problem | first policy turn on a problem (level resets to guided) | before step 1 |
| signals | quality_source | how the reasoning level was obtained: `llm`, `heuristic` (LLM scoring failed, word-count fallback) or `none` (no explanation, level 1) | step 1 |
| decisions | suggested_level | level suggested by S before the two-turn rule | before step 1 |
| decisions | reason | `override`, `threshold`, `pending`, `fixed`, or `why_cap` | before step 1 (`why_cap` in step 1) |
| decisions | generation_issues | verifier issues per try, e.g. `try1: reveals the answer in ask mode` | before step 1 |
| webcam_windows | face_ratio | share of frames with a face in the 10 s window | before step 1 |

## Behaviour decisions made during the build

- **Why cap (step 1).** If `ask_why` was already asked on a problem, the turn's action is logged as `challenge` (ask mode) with `reason = why_cap`, and the learner moves to the next problem. The policy's original behaviour is still in `signals.behaviour`.
- **Skips (step 1).** A skip gets a fixed transition message, identical in all conditions. No policy decision row is written, so skips never enter the rating sample.
- **"Fine" check-ins (step 1).** Logged as a learner turn only. No signals, no decision, no reply.
- **Which turns count (step 1).** Attempts, replies and hint requests count for e, h, t and the check-in counter. Check-ins and skips do not. Counts include the current turn.
- **Reasoning scoring (step 1).** Attempts are scored (no explanation = level 1). A reply is scored only when it follows a correct attempt on the same problem, because that is the only case where the level changes the behaviour.
- **Transcript sent to the LLM (step 1).** Only turns on the current problem (last 8), plus the problem, reference, tests, hints and the learner's profile answers. No names, codes or webcam data.
- **Regeneration (step 1).** On a verifier failure the second try is told what was wrong. Tokens and latency are summed over both tries.
- **Prompt change (step 1).** The `challenge` action now says "if a NEXT PROBLEM is given", so the last problem does not invent a next one.

## Learner API additions and choices (step 2)

Endpoints beyond Table 4.30:

- `POST /participants/check-code`: checks the study code on the Join screen, before consent.
- `POST /sessions/{id}/webcam/off`: the one-click off switch. Turns after it have no webcam signal (`c` missing).

Other choices:

- **Stages** (`GET /participants/me`): lesson → pretest → session → posttest → survey → waiting → delayed → done.
- **When the delayed test opens:** `DELAYED_DAYS` after session 1 is completed (the questionnaire is submitted, `participants.session1_completed_at`).
- **Resuming:** `POST /sessions` resumes the open session after a page reload. Only one tutoring session per participant.
- **Leaving early:** a session left open past `SESSION_MINUTES` is closed the next time the participant's stage is checked.
- **Feedback on tests:** the learner never sees their test score or their condition. The pre-test response only says it was submitted.
- **Assignment:** stratum = `low` if pre-test score ≤ `PRETEST_CUT`, else `high`. Within a stratum, the participant gets the condition with the fewest participants so far (ties broken at random).
- **Test answers:** each test attempt stores, per item, the answer and whether it was correct, in `test_attempts.answers`.
- **Questionnaire:** all SUS, UES-SF and trust/privacy items are required (1–5). Open questions are optional; blank answers are not stored.
- **Withdrawal:** the learner withdraws with their own code, or the researcher removes a participant with a login. A collaborator cannot.
- **Participant codes:** 8 characters from an alphabet without 0/O and 1/I.
- **Webcam windows:** at most 60 s long. Refused if the participant did not consent or switched the webcam off.

## Admin API choices (step 3)

- **Policy versions.** A version can be activated only after it is frozen, and activating one deactivates the others. Without an active version the tutor uses the built-in defaults (weights 0.3/0.3/0.3/0.1, thresholds 0.3/0.6) and logs `policy_version_id = NULL`. The step 4 seed creates a frozen, active default version so every decision has a version.
- **Replay.** Re-runs each session's logged signals with the adaptive policy of the chosen version and compares the result with the logged decision on support level, mode and action.
  - By default only adaptive-condition sessions are replayed. Other conditions can be included; for them the result is a counterfactual ("what adaptive would have done").
  - A `why_cap` turn is compared as `ask_why`, the policy's own output.
  - `drop_webcam` sets `c` to missing on every turn.
- **Review sample.** `POST /admin/decisions/sample` adds N random decisions (all conditions) that are not yet in the sample.
  - Raters see the decisions in a fixed shuffled order (hash of the decision ID), so the order does not follow participant order.
  - Raters see the problem and reference, the earlier turns on that problem, the learner turn, the signals (e, h, t, c, S, suggested level, behaviour, consecutive errors, self-report, reasoning level), the mode and action, and the tutor reply.
  - Hidden from raters: condition, participant/session IDs, support level, reason and policy version. The last three can give the condition away (socratic is always "guided", direct always "explain", fixed conditions log reason "fixed").
- **Ratings.** One per rater per decision; resubmitting replaces it. The overall rating is `appropriate`, `partly_appropriate` or `not_appropriate`. Each of the three criteria is `yes`, `partly` or `no`. The criterion wording in `content.RATING_CRITERIA` is a placeholder until it is pasted from Section 3.3.
- **Kappa.** Cohen's kappa and percent agreement for every pair of raters, over the decisions both rated: overall rating and each criterion separately.
- **Overview.** Per condition: joined, pre-test done, session 1 completed, delayed test done, delayed test due, delayed test overdue. Attrition = completed session 1 but the delayed test is more than 3 days overdue (`ATTRITION_GRACE_DAYS`).
- **Export.** One CSV per table except `users` (emails and password hashes). Ratings show the rater as `role#id`. Also `scores.csv`: one row per participant with condition, stratum, form order and pre/post/delayed scores, for `analysis/retention.py`.
- **Problem editor.** On create and update, a tutoring problem or write item must include strings that should match and strings that should not, and the reference must pass all of them. For predict items the answer key is computed from the pattern. Delete only deactivates.

## Setup and LLM settings (step 4)

- **Seeding.** Runs on every start when `SEED_ON_STARTUP=1`, or by hand with `python -m app.seed`. It is idempotent.
  - It adds missing problems and test items (by key).
  - If no policy version exists, it creates version 1: the Section 3.3 default (weights 0.3/0.3/0.3/0.1, thresholds 0.3/0.6), frozen and active.
  - It creates or updates the researcher and collaborator logins from env vars.
- **Startup check.** On a non-SQLite database the app refuses to start with a JWT secret shorter than 32 characters. It warns when the LLM provider is `mock` or the API key is empty.
- **LLM generation settings** (for the "fixed model and settings" description in the report):
  - The model ID returned by the provider is logged on every decision, so any change of model would show in the data.
  - Anthropic: current Claude models reject `temperature`, so it is not sent unless `LLM_TEMPERATURE` is set. `output_config.effort` is sent (default `low`). The logged temperature for these turns is empty.
  - OpenAI and Gemini: temperature 0.2 by default.
  - `max_tokens` defaults to 1024 because thinking models count their thinking toward it. Reply length is controlled by the prompt (under 90 words).
  - Reasoning scoring uses the same limit.
- **Refusals.** If the model declines a request (Anthropic `stop_reason: "refusal"`), the turn is treated as a failed generation: one regeneration, then the pre-written fallback, flagged.
  - Anthropic's server-side model fallback is deliberately **not** enabled, because it would answer with a different model and break the fixed-model rule.

## Learner screens (step 5)

- **Routing.** Hash routing (`#/study`), so Vercel needs no rewrite rules.
  - One page, `#/study`, asks the backend for the participant's stage and shows that screen: pre-test, session, post-test, questionnaire, waiting, delayed test or done.
  - Reloading the page, or coming back with the code a week later, lands on the right step.
- **One composer.** The tutoring screen has a pattern box and a "reasoning or reply" box.
  - A pattern (with optional reasoning) is sent as an `attempt`.
  - Text alone is sent as a `reply`.
  - Ctrl+Enter sends.
- **Check-in.** "I'm stuck / I'm fine" appears only when the backend says one is due (every `CHECKIN_EVERY` attempt/reply/hint turns). There is no always-on "I'm stuck" button.
- **Skip and end.** "Next problem" (skip) and "End session" both ask for confirmation inline, not in a browser dialog.
- **Timer.** A countdown shows the session time left. At zero the session is ended and the learner moves to the post-test.
- **Webcam indicator.** Shows whether the webcam is on, with a one-click "Turn off". The capture itself comes in step 7.
- **Resuming a session.** After a page reload, only the latest tutor message is shown again, not the full chat history.
- **Tests.** No score is shown. Submitting with unanswered questions shows a warning first; pressing Submit again submits anyway.
- **Questionnaire.** Every 1–5 item must be answered; missing ones are marked in red. Open questions are optional.
- **Drafts.** Test answers and questionnaire answers are kept in the browser's session storage, so they survive a reload of that tab.
- **Participant code.** Kept in the browser's local storage as a convenience. The learner is told to write it down, and can enter it on `#/return`.
- **Study wording.** The information sheet, consent statements and profile options are in `frontend/src/learner/studyText.js`. They are a draft to be replaced with the ethics-approved text; contact and ethics lines are `[bracketed]` placeholders.

## Researcher screens (step 6)

No schema changes. Design and behaviour notes for the report:

- **Location:** the researcher area is at `#/admin` on the same frontend. Login is email + password (bcrypt, JWT). The token lives in `sessionStorage`, so it is gone when the tab closes; any 401 logs the user out.
- **Roles:** the researcher sees Overview, Problems, Policies and Decision review. The pedagogy collaborator sees only Decision review; other routes redirect there.
- **Overview:** totals, the funnel per condition (joined → pre-test → session 1 → delayed open/overdue/done), attrition (delayed test open longer than the grace period without being taken), current stage counts, and the export download. The export excludes the `users` table.
- **Problems:** tutoring problems and test items (forms A–C) can be created, edited and deactivated (soft delete). Every save is validated by the backend: the reference solution must pass its own test strings, which must include both matching and non-matching strings. For predict items the answer key is computed from the pattern. The screen warns that editing tutoring problems during data collection changes the study.
- **Policies:** create a draft version (from an existing one), freeze it (irreversible), and activate it (frozen only; one active version; inline confirmation). The replay runs a version over the logged signals of chosen conditions, with an option to drop the webcam signal, and reports the share of decisions that would change plus examples. Nothing is saved. The policy engine itself is not editable from the UI.
- **Decision review:** the researcher draws the review sample (size, optional seed for reproducibility). Each rater sees one decision at a time in a fixed shuffled order with the problem, the last 10 turns, the signals, the tutor's mode/move and reply, but not the condition, support level, policy version or IDs. Ratings: overall (appropriate / partly / not) plus each Section 3.3 criterion (yes / partly / no) and an optional comment; resubmitting replaces the earlier rating. The researcher sees Cohen's kappa and percent agreement per rater pair, overall and per criterion.
- **Backend tweaks made for the UI:** CORS now exposes `Content-Disposition` (so the export filename is readable cross-origin); the "reference solution fails its tests" message now lists the failing strings readably.

## Webcam module (step 7)

No schema changes. Design and behaviour notes for the report:

- **Dependency:** `@mediapipe/tasks-vision` 1.2.3 (pinned exactly; the Python scripts pin `mediapipe==1.2.3` so the browser and training run the same face model code). It loads as a separate chunk only when the webcam is used. The WASM runtime and `face_landmarker.task` are served from the study site (`public/mediapipe/`), so participants' browsers do not contact a CDN.
- **Pipeline:** Face Landmarker (VIDEO mode, 1 face, blendshapes + facial transformation matrix) at 5 fps. Every 10 s the frames are reduced to 48 features (mean and population std of 19 blendshapes; mean, std and mean absolute value of head pitch/yaw/roll; face-present ratio). A logistic regression from `/webcam_model.json` (shared standardisation, separate confusion and disengagement coefficients) gives two probabilities. Only `confusion_prob`, `disengaged_prob` and `face_ratio` are POSTed with the window's start and end times.
- **Privacy:** frames go straight from the camera into MediaPipe in the tab and are discarded. They are never drawn on a canvas, stored or uploaded. The camera stops the moment the learner clicks "Turn off", without waiting for the server.
- **Untrained model:** while `webcam_model.json` is missing, marked `untrained`, built on another feature spec version, or has features in a different order, the camera is **not opened** and nothing is sent. The learner sees "Webcam not in use", and `c` stays missing for every turn.
- **Too little face:** if fewer than 10 of the window's frames contain a face, no features are computed and the window carries `face_ratio` only (probabilities null), so it does not contribute to `c`.
- **Camera failure or denied permission:** the session continues, the learner sees "Webcam unavailable", and the session's `webcam_enabled` is set to false (later turns have no `c`).
- **Shared feature definition:** `ml/feature_spec.json` is read by both `frontend/src/webcam/features.js` and `ml/features.py`. Both are tested against the same fixture (`ml/parity_fixture.json`, synthetic frames with known head angles) and agree to 1e-9. The real-image matrix layout check is in `ml/check_parity.md`, with a table to record the result.
- **Head pose convention:** R = Rz(roll)·Ry(yaw)·Rx(pitch); pitch = atan2(R21, R22), yaw = asin(−R20), roll = atan2(R10, R00), in degrees. The JS matrix is read as column-major (MediaPipe's default), and the browser logs a warning if a frame suggests otherwise.
- **Consent wording:** the profile page and the information sheet draft now say that the estimate covers looking confused *or distracted* and how much of the time the face was in view (three numbers per 10 s), matching what is actually sent. Update the ethics text to match.

## Improvements to steps 1-7

No schema changes.

- **Resume keeps the conversation:** `POST /sessions` on an unfinished session now also returns `history` (tutor and learner messages in order, attempt feedback recomputed, "Problem n of N" lines). Before, a reload showed only the last tutor message. No answer keys are included.
- **One turn at a time per session:** a second turn sent while one is still being answered gets 409 "the previous message is still being answered", and the tutor screen no longer sends two turns on a double click. This stops duplicate turn numbers in the log. The guard is per server process, so run the backend with one worker (the default).
- **Wider labelling check (FR7-7):** the reply verifier now also rejects phrasings such as "you seem confused", "you're having trouble with", "you haven't understood", "you misunderstood" and "your confusion". A rejected draft is regenerated once, then replaced by the fixed fallback, as before.

## Improvements to steps 1-7, round 2

**Schema change:** `participants.seq` is now **unique**. New databases get it automatically. An existing database (e.g. on Neon) needs:

    DROP INDEX ix_participants_seq;
    CREATE UNIQUE INDEX ix_participants_seq ON participants (seq);

(If two participants already share a seq, fix that first.) Joining retries with the next number when two people join at the same moment, so two participants can no longer get the same sequence number and so the same test-form order.

- **Test strings strengthened (content):** a new check (`tests/test_content.py::test_tests_reject_near_miss_patterns`) generates near-miss versions of every reference solution (a member dropped from a class, a range one character short or long, a looser or tighter quantifier, a missing anchor, an unescaped dot) and requires the test strings to reject each one. Strings were added to P01, P02, P03, P06, P07, P08, P10, P11, P12 and to write items 1 and 7 in all three test forms (one string each per form, so the forms stay parallel). No prompts or reference solutions changed. Exempt: `{n}` versus `{n,}` with nothing after the run (P03, item 3), which find exactly the same strings with `re.search`.
  - Example: `[aei]` used to pass P01 ("any vowel"); it now fails on "dog" and "sun".
  - Existing databases keep their old test strings; `python -m app.seed --update-tests` replaces them with the ones in `content.py`. It is never run automatically, because it overwrites edits made on the researcher screen and changes scoring if participants have already started.
  - In the report, the tutoring and test items now have more hidden test strings than before; update any table that lists them or their counts.
- **Leak check without backticks (FR7-3):** in ask mode the verifier now also tests pattern-like words outside backticks (single words and pairs of neighbouring words, with surrounding punctuation stripped, only if they contain a regex metacharacter). A working pattern written as plain text is now caught. The learner's own patterns may still be quoted back.
- **Check-in survives a reload:** `POST /sessions` (resume) now returns `checkin_due`, using the same rule as the turn response.

## Frontend redesign: Klass

No schema or API changes. The interface is now called **Klass** and follows `frontend/DESIGN_SYSTEM.md` (Sage & Linen palette, Newsreader / Geist / JetBrains Mono, Lucide icons). It is identical in all three conditions.

- **New dependencies (frontend):** `lucide-react` 1.76.0 (icons), `@fontsource-variable/newsreader`, `@fontsource-variable/geist` and `@fontsource-variable/jetbrains-mono` 5.3.0 (fonts bundled with the site, so no font CDN is contacted).
- **Unchanged behaviour:** all API calls and payloads, the study flow and stage routing, test items and scoring, the tutor turn logic (timestamps, double-send guard, resume, check-ins, skip, end, timer), webcam handling, researcher roles and every admin action.
- **Participant-facing wording that is new** (check against the ethics application if it quotes screens):
  - Browser tab and top bar: "Klass" (was "Regex Tutor Study"). The study title on the entry page is unchanged.
  - Entry page: "Start the study" and a four-step outline drawn from the information sheet (a short test; work through problems with the tutor, about 25 minutes; another short test and a questionnaire; one more short test 7 days later).
  - Joining: a step indicator (Information, About you, Your code); "Please read this before you decide to take part."; "Answer every question to continue."; the webcam question is marked "Optional"; a Copy button next to the participant code.
  - Tests: "Test 1 of 3" (2, 3) above the title; a progress bar ("n of 8 answered"); "You will not see your score. Answers are saved in this browser until you submit."
  - Questionnaire: a progress bar; the open questions are marked "Optional".
  - Withdrawal: the deleted data is listed as four items (test answers; tutoring session and messages; questionnaire answers; webcam estimates); a "Keep taking part" link.
  - Tutor: the learner's hint, skip and check-in turns are shown as short notes; the timer turns amber in the last two minutes.
- **Accessibility adjustments to the spec palette** are listed in `DESIGN_SYSTEM.md` (darker secondary text, primary button fill, warning text and input borders, to meet WCAG AA).

## Introductory lesson

A short fixed lesson before the pre-test, because the learners have not studied regular expressions. A pre-test without it would give scores close to zero: a poor baseline, with nothing to balance the conditions on. The lesson is static text, identical for everyone: no LLM call, and nobody has a condition yet when they read it. The condition is still assigned after the pre-test.

- **Meaning of the scores:** the pre-test now measures what a learner knows after the lesson. Gains from pre-test to post-test and to the delayed test therefore exclude what the lesson itself taught.
- **Stage:** `lesson`, so the flow is lesson → pretest → session → posttest → survey → waiting → delayed → done. A participant who has taken the pre-test or has a tutoring session is never sent back to it.
- **Column:** `participants.lesson_completed_at` (nullable, timezone-aware). Set once; later calls do not change it. It is in `participants.csv` in the export. Time on the lesson is approximately `lesson_completed_at` − `consented_at`. This includes the time on the participant code page and any time the learner was away.
- **Existing databases:** the column is added at startup if it is missing (SQLite and PostgreSQL). No manual step, and no rows change.
- **Endpoint:** `POST /lesson/complete` (`X-Participant` header) returns the current stage. `GET /tests/pre`, `POST /tests/pre/attempts` and `POST /sessions` return 409 until the lesson is completed. `POST /participants` returns stage `lesson`.
- **Timing and webcam:** the tutoring session row is created only after the lesson and the pre-test, so the 25-minute timer, the response-time signal and the webcam all start after them.
- **Screen:** `frontend/src/learner/Lesson.jsx`. Six sections (what a regex is, character classes, quantifiers, anchors, groups, escaping), each with a table of examples, and one button, "Continue to the first test". There is no minimum reading time and no link back to the lesson from the test.
- **Wording for review:** the text is in `frontend/src/learner/lessonText.js` and the examples in `lessonExamples.json`. The examples avoid the shapes of the test items, because the pre-test follows directly. A test checks every example with `re.search`, and that no pattern or string is reused from the tutoring problems or test forms.
- **Participant-facing wording that changed:** the entry page outline starts with "Read a short lesson (About 5 minutes)", the participant code page button is "Start with a short lesson", and "What is this study about?" in the information sheet puts the lesson first. Update the ethics text to match.
- **Researcher screens:** "Lesson" is the first stage in the overview chart and the participant list.

## Klass: the revised design (report of Academic Project 1, final version)

Everything above describes the earlier three-condition design. Its code, tests and records are kept.

### Where the report leaves room, and what the code does

| Report | Question | Decision in the code |
|---|---|---|
| Algorithm 4.2 and Table 4.47 | The algorithm uses guess 0.60 whenever help was used, but the worked example (0.146 to 0.119) needs 0.20 for a wrong answer | 0.60 applies to correct answers only, which is also the reason given in Section 3.4. **Correct the algorithm in the report** |
| Section 3.4 | From which estimate is a skill "ready"? | 0.80, stored with the policy version |
| Table 3.2 | What counts as targeted help, so that a repeated misconception becomes a returned one? | A specific hint, a targeted explanation or a worked example. A targeted question does not count, otherwise "repeated" could never occur |
| Table 4.47, step 2 | Response time needs earlier turns to compare with | One earlier turn is enough in Klass (two in the old design) |
| FR4-1 | Is a pattern that cannot run a wrong answer? | No. It is reported, and it changes neither score nor learner model. A pattern that runs too long is wrong (FR4-3) |
| FR8-4 | May an explanation show a working pattern? | Never, stricter than the report. Every reply is checked against the test strings |
| Section 3.6.3 | Diagnosis in the struggle-only version | Computed and stored for the analysis, then dropped before the policy chooses. No prompt, reply or mark can contain it |
| FR9-1 | What happens after a failed check question? | The result is stored, mastery falls, the misconception stays open and the next problem follows |
| Study plan | Length of practice | `SKILL_MINUTES=10` for each skill, plus 5 minutes to finish an open check question. **An assumption to confirm in the pilot** |
| FR14-1 | How are the six allocations balanced? | Complete random blocks of six, given out when the first test is submitted. A withdrawal frees its place |
| FR2-6 | What may the progress page show in the study? | No suggestions and no list of ideas, because both would reveal the diagnosis |
| FR3-4 | "I'm fine" after the question every three turns | Recorded, no reply, not used as a signal |
| Trust items | The item about the webcam setting | Not asked in Klass. The other items keep their numbers |

### Corrections the report itself needs

- Table 4.51 links use cases to requirement numbers of an earlier numbering. For example UC-6 Diagnose Answer points to
  Module 3 and 4, while diagnosis is Module 5.
- The status columns of Tables 4.1 to 4.17 are out of date. `chapter5-status.md` has the current ones.

### Engineering choices

- The answer and everything that follows from it are saved before the language model is called. Before this change one
  slow reply locked SQLite for every learner. If the server stops during a reply, only the reply is missing.
- Failed logins: five in 15 minutes lock the address for that time. The count is in memory, so it suits one server process.
- Export: a fixed list of columns. Cells that start like a formula get a leading `'`.
- Study 1: an engine answer of "unknown" on a labelled answer counts as a miss. Study 2: kappa has linear weights.

### Consistency review, 30 December 2026

Changed, because the report is explicit:

- **Lesson order (FR2-6).** The server accepted a later lesson before an earlier one was finished, although the page did not
  offer it. In study mode it now answers 409. Class use is unchanged. Test:
  `test_lessons_follow_the_fixed_order_in_the_study_only`.
- **Participant code.** While someone registers, the code of an earlier learner in the same browser is not shown anywhere,
  and it is no longer filled in on the withdrawal page.

**Not changed. Each needs a decision by the author:**

| # | Report | Software | Decision needed |
|---|---|---|---|
| 1 | Section 3.6.2: each turn is replayed twice, "the replay stops at the decision", and reviewers rate the two *decisions* | The replay goes on to the language model. Reviewers read and rate the *reply text*, next to a correct answer. They never see the action, level or target. The page is called "Rate interventions" | Rate decisions, replies, or both? Rating replies also measures the wording of the model. Either the report or the screen has to change before Study 2 |
| 2 | Table 3.4: about 100 turns across learners and skills, with unknown diagnoses among them | A plain random sample | Stratify the sample? |
| 3 | Section 3.6.2: results for each reviewer | The report page averages the reviewers | Report them separately? |
| 4 | Section 3.6.3: both versions share a **hint limit** | There is no hint limit in either version, so the versions are equal in this | Set a number, or remove the words from the report |
| 5 | Not stated | "End practice" closes a skill for good in the study, also after one minute or during a check question | Keep, or ask for a minimum? State how such skills are analysed |
| 6 | Not stated | A skipped problem is recorded, but does not appear in the learner's progress and is not an attempt | State how skips are analysed |
| 7 | Class view for lecturers | Counts and the Study 1 and 2 samples mix study participants and class learners | Should the class view leave out study participants? |
| 8 | Reviewers are blind | Rating screens hide version, engine result and learner. A *researcher* account can also open the decision inspector | Let only collaborators rate, or state the limitation |

Checked and in order: 207 recorded decisions of the struggle-only version contained no targeted action, target or mark.
Nothing sent to a learner names the version. Study progress has no list of ideas. Practice, tests and lessons open only at
their stage. Hints are refused during a check question. Lecturers and collaborators get 403 for participants, decisions,
export and study reports.

### Design choices that touch the study

- The tutor panel names a reply "A question", "A hint" or "An explanation". The name comes from the visible words and the
  learner's own request only. A worked example is called "An explanation", because its own name would show the version.
- The four lessons have new controls ("Change it and watch"). They are the same for everybody and come before allocation.
  They do make the lesson richer than the one described in the report: mention them, and pilot the lesson time.
- The skill map no longer shows "Not started" beside "Lesson read" or "Practice started", or "Practising" beside "Practice
  finished, none solved". Only the label changed, in class and study mode, and it is the same for both versions of the tutor.
- The public entry page explains no symbol and has no pattern to try, so nobody is taught before the first lesson.
- The consent statement says "information above". On wide screens the information is now beside it. The wording was left
  for the author, because it is ethics text.

## Klass as a general platform

Klass is now presented and built as a platform. Regular expressions is its first course, and the only one. The policy, the
learner model, the diagnosis engine, the database and the study flow did not change. A test holds the exact prompts and
fixed texts of the tutor from before this work: they come out the same.

### What the report has to say differently

| Report | Now | Change to make |
|---|---|---|
| Section 4.5: the course module "provides two functions, check(answer, problem) and diagnose(answer, problem)" | Those two were not enough. A course also gives its wording for the prompts and fixed texts, the check that a reply does not reveal an answer, the clean-up of an answer, the text of a result, the prompts for scoring reasoning and for labelling in Study 1, and typical wrong answers for the problem editor (`backend/app/course/base.py`). On the screens it gives the answer editor, examples, marks, previews and lesson controls (`frontend/src/courses/`) | Describe the wider interface, on the server and on the screens |
| Section 4.5: "This is a design aim and has not been tested". Extensibility requirement: "Design review; not tested in this project" | An automatic test runs a very small second course (adding whole numbers) through lesson, wrong answer, diagnosis, tutor reply, check question and progress, with the regular expressions course removed | "The server part was tested with a small artificial course. Teaching another subject was not tested." The test uses the offline model, covers no screens and says nothing about learning, or about how hard a diagnosis engine for another subject would be |
| Section 4.5: only a new course module is needed | True for the engine. A real course also needs its own screens in `frontend/src/courses/` and one line in each of the two lists of courses | Name both parts |
| Section 6.3: "add a second course to test whether the design carries over to another subject" | Still future work | Keep |
| Table 4.50, interface screens | New: Course catalogue (learner with a class code; courses with their skills, link to the skill map). New: a separate address for study invitations | Add both. The catalogue is not part of the study |

### Choices that touch the study

- **Send study participants to `/#/join`, not to the front page.** The front page now says that Klass looks for the
  misconception and adapts its help. That describes only one of the two versions in the study, so it could change what
  participants expect. `/#/join` keeps the wording from before. Study codes still work on the front page, so the
  invitation has to carry the right link.
- The front page says "looks for", not "finds": the diagnosis can be unknown, and it can be wrong.
- Study participants never see the catalogue, and the server refuses them any course except regular expressions. The
  stages, the allocation of the two versions and the order of the skills use the skills of that course only.
- The information sheet, the consent statements, the question about earlier experience, the tests and the reminder not to
  practise still name regular expressions. People with a class code are asked the same question about experience.
- The information for class learners no longer names a subject: "Your answers" instead of "Your patterns".
- The replies of the offline demonstration model lost the word "pattern", so that they fit any course. It is never used
  with participants.
