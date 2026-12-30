"""The regular expressions course: skills, misconceptions, practice problems and check questions.

Practice problems, check questions, lesson examples and test items never share a task
(tests/test_course_content.py). Test items stay in app/content.py."""
from __future__ import annotations

from app.course.base import Misconception, Skill
from app.course.regex import edits as ed

SKILLS = (
    Skill("classes", "A", "Character classes", "Match one character from a set or a range", 1),
    Skill("quantifiers", "B", "Quantifiers", "Say how many times something repeats", 2),
    Skill("anchors", "C", "Anchors", "Tie a pattern to the start or the end", 3),
    Skill("groups", "D", "Groups and alternation", "Treat several characters as one unit", 4),
)

MISCONCEPTIONS = (
    Misconception(
        ed.CLASS_AS_GROUP, "classes", "Class used as a group", "Square and round brackets",
        "Square brackets are taken to hold whole words. They match a single character from the set.",
        "^[cat|dog]$", "exactly “cat” or “dog”",
        "Look at `{focus}`. How many characters can one pair of square brackets match?",
        "Square brackets always match exactly one character. `[me|us]` matches just “m”, “e”, “|”, “u” or “s”. "
        "Which kind of bracket keeps a whole word together?",
        "The part `{focus}` matches one single character from that set, not a whole word. Round brackets keep "
        "words whole: `(me|us)` matches “me” or “us”. Which brackets does your pattern need here?",
        "Take a different task: match exactly “pen” or “ink”. `^[pen|ink]$` accepts only single characters such "
        "as “p”. `^(pen|ink)$` accepts the two whole words. What does that change suggest for your own pattern?",
        note="How many characters does this part match?"),
    Misconception(
        ed.INCOMPLETE_RANGE, "classes", "Incomplete range", "Covering every character",
        "The character class leaves out some of the characters that the task allows.",
        "^[a-z]+$", "letters in either case",
        "Look at `{focus}`. Which characters does the task allow that this set does not include?",
        "A set matches only what is listed in it. `[a-c]` accepts “b” but not “B” or “2”. Compare the characters "
        "in the task with the ones in your set.",
        "The set `{focus}` leaves out some characters that the task allows. Several ranges can sit side by side "
        "in one set: `[a-cX-Z]` accepts “b” and also “Y”. What is missing from yours?",
        "Take a different task: match one character of a seat code, a digit or a letter from A to F. `[0-9]` "
        "misses the letters. `[0-9A-F]` covers both. Which characters still need a place in your set?",
        note="Which characters can this set match?"),
    Misconception(
        ed.UNESCAPED_DOT, "classes", "Unescaped dot", "A real full stop",
        "The dot is taken to mean a full stop. Without a backslash it matches any character.",
        "^[0-9]+.[0-9]+$", "digits, a full stop, digits",
        "Look at the `.` in your pattern. Which characters can it match?",
        "On its own, a dot matches any character: `a.c` accepts “a.c”, “abc” and “a-c”. What tells the pattern "
        "that you mean a real full stop?",
        "In your pattern the `.` accepts any character, not only a full stop. A backslash removes a symbol's "
        "special meaning: `\\?` is a real question mark. How would you write a real full stop?",
        "Take a different task: match “Mr. ” at the start of a name. `^Mr. ` also accepts “Mrs ”. `^Mr\\. ` "
        "accepts only the full stop. Where does your pattern need the same change?",
        note="Which characters can this match?"),
    Misconception(
        ed.STAR_PLUS, "quantifiers", "Star and plus confused", "Star or plus",
        "The symbols *, + and ? are mixed up, often by forgetting that * allows zero.",
        "^[0-9]*$", "one or more digits",
        "Look at `{focus}`. What is the smallest number of times that part can appear?",
        "Each symbol sets a minimum: `*` allows none at all, `+` needs at least one, and `?` allows none or one. "
        "What is the smallest number the task allows?",
        "The symbol after an item sets how often it may appear. `b*` accepts an empty string, but `b+` does not, "
        "and `b?` stops at one. Which of these fits the smallest and largest number in the task?",
        "Take a different task: “w” followed by at least one “o”. `^wo*$` also accepts “w” alone. `^wo+$` needs "
        "at least one “o”. Which symbol does your own pattern need?",
        note="What is the smallest number this allows?"),
    Misconception(
        ed.REPEAT_COUNT, "quantifiers", "Wrong repeat count", "Counting repeats",
        "The numbers in the curly brackets do not match the count in the task.",
        "^[0-9]{3,}$", "exactly three digits",
        "Look at `{focus}`. Which numbers of repeats does it allow?",
        "The comma matters: `{2}` means exactly two, `{2,}` means two or more, and `{2,5}` means two to five. "
        "Which form fits the task?",
        "Curly brackets state the count: `k{2}` is exactly two, `k{2,}` has no upper limit, and `k{2,5}` stops at "
        "five. Read `{focus}` the same way. Which counts does it allow that the task does not, or the reverse?",
        "Take a different task: match exactly two capital letters. `^[A-Z]{2,}$` also accepts “ABC”. "
        "`^[A-Z]{2}$` stops at two. What should the numbers in your own pattern say?",
        note="Which numbers of repeats does this allow?"),
    Misconception(
        ed.ANCHORS, "anchors", "Missing or extra anchor", "Where the match starts and ends",
        "The pattern is not tied to the right place, so extra text is accepted or good text is refused.",
        "^cat", "exactly “cat”",
        "Think about the text around your match. What does your pattern say about what may come before it and after it?",
        "`^` ties the match to the start and `$` ties it to the end. Without one of them, extra text on that side "
        "is allowed. Which sides does the task fix?",
        "A pattern can match anywhere unless an anchor stops it. `^sun` accepts “sunny”, `sun$` accepts “fun in "
        "the sun”, and using both accepts only “sun”. Which sides should be fixed in this task?",
        "Take a different task: match exactly “open”. `^open` also accepts “opened”. `^open$` fixes both ends. "
        "Which ends does your own task ask you to fix?",
        note="What may come before and after the match?"),
    Misconception(
        ed.QUANTIFIER_SCOPE, "groups", "Quantifier scope", "What a quantifier repeats",
        "The quantifier is taken to repeat the whole word, not only the item before it.",
        "^ha{2,}$", "“ha” two or more times",
        "You have the right idea about repeating. Look at `{focus}`: which character, or characters, does it repeat here?",
        "A quantifier acts only on the item just before it. Compare what `e{2}` and `(we){2}` repeat. How could "
        "you make your word one item?",
        "`{focus}` repeats only the item directly before it, which is a single character here. Round brackets "
        "turn several characters into one item. Which characters should be repeated together?",
        "Take a different word: “we” three times. `^we{3}$` repeats only the “e”, so it matches “weee”. "
        "`^(we){3}$` repeats the whole word, so it matches “wewewe”. What would you change in your own pattern?",
        note="Which part of your expression does `{focus}` repeat?"),
    Misconception(
        ed.ALTERNATION_SCOPE, "groups", "Alternation scope", "How far “or” reaches",
        "The | is taken to separate two words. It separates everything on its left from everything on its right.",
        "^cat|dog$", "exactly “cat” or “dog”",
        "Look at the `|` in your pattern. What exactly is on its left side, and what is on its right side?",
        "`|` splits the whole pattern in two, anchors included. In `^am|pm$`, the `^` belongs only to “am”. How "
        "could you keep the choice in one place?",
        "The `|` divides everything around it, so each anchor belongs to only one of the choices. Round brackets "
        "limit how far it reaches. Which part of your pattern is the choice?",
        "Take a different task: match exactly “am” or “pm”. `^am|pm$` also accepts “amber”. `^(am|pm)$` applies "
        "both anchors to both choices. Where would brackets go in your own pattern?",
        note="What is on each side of this bar?"),
)


