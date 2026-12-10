import assert from "node:assert/strict";
import { test } from "node:test";
import { bestNightDate, heatLevel, nightShortDate, nightTitle, nightWeekday } from "./night.ts";

test("heatLevel splits 0..100 into five steps", () => {
  assert.deepEqual([0, 19.9, 20, 59.9, 60, 80, 100].map(heatLevel), [0, 0, 1, 2, 3, 4, 4]);
});

test("bestNightDate skips nights without a forecast and without darkness", () => {
  const nights = [
    { date: "2026-12-10", q: 41 },
    { date: "2026-12-11", q: null },
    { date: "2026-12-12", q: 73 },
    { date: "2026-12-13", q: 73 },
  ];
  assert.equal(bestNightDate(nights), "2026-12-12");
  assert.equal(bestNightDate([{ date: "2026-06-21", q: 0 }]), null);
  assert.equal(bestNightDate([]), null);
});

test("a night is named by its evening and the next morning", () => {
  assert.equal(nightShortDate("2026-12-31"), "31.12");
  assert.equal(nightWeekday("2026-12-10"), "чт");
  assert.equal(nightTitle("2026-12-31"), "Ніч 31 грудня → 1 січня");
});
