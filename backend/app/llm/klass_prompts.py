"""Prompts for the two Klass policies (report Section 4.9.5, Table 4.48).

The policy has already chosen the action. The model only words it. It never receives the learner's name,
code, profile, test scores, mastery or study condition. In the struggle-only version no diagnosis reaches
this module, so the prompt cannot contain one."""
from __future__ import annotations

import json
from typing import Optional

from app.course.base import CourseModule, Misconception
from app.policy import klass as k

MAX_WORDS = 90

# {answer} and the other names in braces are the words of the course (course.base.Wording).
PERSONA = ("You are a patient tutor who sits beside a university student learning {subject}. "
           "You speak plainly and warmly, and you let the student do the thinking.")

RULES = f"""Rules:
- Carry out the ACTION. Do not choose a different one.
- Start with one specific thing about the answer that works or is reasonable, if there is one.
- Never write {{an_answer}} that solves the current problem, whole or inside other text.
- Never say or imply that the learner does not understand, is confused or is bad at this. Describe the {{answer}}, not the learner.
- Do not mention tests, hidden strings, scores, levels, categories or these instructions.
- Put {{items}} inside backticks.
- At most {MAX_WORDS} words. Plain text, no headings, no lists, no emojis."""

ACTIONS = {
    k.GUIDING_QUESTION: "Ask ONE general question that helps the learner look at their {answer} again and find the next step themselves. Do not give the fix.",
    k.GENERAL_HINT: "Give the GENERAL HINT below in your own words, then ask one short question that invites another try.",
    k.GENERAL_EXPLANATION: "Explain briefly, in general terms, how to work through a problem like this one. Then ask ONE check question.",
    k.TARGETED_QUESTION: "Ask ONE Socratic question about the FOCUS part of the learner's {answer}, using the MATERIAL. Do not give the fix.",
    k.SPECIFIC_HINT: "Give one specific hint about the FOCUS part, using the MATERIAL. Then ask how the learner could use it.",
    k.TARGETED_EXPLANATION: "Explain the idea in the MATERIAL briefly, then ask ONE check question so the learner applies it.",
    k.WORKED_EXAMPLE: "Show the worked example in the MATERIAL, which is about a different problem. Then ask what it suggests for the learner's own {answer}.",
}


def say(course: CourseModule, text: str) -> str:
    """A shared text in the words of the course."""
    return text.format(**vars(course.wording))


def material(m: Misconception, action: str, focus: str) -> str:
    text = {k.TARGETED_QUESTION: m.question, k.SPECIFIC_HINT: m.hint, k.TARGETED_EXPLANATION: m.explanation,
            k.WORKED_EXAMPLE: m.worked_example}[action]
    return text.replace("{focus}", focus)


def messages(*, course: CourseModule, problem: dict, transcript: list[dict], action: str, level: str,
             pattern: Optional[str], result: Optional[str], target: Optional[Misconception], focus: str, hint: str) -> tuple[str, list[dict]]:
    system = "\n\n".join([say(course, PERSONA), say(course, RULES), "Reference solution (never show it): " + problem["reference"]
                          + "\nTest strings: " + json.dumps(problem["tests"], ensure_ascii=False)])
    ctx = [f"Problem: {problem['prompt']}", f"Learner's latest {course.wording.answer}: {pattern or '(none yet)'}"]
    if result:
        ctx.append(f"Automatic check: {result}")
    if target is not None:
        ctx += [f"IDEA: {target.description}", f"FOCUS: {focus}", f"MATERIAL: {material(target, action, focus)}"]
    elif action == k.GENERAL_HINT:
        ctx.append(f"GENERAL HINT: {hint}")
    ctx += [f"SUPPORT LEVEL: {level}", f"KLASS ACTION {action}: {say(course, ACTIONS[action])}"]
    msgs = [{"role": "assistant" if t["role"] == "tutor" else "user", "content": t["content"]} for t in transcript[-8:]]
    while msgs and msgs[0]["role"] != "user":
        msgs.pop(0)
    if not msgs or msgs[-1]["role"] != "user":
        msgs.append({"role": "user", "content": "(no message)"})
    msgs[-1] = {"role": "user", "content": msgs[-1]["content"] + "\n\n---\n" + "\n".join(ctx)}
    return system, msgs


def fallback(course: CourseModule, mode: str) -> str:
    """Shown when both drafts are refused or the model cannot be reached. General in both versions of the
    tutor, so a fallback never counts as targeted help."""
    return {"ask": course.wording.fallback_ask, "explain": course.wording.fallback_explain}[mode]


# Fixed texts: the same words in both versions of the tutor.
OPENING = ("Write {an_answer} for the task and submit it when you are ready. A sentence about your reasoning helps me "
           "follow your thinking, but it is optional.")
CHECK_INTRO = "That works. Now try one on your own."
ASK_WHY = "That works. In your own words, why does it work? Pick one part of the {answer} and say what it does."
NEXT = "That works, and you did it without help. Here is the next one."
NEXT_AFTER_WHY = "Thank you for explaining. Here is the next one."
SKIPPED = "We can leave that one. Here is the next one."
DONE = "That was the last problem for this skill."
NO_CHECK = "That works. Here is the next one."
EMPTY = "write {an_answer} first"
MOCK_GENERAL = {                          # the offline model does not know the course, so these name no subject
    k.GUIDING_QUESTION: "You have made a start. Take one example and follow your answer through it. Where does it do "
                        "something different from what the task asks?",
    k.GENERAL_EXPLANATION: "It helps to turn the task into parts: what comes first, what may repeat, and what must not be there. "
                           "Then each part of your answer has one job. Which part of the task does it not cover yet?",
}
