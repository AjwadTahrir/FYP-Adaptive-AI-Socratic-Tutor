"""What the regular expressions tutor sends to the language model, and what it says itself, word for word.

Saved before the course interface was widened. The study depends on these texts, so moving code must not change
them. They are recorded where a text leaves the server, not where it is written, so the test does not care which
module holds it. After an intended change of wording: SAVE_PROMPTS=1 pytest tests/test_saved_prompts.py, then read
the difference in tests/data/saved_prompts.json before committing it."""
import asyncio
import json
import os
from pathlib import Path

from app.config import settings
from app.course.regex import REGEX
from app.llm import client as llm
from app.models import DiagnosisItem, DiagnosisRow, Problem
from app.policy import klass as k
from app.services import klass_tutor, research

SAVED = Path(__file__).parent / "data" / "saved_prompts.json"
WHY = "The group makes the whole word one item, so the quantifier repeats both letters and not only the last one."


def compare(name: str, got) -> None:
    got = json.loads(json.dumps(got, ensure_ascii=False))
    saved = json.loads(SAVED.read_text(encoding="utf-8")) if SAVED.exists() else {}
    if os.getenv("SAVE_PROMPTS") == "1":
        saved[name] = got
        SAVED.write_text(json.dumps(saved, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        return
    assert got == saved[name]


def record(monkeypatch, reply=None) -> list:
    """Keep every request to the model. `reply` replaces the answer; otherwise the mock model answers."""
    calls, real = [], llm.complete

    async def complete(system, messages, *a, **kw):
        calls.append({"system": system, "messages": messages})
        return llm.LLMResult(reply, "test") if reply is not None else await real(system, messages, *a, **kw)
    monkeypatch.setattr(llm, "complete", complete)
    return calls


def _problem(db, key):
    return db.query(Problem).filter_by(key=key).one()


def _generate(db, action, level, target=None, result="4 of 6 test strings behave as the task asks", pattern="^ha{2,}$"):
    m = REGEX.misconception(target) if target else None
    c = k.Choice(None, level, level, action, "", "", target, k.State())
    turns = [{"role": "tutor", "content": "Hello."}, {"role": "user", "content": f"My pattern: `{pattern}`"}]
    return asyncio.run(klass_tutor.generate(_problem(db, "PD1"), turns, c, pattern, result, m, "{2,}" if m else "",
                                            REGEX.general_hints[0], (pattern,)))


def test_every_action(klass, db, monkeypatch):
    calls, codes = record(monkeypatch, "What does this part do?"), [m.code for m in REGEX.misconceptions]
    for action in (k.GUIDING_QUESTION, k.GENERAL_HINT, k.GENERAL_EXPLANATION):
        for level in (k.INDEPENDENT, k.GUIDED, k.EXPLAIN):
            _generate(db, action, level)
    for action in (k.TARGETED_QUESTION, k.SPECIFIC_HINT, k.TARGETED_EXPLANATION, k.WORKED_EXAMPLE):
        for code in codes:
            _generate(db, action, k.GUIDED, code)
    _generate(db, k.GUIDING_QUESTION, k.INDEPENDENT, result=None, pattern=None)
    assert len(calls) == 9 + 4 * 8 + 1
    compare("actions", calls)


def test_refused_drafts_and_fallbacks(klass, db, monkeypatch):
    out = {}
    for name, reply in {"answer in backticks": "Try `^(ha){2,}$`.", "answer without backticks": "Try ^(ha){2,}$ now.",
                        "solution tags": "<solution>^x$</solution>", "own pattern": "Look at `^ha{2,}$` again.",
                        "another pattern": "What does `^a+$` match?", "label": "You are confused about this misconception.",
                        "empty": " ", "long": "word " * 140}.items():
        with monkeypatch.context() as m:
            calls = record(m, reply)
            for action in (k.GUIDING_QUESTION, k.GENERAL_EXPLANATION):
                gen, drafts = _generate(db, action, k.GUIDED)
                out[f"{name}, {action}"] = {"text": gen.text.strip(), "status": gen.status, "issues": [d["issues"] for d in drafts],
                                            "last request": calls[-1]["messages"][-1]["content"]}
    status = {name: v["status"] for name, v in out.items()}
    assert {name.split(",")[0] for name, v in status.items() if v == "ok"} == {"own pattern", "another pattern"}
    assert set(status.values()) == {"ok", "fallback"}
    compare("refused", out)


def test_reasoning_and_labelling_prompts(klass, db, factory, monkeypatch):
    who = klass.join("CLASS1")
    klass.post(who, "/lesson/complete", {"skill": "groups"})
    sid = klass.post(who, "/sessions", {"skill": "groups"})["session_id"]
    klass.turn(who, sid, kind="attempt", pattern="^ha{2,}$")
    calls = record(monkeypatch)
    klass.turn(who, sid, kind="attempt", pattern="^(ha){2,}$", explanation=WHY)
    scoring = [c for c in calls if "reasoning_level" in c["messages"][-1]["content"]]
    assert len(scoring) == 1
    db.add(DiagnosisItem(turn_id=db.query(DiagnosisRow).one().turn_id))
    db.commit()
    calls.clear()
    asyncio.run(research.llm_labels(db))
    assert len(calls) == 1
    compare("scoring and labelling", {"scoring": scoring, "labelling": calls})


def test_what_the_tutor_says_itself(klass, db, monkeypatch):
    """Every fixed sentence and every kind of feedback, in the order of a learner's work."""
    monkeypatch.setattr(settings, "score_reasoning_with_llm", False)
    who, out = klass.join("CLASS1"), []
    for s in ("quantifiers", "groups"):
        klass.post(who, "/lesson/complete", {"skill": s})

    def note(what, r):
        fb = next((i["feedback"] for i in reversed(r.get("items", [])) if i.get("feedback")), r.get("feedback"))
        out.append({"after": what, "tutor": r.get("tutor_message") if what != "hint" else None, "feedback": fb,
                    "error": r.get("detail")})
        return r
    s = klass.post(who, "/sessions", {"skill": "groups"})
    sid = s["session_id"]
    out.append({"opening": s["opening"]})
    note("empty", klass.turn(who, sid, kind="attempt", pattern=" ", status=422))
    note("cannot run", klass.turn(who, sid, kind="attempt", pattern="^(ha"))
    note("wrong", {**klass.turn(who, sid, kind="attempt", pattern="^ha{2,}$"), "tutor_message": None})
    note("hint", klass.turn(who, sid, kind="hint"))
    note("solved after help", klass.turn(who, sid, kind="attempt", pattern="^(ha){2,}$"))
    note("empty check", klass.post(who, f"/sessions/{sid}/check", {"pattern": ""}, 422))
    note("check cannot run", klass.post(who, f"/sessions/{sid}/check", {"pattern": "["}))
    note("check", klass.post(who, f"/sessions/{sid}/check", {"pattern": "^no$"}))
    note("solved alone", klass.turn(who, sid, kind="attempt", pattern="^(cat|dog)$"))
    note("said why", klass.turn(who, sid, kind="reply", message=WHY))
    note("last one skipped", klass.turn(who, sid, kind="skip"))

    sid = klass.post(who, "/sessions", {"skill": "quantifiers"})["session_id"]
    note("skipped", klass.turn(who, sid, kind="skip"))
    note("solved alone with a reason", klass.turn(who, sid, kind="attempt", pattern="^[0-9]{3}$", explanation=WHY))
    db.query(Problem).filter_by(kind="check", skill_id="quantifiers").update({"active": False})
    db.commit()
    klass.turn(who, sid, kind="hint")
    note("solved after help, last problem", klass.turn(who, sid, kind="attempt", pattern="^ho{2,4}t$"))
    sid = klass.post(who, "/sessions", {"skill": "quantifiers"})["session_id"]
    klass.turn(who, sid, kind="hint")
    note("solved after help, no check", klass.turn(who, sid, kind="attempt", pattern="^[0-9]+$"))
    compare("fixed texts", out)


def test_too_slow_to_run(klass, db, monkeypatch):
    from app.checker import CheckResult
    slow = CheckResult(False, "pattern took too long to run", total=6, timed_out=True)
    compare("too slow", klass_tutor.feedback(_problem(db, "PD1"), "(a+)+$", slow))
