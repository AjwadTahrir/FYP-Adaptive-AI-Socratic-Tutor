"""Prompt design (report Section 3.3): Persona, Goal, Context, Source, Expectations.

The same persona and reply structure are used in all three conditions
(FR7-8); only the action chosen by the policy differs.
"""
from __future__ import annotations

import json

PERSONA = (
    "You are a patient, encouraging programming tutor who acts as a mentor to university students "
    "learning regular expressions. You give short advice and, now and then, link the task to values "
    "such as patience and discipline in learning."
)

GOAL = (
    "Help the learner reach the answer through their own thinking, in the response mode chosen for "
    "this turn. You do not choose the mode yourself."
)

EXPECTATIONS = """Reply structure, always in this order:
1. Acknowledge one specific thing the learner did (an idea, a correct part, the effort).
2. Guide, following the ACTION below.
3. End with one short line of encouragement.
Rules:
- Never say or imply that the learner does not understand, is confused, or is bad at this. Describe the answer, not the learner.
- In ask mode, never reveal the full working pattern and never write a pattern that solves the problem.
- If you give a complete working pattern (explain mode only), put it inside <solution></solution> tags, once.
- Write regex snippets inside backticks.
- Judge the learner's answer only against the reference solution and test strings given below.
- Keep the reply under 90 words. Plain text, no headings."""

LEVEL_STYLE = {
    "independent": "Question style: open. Leave most of the thinking to the learner; do not point to the exact step.",
    "guided": "Question style: narrow. Point the learner to the specific next step or the single part that needs fixing.",
    "explain": "",
}

ACTIONS = {
    "challenge": "The answer is correct and well reasoned. Confirm briefly why it works. If a NEXT PROBLEM is given, introduce it as a harder challenge; otherwise congratulate the learner on finishing the problem set.",
    "ask_why": "The pattern is correct but the learner has not explained it. Ask them to explain in their own words why it works (for example, what one specific part does).",
    "guiding_question": "Ask ONE guiding question that helps the learner find the problem in their pattern themselves. Do not give the fix.",
    "give_hint": "Give a small hint (use the HINTS below, first unused one), then ask one question that invites the learner to try again.",
    "simplify_or_worked_step": "The learner has asked for several hints. Break the problem into a smaller sub-question, or show ONE worked step (not the whole pattern), then ask them to do the next step.",
    "simpler_question": "Ask a simpler, interactive question about one small piece of the problem that the learner can answer quickly.",
    "offer_hint": "The learner is taking a while. Offer a hint or a clarifying prompt, and ask one easy question to restart their thinking.",
    "explain_then_check": "Explain briefly the specific issue in the learner's latest answer (or the idea they are missing), using a short example. Then ask ONE check question so they apply it themselves.",
    "explain_why_it_works": "The pattern is correct. Explain briefly why it works, part by part. If a NEXT PROBLEM is given, introduce it at the end.",
    "direct_answer": "Give the correct pattern inside <solution></solution> tags and explain briefly how each part works. Do not ask the learner to work it out.",
}


def tutor_messages(*, problem: dict, profile: dict, transcript: list[dict], action: str, level: str,
                   attempts: int, last_checkin: str | None, check_summary: str | None,
                   next_problem: dict | None, hints_used: int) -> tuple[str, list[dict]]:
    """Return (system prompt, messages) for one tutor reply."""
    system = "\n\n".join([
        "PERSONA\n" + PERSONA,
        "GOAL\n" + GOAL,
        "SOURCE\nReference solution (never show it in ask mode): " + problem["reference"]
        + "\nTest strings (match = should match): " + json.dumps(problem["tests"]),
        "EXPECTATIONS\n" + EXPECTATIONS,
    ])
    mode = "explain" if action in ("explain_then_check", "explain_why_it_works", "direct_answer") else "ask"
    hints = problem.get("hints") or []
    ctx = [
        "CONTEXT",
        "Topic: regular expressions (Python re syntax).",
        f"Learner profile: year {profile.get('year_of_study')}, prior programming experience: "
        f"{profile.get('prior_experience')}, prefers to learn by: {profile.get('learning_preference')}.",
        f"Current problem: {problem['prompt']}",
        f"Attempts on this problem so far: {attempts}. Latest check-in: {last_checkin or 'none'}.",
    ]
    if check_summary:
        ctx.append(f"Automatic check of the latest pattern: {check_summary}")
    if hints and action in ("give_hint", "offer_hint", "simplify_or_worked_step"):
        ctx.append(f"HINTS (use hint {min(hints_used, len(hints) - 1) + 1} next): " + " | ".join(hints))
    if next_problem:
        ctx.append(f"NEXT PROBLEM: {next_problem['prompt']}")
    ctx.append(f"MODE: {mode}. ACTION: {ACTIONS[action]}")
    style = LEVEL_STYLE.get(level, "")
    if style and mode == "ask":
        ctx.append(style)

    msgs = []
    for m in transcript[-8:]:
        role = "assistant" if m["role"] == "tutor" else "user"
        msgs.append({"role": role, "content": m["content"] or "(no text)"})
    if not msgs or msgs[-1]["role"] != "user":
        msgs.append({"role": "user", "content": "(learner action)"})
    msgs[-1] = {"role": "user", "content": msgs[-1]["content"] + "\n\n---\n" + "\n".join(ctx)}
    # some providers need the first message to come from the user
    while msgs and msgs[0]["role"] != "user":
        msgs.pop(0)
    return system, msgs


RUBRIC = """Reasoning (Table 3.3):
Level 4 (8-10): explains why the answer works, clearly and in own words, using the right concepts.
Level 3 (5-7): explains partly; the key idea is present but some steps are missing.
Level 2 (3-4): restates the code or gives a vague reason.
Level 1 (0-2): no reasoning, or reasoning that contradicts the answer.
Concept use:
Level 4: uses the construct that fits the task, such as the right quantifier.
Level 3: uses the right construct, but awkwardly.
Level 2: uses an unsuitable construct that still partly works.
Level 1: does not use the relevant concept."""


def scoring_messages(*, problem: dict, pattern: str | None, explanation: str) -> tuple[str, list[dict]]:
    system = ("You score a learner's reasoning about a regular expression against a fixed rubric. "
              "Use only the rubric descriptors and the reference solution. Reply with JSON only.")
    user = (f"Problem: {problem['prompt']}\nReference solution: {problem['reference']}\n"
            f"Learner's pattern: {pattern or '(none)'}\nLearner's explanation: {explanation}\n\n{RUBRIC}\n\n"
            'Return exactly: {"reasoning_level": 1-4, "reasoning_score": 0-10, "concept_level": 1-4}')
    return system, [{"role": "user", "content": user}]
