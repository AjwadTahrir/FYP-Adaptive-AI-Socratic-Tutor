import assert from "node:assert/strict";
import test from "node:test";
import { delayedTestIcs, icsText, icsTime } from "./calendar.js";

test("times are UTC basic format", () => {
  assert.equal(icsTime("2027-01-04T09:15:00+08:00"), "20270104T011500Z");
});

test("text is escaped", () => {
  assert.equal(icsText("a, b; c\\d\ne"), "a\\, b\\; c\\\\d\\ne");
});

test("delayed-test reminder", () => {
  const ics = delayedTestIcs({ opensAt: "2027-01-04T01:15:00Z", code: "AB12CD34",
                               url: "https://example.test/#/return", now: new Date("2026-12-28T00:00:00Z") });
  const lines = ics.split("\r\n");
  assert.ok(ics.endsWith("\r\n"));
  assert.equal(lines[0], "BEGIN:VCALENDAR");
  assert.ok(lines.includes("DTSTART:20270104T011500Z"));
  assert.ok(lines.includes("DTEND:20270104T014500Z"));
  assert.ok(lines.includes("TRIGGER:PT0M"));
  assert.ok(lines.every((l) => l.length <= 75), "lines are folded");
  const unfolded = ics.replace(/\r\n /g, "");
  assert.match(unfolded, /Your participant code: AB12CD34/);
  assert.match(unfolded, /https:\/\/example\.test\/#\/return/);
  assert.equal((unfolded.match(/BEGIN:VEVENT/g) || []).length, 1);
});
