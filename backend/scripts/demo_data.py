"""Fill an empty database with SYNTHETIC learners, for a demonstration or for looking at the staff screens.

    .venv/Scripts/python.exe scripts/demo_data.py demo.db

Every learner is made up by this script and moves through the real API with the mock language model, so the
logs have the real shape and no meaning: never report these numbers. It only writes to a new file, so it can
never touch study data."""
import os
import random
import sys
from datetime import timedelta
from pathlib import Path

if len(sys.argv) != 2:
    sys.exit(__doc__)
target = Path(sys.argv[1]).resolve()
if target.exists():
    sys.exit(f"{target} already exists. Choose a new file name.")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.update(DATABASE_URL=f"sqlite:///{target.as_posix()}", LLM_PROVIDER="mock", LLM_MODEL="mock",
                  STUDY_CODE="DEMOSTUDY", CLASS_CODE="DEMOCLASS", STUDY_DESIGN="klass", RATE_LIMIT_PER_MIN="100000")
os.environ.setdefault("JWT_SECRET", "demo-only-secret-of-32-characters!")

from fastapi.testclient import TestClient  # noqa: E402

from app.db import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Participant, Problem  # noqa: E402
from app.course.registry import STUDY_COURSE, for_skill, get  # noqa: E402

rng = random.Random(2027)
SKILLS = [s.code for s in get(STUDY_COURSE).skills]
clock = 1_000_000


def main() -> None:
    with TestClient(app) as c:
        with SessionLocal() as db:
            info = {}
            for p in db.query(Problem).filter(Problem.kind.in_(("practice", "check"))):
                wrong = list({r["code"]: r["pattern"] for r in for_skill(p.skill_id).coverage(p.reference_solution, p.answer_key["tests"])
                              if r["rejected"]}.values())      # one wrong pattern for each kind of mistake
                info[p.problem_id] = (p.reference_solution, wrong or ["x"])

        def call(method, path, who=None, body=None):
            r = c.request(method, path, headers={"X-Participant": who} if who else {}, json=body)
            if r.status_code >= 300:
                raise SystemExit(f"{method} {path}: {r.status_code} {r.text}")
            return r.json()

        def turn(who, sid, **body):
            global clock
            start, clock = clock, clock + rng.randint(8, 70) * 1000
            return call("POST", f"/sessions/{sid}/turns", who, {**body, "client_shown_at": start, "client_submitted_at": clock})

        def practise(who, skill, ability):
            s = call("POST", "/sessions", who, {"skill": skill})
            sid = s["session_id"]
            for _ in range(60):
                if s["session_over"]:
                    return
                if s["phase"] == "check":
                    right, wrong = info[call("GET", f"/sessions/{sid}/check", who)["problem"]["problem_id"]]
                    out = call("POST", f"/sessions/{sid}/check", who, {"pattern": right if rng.random() < ability else rng.choice(wrong)})
                    if out.get("session_over"):
                        return
                    s = call("POST", "/sessions", who, {"skill": skill})
                    continue
                right, wrong = info[s["problem"]["problem_id"]]
                if s["solved"]:
                    s = turn(who, sid, kind="reply", message="The group makes the whole word one item.") if rng.random() < .6 else turn(who, sid, kind="skip")
                elif rng.random() < ability * .6:
                    s = turn(who, sid, kind="attempt", pattern=right)
                elif rng.random() < .2:
                    s = turn(who, sid, kind="hint")
                elif rng.random() < .1:
                    s = turn(who, sid, kind="checkin", checkin="stuck")
                else:
                    s = turn(who, sid, kind="attempt", pattern=rng.choice(wrong))

        def join(code):
            return call("POST", "/participants", None, {"study_code": code, "consent": True, "year_of_study": rng.randint(1, 4),
                                                        "prior_experience": rng.choice(["none", "some"])})["participant_id"]

        items = call("GET", "/surveys/items")
        questions = [(i, x["item_no"]) for i in ("SUS", "UES", "TRUST") for x in items[i]]
        for n in range(14):                                   # study: people at every stage
            who, ability = join("DEMOSTUDY"), rng.uniform(.35, .85)
            if n == 13:
                continue
            for s in SKILLS:
                call("POST", "/lesson/complete", who, {"skill": s})
            if n == 12:
                continue
            call("POST", "/tests/pre/attempts", who, {"answers": {}})
            for s in SKILLS[:2 if n == 11 else 4]:
                practise(who, s, ability)
            if n >= 10:
                continue
            call("POST", "/tests/post/attempts", who, {"answers": {}})
            if n == 9:
                continue
            call("POST", "/surveys", who, {"responses": [
                {"instrument": i, "item_no": no, "value": str(rng.randint(2, 5))} for i, no in questions]})
            if n < 6:                                         # the week has passed
                with SessionLocal() as db:
                    p = db.get(Participant, who)
                    p.session1_completed_at -= timedelta(days=8 if n else 20)
                    db.commit()
                if n > 1:
                    call("POST", "/tests/delayed/attempts", who, {"answers": {}})
        for _ in range(6):                                    # class use
            who, ability = join("DEMOCLASS"), rng.uniform(.35, .85)
            for s in rng.sample(SKILLS, 2):
                call("POST", "/lesson/complete", who, {"skill": s})
                practise(who, s, ability)
    print(f"Wrote 20 synthetic learners to {target}")


if __name__ == "__main__":
    main()
