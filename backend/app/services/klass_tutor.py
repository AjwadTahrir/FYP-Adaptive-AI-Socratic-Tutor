"""One learner turn on the Klass platform (report Sections 3.5, 4.5 and 4.9).

  check the answer -> diagnose a wrong one -> update the learner model -> compute the signals
  -> choose the response -> word it with the LLM -> check the wording -> store one linked record

Steps up to and including the choice are deterministic. The diagnosis is stored in both versions of the
tutor. choose() drops it for the struggle-only version before anything downstream can use it, so neither
the prompt, the reply nor the mark on the learner's pattern can contain it there."""
from __future__ import annotations

import logging
from dataclasses import asdict
from datetime import timedelta
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session as DB

from app.config import settings
from app.course.base import CheckResult, Diagnosis, Misconception
from app.course.registry import for_skill
from app.learner.bkt import BktParams
from app.llm import client as llm
from app.llm import klass_prompts as kp
from app.llm import verify
from app.models import Decision, DiagnosisRow, Participant, PolicyVersion, Problem, Session, Skill, Signal, Turn, now
from app.policy import klass as k
from app.policy import signals as sg
from app.services import learner_model as lm
from app.services.tutor import Generation, TurnError, TurnIn, aware, problem_dict, score_reasoning

log = logging.getLogger("tutor")
ENGINE_VERSION = "1.0"
CHECK_GRACE = timedelta(minutes=5)       # a check question that was already open may still be finished
HELP_KINDS = ("attempt", "hint", "stuck", "reply")
SIGNAL_KINDS = ("attempt", "hint", "reply")


# ---------------------------------------------------------------- problems and session

def practice_problems(db: DB, skill: str) -> list[Problem]:
    return list(db.scalars(select(Problem).where(Problem.kind == "practice", Problem.skill_id == skill,
                                                 Problem.active.is_(True))
                           .order_by(Problem.sort_order, Problem.problem_id)))


def next_problem(db: DB, current: Problem) -> Optional[Problem]:
    key = (current.sort_order, current.problem_id)
    return next((p for p in practice_problems(db, current.skill_id) if (p.sort_order, p.problem_id) > key), None)


def check_for(db: DB, problem: Problem) -> Optional[Problem]:
    return db.scalars(select(Problem).where(Problem.kind == "check", Problem.check_for_id == problem.problem_id,
                                            Problem.active.is_(True)).order_by(Problem.problem_id)).first()


def public_problem(db: DB, p: Optional[Problem]) -> Optional[dict]:
    """What a learner may see. Hidden strings, the reference, the hints and the expected misconceptions stay here."""
    if p is None:
        return None
    ids = [x.problem_id for x in practice_problems(db, p.skill_id)]
    return {"problem_id": p.problem_id, "title": p.title, "prompt": p.prompt, "skill": p.skill_id,
            "examples": p.examples or [], "position": ids.index(p.problem_id) + 1 if p.problem_id in ids else None,
            "total": len(ids)}


def active_policy(db: DB) -> PolicyVersion:
    pv = db.scalars(select(PolicyVersion).where(PolicyVersion.design == "klass", PolicyVersion.active.is_(True))
                    .order_by(PolicyVersion.version_id.desc())).first()
    if pv is None:
        raise TurnError(500, "no active policy version")
    return pv


def policy_config(pv: PolicyVersion) -> k.Config:
    return k.Config(lower=pv.lower_threshold, upper=pv.upper_threshold, use_diagnosis=pv.uses_diagnosis)


def start_session(db: DB, p: Participant, skill: str, condition: str) -> Session:
    problems = practice_problems(db, skill)
    if not problems:
        raise TurnError(409, "there are no practice problems for this skill yet")
    pv = active_policy(db)
    sess = Session(participant_id=p.participant_id, condition=condition, skill_id=skill, webcam_enabled=False,
                   current_problem_id=problems[0].problem_id, policy_version_id=pv.version_id, started_at=now(),
                   policy_level=k.State().level)
    db.add(sess)
    db.commit()
    return sess


def deadline(sess: Session, p: Participant):
    """Only the study limits the time for a skill."""
    return aware(sess.started_at) + timedelta(minutes=settings.skill_minutes) if p.mode == "study" else None


