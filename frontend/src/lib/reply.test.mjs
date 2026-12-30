import assert from "node:assert/strict";
import { test } from "node:test";
import { replyKind, splitReply } from "./reply.js";
import { change, compile, repeatDepth } from "../courses/regex/regex.js";

test("a closing question is split off, and code never ends a sentence", () => {
  assert.deepEqual(splitReply("Look at `a.b? c`. Which part repeats?"), { lead: "Look at `a.b? c`.", question: "Which part repeats?" });
  assert.deepEqual(splitReply("Which part repeats?"), { lead: "", question: "Which part repeats?" });
  assert.deepEqual(splitReply("Read it again."), { lead: "Read it again.", question: "" });
  assert.equal(splitReply("Does it match “ha”? Try `{2,}`.").question, "");
});

test("no words are lost when a reply is split", () => {
  for (const t of ["One. Two! Three?", "It matches “weee”. What would you change?", "Plain"]) {
    const { lead, question } = splitReply(t);
    assert.equal([lead, question].filter(Boolean).join(" "), t);
  }
});

test("the kind depends only on the visible words and the learner's own request", () => {
  assert.equal(replyKind("What does `+` repeat?", "attempt"), "question");
  assert.equal(replyKind("What does `+` repeat?", "hint"), "hint");
  assert.equal(replyKind("The plus repeats the item before it.", "stuck"), "explanation");
  assert.equal(replyKind(`${"Long worked text. ".repeat(12)}What would you change?`, "attempt"), "explanation");
});

test("lesson patterns run within limits", () => {
  assert.deepEqual(compile("[a-f][0-9]").find("xc4"), [1, 3]);
  assert.equal(compile("^the$").find("then"), null);
  assert.ok(compile("(la").problem);
  assert.ok(compile("").problem);
  assert.ok(compile("a".repeat(81)).problem);
  assert.equal(repeatDepth("(a+)+"), 2);
  assert.ok(compile("(((a+)+)+)+$").problem);
  assert.deepEqual(compile("^a{,2}$").find("aa"), [0, 2]);
});

test("the change between a pattern and its repair", () => {
  assert.deepEqual(change("^ha{2,}$", "^(ha){2,}$").filter((x) => x.op !== "same"), [{ op: "in", text: "(" }, { op: "in", text: ")" }]);
  for (const [a, b] of [["^cat", "^cat$"], ["[a-z]*", "[a-z]+"], ["", "a"], ["abc", ""]]) {
    const c = change(a, b);
    assert.equal(c.filter((x) => x.op !== "in").map((x) => x.text).join(""), a);
    assert.equal(c.filter((x) => x.op !== "out").map((x) => x.text).join(""), b);
  }
});
