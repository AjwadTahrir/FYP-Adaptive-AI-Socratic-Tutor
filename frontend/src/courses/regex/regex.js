// Regular expression syntax for display only: colours, bracket pairs and a hint while typing.
// The server decides whether a pattern is valid and correct.

/** Tokens as {kind, text, start, end}. Joining the texts gives the pattern back. */
export function tokens(pattern) {
  const out = [];
  const add = (kind, text, start) => out.push({ kind, text, start, end: start + text.length });
  let i = 0;
  while (i < pattern.length) {
    const c = pattern[i];
    let len = 1, kind = "literal";
    if (c === "\\") { len = Math.min(2, pattern.length - i); kind = "escape"; }
    else if (c === "[") {
      let j = i + 1;
      if (pattern[j] === "^") j += 1;
      if (pattern[j] === "]") j += 1;
      while (j < pattern.length && pattern[j] !== "]") j += pattern[j] === "\\" ? 2 : 1;
      if (j < pattern.length) len = j + 1 - i;
      kind = "class";
    }
    else if (c === "(" || c === ")" || c === "|") { kind = "group"; if (pattern.startsWith("(?:", i)) len = 3; }
    else if (c === "^" || c === "$") kind = "anchor";
    else if (c === "*" || c === "+" || c === "?") kind = "quant";
    else if (c === ".") kind = "class";
    else if (c === "{") {
      const m = /^\{\d*,?\d*\}/.exec(pattern.slice(i));
      if (m && /\d/.test(m[0])) { len = m[0].length; kind = "quant"; }
    }
    add(kind, pattern.slice(i, i + len), i);
    i += len;
  }
  return out;
}

/** The bracket pair at the caret, as two positions, or null. The caret counts on either side of a bracket. */
export function pairAt(pattern, caret) {
  const open = [], pairs = [];
  for (const t of tokens(pattern)) {
    if (t.kind === "group" && t.text[0] === "(") open.push(t.start);
    else if (t.text === ")" && open.length) pairs.push([open.pop(), t.start]);
    else if (t.kind === "class" && t.text.length > 1) pairs.push([t.start, t.end - 1]);
    else if (t.kind === "quant" && t.text.length > 1) pairs.push([t.start, t.end - 1]);
  }
  return pairs.find((p) => p.some((x) => x === caret || x === caret - 1)) || null;
}

/** One short remark about an unfinished pattern, or null. */
export function unfinished(pattern) {
  let depth = 0;
  for (const t of tokens(pattern)) {
    if (t.kind === "class" && t.text === "[") return "This [ has no closing ] yet.";
    if (t.text === "\\") return "A backslash needs a character after it.";
    if (t.kind === "group" && t.text[0] === "(") depth += 1;
    if (t.text === ")") depth -= 1;
    if (depth < 0) return "This ) has no opening ( before it.";
  }
  return depth ? "This ( has no closing ) yet." : null;
}

const LONGEST = 80;

/** Levels of repetition inside repetition: `(a+)+` has two. Deep nesting is what makes a pattern slow. */
export function repeatDepth(pattern) {
  const stack = [0];
  let last = 0, deepest = 0;                        // `last`: depth of the item just read
  const keep = () => { stack[stack.length - 1] = Math.max(stack[stack.length - 1], last); deepest = Math.max(deepest, last); };
  for (const t of tokens(pattern)) {
    if (t.kind === "group" && t.text[0] === "(") { stack.push(0); last = 0; }
    else if (t.kind === "group" && t.text === ")") { last = stack.length > 1 ? stack.pop() : 0; keep(); }
    else if (t.kind === "quant") { last += 1; keep(); }
    else last = 0;
  }
  return deepest;
}

/** Prepares a pattern for the lesson strings, in the browser only. Returns {find} or {problem}.
    Bounded: short patterns, at most two levels of repetition, and only the short strings of the lesson. */
export function compile(pattern) {
  if (!pattern) return { problem: "Write a pattern to see what it finds." };
  if (pattern.length > LONGEST) return { problem: `Keep it under ${LONGEST} characters here.` };
  if (repeatDepth(pattern) > 2) return { problem: "Too many repeats inside repeats to run here." };
  let rx;
  try { rx = new RegExp(pattern.replace(/\{,(\d+)\}/g, "{0,$1}")); } catch { return { problem: unfinished(pattern) || "This pattern is not complete yet." }; }
  return { find: (text) => { const m = rx.exec(String(text).slice(0, 60)); return m ? [m.index, m.index + m[0].length] : null; } };
}

/** What it takes to turn one text into another, character by character: [{op: "same" | "out" | "in", text}]. */
export function change(from, to) {
  const n = from.length, m = to.length;
  const lcs = Array.from({ length: n + 1 }, () => new Array(m + 1).fill(0));
  for (let i = n - 1; i >= 0; i -= 1) for (let j = m - 1; j >= 0; j -= 1) lcs[i][j] = from[i] === to[j] ? lcs[i + 1][j + 1] + 1 : Math.max(lcs[i + 1][j], lcs[i][j + 1]);
  const out = [];
  const add = (op, c) => { const last = out[out.length - 1]; if (last?.op === op) last.text += c; else out.push({ op, text: c }); };
  let i = 0, j = 0;
  while (i < n || j < m) {
    if (i < n && j < m && from[i] === to[j]) { add("same", from[i]); i += 1; j += 1; }
    else if (j >= m || (i < n && lcs[i + 1][j] >= lcs[i][j + 1])) { add("out", from[i]); i += 1; }
    else { add("in", to[j]); j += 1; }
  }
  return out;
}
