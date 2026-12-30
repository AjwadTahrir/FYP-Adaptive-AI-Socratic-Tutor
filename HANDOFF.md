> Historical: the build prompt of the first, three-condition version. For the current state read `README.md` and `DEVELOPMENT_PROGRESS.md`.

# Handoff prompt for Claude Code

Paste everything below the line into Claude Code, from inside the unzipped `socratic-tutor/` folder.

---

You are continuing the build of my Final Year Project (Universiti Malaya, WIA3002/WIA3003): an **Adaptive Socratic AI Tutor** for learning **regular expressions**. Each tutor turn, an explicit policy decides whether the tutor **asks** a Socratic question or **explains**. The LLM only writes the reply in the mode the policy chose. It never chooses the mode. This is a research system, so every decision must be logged, inspectable and replayable.

The study compares three conditions, between-subjects, 30 participants (10 each):
- **adaptive**: the policy decides
- **socratic**: always asks
- **direct**: always explains / gives the answer

The primary outcome is retained gain: pre-test to a delayed test 7 days later.

## Stack

| Part | Choice |
| --- | --- |
| Backend | FastAPI (Python 3.11+), SQLAlchemy 2.0 |
| Database | PostgreSQL in production (Neon). SQLite fallback for local dev via `DATABASE_URL` |
| Frontend | React + Vite, plain JS/JSX, minimal dependencies, simple custom routing is fine |
| Webcam | MediaPipe Face Landmarker (`@mediapipe/tasks-vision`) in the browser, plus a logistic regression whose weights are loaded from a JSON file |
| LLM | One provider/model/settings fixed for the whole study. Providers: `anthropic`, `openai`, `gemini`, and `mock` for offline dev |
| Hosting | Vercel (frontend), Render (backend), Neon (database) |

## What already exists (written in a previous session)

### Tested: 28 pytest tests pass

- **`backend/app/policy/engine.py`**: the decision policy. Don't change its behaviour without asking me.
  - `struggle_score`, `decide`, `classify_behaviour`, `replay`
  - `PolicyConfig`, `PolicyState`, `TurnSignals`
- **`backend/app/policy/signals.py`**: `errors_norm`, `hints_norm`, `rt_norm`, `webcam_conf`, `consecutive_errors`.
- **`backend/app/checker.py`**: regex answer checking against hidden test strings.
  - Times out via the `regex` package, or a killable subprocess as fallback.
  - Correctness level 1–4.
- **`backend/app/content.py`**:
  - 12 tutoring problems
  - 3 parallel test forms (A/B/C × 8 items: write-a-pattern and predict-the-matches)
  - Latin-square form orders, SUS items, trust/privacy items, open questions
  - UES-SF placeholders. I'll paste the real items myself.
- **`backend/app/stats.py`**: Cohen's kappa, balanced condition choice.
- **`backend/tests/`**: tests for all of the above. Run with `cd backend && python -m pytest -q`.

### Written but never run: review, fix and test these

- **`backend/app/config.py`**: env settings. No pydantic-settings; optional python-dotenv.
- **`backend/app/db.py`**: engine, `SessionLocal`, `Base`, `get_db`. Rewrites postgres URLs to `postgresql+psycopg://`.
- **`backend/app/models.py`**: all 12 tables.
- **`backend/app/auth.py`**:
  - bcrypt + PyJWT logins for the researcher and collaborator
  - learners identified by their participant code in the `X-Participant` header
- **`backend/app/llm/prompts.py`**:
  - persona prompt (Persona, Goal, Context, Source, Expectations)
  - action instructions
  - reasoning-scoring prompt with the rubric
- **`backend/app/llm/verify.py`**: reply checks.
  - No labelling the learner.
  - No answer leak in ask mode. Learner's own patterns may be quoted back.
  - Any `<solution>` in explain mode must pass the tests.
  - Also `parse_score`.
- **`backend/app/llm/client.py`**: async httpx calls to the three providers, plus the `mock` provider. Returns model, tokens, latency.

## The policy (report Section 3.3). Already implemented; keep everything consistent with it

### Signals

| Signal | Definition |
| --- | --- |
| `e` | Incorrect attempts in the last 5 learner turns, capped at 3, divided by 3 |
| `h` | Hint requests in the last 5 learner turns, capped at 3, divided by 3 |
| `t` | `min(1, max(0, (r − 1)/2))`, where `r` = response time ÷ the learner's running median. Missing until 2 earlier times exist |
| `c` | Mean webcam confusion probability over the 10-second windows that overlap the turn (client epoch ms). Missing if webcam is off |

### Score