def close_if_time_up(db: DB, sess: Optional[Session], p: Participant) -> None:
    if sess is None or sess.ended_at is not None or (end := deadline(sess, p)) is None:
        return
    if now() >= end + (CHECK_GRACE if sess.phase == "check" else timedelta(0)):
        sess.ended_at = now()
        db.commit()


# ---------------------------------------------------------------- views

def feedback(problem: Problem, pattern: str, chk: CheckResult) -> dict:
    """Factual result, the same in both versions. Hidden strings are counted but never named."""
    course = for_skill(problem.skill_id)
    return {"valid": chk.valid or chk.timed_out, "correct": chk.is_correct, "passed": chk.passed, "total": chk.total,
            "text": course.feedback_text(chk),
            "examples": course.example_results(pattern, problem.examples or []) if chk.valid else []}


def _turns(db: DB, sess: Session) -> list[Turn]:
    return list(db.scalars(select(Turn).where(Turn.session_id == sess.session_id).order_by(Turn.turn_id)))


def checkin_due(sess: Session, turns: list[Turn], solved: bool) -> bool:
    """FR3-4: ask whether the learner is stuck after every three of their turns, in both versions."""
    learner = [t for t in turns if t.role == "learner"]
    n = sum(t.kind in SIGNAL_KINDS for t in learner)
    return (n > 0 and n % max(1, settings.checkin_every) == 0 and learner[-1].kind in SIGNAL_KINDS and not solved
            and learner[-1].problem_id == sess.current_problem_id and sess.phase == "practice" and sess.ended_at is None)


def view(db: DB, sess: Session, p: Participant) -> dict:
    """The practice screen: the current problem and the conversation about it."""
    problem, course = db.get(Problem, sess.current_problem_id), for_skill(sess.skill_id)
    turns = _turns(db, sess)
    marks = {d.reply_turn_id: d.annotation for d in db.scalars(
        select(Decision).join(Turn, Turn.turn_id == Decision.turn_id).where(Turn.session_id == sess.session_id))}
    items = [_item(problem, t, marks.get(t.turn_id)) for t in turns if t.problem_id == problem.problem_id]
    solved = {t.problem_id for t in turns if t.kind == "attempt" and t.is_correct}
    end = deadline(sess, p)
    return {"session_id": sess.session_id, "course": course.course, "skill": sess.skill_id,
            "skill_name": db.get(Skill, sess.skill_id).name, "phase": sess.phase,
            "session_over": sess.ended_at is not None, "problem": public_problem(db, problem), "items": items,
            "solved": problem.problem_id in solved, "problems_solved": len(solved), "opening": kp.say(course, kp.OPENING),
            "checkin_due": checkin_due(sess, turns, problem.problem_id in solved),
            "ends_at": end.isoformat() if end else None}


def _item(problem: Problem, t: Turn, annotation: Optional[dict]) -> dict:
    out = {"id": t.turn_id, "role": t.role, "kind": t.kind, "text": t.message}
    if t.role == "tutor" and annotation:
        out["annotation"] = annotation
    if t.kind == "attempt" and t.pattern:
        out["pattern"] = t.pattern
        out["feedback"] = feedback(problem, t.pattern, for_skill(problem.skill_id).check(t.pattern, problem_dict(problem)["tests"]))
    return out


# ---------------------------------------------------------------- one turn

def _diagnose(db: DB, p: Participant, turn: Turn, problem: Problem) -> Diagnosis:
    course, tests = for_skill(problem.skill_id), problem_dict(problem)["tests"]
    try:
        d = course.diagnose(turn.pattern, tests)
    except Exception:  # noqa: BLE001  a failed diagnosis must never stop the learner (NFR)
        log.exception("diagnosis failed for turn %s", turn.turn_id)
        d = Diagnosis(reason="error")
    db.add(DiagnosisRow(turn_id=turn.turn_id, misconception_id=d.code, is_unknown=d.is_unknown, repair=d.repair,
                        focus=list(d.focus) if d.focus else None, level=d.level, edits_tried=d.edits_tried,
                        reason=d.reason, working=[list(w) for w in d.working], time_ms=d.time_ms,
                        engine_version=ENGINE_VERSION))
    db.flush()
    if d.code:
        lm.record_seen(db, p.participant_id, d.code, turn)
    return d


