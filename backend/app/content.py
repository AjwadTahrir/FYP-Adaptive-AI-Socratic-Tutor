"""Seed content: tutoring problems and three parallel test forms (report 3.5).

Patterns use Python `re` syntax and are checked with re.search against the
hidden test strings, so "nothing else" items need ^ and $.
Each test form has eight items in the same order: character classes,
quantifiers, anchors and groups, each as a 'write a pattern' and a
'predict the matches' item. tests/test_content.py checks every reference
solution and answer key.
"""


def T(text, match):
    return {"text": text, "match": match}


TUTOR_PROBLEMS = [
    dict(key="P01", concept="character classes", difficulty=1,
         title="Any vowel",
         prompt="Write a pattern that matches strings containing at least one lowercase vowel (a, e, i, o or u).",
         reference=r"[aeiou]",
         tests=[T("cat", True), T("rhythm", False), T("sky", False), T("tree", True), T("BCD", False),
                T("lip", True), T("dog", True), T("sun", True)],
         hints=["Square brackets [ ] match one character from a set.",
                "List the five vowels inside one pair of square brackets."]),
    dict(key="P02", concept="character classes", difficulty=1,
         title="Contains a digit",
         prompt="Write a pattern that matches strings containing at least one digit (0 to 9).",
         reference=r"\d",
         tests=[T("room 5", True), T("abc", False), T("x9y", True), T("no digits here", False), T("version 0", True)],
         hints=["A range such as [0-9] covers a run of characters.",
                "There is also a shorthand class for digits that starts with a backslash."]),
    dict(key="P03", concept="quantifiers", difficulty=2,
         title="Three or more digits in a row",
         prompt="Write a pattern that matches strings containing three or more digits in a row.",
         reference=r"\d{3,}",
         tests=[T("12", False), T("123", True), T("a1234b", True), T("1 2 3", False), T("99x", False), T("2099", True)],
         hints=["Curly braces {m,n} say how many times the item before them repeats.",
                "Leave the upper limit empty, as in {3,}, to mean 'three or more'."]),
    dict(key="P04", concept="quantifiers", difficulty=2,
         title="Color or colour",
         prompt="Write a pattern that matches both spellings: 'color' and 'colour'.",
         reference=r"colou?r",
         tests=[T("color", True), T("colour", True), T("colr", False), T("colouur", False), T("the colour red", True)],
         hints=["Only one letter differs between the two spellings.",
                "A ? after a character makes that character optional."]),
    dict(key="P05", concept="anchors", difficulty=2,
         title="Starts with Error",
         prompt="Write a pattern that matches log lines that start with the word 'Error'.",
         reference=r"^Error",
         tests=[T("Error: disk full", True), T("An Error occurred", False), T("Errors found", True), T("error: lower case", False)],
         hints=["Without an anchor, a pattern can match anywhere in the line.",
                "The ^ anchor ties the match to the start of the string."]),
    dict(key="P06", concept="anchors", difficulty=3,
         title="Exactly a 4-digit PIN",
         prompt="Write a pattern that matches a string that is exactly a 4-digit PIN and nothing else.",
         reference=r"^\d{4}$",
         tests=[T("1234", True), T("12345", False), T("PIN 1234", False), T("0000", True), T("123", False), T("1999", True)],
         hints=["Four digits can be written with a quantifier: \\d{4}.",
                "To forbid anything before or after, anchor both ends with ^ and $."]),
    dict(key="P07", concept="character classes", difficulty=3,
         title="Car plate",
         prompt="Write a pattern for a simple car plate: 1 to 3 uppercase letters, one space, then 1 to 4 digits, and nothing else.",
         reference=r"^[A-Z]{1,3} \d{1,4}$",
         tests=[T("WXY 1234", True), T("J 1", True), T("wxy 1234", False), T("ABCD 12", False), T("ABC 12345", False), T("ABC1234", False),
                T("AZ 90", True)],
         hints=["Build it in three parts: letters, a space, digits.",
                "Use {1,3} and {1,4} for the lengths, and anchor both ends."]),
    dict(key="P08", concept="groups", difficulty=3,
         title="Laughing",
         prompt="Write a pattern that matches 'ha' repeated two or more times (haha, hahaha, ...) as the whole string.",
         reference=r"^(ha){2,}$",
         tests=[T("haha", True), T("hahaha", True), T("ha", False), T("hah", False), T("hahah", False), T("ahaha", False)],
         hints=["A quantifier repeats only the item just before it.",
                "Put 'ha' in round brackets so the quantifier repeats the whole group."]),
    dict(key="P09", concept="groups", difficulty=3,
         title="Cat or dog",
         prompt="Write a pattern that matches a string that is exactly 'cat' or exactly 'dog'.",
         reference=r"^(cat|dog)$",
         tests=[T("cat", True), T("dog", True), T("cats", False), T("hotdog", False), T("bird", False)],
         hints=["The | symbol means 'or'.",
                "Group the choices with ( ) so the anchors apply to both."]),
    dict(key="P10", concept="groups", difficulty=4,
         title="24-hour time",
         prompt="Write a pattern that matches a 24-hour time in HH:MM format, from 00:00 to 23:59, as the whole string.",
         reference=r"^([01]\d|2[0-3]):[0-5]\d$",
         tests=[T("09:30", True), T("23:59", True), T("24:00", False), T("9:30", False), T("12:60", False), T("00:00", True),
                T("19:05", True), T("20:15", True), T("123:45", False), T("12:345", False)],
         hints=["Hours from 00 to 19 and hours from 20 to 23 follow different rules.",
                "Minutes are a digit 0-5 followed by any digit."]),
    dict(key="P11", concept="character classes", difficulty=4,
         title="Student email",
         prompt="Write a pattern for a student email: one or more lowercase letters or digits, then '@siswa.um.edu.my', and nothing else.",
         reference=r"^[a-z0-9]+@siswa\.um\.edu\.my$",
         tests=[T("23001835@siswa.um.edu.my", True), T("ali99@siswa.um.edu.my", True), T("ali@siswaXum.edu.my", False),
                T("Ali@siswa.um.edu.my", False), T("@siswa.um.edu.my", False), T("ali@siswa.um.edu.my.com", False),
                T("zara7@siswa.um.edu.my", True)],
         hints=["A plain . matches any character, not just a dot.",
                "Escape each dot as \\. so it matches a real dot."]),
    dict(key="P12", concept="groups", difficulty=4,
         title="Hex colour",
         prompt="Write a pattern for a hex colour code: '#' followed by exactly 3 or exactly 6 hex digits (0-9, a-f, A-F), and nothing else.",
         reference=r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$",
         tests=[T("#fff", True), T("#1A2b3C", True), T("#ffff", False), T("fff", False), T("#12345g", False), T("#abcdef", True),
                T("#09f", True), T("#aAF", True), T("#09afAF", True), T("#1234567", False), T("#ffG", False), T("#12345G", False),
                T("#fgf", False), T("x#fff", False)],
         hints=["A character class can hold several ranges: [0-9a-fA-F].",
                "Exactly 3 or exactly 6 is an 'or' between two quantified classes."]),
]


