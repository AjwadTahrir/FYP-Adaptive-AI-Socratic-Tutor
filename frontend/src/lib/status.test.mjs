import assert from "node:assert/strict";
import test from "node:test";
import { fact, label } from "./status.js";

const row = (x) => ({ status: "not_started", lesson_done: false, practice: "none", solved: 0, problems: 3, minutes: 3, ...x });
const says = (x) => [label(row(x)), fact(row(x))];

test("a skill nobody has opened is not started", () => {
  assert.deepEqual(says({}), ["Not started", "Lesson, about 3 minutes"]);
});

test("a skill with any work is never called not started", () => {
  assert.deepEqual(says({ lesson_done: true }), [null, "Lesson read"]);
  assert.deepEqual(says({ lesson_done: true, practice: "open" }), [null, "Practice started"]);
  assert.deepEqual(says({ lesson_done: true, practice: "done" }), [null, "Practice finished, none solved"]);
});

test("a finished practice with nothing solved is not called practising", () => {
  assert.deepEqual(says({ status: "practising", lesson_done: true, practice: "done" }), [null, "Practice finished, none solved"]);
});

test("labels that agree with the record stay", () => {
  assert.deepEqual(says({ status: "practising", lesson_done: true, practice: "open", solved: 1 }), ["Practising", "1 of 3 problems solved"]);
  assert.deepEqual(says({ status: "ready", lesson_done: true, practice: "done", solved: 3 }), ["Ready", "3 of 3 problems solved"]);
});