def _last_diagnosis(db: DB, sess: Session, problem_id: int) -> tuple[Optional[DiagnosisRow], Optional[Turn]]:
    """The diagnosis of the latest wrong answer on this problem. An UNKNOWN one replaces an older named one."""
    row = db.execute(select(DiagnosisRow, Turn).join(Turn, Turn.turn_id == DiagnosisRow.turn_id)
                     .where(Turn.session_id == sess.session_id, Turn.problem_id == problem_id)
                     .order_by(Turn.turn_id.desc()).limit(1)).first()
    return (row[0], row[1]) if row else (None, None)


def helped_before(turns: list[Turn], decisions: dict[int, Decision], problem_id: int) -> bool:
    """Help = any question, hint, explanation or example that the tutor gave on this problem. The same rule
    in both versions, so both give check questions equally often for the same behaviour."""
    path = (k.ASK_WHY, k.NEXT_PROBLEM, k.CHECK_QUESTION)
    return any(t.problem_id == problem_id and t.turn_id in decisions and decisions[t.turn_id].action not in path
               for t in turns)


def _new_turn(sess: Session, problem_id: int, no: int, role: str, kind: str, **kw) -> Turn:
    return Turn(session_id=sess.session_id, problem_id=problem_id, turn_no=no, role=role, kind=kind, **kw)


async def generate(problem: Problem, transcript: list[dict], c: k.Choice, pattern: Optional[str],
                   result: Optional[str], target: Optional[Misconception], focus: str, hint: str,
                   allowed: tuple) -> tuple[Generation, list[dict]]:
    """Word the chosen action. Two drafts at most, then a fixed general text."""
    pdict, course = problem_dict(problem), for_skill(problem.skill_id)
    system, msgs = kp.messages(course=course, problem=pdict, transcript=transcript, action=c.action, level=c.level, pattern=pattern,
                               result=result, target=target, focus=focus, hint=hint)
    gen = Generation("", "fallback", model=settings.llm_model, tokens_in=0, tokens_out=0, latency_ms=0)
    drafts, tries = [], msgs
    for i in range(2):
        try:
            res = await llm.complete(system, tries)
        except llm.LLMError as exc:
            drafts.append({"text": None, "issues": [f"llm error: {str(exc)[:200]}"]})
            continue
        gen.model = res.model
        gen.tokens_in += res.tokens_in or 0
        gen.tokens_out += res.tokens_out or 0
        gen.latency_ms += res.latency_ms or 0
        issues = verify.problems_with_klass(res.text, course, pdict, allowed, kp.MAX_WORDS)
        drafts.append({"text": res.text, "issues": issues})
        if not issues:
            gen.text, gen.status = res.text.strip(), "ok" if i == 0 else "regenerated"
            return gen, drafts
        note = "\n\nYour previous draft was refused because it " + "; ".join(issues) + ". Write it again and keep every rule."
        tries = msgs[:-1] + [{"role": "user", "content": msgs[-1]["content"] + note}]
    gen.text = kp.fallback(course, c.mode)
    gen.issues = [f"draft {i + 1}: " + ", ".join(d["issues"]) for i, d in enumerate(drafts)]
    return gen, drafts


def _transcript(turns: list[Turn], problem: Problem) -> list[dict]:
    out, answer = [], for_skill(problem.skill_id).wording.answer
    for t in turns:
        if t.problem_id != problem.problem_id:
            continue
        text = t.message
        if t.kind == "attempt":
            text = f"My {answer}: `{t.pattern}`" + (f"\nMy reasoning: {t.message}" if t.message else "")
        elif t.kind == "hint":
            text = "Can I have a hint?"
        elif t.kind == "stuck":
            text = "I'm stuck."
        if text:
            out.append({"role": t.role, "content": text})
    return out