def W(no, concept, prompt, reference, tests):
    return dict(item_no=no, item_type="write", concept=concept, prompt=prompt, reference=reference, tests=tests)


def P(no, concept, pattern, options):
    return dict(item_no=no, item_type="predict", concept=concept,
                prompt=f"Which of these strings does the pattern {pattern} match? Select all that match.",
                pattern=pattern, options=options)


TEST_FORMS = {
    "A": [
        W(1, "character classes", "Write a pattern that matches strings containing an uppercase letter.", r"[A-Z]",
          [T("hello", False), T("heLlo", True), T("123", False), T("A", True), T("Zoo", True)]),
        P(2, "character classes", r"[aeiou]\d", ["a1", "b2", "e9x", "9a", "u"]),
        W(3, "quantifiers", "Write a pattern that matches strings containing two or more z's in a row.", r"z{2,}",
          [T("pizza", True), T("zoo", False), T("buzz", True), T("z z", False)]),
        P(4, "quantifiers", r"ab+c", ["ac", "abc", "abbbc", "abcc", "a bc"]),
        W(5, "anchors", "Write a pattern that matches file names ending in '.py'.", r"\.py$",
          [T("main.py", True), T("main.pyc", False), T("py", False), T("app_py", False), T("test.py", True)]),
        P(6, "anchors", r"^go", ["go home", "ago", "Go", "going", "g o"]),
        W(7, "groups", "Write a pattern that matches 'ab' repeated one or more times, and nothing else.", r"^(ab)+$",
          [T("ab", True), T("abab", True), T("aba", False), T("", False), T("abba", False), T("cab", False)]),
        P(8, "groups", r"^(red|blue)$", ["red", "blue", "redblue", "Red", "blue "]),
    ],
    "B": [
        W(1, "character classes", "Write a pattern that matches strings containing a digit from 5 to 9.", r"[5-9]",
          [T("a7", True), T("1234", False), T("9", True), T("five", False), T("x5", True)]),
        P(2, "character classes", r"[xyz]\d", ["x5", "a5", "zz9", "5x", "y"]),
        W(3, "quantifiers", "Write a pattern that matches strings containing three or more exclamation marks in a row.", r"!{3,}",
          [T("wow!!!", True), T("hi!!", False), T("!!!!", True), T("! ! !", False)]),
        P(4, "quantifiers", r"xy+z", ["xz", "xyz", "xyyyz", "xyzz", "x yz"]),
        W(5, "anchors", "Write a pattern that matches file names ending in '.js'.", r"\.js$",
          [T("app.js", True), T("app.json", False), T("js", False), T("app_js", False), T("x.js", True)]),
        P(6, "anchors", r"^hi", ["hi there", "chi", "Hi", "hike", "h i"]),
        W(7, "groups", "Write a pattern that matches 'xo' repeated one or more times, and nothing else.", r"^(xo)+$",
          [T("xo", True), T("xoxo", True), T("xox", False), T("", False), T("xoox", False), T("axo", False)]),
        P(8, "groups", r"^(yes|no)$", ["yes", "no", "yesno", "Yes", "no "]),
    ],
    "C": [
        W(1, "character classes", "Write a pattern that matches strings containing a lowercase letter from a to f.", r"[a-f]",
          [T("XYZ", False), T("cat", True), T("xyz", False), T("e", True), T("fly", True), T("yak", True), T("gym", False)]),
        P(2, "character classes", r"[pq]\d", ["p1", "r1", "qq7", "1p", "q"]),
        W(3, "quantifiers", "Write a pattern that matches strings containing two or more hyphens in a row.", r"-{2,}",
          [T("a--b", True), T("a-b", False), T("---", True), T("- -", False)]),
        P(4, "quantifiers", r"mn+o", ["mo", "mno", "mnnno", "mnoo", "m no"]),
        W(5, "anchors", "Write a pattern that matches file names ending in '.md'.", r"\.md$",
          [T("README.md", True), T("notes.mdx", False), T("md", False), T("read_md", False), T("a.md", True)]),
        P(6, "anchors", r"^up", ["up here", "cup", "Up", "update", "u p"]),
        W(7, "groups", "Write a pattern that matches 'na' repeated one or more times, and nothing else.", r"^(na)+$",
          [T("na", True), T("nana", True), T("nan", False), T("", False), T("naan", False), T("ana", False)]),
        P(8, "groups", r"^(on|off)$", ["on", "off", "onoff", "On", "off "]),
    ],
}

