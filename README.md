# Klass

A learning platform that looks for the misconception behind a wrong answer and adapts its help. Regular expressions is
its first course, and the only one so far. Final year project, Universiti Malaya.

The learner sends an answer. The server checks it, finds the smallest repair, names the misconception, updates the
learner model and lets a fixed policy choose the kind of help. A language model only words the reply. Every step is
stored, so every decision can be inspected and replayed.

## Run it

Needs Python 3.12 and Node 20 or later. Two terminals:

```powershell
cd backend
python -m venv .venv                                  # first time only
.venv\Scripts\pip install -r requirements.txt         # first time only
copy .env.example .env                                # first time only, then fill in the logins
.venv\Scripts\python -m uvicorn app.main:app --reload
```

```powershell
cd frontend
npm install                                           # first time only
npm run dev
```

Learners: http://localhost:5173. Study invitations: http://localhost:5173/#/join (see `docs/report-sync.md` for why). Staff: http://localhost:5173/#/admin.
The study code is `STUDY_CODE` (default `REGEX2027`). Set `CLASS_CODE` to let a class use Klass outside the study.
Without a key the tutor uses the offline mock model, which is enough for a demonstration.

On start the server upgrades the database. It first copies an older SQLite file to `tutor.db.before-....bak`.

## See it with synthetic data

```powershell
cd backend
.venv\Scripts\python scripts\demo_data.py demo.db     # 20 made-up learners, always in a new file
$env:DATABASE_URL="sqlite:///./demo.db"; $env:STUDY_CODE="DEMOSTUDY"; $env:CLASS_CODE="DEMOCLASS"
.venv\Scripts\python -m uvicorn app.main:app
```

These numbers mean nothing and must never be reported.

## Check it

```powershell
cd backend;  .venv\Scripts\python -m pytest -q        # one test is skipped without PostgreSQL
cd frontend; npm test; npm run lint; npm run build
cd ml;       .venv\Scripts\python -m pytest -q        # the earlier webcam experiment
```

`backend/scripts/check_postgres.sh` repeats the main scenario on a throwaway PostgreSQL container (needs Docker;
set `PYTHON=.venv/Scripts/python.exe`).

## Add a course

1. Write a subclass of `CourseModule` (`backend/app/course/base.py`) and add it to `COURSES` in `registry.py`. Codes of skills,
   misconceptions and problems must differ from those of every other course. A test checks this.
2. Write its screens (`frontend/src/courses/index.js` lists what is needed) and add them to `COURSES` there.
3. The next start puts its skills and problems into the database, and it appears in the catalogue.

`backend/tests/sums_course.py` is a tiny example. It is for tests only. Do not add it to the registry.

## Where things are

| Path | What |
|---|---|
| `backend/app/course/` | `base.py` says what a course must provide, `registry.py` finds the course of a skill, `regex/` is the course on regular expressions with its diagnosis engine |
| `frontend/src/courses/` | The screens that belong to one course: answer editor, examples, marks, lesson controls |
| `backend/app/learner/` | The learner model: Bayesian Knowledge Tracing and the state of each misconception |
| `backend/app/policy/` | `klass.py` chooses the help; `engine.py` is the earlier three-condition policy |
| `backend/app/services/klass_tutor.py` | One turn from answer to reply |
| `backend/migrations/` | Database versions |
| `frontend/src/learner/`, `frontend/src/admin/` | Learner and staff screens |
| `docs/chapter5-status.md` | Every requirement of the report with its status and evidence |
| `docs/report-sync.md` | Decisions and differences that the report has to pick up |
| `DEVELOPMENT_PROGRESS.md` | State of the work and what is left |