`S` = weighted average of the available signals. Missing signals are dropped and the remaining weights rescaled. The webcam share is capped at 0.1.

- Start weights: e 0.3, h 0.3, t 0.3, c 0.1
- Thresholds: lower 0.3, upper 0.6

### Stage 1 (adaptive only): support level

- **Override:** a stuck check-in, or 2 consecutive incorrect attempts on the problem, goes to `explain` at once.
- **Otherwise:** `S` < lower gives `independent`, `S` > upper gives `explain`, anything else gives `guided`.
- **Two-turn rule:** the level changes only if the same new level is suggested on 2 consecutive turns.
- **New problem:** each new problem resets to `guided`.

### Stage 2: action

The action comes from the behaviour (rows of Table 3.2). At the explain level, the action is `explain_then_check`, or `explain_why_it_works` if the answer was correct.

| Behaviour | Ask-mode action |
| --- | --- |
| correct_reasoned | challenge (move to next harder problem) |
| correct_unreasoned | ask_why |
| incorrect_first | guiding_question |
| hint_request | give_hint |
| repeated_hints | simplify_or_worked_step |
| short_reply | simpler_question |
| slow_response | offer_hint |
| discussing | guiding_question |

### Fixed conditions

- **socratic:** always ask (stuck gives `simpler_question`).
- **direct:** `direct_answer`, or `explain_why_it_works` if correct.

The struggle score is still computed and logged in every condition.

## What to build next, in this order. Stop after each step so I can run it

### 1. Tutor turn service (`backend/app/services/tutor.py`), following report Section 4.7

1. **Receive the learner turn.** Kinds:
   - `attempt`: pattern plus optional explanation
   - `reply`: text only
   - `hint`
   - `checkin` (stuck/fine). A "fine" check-in is logged with no tutor reply.
   - `skip`
2. **Check correctness and score reasoning.**
   - Check the pattern with `checker.check_pattern`.
   - Score reasoning with the LLM scoring prompt. No explanation means level 1. Scoring failure falls back to a word-count heuristic.
   - A `reply` carries over the correctness of the last attempt on that problem.
3. **Run the policy.**
   - Build signals from the session history and the webcam windows.
   - `classify_behaviour`, then `decide` with the active policy version.
   - Save the policy state (`policy_level`/`policy_pending`) on the session.
4. **Handle progression.**
   - Advance to the next problem (by `sort_order`) after `challenge`, after `explain_why_it_works`, or after a correct answer in the direct condition.
   - If `ask_why` was already asked once on this problem, advance instead of asking again (log `reason="why_cap"`).
   - Session ends when the problems run out or `SESSION_MINUTES` passes.
5. **Generate and verify the reply.**
   - Generate with `prompts.tutor_messages`.
   - Verify with `verify.problems_with`.
   - Regenerate once on failure. If it fails twice, use a pre-written fallback for that action and flag the turn (FR7-5).
   - Display with `verify.for_display`.
6. **Save one linked record per turn:**
   - learner turn + signals row + tutor reply turn
   - decision row: policy version, suggested and support level, mode, action, reason, model, temperature, tokens, latency, generation status/issues
7. **Return:**
   - the tutor message
   - the current (or next) problem, without answer keys
   - "x of y tests passed" (same feedback in all conditions)
   - `checkin_due` (every `CHECKIN_EVERY` learner turns)
   - `session_over`

### 2. Learner API (report Table 4.30)

- **`POST /participants`**
  - Checks the study code, consent, profile (year, prior experience, learning preference) and webcam choice.
  - Creates a random pseudonymous code shown to the learner.
  - Assigns the form order by sequence number.
- **`GET /participants/me`:** current stage, and when the delayed test opens.
- **`DELETE /participants/{id}`:** withdraw. Delete every linked row explicitly, so it works on both SQLite and Postgres.
- **`GET /tests/{type}`:** items for the participant's form, **without answer keys**.
- **`POST /tests/{type}/attempts`**
  - Scores the test.
  - After the **pre**-test, assigns the condition, stratified by pre-test score (cut `PRETEST_CUT`).
  - The delayed test is refused before `DELAYED_DAYS` days (FR2-6).
- **`POST /sessions`:** requires the pre-test. Sends a fixed opening message plus the first problem, identical across conditions.
- **`POST /sessions/{id}/turns`**, **`POST /sessions/{id}/webcam`** (one 10-second window: confusion, disengaged, face ratio), **`POST /sessions/{id}/end`**
- **`GET /surveys/items`**, **`POST /surveys`:** SUS, UES-SF, trust/privacy, open questions. Marks session 1 complete.
- **Rule:** test scores must never reach the policy (FR2-7).