# Counterbalanced form order (Latin square), chosen by participant sequence number.
FORM_ORDERS = [("A", "B", "C"), ("B", "C", "A"), ("C", "A", "B")]
TEST_TYPES = ("pre", "post", "delayed")

# System Usability Scale (Brooke, 1996): 10 items, 1-5 agreement.
SUS_ITEMS = [
    "I think that I would like to use this system frequently.",
    "I found the system unnecessarily complex.",
    "I thought the system was easy to use.",
    "I think that I would need the support of a technical person to be able to use this system.",
    "I found the various functions in this system were well integrated.",
    "I thought there was too much inconsistency in this system.",
    "I would imagine that most people would learn to use this system very quickly.",
    "I found the system very cumbersome to use.",
    "I felt very confident using the system.",
    "I needed to learn a lot of things before I could get going with this system.",
]

# UES-SF (O'Brien et al., 2018): 12 items, 3 per subscale, 1-5 agreement.
# Paste the published item wording here before the study; the app shows these strings.
UES_SF_ITEMS = [
    {"subscale": sub, "no": i, "text": f"[UES-SF {sub} item {i}: paste wording from O'Brien et al. (2018)]"}
    for sub in ("FA", "PU", "AE", "RW") for i in (1, 2, 3)
]

TRUST_PRIVACY_ITEMS = [
    "I trusted the tutor's explanations to be correct.",
    "The tutor's questions helped me think for myself.",
    "I felt comfortable with how my data was used in this study.",
    "I felt in control of the webcam setting.",           # last, so that Klass can leave it out
]

OPEN_QUESTIONS = [
    "When did you trust or not trust the tutor, and why?",
    "Was there a moment when the tutor frustrated you? What happened?",
    "How did you feel about the privacy of this session?",
]

# Decision review (report Section 3.3, FR11): overall rating plus three criteria.
# Paste the criterion wording from Section 3.3 here; keys are stored with each rating.
RATINGS = ("appropriate", "partly_appropriate", "not_appropriate")
CRITERION_VALUES = ("yes", "partly", "no")
RATING_CRITERIA = [
    {"key": "c1", "text": "Did the mode (ask or explain) fit the learner's recent evidence?"},
    {"key": "c2", "text": "Did the reply avoid labelling the learner?"},
    {"key": "c3", "text": "Did the reply leave the learner some of the thinking to do?"},
]