async def handle_turn(db: DB, sess: Session, p: Participant, tin: TurnIn) -> dict:
    kind, course = "stuck" if tin.kind == "checkin" else tin.kind, for_skill(sess.skill_id)
    if sess.ended_at is not None:
        raise TurnError(409, "this session has ended")
    if sess.phase == "check":
        raise TurnError(409, "answer the check question first")
    if kind == "attempt" and not (tin.pattern or "").strip():
        raise TurnError(422, kp.say(course, kp.EMPTY))
    if kind == "reply" and not (tin.message or "").strip():
        raise TurnError(422, "write a message first")
    if tin.checkin == "fine":                       # the answer to the question after every three turns; no reply needed
        turns = _turns(db, sess)
        db.add(_new_turn(sess, sess.current_problem_id, max((t.turn_no for t in turns), default=0) + 1, "learner", "fine"))
        db.commit()
        return _out(db, sess, p, None)
    problem = db.get(Problem, sess.current_problem_id)
    pid, tests = problem.problem_id, problem_dict(problem)["tests"]
    turns = _turns(db, sess)
    decisions = {d.turn_id: d for d in db.scalars(select(Decision).join(Turn, Turn.turn_id == Decision.turn_id)
                                                  .where(Turn.session_id == sess.session_id))}
    learner_turns = [t for t in turns if t.role == "learner"]
    solved = any(t.problem_id == pid and t.is_correct for t in learner_turns)
    if solved and kind in ("attempt", "hint", "stuck"):
        raise TurnError(409, "this problem is already solved")
    no = max((t.turn_no for t in turns), default=0) + 1
    rt = None
    if tin.client_shown_at and tin.client_submitted_at and tin.client_submitted_at > tin.client_shown_at:
        rt = int(tin.client_submitted_at - tin.client_shown_at)
    text = {"attempt": tin.explanation, "reply": tin.message}.get(kind)
    pattern = course.clean(tin.pattern) if kind == "attempt" else None
    helped = helped_before(turns, decisions, pid)
    turn = _new_turn(sess, pid, no, "learner", kind, message=(text or "").strip() or None, pattern=pattern,
                     response_time_ms=rt, client_shown_at=tin.client_shown_at,
                     client_submitted_at=tin.client_submitted_at, help_used=helped,
                     problem_revision=problem.revision)

    if kind == "skip":
        db.add(turn)
        nxt = next_problem(db, problem)
        message = kp.SKIPPED if nxt else kp.DONE
        db.add(_new_turn(sess, pid, no + 1, "tutor", "message", message=message))
        return _advance(db, sess, p, nxt, message)

    # ---- 1. check the answer. A pattern that cannot run is reported, not counted as a wrong answer.
    chk: Optional[CheckResult] = None
    if kind == "attempt":
        chk = course.check(pattern, tests)
        if not chk.valid and not chk.timed_out:
            db.add(turn)
            db.commit()
            return _out(db, sess, p, None)
        turn.is_correct, turn.correctness_level = chk.is_correct, chk.correctness_level

    # ---- 2. reasoning: scored by the LLM, never the correctness
    asked_why = any(d.action == k.ASK_WHY and t.problem_id == pid for t in turns if (d := decisions.get(t.turn_id)))
    reasoning = source = None
    if turn.message and (chk and chk.is_correct or kind == "reply" and solved):
        shown = pattern or next(t.pattern for t in reversed(learner_turns) if t.problem_id == pid and t.is_correct)
        reasoning, source = await score_reasoning(problem_dict(problem), shown, turn.message, course)
        turn.reasoning_level = reasoning

    # ---- 3. diagnosis and learner model
    db.add(turn)
    db.flush()
    bkt = BktParams.of(db.get(PolicyVersion, sess.policy_version_id).bkt)
    if chk is not None:
        lm.record_answer(db, p.participant_id, problem.skill_id, turn, chk.is_correct, helped, bkt)
        if not chk.is_correct:
            _diagnose(db, p, turn, problem)
    dx, dx_turn = _last_diagnosis(db, sess, pid)

    # ---- 4. signals and policy
    past = [sg.PastTurn(t.kind, t.problem_id, t.is_correct if t.kind == "attempt" else None, t.response_time_ms)
            for t in learner_turns if t.kind in SIGNAL_KINDS and not (t.kind == "attempt" and t.is_correct is None)]
    window = past + ([sg.PastTurn(kind, pid, turn.is_correct, rt)] if kind in SIGNAL_KINDS else [])
    is_new = not any(t.problem_id == pid for t in learner_turns if t.turn_id in decisions)
    situation = k.Situation(
        e=sg.errors_norm(window), h=sg.hints_norm(window),
        t=sg.rt_norm(rt, [x.response_ms for x in past], min_prior=1) if kind != "stuck" else None,
        stuck=kind == "stuck", hint=kind == "hint", consecutive_errors=sg.consecutive_errors(window, pid),
        new_problem=is_new, correct=bool(turn.is_correct) or solved, helped=helped, reasoning=reasoning,
        asked_why=asked_why, target=dx.misconception_id if dx else None,
        status=lm.get_history(db, p.participant_id, dx.misconception_id if dx else None).status)
    c = k.choose(situation, policy_config(db.get(PolicyVersion, sess.policy_version_id)),
                 k.State(sess.policy_level, sess.policy_pending), sess.condition)
    sess.policy_level, sess.policy_pending = c.state.level, c.state.last_suggestion

    # ---- 5. the reply
    action, basis = c.action, c.basis
    check = check_for(db, problem) if action == k.CHECK_QUESTION else None
    if action == k.CHECK_QUESTION and check is None:
        action, basis = k.NEXT_PROBLEM, "solved after help, but no check question is available"
    nxt = next_problem(db, problem) if action == k.NEXT_PROBLEM else None
    annotation, drafts = None, None
    if action in (k.CHECK_QUESTION, k.NEXT_PROBLEM, k.ASK_WHY):
        message = {k.CHECK_QUESTION: kp.CHECK_INTRO, k.ASK_WHY: kp.say(course, kp.ASK_WHY),
                   k.NEXT_PROBLEM: kp.NO_CHECK if helped else kp.NEXT_AFTER_WHY if asked_why else kp.NEXT}[action]
        if action == k.NEXT_PROBLEM and nxt is None:
            message = kp.DONE
        gen = Generation(message, "fixed")
    else:
        target = course.misconception(c.target) if c.target else None
        attempt = turn if kind == "attempt" else next(
            (t for t in reversed(learner_turns) if t.problem_id == pid and t.is_correct is not None), None)
        focus = dx_turn.pattern[slice(*dx.focus)] if target and dx.focus else ""
        n_hints = sum(1 for t in turns if t.problem_id == pid and (d := decisions.get(t.turn_id)) and d.action == k.GENERAL_HINT)
        hints = problem.hints or course.general_hints
        res = course.check(attempt.pattern, tests) if attempt else None
        summary = course.result_text(res) if res else None
        allowed = tuple({t.pattern for t in learner_turns + [turn] if t.pattern})
        # Save the answer and what followed from it before waiting for the language model. An open write would keep
        # SQLite locked for every other learner until the reply arrives. If the server stops while it waits, the
        # answer and the learner model are kept and only the reply is missing.
        db.commit()
        gen, drafts = await generate(problem, _transcript(turns + [turn], problem), c, attempt.pattern if attempt else None,
                                     summary, target, focus, hints[min(n_hints, len(hints) - 1)], allowed)
        if target and gen.status != "fallback":
            if dx.focus:
                annotation = {"pattern": dx_turn.pattern, "start": dx.focus[0], "end": dx.focus[1],
                              "note": target.note.replace("{focus}", focus)}
            if c.action in k.TARGETED_HELP:
                lm.record_help(db, p.participant_id, c.target, c.action, turn)

    # ---- 6. one linked record
    reply = _new_turn(sess, pid, no + 1, "tutor", "message", message=gen.text, flagged=gen.status == "fallback")
    db.add(reply)
    db.flush()
    db.add(Signal(turn_id=turn.turn_id, errors_norm=situation.e, hints_norm=situation.h, rt_norm=situation.t,
                  quality=reasoning, quality_source=source, self_report="stuck" if kind == "stuck" else None,
                  struggle_score=c.score, support_level=c.level, consecutive_errors=situation.consecutive_errors,
                  behaviour=None, new_problem=is_new))
    db.add(Decision(turn_id=turn.turn_id, reply_turn_id=reply.turn_id, policy_version_id=sess.policy_version_id,
                    suggested_level=c.suggested, support_level=c.level, mode=c.mode, action=action, reason=c.reason,
                    basis=basis, target=c.target, target_status=situation.status if c.target else None,
                    annotation=annotation, drafts=drafts, llm_model=gen.model,
                    temperature=settings.llm_temperature if drafts else None, tokens_in=gen.tokens_in,
                    tokens_out=gen.tokens_out, latency_ms=gen.latency_ms, generation_status=gen.status,
                    generation_issues="; ".join(gen.issues) or None))
    if action == k.CHECK_QUESTION:
        sess.phase = "check"
    if action == k.NEXT_PROBLEM:
        sess.problems_solved = (sess.problems_solved or 0) + 1
        return _advance(db, sess, p, nxt, gen.text)
    db.commit()
    return _out(db, sess, p, gen.text)


