import assert from "node:assert/strict";
import test from "node:test";
import { pairAt, tokens, unfinished } from "./regex.js";

test("tokens join back to the pattern", () => {
  for (const p of ["^ha{2,}$", "^(?:a|b)+\\.[^\\]x-z]*$", "[]a]", "a{b}c{,3}", "(", "[abc", "x\\", ""])
    assert.equal(tokens(p).map((t) => t.text).join(""), p);
});

test("kinds", () => {
  assert.deepEqual(tokens("^(ha){2,}\\.[a-z]$").map((t) => t.kind),
    ["anchor", "group", "literal", "literal", "group", "quant", "escape", "class", "anchor"]);
  assert.equal(tokens("a{b}")[1].kind, "literal");
});

test("bracket pairs next to the caret", () => {
  assert.deepEqual(pairAt("^(ha){2,}$", 1), [1, 4]);
  assert.deepEqual(pairAt("^(ha){2,}$", 9), [5, 8]);
  assert.deepEqual(pairAt("((a)b)", 6), [0, 5]);
  assert.equal(pairAt("^(ha", 2), null);
  assert.equal(pairAt("\\(a\\)", 1), null);
});

test("remarks about unfinished patterns", () => {
  assert.match(unfinished("^(ha"), /closing \)/);
  assert.match(unfinished("[a-z"), /closing \]/);
  assert.match(unfinished("ha)"), /opening \(/);
  assert.match(unfinished("a\\"), /backslash/);
  assert.equal(unfinished("^(ha){2,}\\($"), null);
});