def _p(key, skill, title, prompt, reference, match, nomatch, codes, examples, hints=(), source=None):
    """match/nomatch: hidden test strings. examples: the few strings the learner is shown."""
    return dict(key=key, skill=skill, title=title, prompt=prompt, reference=reference, hints=list(hints),
                tests=[dict(text=x, match=True) for x in match] + [dict(text=x, match=False) for x in nomatch],
                misconceptions=list(codes), source=source,
                examples=[dict(text=x, match=x in match) for x in examples])


_READ = "Read the task once more and list what must be true of every string that matches."
_PARTS = "Split the task into parts and write the pattern for one part at a time."
_EXAMPLES = "Take one example string and follow your pattern through it, character by character."
HINTS = (_READ, _PARTS, _EXAMPLES)          # general hints: about the task, never about a particular mistake

PRACTICE = (
    _p("PA1", "classes", "Letters only",
       "Write a pattern that matches one or more letters, in upper or lower case, and nothing else.",
       "^[a-zA-Z]+$", ["Hello", "abc", "ABC", "x"], ["abc1", "1abc", "", "two words", "a_b"],
       (ed.INCOMPLETE_RANGE, ed.STAR_PLUS, ed.ANCHORS), ["Hello", "abc", "two words"]),
    _p("PA2", "classes", "Version number",
       "Write a pattern that matches digits, then a full stop, then digits, and nothing else.",
       r"^[0-9]+\.[0-9]+$", ["3.14", "10.5", "0.0"], ["3x14", "314", ".5", "5.", "v1.2", "1.2b"],
       (ed.UNESCAPED_DOT, ed.STAR_PLUS, ed.ANCHORS), ["3.14", "10.5", "5."]),
    _p("PA3", "classes", "Tea or milk",
       "Write a pattern that matches exactly “tea” or exactly “milk”, and nothing else.",
       "^(tea|milk)$", ["tea", "milk"], ["t", "m", "|", "teamilk", "iced tea", "milky", "teas", "oat milk"],
       (ed.CLASS_AS_GROUP, ed.ALTERNATION_SCOPE, ed.ANCHORS), ["tea", "milk", "milky"]),
    _p("PB1", "quantifiers", "A whole number",
       "Write a pattern that matches one or more digits and nothing else.",
       "^[0-9]+$", ["7", "42", "2048"], ["", "12a", "a12", "1 2"],
       (ed.STAR_PLUS, ed.ANCHORS), ["7", "2048", "12a"]),
    _p("PB2", "quantifiers", "Three digits",
       "Write a pattern that matches exactly three digits and nothing else.",
       "^[0-9]{3}$", ["123", "007", "999"], ["12", "1234", "a123", "123a", ""],
       (ed.REPEAT_COUNT, ed.ANCHORS), ["123", "007", "1234"]),
    _p("PB3", "quantifiers", "An owl's hoot",
       "Write a pattern that matches “h”, then two to four “o”s, then “t”, and nothing else.",
       "^ho{2,4}t$", ["hoot", "hooot", "hoooot"], ["hot", "ht", "hooooot", "shoot", "hoots"],
       (ed.REPEAT_COUNT, ed.ANCHORS), ["hoot", "hooot", "hot"]),
    _p("PC1", "anchors", "Error lines",
       "Write a pattern that matches lines that start with the word “Error”. Anything may follow it.",
       "^Error", ["Error: disk full", "Error", "Errors found"], ["An Error occurred", "error: low disk", "No Error"],
       (ed.ANCHORS,), ["Error: disk full", "An Error occurred"]),
    _p("PC2", "anchors", "All done",
       "Write a pattern that matches lines that end with the word “done”. Anything may come before it.",
       "done$", ["all done", "done", "homework is done"], ["done!", "done now", "not yet", "Done"],
       (ed.ANCHORS,), ["all done", "done now"]),
    _p("PC3", "anchors", "Just stop",
       "Write a pattern that matches the word “stop” and nothing else.",
       "^stop$", ["stop"], ["nonstop", "stops", "stop it", "Stop", "please stop now"],
       (ed.ANCHORS,), ["stop", "nonstop", "stops"]),
    _p("PD1", "groups", "Laughing out loud",
       "Write a pattern that matches “ha” repeated two or more times, and nothing else.",
       "^(ha){2,}$", ["haha", "hahaha"], ["ha", "hah", "hahah", "ahaha"],
       (ed.QUANTIFIER_SCOPE, ed.REPEAT_COUNT, ed.ANCHORS), ["haha", "hahaha", "ha"]),
    _p("PD2", "groups", "Cat or dog",
       "Write a pattern that matches exactly “cat” or exactly “dog”, and nothing else.",
       "^(cat|dog)$", ["cat", "dog"], ["cats", "hotdog", "catdog", "bird", "c", "|"],
       (ed.ALTERNATION_SCOPE, ed.CLASS_AS_GROUP, ed.ANCHORS), ["cat", "dog", "hotdog"]),
    _p("PD3", "groups", "Cha-cha-cha",
       "Write a pattern that matches “cha” repeated exactly three times, and nothing else.",
       "^(cha){3}$", ["chachacha"], ["chaaa", "chacha", "chachachacha", "cha", "chachachax", "xchachacha"],
       (ed.QUANTIFIER_SCOPE, ed.REPEAT_COUNT, ed.ANCHORS), ["chachacha", "chacha"]),
)

