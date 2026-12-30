"""Tutor turn service (report Section 4.7).

One call to handle_turn() processes one learner turn:
  1. receive and log the learner turn
  2. check correctness and score reasoning
  3. build the signals and run the policy (engine.decide)
  4. handle progression (next problem, why cap, end of session)
  5. generate the reply in the chosen mode, verify it, regenerate once,
     else use a pre-written fallback and flag the turn (FR7-5)
  6. save learner turn + signals + tutor turn + decision in one commit
  7. return the reply, the problem (no answer keys), test feedback,
     whether a check-in is due and whether the session is over

Test scores never reach this module (FR2-7). The LLM never sees names,
participant codes or webcam data; it gets the problem, the learner's
profile answers and the learner's own messages on the current problem.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session as DB

from app.checker import CheckResult, check_pattern, clean_pattern
from app.config import settings
from app.llm import client as llm
from app.llm import prompts, verify
from app.models import Decision as DecisionRow
from app.models import Participant, PolicyVersion, Problem, Session, Signal, Turn, WebcamWindow, now
from app.policy import engine as pe
from app.policy import signals as sg

KINDS = ("attempt", "reply", "hint", "checkin", "skip")
POLICY_KINDS = ("attempt", "reply", "hint")          # turns that count for e, h, t and the check-in counter
ADVANCE_ACTIONS = ("challenge", "explain_why_it_works")
HINT_ACTIONS = ("give_hint", "offer_hint", "simplify_or_worked_step")

# Fixed system messages: identical in all three conditions (FR7-8).
OPENING_MESSAGE = ("Hi! In this session we will work through some regular expression problems together. "
                   "Type a pattern and, if you can, a short explanation of your reasoning. "
                   "You can ask for a hint at any time. Here is the first problem.")
SKIP_MESSAGE = "No problem, let's move on. Here is the next problem."
END_MESSAGE = "That was the last problem. Thank you for working through the session!"


class TurnError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


@dataclass
class TurnIn:
    kind: str
    pattern: Optional[str] = None
    explanation: Optional[str] = None      # reasoning that comes with an attempt
    message: Optional[str] = None          # free text of a reply
    checkin: Optional[str] = None          # stuck | fine
    client_shown_at: Optional[int] = None  # epoch ms when the tutor message was shown
    client_submitted_at: Optional[int] = None


@dataclass
class Generation:
    text: str
    status: str                            # ok | regenerated | fallback
    issues: list = field(default_factory=list)
    model: Optional[str] = None
    tokens_in: Optional[int] = None
    tokens_out: Optional[int] = None
    latency_ms: Optional[int] = None


# ---------------------------------------------------------------- problems

def problem_dict(p: Problem) -> dict:
    """The shape prompts.py and verify.py expect (contains the answer key: server side only)."""
    return {"prompt": p.prompt, "reference": p.reference_solution or "",
            "tests": (p.answer_key or {}).get("tests", []), "hints": p.hints or []}


def tutor_problems(db: DB) -> list[Problem]:
    return list(db.scalars(select(Problem).where(Problem.kind == "tutor", Problem.active.is_(True))
                           .order_by(Problem.sort_order, Problem.problem_id)))


def next_problem(db: DB, current: Problem) -> Optional[Problem]:
    key = (current.sort_order, current.problem_id)
    return next((p for p in tutor_problems(db) if (p.sort_order, p.problem_id) > key), None)


def public_problem(db: DB, p: Optional[Problem]) -> Optional[dict]:
    """What the learner sees: no reference solution, tests or hints."""
    if p is None:
        return None
    ids = [x.problem_id for x in tutor_problems(db)]
    pos = ids.index(p.problem_id) + 1 if p.problem_id in ids else None
    return {"problem_id": p.problem_id, "title": p.title, "prompt": p.prompt, "topic": p.topic,
            "difficulty": p.difficulty, "position": pos, "total": len(ids)}


# ---------------------------------------------------------------- session start

def start_session(db: DB, participant: Participant) -> tuple[Session, dict]:
    """Create a tutoring session with the fixed opening message and first problem."""
    if not participant.condition:
        raise TurnError(409, "complete the pre-test first")
    problems = tutor_problems(db)
    if not problems:
        raise TurnError(500, "no tutoring problems are configured")
    first = problems[0]
    sess = Session(participant_id=participant.participant_id, condition=participant.condition,
                   webcam_enabled=bool(participant.webcam_consent), current_problem_id=first.problem_id,
                   policy_level=pe.GUIDED, started_at=now())
    db.add(sess)
    db.flush()
    db.add(Turn(session_id=sess.session_id, problem_id=first.problem_id, turn_no=1, role="tutor",
                kind="message", message=OPENING_MESSAGE))
    db.commit()
    return sess, {"session_id": sess.session_id, "tutor_message": OPENING_MESSAGE,
                  "problem": public_problem(db, first), "session_over": False}


# ---------------------------------------------------------------- helpers

def aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)   # SQLite drops the timezone


def time_up(sess: Session) -> bool:
    return now() - aware(sess.started_at) >= timedelta(minutes=settings.session_minutes)


def active_policy(db: DB) -> pe.PolicyConfig:
    pv = db.scalars(select(PolicyVersion).where(PolicyVersion.design == "three_condition",
                                                   PolicyVersion.active.is_(True))
                    .order_by(PolicyVersion.version_id.desc())).first()
    if pv is None:
        return pe.PolicyConfig()
    return pe.PolicyConfig(weights=dict(pv.weights), lower=pv.lower_threshold, upper=pv.upper_threshold,
                           version_id=pv.version_id)


def _session_turns(db: DB, sess: Session) -> list[Turn]:
    return list(db.scalars(select(Turn).where(Turn.session_id == sess.session_id).order_by(Turn.turn_id)))


def _count_actions(db: DB, sess: Session, problem_id: int, actions: tuple) -> int:
    return db.scalar(select(func.count()).select_from(DecisionRow)
                     .join(Turn, DecisionRow.turn_id == Turn.turn_id)
                     .where(Turn.session_id == sess.session_id, Turn.problem_id == problem_id,
                            DecisionRow.action.in_(actions))) or 0


def _webcam_c(db: DB, sess: Session, start_ms: Optional[int], end_ms: Optional[int]) -> Optional[float]:
    if not sess.webcam_enabled or not start_ms or not end_ms or end_ms <= start_ms:
        return None
    rows = db.execute(select(WebcamWindow.window_start, WebcamWindow.window_end, WebcamWindow.confusion_prob)
                      .where(WebcamWindow.session_id == sess.session_id,
                             WebcamWindow.window_start < end_ms, WebcamWindow.window_end > start_ms)).all()
    return sg.webcam_conf([tuple(r) for r in rows], start_ms, end_ms)


def heuristic_reasoning(text: str) -> int:
    words = len((text or "").split())
    return 1 if words < 3 else 2 if words < 8 else 3 if words < 20 else 4


async def score_reasoning(pdict: dict, pattern: Optional[str], text: str, course=None) -> tuple[int, str]:
    """Reasoning level 1-4 (Table 3.3) and its source: llm or heuristic. Klass passes the course of the problem."""
    if settings.score_reasoning_with_llm:
        system, msgs = (course.scoring_messages(problem=pdict, answer=pattern, explanation=text) if course else
                        prompts.scoring_messages(problem=pdict, pattern=pattern, explanation=text))
        try:
            res = await llm.complete(system, msgs)   # thinking models need the full budget
            parsed = verify.parse_score(res.text)
            if parsed:
                return parsed["reasoning_level"], "llm"
        except llm.LLMError:
            pass
    return heuristic_reasoning(text), "heuristic"


def _check_summary(chk: Optional[CheckResult], pattern: Optional[str]) -> Optional[str]:
    if chk is None:
        return None
    if not chk.valid:
        return f"pattern `{pattern}` could not be run: {chk.error}"
    s = f"pattern `{pattern}` passes {chk.passed} of {chk.total} tests."
    if chk.failing:
        s += " Failing: " + "; ".join(f"'{t}' should {'match' if m else 'not match'}" for t, m in chk.failing[:4])
    return s


def _feedback(chk: Optional[CheckResult]) -> Optional[dict]:
    """The same test-result feedback in every condition."""
    if chk is None:
        return None
    text = chk.error if not chk.valid else f"{chk.passed} of {chk.total} tests passed"
    return {"passed": chk.passed, "total": chk.total, "valid": chk.valid, "text": text}


def _transcript_content(t: Turn) -> Optional[str]:
    if t.role == "tutor":
        return t.message
    if t.kind == "attempt":
        s = f"My pattern: `{t.pattern}`"
        return s + (f"\nMy reasoning: {t.message}" if t.message else "")
    if t.kind == "reply":
        return t.message
    if t.kind == "hint":
        return "(asks for a hint)"
    if t.kind == "checkin" and t.message == "stuck":
        return "(says: I'm stuck)"
    return None


# Fixed texts for the learner's non-typed actions, as the tutor screen shows them.
ACTION_TEXT = {"hint": "Can I have a hint?", "skip": "Next problem, please.",
               "stuck": "I'm stuck.", "fine": "I'm fine, thanks."}


def history_view(db: DB, turns: list[Turn], current_problem_id: Optional[int]) -> list[dict]:
    """The conversation so far, for redisplay after a reload. No answer keys; the
    attempt feedback is recomputed with the same text as in the live turn, and a
    "Problem n of N" line marks each move to a new problem, as on the live screen."""
    cache: dict[int, Optional[Problem]] = {}

    def prob(pid: Optional[int]) -> Optional[Problem]:
        if pid not in cache:
            cache[pid] = db.get(Problem, pid) if pid else None
        return cache[pid]

    def banner(pid: Optional[int]) -> list[dict]:
        pp = public_problem(db, prob(pid))
        return [{"role": "system", "text": f"Problem {pp['position']} of {pp['total']}: {pp['title']}"}] if pp else []

    out: list[dict] = []
    shown = turns[0].problem_id if turns else None
    for t in turns:
        if t.problem_id != shown:
            out += banner(t.problem_id)
            shown = t.problem_id
        if t.role == "tutor":
            out.append({"role": "tutor", "text": t.message})
        elif t.kind == "attempt":
            p = prob(t.problem_id)
            chk = check_pattern(t.pattern, problem_dict(p)["tests"]) if p else None
            out.append({"role": "learner", "attempt": t.pattern, "text": t.message, "feedback": _feedback(chk)})
        elif t.kind == "reply":
            out.append({"role": "learner", "text": t.message})
        elif t.kind in ("hint", "skip"):
            out.append({"role": "learner", "text": ACTION_TEXT[t.kind]})
        elif t.kind == "checkin" and t.message in ACTION_TEXT:
            out.append({"role": "learner", "text": ACTION_TEXT[t.message]})
    if current_problem_id and current_problem_id != shown:
        out += banner(current_problem_id)
    return out


def checkin_due(turns: list[Turn]) -> bool:
    """Whether the check-in prompt was showing: the same rule as at the end of
    handle_turn, applied to the stored turns (for redisplay after a reload)."""
    learner = [t for t in turns if t.role == "learner"]
    n_policy = sum(1 for t in learner if t.kind in POLICY_KINDS)
    return bool(learner) and learner[-1].kind in POLICY_KINDS and n_policy % max(1, settings.checkin_every) == 0


_locks: dict[int, asyncio.Lock] = {}


def session_lock(session_id: int) -> asyncio.Lock:
    """One turn at a time per session (a double click would otherwise log two turns
    with the same turn number). Per process: run one backend worker."""
    return _locks.setdefault(session_id, asyncio.Lock())


# ---------------------------------------------------------------- generation

def fallback_text(action: str, pdict: dict, hints_used: int, nxt: Optional[Problem]) -> str:
    """Pre-written replies used when generation fails twice. Ask-mode texts contain no pattern."""
    hints = pdict.get("hints") or []
    hint = hints[min(hints_used, len(hints) - 1)] if hints else "Look again at what each part of your pattern matches."
    nxt_line = f" Next problem: {nxt.prompt}" if nxt else ""
    texts = {
        "challenge": "Well done, your pattern passes every test and your reasoning is clear." + (nxt_line or " That was the last problem."),
        "ask_why": "Your pattern passes all the tests. Can you explain in your own words why it works?",
        "guiding_question": "You have made a start. Look at the failing test strings: which one does your pattern treat differently from what the problem asks?",
        "give_hint": f"Here is a hint: {hint} How would you change your pattern?",
        "simplify_or_worked_step": f"Let's take one small step. {hint} Can you write just that part?",
        "simpler_question": "Let's try a smaller piece. Which part of the test strings should your pattern match first?",
        "offer_hint": f"Take your time. If it helps: {hint} What could the first part of the pattern be?",
        "explain_then_check": f"Here is the idea to use: {hint} How would you change your pattern with that in mind?",
        "explain_why_it_works": "Well done, your pattern passes every test: each part of it covers one requirement of the problem." + nxt_line,
        "direct_answer": f"Here is a pattern that works: <solution>{pdict['reference']}</solution> Each part of it covers one requirement of the problem.",
    }
    return texts[action] + " Keep going, patience pays off."


async def generate_reply(system: str, msgs: list[dict], mode: str, pdict: dict, allowed: tuple,
                         fallback: str) -> Generation:
    gen = Generation(text="", status="fallback", model=settings.llm_model, tokens_in=0, tokens_out=0, latency_ms=0)
    tries = msgs
    for i in range(2):
        label = f"try{i + 1}"
        try:
            res = await llm.complete(system, tries)
        except llm.LLMError as exc:
            gen.issues.append(f"{label}: llm error: {str(exc)[:200]}")
            continue
        gen.model = res.model
        gen.tokens_in += res.tokens_in or 0
        gen.tokens_out += res.tokens_out or 0
        gen.latency_ms += res.latency_ms or 0
        problems = verify.problems_with(res.text, mode, pdict, allowed)
        if not problems:
            gen.text, gen.status = res.text, ("ok" if i == 0 else "regenerated")
            return gen
        gen.issues.append(f"{label}: " + ", ".join(problems))
        note = ("\n\nYour previous draft was rejected because it " + "; ".join(problems)
                + ". Write the reply again and follow every rule.")
        tries = msgs[:-1] + [{"role": "user", "content": msgs[-1]["content"] + note}]
    gen.text = fallback
    return gen


# ---------------------------------------------------------------- main entry

async def handle_turn(db: DB, sess: Session, participant: Participant, tin: TurnIn) -> dict:
    if sess.ended_at is not None:
        raise TurnError(409, "this session has ended")
    if tin.kind not in KINDS:
        raise TurnError(422, f"unknown turn kind {tin.kind}")
    if tin.kind == "attempt" and not (tin.pattern or "").strip():
        raise TurnError(422, "an attempt needs a pattern")
    if tin.kind == "checkin" and tin.checkin not in ("stuck", "fine"):
        raise TurnError(422, "checkin must be 'stuck' or 'fine'")
    problem = db.get(Problem, sess.current_problem_id) if sess.current_problem_id else None
    if problem is None:
        raise TurnError(409, "no current problem")

    turns = _session_turns(db, sess)
    turn_no = (max((t.turn_no for t in turns), default=0)) + 1
    history = [t for t in turns if t.role == "learner"]
    rt = None
    if tin.client_shown_at and tin.client_submitted_at and tin.client_submitted_at > tin.client_shown_at:
        rt = int(tin.client_submitted_at - tin.client_shown_at)

    text = {"attempt": tin.explanation, "reply": tin.message, "checkin": tin.checkin}.get(tin.kind)
    text = (text or "").strip() or None
    learner = Turn(session_id=sess.session_id, problem_id=problem.problem_id, turn_no=turn_no, role="learner",
                   kind=tin.kind, message=text, pattern=(tin.pattern or "").strip() or None if tin.kind == "attempt" else None,
                   response_time_ms=rt, client_shown_at=tin.client_shown_at,
                   client_submitted_at=tin.client_submitted_at)

    # ---- check-in "fine": logged, no reply, no decision
    if tin.kind == "checkin" and tin.checkin == "fine":
        db.add(learner)
        over = _maybe_end_for_time(sess)
        db.commit()
        return _out(db, learner, None, problem, None, False, over)

    # ---- skip: fixed transition message, no policy decision
    if tin.kind == "skip":
        nxt = next_problem(db, problem)
        db.add(learner)
        msg = SKIP_MESSAGE if nxt else END_MESSAGE
        db.add(Turn(session_id=sess.session_id, problem_id=problem.problem_id, turn_no=turn_no + 1,
                    role="tutor", kind="message", message=msg))
        over = None
        if nxt:
            sess.current_problem_id = nxt.problem_id
            over = _maybe_end_for_time(sess)
        else:
            sess.ended_at, over = now(), "completed"
        db.commit()
        return _out(db, learner, msg, nxt or problem, None, False, over)

    # ---- 2. correctness and reasoning
    pdict = problem_dict(problem)
    attempts_here = [t for t in history if t.kind == "attempt" and t.problem_id == problem.problem_id]
    chk: Optional[CheckResult] = None
    is_correct: Optional[bool] = None
    reasoning, source = None, None
    if tin.kind == "attempt":
        chk = check_pattern(learner.pattern, pdict["tests"])
        learner.is_correct, learner.correctness_level = chk.is_correct, chk.correctness_level
        is_correct = chk.is_correct
        if text:
            reasoning, source = await score_reasoning(pdict, learner.pattern, text)
        else:
            reasoning, source = 1, "none"
        learner.reasoning_level = reasoning
    elif tin.kind == "reply":
        last = attempts_here[-1] if attempts_here else None
        is_correct = last.is_correct if last else None          # a reply carries the last attempt's correctness
        if is_correct:
            reasoning, source = await score_reasoning(pdict, last.pattern, text or "")
            learner.reasoning_level = reasoning

    # ---- 3. signals and policy
    def past(t: Turn) -> sg.PastTurn:
        return sg.PastTurn(t.kind, t.problem_id, t.is_correct if t.kind == "attempt" else None, t.response_time_ms)

    hist_past = [past(t) for t in history if t.kind in POLICY_KINDS]
    stuck = tin.kind == "checkin"                                 # only "stuck" check-ins get this far
    hist_now = hist_past + ([] if stuck else [past(learner)])
    e, h = sg.errors_norm(hist_now), sg.hints_norm(hist_now)
    t_sig = None if stuck else sg.rt_norm(rt, [p.response_ms for p in hist_past])
    c = _webcam_c(db, sess, tin.client_shown_at, tin.client_submitted_at)
    pid = problem.problem_id
    new_problem = not any(t.problem_id == pid and (t.kind in POLICY_KINDS or (t.kind == "checkin" and t.message == "stuck"))
                          for t in history)
    behaviour = pe.classify_behaviour(
        tin.kind, is_correct=is_correct, reasoning_level=reasoning,
        attempts_on_problem=sum(1 for p in hist_now if p.kind == "attempt" and p.problem_id == pid),
        hints_on_problem=sum(1 for p in hist_now if p.kind == "hint" and p.problem_id == pid),
        t=t_sig, word_count=len((text or "").split()), stuck=stuck)
    sig = pe.TurnSignals(e=e, h=h, t=t_sig, c=c, stuck=stuck,
                         consecutive_errors=sg.consecutive_errors(hist_now, pid),
                         behaviour=behaviour, new_problem=new_problem)
    cfg = active_policy(db)
    d = pe.decide(sig, cfg, pe.PolicyState(sess.policy_level or pe.GUIDED, sess.policy_pending), sess.condition)
    sess.policy_level, sess.policy_pending = d.state.level, d.state.pending

    # ---- 4. progression
    action, mode, reason = d.action, d.mode, d.reason
    if action == "ask_why" and _count_actions(db, sess, pid, ("ask_why",)) >= 1:
        action, reason = "challenge", "why_cap"                 # asked once already: move on, still ask mode
    advance = action in ADVANCE_ACTIONS
    nxt = next_problem(db, problem) if advance else None

    # ---- 5. generate and verify
    hints_used = _count_actions(db, sess, pid, HINT_ACTIONS)
    latest_attempt = learner if tin.kind == "attempt" else (attempts_here[-1] if attempts_here else None)
    latest_chk = chk if tin.kind == "attempt" else (
        check_pattern(latest_attempt.pattern, pdict["tests"]) if latest_attempt else None)
    checkins = [t.message for t in history if t.kind == "checkin"] + (["stuck"] if stuck else [])
    transcript = [{"role": t.role, "content": _transcript_content(t)}
                  for t in turns + [learner] if t.problem_id == pid and _transcript_content(t)]
    system, msgs = prompts.tutor_messages(
        problem=pdict,
        profile={"year_of_study": participant.year_of_study, "prior_experience": participant.prior_experience,
                 "learning_preference": participant.learning_preference},
        transcript=transcript, action=action, level=d.support_level,
        attempts=len(attempts_here) + (1 if tin.kind == "attempt" else 0),
        last_checkin=checkins[-1] if checkins else None,
        check_summary=_check_summary(latest_chk, latest_attempt.pattern if latest_attempt else None),
        next_problem={"prompt": nxt.prompt} if nxt else None, hints_used=hints_used)
    allowed = tuple({x for t in history + [learner] if t.pattern for x in (t.pattern, clean_pattern(t.pattern))})
    gen = await generate_reply(system, msgs, mode, pdict, allowed,
                               fallback_text(action, pdict, hints_used, nxt))
    shown = verify.for_display(gen.text)

    # ---- 6. save one linked record
    db.add(learner)
    db.flush()
    reply = Turn(session_id=sess.session_id, problem_id=pid, turn_no=turn_no + 1, role="tutor", kind="message",
                 message=shown, flagged=gen.status == "fallback")
    db.add(reply)
    db.flush()
    db.add(Signal(turn_id=learner.turn_id, errors_norm=e, hints_norm=h, rt_norm=t_sig, quality=reasoning,
                  quality_source=source, self_report="stuck" if stuck else None, webcam_conf=c,
                  struggle_score=d.struggle_score, support_level=d.support_level,
                  consecutive_errors=sig.consecutive_errors, behaviour=behaviour, new_problem=new_problem))
    db.add(DecisionRow(turn_id=learner.turn_id, reply_turn_id=reply.turn_id, policy_version_id=cfg.version_id,
                       suggested_level=d.suggested_level, support_level=d.support_level, mode=mode, action=action,
                       reason=reason, llm_model=gen.model, temperature=settings.llm_temperature,
                       tokens_in=gen.tokens_in, tokens_out=gen.tokens_out, latency_ms=gen.latency_ms,
                       generation_status=gen.status, generation_issues="; ".join(gen.issues) or None))
    over = None
    if advance:
        sess.problems_solved = (sess.problems_solved or 0) + 1
        if nxt:
            sess.current_problem_id = nxt.problem_id
        else:
            sess.ended_at, over = now(), "completed"
    over = over or _maybe_end_for_time(sess)
    db.commit()

    # ---- 7. response
    n_policy = sum(1 for t in history if t.kind in POLICY_KINDS) + (0 if stuck else 1)
    due = (not stuck) and n_policy % max(1, settings.checkin_every) == 0
    return _out(db, learner, shown, nxt or problem, _feedback(chk), due, over)


def _maybe_end_for_time(sess: Session) -> Optional[str]:
    if sess.ended_at is None and time_up(sess):
        sess.ended_at = now()
        return "time_up"
    return None


def _out(db: DB, learner: Turn, message: Optional[str], problem: Optional[Problem], feedback: Optional[dict],
         checkin_due: bool, over: Optional[str]) -> dict:
    return {"turn_id": learner.turn_id, "tutor_message": message,
            "problem": None if over else public_problem(db, problem), "feedback": feedback,
            "checkin_due": bool(checkin_due and not over), "session_over": over is not None, "end_reason": over}