def _advance(db: DB, sess: Session, p: Participant, nxt: Optional[Problem], message: Optional[str]) -> dict:
    sess.phase = "practice"
    if nxt is None:
        sess.ended_at = now()
    else:
        sess.current_problem_id = nxt.problem_id
    db.commit()
    return _out(db, sess, p, message)


def _out(db: DB, sess: Session, p: Participant, transition: Optional[str]) -> dict:
    close_if_time_up(db, sess, p)
    return {**view(db, sess, p), "tutor_message": transition}


# ---------------------------------------------------------------- check question

def get_check(db: DB, sess: Session) -> dict:
    if sess.ended_at is not None or sess.phase != "check":
        raise TurnError(409, "there is no check question right now")
    check = check_for(db, db.get(Problem, sess.current_problem_id))
    out = public_problem(db, check)
    out.pop("position"), out.pop("total")
    return {"session_id": sess.session_id, "course": for_skill(sess.skill_id).course, "problem": out}


def submit_check(db: DB, sess: Session, p: Participant, tin: TurnIn) -> dict:
    """One counted submission, no tutor. A pattern that cannot run may be corrected first."""
    if sess.ended_at is not None or sess.phase != "check":
        raise TurnError(409, "there is no check question right now")
    source, course = db.get(Problem, sess.current_problem_id), for_skill(sess.skill_id)
    check = check_for(db, source)
    pattern, tests = course.clean(tin.pattern or ""), problem_dict(check)["tests"]
    if not pattern:
        raise TurnError(422, kp.say(course, kp.EMPTY))
    chk = course.check(pattern, tests)
    fb = feedback(check, pattern, chk)
    if not fb["valid"]:
        return {"accepted": False, "feedback": fb}
    no = (db.scalar(select(func.max(Turn.turn_no)).where(Turn.session_id == sess.session_id)) or 0) + 1
    rt = None
    if tin.client_shown_at and tin.client_submitted_at and tin.client_submitted_at > tin.client_shown_at:
        rt = int(tin.client_submitted_at - tin.client_shown_at)
    turn = _new_turn(sess, check.problem_id, no, "learner", "check", pattern=pattern, is_correct=chk.is_correct,
                     correctness_level=chk.correctness_level, response_time_ms=rt, help_used=False,
                     client_shown_at=tin.client_shown_at, client_submitted_at=tin.client_submitted_at,
                     problem_revision=check.revision)
    db.add(turn)
    db.flush()
    bkt = BktParams.of(db.get(PolicyVersion, sess.policy_version_id).bkt)
    lm.record_answer(db, p.participant_id, check.skill_id, turn, chk.is_correct, False, bkt, kind="check")
    if chk.is_correct:
        lm.record_check_passed(db, p.participant_id, sess.session_id, source.problem_id, turn)
    else:
        _diagnose(db, p, turn, check)             # recorded only: a check question gets no help
    sess.problems_solved = (sess.problems_solved or 0) + 1
    out = _advance(db, sess, p, next_problem(db, source), None)
    return {"accepted": True, "feedback": fb, "session_over": out["session_over"]}


def params_dict(pv: PolicyVersion) -> dict:
    return asdict(BktParams.of(pv.bkt))