# One check question for each practice problem, on the same idea. The pairing is fixed, so both versions
# of the tutor ask the same question and the choice says nothing about a diagnosis.
CHECKS = (
    _p("CA1", "classes", "Room code",
       "Write a pattern that matches one or more capital letters or digits, and nothing else.",
       "^[A-Z0-9]+$", ["B12", "LAB", "404", "X"], ["b12", "", "B 12", "B-12", "404x"],
       (ed.INCOMPLETE_RANGE, ed.STAR_PLUS, ed.ANCHORS), ["B12", "b12"], source="PA1"),
    _p("CA2", "classes", "A price",
       "Write a pattern that matches one or more digits, then a full stop, then exactly two digits, and nothing else.",
       r"^[0-9]+\.[0-9]{2}$", ["4.50", "12.00"], ["4x50", "450", "4.5", "4.500", ".50", "RM4.50", "4.50 each"],
       (ed.UNESCAPED_DOT, ed.STAR_PLUS, ed.REPEAT_COUNT, ed.ANCHORS), ["4.50", "4.5"], source="PA2"),
    _p("CA3", "classes", "Bus or train",
       "Write a pattern that matches exactly “bus” or exactly “train”, and nothing else.",
       "^(bus|train)$", ["bus", "train"], ["b", "t", "|", "bustrain", "minibus", "trains", "busy", "a train"],
       (ed.CLASS_AS_GROUP, ed.ALTERNATION_SCOPE, ed.ANCHORS), ["bus", "minibus"], source="PA3"),
    _p("CB1", "quantifiers", "One small word",
       "Write a pattern that matches one or more lowercase letters and nothing else.",
       "^[a-z]+$", ["a", "word", "regex"], ["", "Word", "two words", "word1"],
       (ed.STAR_PLUS, ed.ANCHORS), ["word", "word1"], source="PB1"),
    _p("CB2", "quantifiers", "A postcode",
       "Write a pattern that matches exactly five digits and nothing else.",
       "^[0-9]{5}$", ["50603", "00100"], ["5060", "506033", "KL50603", "50603x", ""],
       (ed.REPEAT_COUNT, ed.ANCHORS), ["50603", "5060"], source="PB2"),
    _p("CB3", "quantifiers", "A short beep",
       "Write a pattern that matches “b”, then one to three “e”s, then “p”, and nothing else.",
       "^be{1,3}p$", ["bep", "beep", "beeep"], ["bp", "beeeep", "beeps", "a beep"],
       (ed.REPEAT_COUNT, ed.ANCHORS), ["beep", "bp"], source="PB3"),
    _p("CC1", "anchors", "Opening a letter",
       "Write a pattern that matches lines that start with “Dear”. Anything may follow it.",
       "^Dear", ["Dear Sir", "Dear", "Dearest friend"], ["Oh Dear", "dear all", "My Dear Watson"],
       (ed.ANCHORS,), ["Dear Sir", "Oh Dear"], source="PC1"),
    _p("CC2", "anchors", "Ends with cake",
       "Write a pattern that matches lines that end with “cake”. Anything may come before it.",
       "cake$", ["pancake", "cake", "a slice of cake"], ["cakes", "cake shop", "Cake"],
       (ed.ANCHORS,), ["pancake", "cakes"], source="PC2"),
    _p("CC3", "anchors", "Ready",
       "Write a pattern that matches the word “ready” and nothing else.",
       "^ready$", ["ready"], ["already", "ready?", "not ready", "Ready", "ready now"],
       (ed.ANCHORS,), ["ready", "already"], source="PC3"),
    _p("CD1", "groups", "No, no, no",
       "Write a pattern that matches “no” repeated two or more times, and nothing else.",
       "^(no){2,}$", ["nono", "nonono"], ["no", "noo", "non", "nonon", "onono"],
       (ed.QUANTIFIER_SCOPE, ed.REPEAT_COUNT, ed.ANCHORS), ["nono", "no"], source="PD1"),
    _p("CD2", "groups", "Sun or moon",
       "Write a pattern that matches exactly “sun” or exactly “moon”, and nothing else.",
       "^(sun|moon)$", ["sun", "moon"], ["sunny", "full moon", "sunmoon", "s", "|", "star"],
       (ed.ALTERNATION_SCOPE, ed.CLASS_AS_GROUP, ed.ANCHORS), ["sun", "sunny"], source="PD2"),
    _p("CD3", "groups", "The doorbell",
       "Write a pattern that matches “ding” repeated exactly two times, and nothing else.",
       "^(ding){2}$", ["dingding"], ["ding", "dingg", "dingdingding", "dingdingx", "xdingding"],
       (ed.QUANTIFIER_SCOPE, ed.REPEAT_COUNT, ed.ANCHORS), ["dingding", "ding"], source="PD3"),
)
