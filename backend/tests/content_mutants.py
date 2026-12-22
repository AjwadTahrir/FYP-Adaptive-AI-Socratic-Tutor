"""Near-miss patterns ("mutants") of a reference solution: a vowel dropped from a
class, a range one character short, a looser quantifier, a missing anchor, an
unescaped dot. tests/test_content.py checks that every item's test strings
reject each of them, so a common wrong answer cannot pass as correct."""
import re


def _shift(c: str, d: int) -> str:
    return chr(ord(c) + d)


def _class_mutants(ref: str) -> set[str]:
    out = set()
    for m in re.finditer(r"\[([^\]]+)\]", ref):
        body = m.group(1)
        items = re.findall(r"\\.|.-.|.", body)
        for i in range(len(items)):                       # drop one member or range
            rest = "".join(items[:i] + items[i + 1:])
            if rest:
                out.add(ref[:m.start(1)] + rest + ref[m.end(1):])
        for r in re.finditer(r"(\w)-(\w)", body):          # shrink or widen a range by one
            a, b = r.group(1), r.group(2)
            for na, nb in ((_shift(a, 1), b), (a, _shift(b, -1)), (a, _shift(b, 1)), (_shift(a, -1), b)):
                if na.isalnum() and nb.isalnum() and na <= nb:
                    nbody = body[:r.start()] + f"{na}-{nb}" + body[r.end():]
                    out.add(ref[:m.start(1)] + nbody + ref[m.end(1):])
    return out


def _quantifier_mutants(ref: str) -> set[str]:
    out = set()
    for m in re.finditer(r"\{(\d+)(,?)(\d*)\}", ref):
        lo, comma, hi = int(m.group(1)), m.group(2), m.group(3)
        alts = {"+", "*", f"{{{lo + 1}{comma}{hi}}}"}
        if lo > 1:
            alts.add(f"{{{lo - 1}{comma}{hi}}}")
        if comma and hi:
            alts |= {f"{{{lo},{int(hi) + 1}}}", f"{{{lo},}}"}
            if int(hi) - 1 >= lo:
                alts.add(f"{{{lo},{int(hi) - 1}}}")
        if not comma:
            alts.add(f"{{{lo},}}")
        if comma and not hi:
            alts.add(f"{{{lo}}}")
        for a in alts:
            out.add(ref[:m.start()] + a + ref[m.end():])
    for m in re.finditer(r"(?<!\\)[?+*]", ref):
        for a in ("", "*", "+", "?"):
            out.add(ref[:m.start()] + a + ref[m.end():])
    return out


def mutants(ref: str) -> set[str]:
    out = _class_mutants(ref) | _quantifier_mutants(ref)
    if ref.startswith("^"):
        out.add(ref[1:])
    if ref.endswith("$"):
        out.add(ref[:-1])
    out |= {ref.replace(r"\d", "[1-9]", 1), ref.replace(r"\d", "[0-8]", 1), ref.replace(r"\.", ".")}
    out.discard(ref)
    return {p for p in out if _compiles(p)}


def _compiles(p: str) -> bool:
    try:
        re.compile(p)
        return True
    except re.error:
        return False