### 3. Admin API

- **Auth:** `POST /auth/login`. Researcher can use everything. Collaborator can use only the review endpoints.
- **`GET /admin/overview`:** participants per condition, completed sessions, delayed tests due, attrition.
- **`GET/POST/PUT /admin/problems`:** delete is a soft-deactivate.
- **Policies:**
  - `GET/POST /admin/policies`, plus freeze and activate.
  - `POST /admin/policies/{id}/replay`: re-run logged signals with `engine.replay`. Option to drop the webcam. Reports how many decisions change.
- **Decision review:**
  - `POST /admin/decisions/sample` draws N (default 100) into the review sample.
  - `GET /admin/decisions/sample` returns the next unrated decision for this rater, with context and signals, **condition hidden**.
  - `POST /admin/decisions/{id}/ratings`: appropriate / partly / not, plus the 3 criteria and a comment.
  - `GET /admin/ratings/kappa`
- **`GET /admin/export`:** a zip of CSVs, participant IDs only.

### 4. Seed, startup and tests

- **Seed script:** problems and test forms from `content.py`, a default active policy version, and researcher and collaborator accounts from env.
- **App setup:** `main.py` with CORS, routers, and table creation on startup.
- **Tests:** API tests using SQLite and `LLM_PROVIDER=mock`, covering the whole learner flow.
- **Files:** `requirements.txt` and `.env.example`.

### 5. Frontend learner screens (Table 4.31)

1. Join (study code)
2. Information and consent
3. Profile and webcam choice
4. Show the participant code
5. Pre-test
6. Tutoring session
   - Problem panel, chat, pattern box plus "explain your reasoning" box.
   - Hint button, "I'm stuck / I'm fine" check-in, next-problem button.
   - Webcam indicator with a one-click off switch.
   - Sends client timestamps for when the tutor message was shown and when the learner submitted.
7. Post-test
8. Questionnaire
9. Done (code and delayed-test date)

Plus a delayed-test entry by code, and a withdraw link.

### 6. Frontend researcher screens

- Login
- Overview
- Problems editor
- Policy versions: create, freeze, activate, replay results
- Decision review
- Export

### 7. Webcam module (browser only)

- **What it does:** Face Landmarker with blendshapes and the transformation matrix, at about 5 fps. Every 10 s it computes features, applies the logistic regression from `/webcam_model.json`, and POSTs only the probabilities.
- **Privacy:** no frame or image ever leaves the browser.
- **Untrained model:** if the model is missing or marked `untrained`, send nothing.
- **Shared features:** define the features in one shared `feature_spec.json`:
  - mean and std of selected blendshapes
  - head pitch/yaw/roll
  - face-present ratio
- **Matrix layout check:** check the matrix layout in JS against Python on one image (`ml/check_parity.md`).

### 8. ML scripts (`ml/`)

- **`extract_features.py`:** runs MediaPipe on the DAiSEE clips with the **same** feature spec.
- **`train_classifier.py`:**
  - Person-independent split: group by subject ID, so no person is in both train and test.
  - Labels: confused = Confusion ≥ 2; disengaged = Engagement ≤ 1. **Check these and the subject-ID format in the dataset first.**
  - Report AUC with a confidence interval.
  - Export `webcam_model.json` (feature names, mean/std, coefficients, intercept, AUC).

### 9. Analysis, README and deploy

- **`analysis/retention.py`:** retained gain per condition, pairwise Hedges' g with 95% bootstrap CIs, Kruskal-Wallis.
- **README:** local setup (SQLite or Docker Postgres, mock LLM), env vars, deploy to Neon/Render/Vercel.

## Rules

- **Privacy:**
  - Never send names, emails, participant IDs or webcam data to the LLM.
  - Never store frames.
  - Data is pseudonymous, not anonymous.
- **Same in all three conditions:** topic, problems and their order, interface, hint button, LLM model and settings, persona, session length, and test-result feedback. Only the policy differs.
- **No-labelling:** the tutor never says or implies the learner doesn't understand.
- **Keep it simple:** no extra frameworks unless needed. Ask before adding a dependency the plan doesn't mention.
- **Schema changes:** the code adds a few columns beyond the report's Table 4.29 (for example `signals.consecutive_errors`, `behaviour`, `new_problem`; `decisions.suggested_level`, `reason`, `generation_issues`; `webcam_windows.face_ratio`). Keep a list of any schema changes in `docs/report-sync.md`, so I can update the report.
- **Run tests after every step.**
- **Commits:** commit after each step with a clear message.

Start by reading the existing files, running the tests, then begin step 1. Show me a short plan for step 1 before writing it.
