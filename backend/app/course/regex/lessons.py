"""The four lessons. Text between backticks is a pattern; text in “ ” is a string.
`reach` marks the part of a pattern that a symbol acts on: [start, end) of the pattern."""


def _ex(pattern, means, match, nomatch, reach=None):
    return dict(pattern=pattern, means=means, match=match, nomatch=nomatch, reach=reach)


LESSONS = {
    "classes": dict(
        minutes=3, objective="Match one character out of several that would be fine.",
        sections=[
            dict(heading="One place, several choices", text=[
                "Most characters in a pattern stand for themselves: `sky` finds “sky”. Square brackets are different. "
                "They stand for one character, chosen from the set inside them."],
                examples=[_ex("b[iu]g", "b, then i or u, then g", ["big", "bug"], ["bag", "biug"], [1, 5])]),
            dict(heading="Ranges save typing", text=[
                "A hyphen inside the brackets means “everything between”. `[a-z]` is any lowercase letter and `[0-9]` is "
                "any digit. Ranges can stand next to each other, and capital letters need a range of their own."],
                examples=[_ex("[A-C][0-9]", "a letter from A to C, then a digit", ["B7", "A0"], ["D7", "b7", "B"], [0, 5]),
                          _ex("[0-9a-f]", "one digit or one letter from a to f", ["7", "c"], ["z", "G"], [0, 8])]),
            dict(heading="The dot, and a real full stop", text=[
                "A dot matches any character at all. To ask for a real full stop, put a backslash before it: `\\.` "
                "The backslash takes away a symbol's special meaning."],
                examples=[_ex("p.t", "p, any character, t", ["pat", "p.t", "p-t"], ["pt"], [1, 2]),
                          _ex(r"p\.t", "p, a full stop, t", ["p.t"], ["pat", "p-t"], [1, 3])]),
            dict(heading="Words need round brackets", text=[
                "Square brackets never hold a word. For a choice between words, use round brackets and a bar. "
                "The last lesson comes back to this."],
                examples=[_ex("(jam|egg)", "the word jam or the word egg", ["jam", "egg"], ["j", "gem"], [0, 9])]),
        ],
        play=dict(pattern="[a-f][0-9]", strings=["c4", "h4", "C4", "44"]),
        exercise=dict(question="Which strings contain a match for `[m-p]\\.`?", pattern=r"[m-p]\.",
                      options=["n.", "nx", "N.", "zip."],
                      reason="The set takes one lowercase letter from m to p, and `\\.` needs a real full stop right after it. "
                             "“zip.” works because the pattern may match inside a longer string.")),
    "quantifiers": dict(
        minutes=3, objective="Say how many times something may repeat.",
        sections=[
            dict(heading="None, one or many", text=[
                "A quantifier follows an item and says how often that item may appear. `*` means zero or more, `+` means "
                "one or more, and `?` means zero or one."],
                examples=[_ex("^mo*$", "m, then any number of o, even none", ["m", "mo", "mooo"], ["o"], [2, 3]),
                          _ex("^mo+$", "m, then at least one o", ["mo", "mooo"], ["m"], [2, 3]),
                          _ex("^cats?$", "cat, with or without s", ["cat", "cats"], ["catss"], [4, 5])]),
            dict(heading="The smallest number matters", text=[
                "`*` and `+` differ in one case only: nothing at all. Ask whether the item may be missing. If it may, "
                "use `*`. If it must be there, use `+`."], examples=[]),
            dict(heading="Exact numbers", text=[
                "Curly brackets hold a count. `{3}` is exactly three, `{3,}` is three or more, and `{3,5}` is three to "
                "five. The comma is what opens the upper end."],
                examples=[_ex("^s{3}$", "exactly three s", ["sss"], ["ss", "ssss"], [1, 2]),
                          _ex("^s{3,}$", "three s or more", ["sss", "sssss"], ["ss"], [1, 2]),
                          _ex("^s{2,3}$", "two or three s", ["ss", "sss"], ["s", "ssss"], [1, 2])]),
        ],
        play=dict(pattern="^br{2,4}$", strings=["br", "brr", "brrrr", "brrrrr"]),
        exercise=dict(question="Which strings does `^ye+t?$` match?", pattern="^ye+t?$",
                      options=["y", "ye", "yeeet", "yet", "yett"],
                      reason="`e+` needs at least one e, so “y” is out. `t?` allows one t at most, so “yett” is out.")),
    "anchors": dict(
        minutes=2, objective="Decide where in the string a match may sit.",
        sections=[
            dict(heading="A pattern can match anywhere", text=[
                "Without an anchor, a pattern looks for a match at every position. `art` finds a match in “party”."],
                examples=[_ex("art", "art, anywhere", ["art", "party", "start"], ["rat"], None)]),
            dict(heading="Start and end", text=[
                "`^` ties the match to the start of the string and `$` ties it to the end. They match a position, not a "
                "character."],
                examples=[_ex("^sea", "starts with sea", ["sea", "seaside"], ["the sea"], [0, 1]),
                          _ex("sea$", "ends with sea", ["sea", "the sea"], ["seaside"], [3, 4])]),
            dict(heading="And nothing else", text=[
                "When a task says “and nothing else”, both ends must be fixed. With only one anchor, extra text can "
                "still sit on the other side."],
                examples=[_ex("^sea$", "exactly sea", ["sea"], ["seaside", "the sea"], [0, 5])]),
        ],
        play=dict(pattern="^the", strings=["the end", "then", "bathe", "The end"]),
        exercise=dict(question="Which strings contain a match for `ing$`?", pattern="ing$",
                      options=["sing", "singer", "ing", "sing it"],
                      reason="The `$` allows nothing after “ing”. Text before it is fine, because there is no `^`.")),
    "groups": dict(
        minutes=3, objective="Make several characters behave like one item.",
        sections=[
            dict(heading="What a quantifier repeats", text=[
                "A quantifier repeats only the item just before it. In `^me{2}$` that item is the letter e. Round "
                "brackets make the whole word one item."],
                examples=[_ex("^me{2}$", "m, then e twice", ["mee"], ["meme"], [2, 3]),
                          _ex("^(me){2}$", "the word me twice", ["meme"], ["mee"], [1, 5])]),
            dict(heading="This or that", text=[
                "A bar means “or”. It splits everything on its left from everything on its right, so it reaches further "
                "than it looks."],
                examples=[_ex("jam|egg", "jam, or egg, anywhere", ["jam", "eggs"], ["gem"], [0, 7])]),
            dict(heading="Keep the choice in brackets", text=[
                "Anchors are part of what the bar splits. `^jam|egg$` means “starts with jam, or ends with egg”. Brackets "
                "limit the choice, so that both anchors apply to both words."],
                examples=[_ex("^jam|egg$", "starts with jam, or ends with egg", ["jam", "jammed", "an egg"], ["eggs"], [0, 4]),
                          _ex("^(jam|egg)$", "exactly jam or exactly egg", ["jam", "egg"], ["jammed", "an egg"], [1, 10])]),
        ],
        play=dict(pattern="^(la){2}$", strings=["lala", "laa", "la", "lalala"]),
        exercise=dict(question="Which strings does `^(bye){2}$` match?", pattern="^(bye){2}$",
                      options=["byebye", "byee", "bye", "byebyebye"],
                      reason="The brackets make “bye” one item, and `{2}` asks for exactly two of them.")),
}
