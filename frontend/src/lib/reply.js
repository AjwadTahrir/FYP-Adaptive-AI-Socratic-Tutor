// How a tutor reply is laid out. Everything here is worked out from the words the learner can already read and
// from what the learner just did, by the same rule in both versions of the tutor. The server's action code is
// never sent to the page, so the layout cannot tell a learner which version they are using.

/** Splits off a closing question: {lead, question}. Marks inside `code` do not end a sentence. */
export function splitReply(text) {
  const t = String(text || "").trim();
  let code = false, start = 0;
  for (let i = 0; i < t.length; i += 1) {
    if (t[i] === "`") code = !code;
    if (code || !".!?".includes(t[i])) continue;
    let j = i + 1;
    while (j < t.length && "”’\"')".includes(t[j])) j += 1;
    if (j < t.length && /\s/.test(t[j])) start = j + 1;
  }
  return /\?[”’"')]*$/.test(t) ? { lead: t.slice(0, start).trim(), question: t.slice(start).trim() } : { lead: t, question: "" };
}

/** question, hint or explanation. `asked` is the kind of the learner's turn just before the reply. */
export function replyKind(text, asked) {
  if (asked === "hint") return "hint";
  const { lead, question } = splitReply(text);
  return question && lead.length <= 120 ? "question" : "explanation";
}
