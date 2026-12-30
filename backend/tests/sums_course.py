"""A tiny course about adding whole numbers. FOR TESTS ONLY: it shows that the engine needs no regular expressions.

It is not in app/, the registry of the app does not know it, and no start or script seeds it."""
import re

from app.course.base import CheckResult, CourseModule, Diagnosis, Misconception, Skill, Wording


def _tests(right, *wrong):
    return [{"text": str(right), "match": True}, *({"text": str(w), "match": False} for w in wrong)]


def _problem(key, title, prompt, right, wrong, source=None):
    return dict(key=key, skill="carrying", title=title, prompt=prompt, reference=str(right), tests=_tests(right, *wrong),
                hints=[], examples=[{"text": str(wrong[0]), "match": False}], misconceptions=["lost_carry"], source=source)


class SumsCourse(CourseModule):
    course, title, summary = "sums", "Sums", "Add whole numbers."
    wording = Wording(subject="to add whole numbers", answer="number", an_answer="a number", item="sum", items="numbers",
                      concept_example="carrying a ten", fallback_ask="Which column would you add first?",
                      fallback_explain="Add the ones first, then the tens. What do the ones give?")
    skills = (Skill("carrying", "A", "Carrying", "Take a ten to the next column", 1),)
    misconceptions = (Misconception(
        "lost_carry", "carrying", "Lost carry", "Where the extra ten goes", "The ten from the ones column is not added.",
        "31", "19 + 22", "You wrote {focus}. What happens to the ten that the ones column makes?",
        "The ones column can make a ten. Where did you put it?", "A ten made by the ones belongs to the tens. Is it in {focus}?",
        "Take 8 + 5: the ones make 13, so one ten moves over. What does that suggest here?", "Is every ten counted?"),)
    lessons = {"carrying": dict(minutes=1, objective="Add with a carry.", sections=[], play={},
                                exercise=dict(pattern="13", question="Which is 8 + 5?", options=["13", "3"], explain="Ten moves over."))}
    general_hints = ("Write the numbers under each other.",)
    practice = (_problem("SP1", "Two buses", "What is 17 + 25?", 42, (32, 312)),
                _problem("SP2", "Two trains", "What is 38 + 44?", 82, (72, 712)))
    checks = (_problem("SC1", "Two boats", "What is 26 + 47?", 73, (63, 613), source="SP1"),)

    def clean(self, answer):
        return (answer or "").strip().rstrip(".")

    def check(self, answer, tests):
        a = self.clean(answer)
        if not a.isdigit():
            return CheckResult(False, "write digits only", total=len(tests))
        bad = [(t["text"], t["match"]) for t in tests if (int(a) == int(t["text"])) != t["match"]]
        return CheckResult(True, None, len(tests) - len(bad), len(tests), bad)

    def diagnose(self, answer, tests, **limits):
        repair = str(int(answer) + 10)
        if self.check(repair, tests).is_correct:
            return Diagnosis("lost_carry", repair, (0, len(answer)), 1, 1, working=[("lost_carry", repair)])
        return Diagnosis(edits_tried=1, reason="no repair works")

    def reveals_answer(self, text, problem, allowed=()):
        return any(n == problem["reference"] and n not in allowed for n in re.findall(r"\d+", text))


SUMS = SumsCourse()
