// Plain names for the codes in the logs, in one place.
export const SKILLS = { classes: "Character classes", quantifiers: "Quantifiers", anchors: "Anchors", groups: "Groups and alternation" };
export const CONDITIONS = { diagnosis: "Struggle + diagnosis", struggle: "Struggle only" };
export const ACTIONS = {
  guiding_question: "Guiding question", general_hint: "General hint", general_explanation: "General explanation",
  targeted_question: "Targeted question", specific_hint: "Specific hint", targeted_explanation: "Targeted explanation",
  worked_example: "Worked example", ask_why: "Ask why it works", check_question: "Check question", next_problem: "Next problem",
};
export const STATUSES = { ok: "First draft passed", regenerated: "Second draft used", fallback: "Fallback text", fixed: "Fixed text" };
export const LEVELS = { independent: "Independent", guided: "Guided", explain: "Explain" };
export const KINDS = { attempt: "Attempt", hint: "Hint request", stuck: "Said “I'm stuck”", fine: "Said they are fine", message: "Tutor", check: "Check answer", reply: "Reply", skip: "Skip" };
export const num = (v, d = 2) => (v == null ? "–" : Number(v).toFixed(d));
export const pct = (v) => (v == null ? "–" : `${Math.round(100 * v)}%`);
export const when = (iso) => new Date(iso).toLocaleString(undefined, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
