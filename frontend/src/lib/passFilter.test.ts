import assert from "node:assert/strict";
import { test } from "node:test";
import { matchesKnown, PASS_PAGE_SIZE, visibleRows } from "./passFilter.ts";

test("unknown brightness is hidden unless the switch is on", () => {
  assert.equal(matchesKnown(null, false), false);
  assert.equal(matchesKnown(null, true), true);
  assert.equal(matchesKnown(3.2, false), true);
  assert.equal(matchesKnown(-1, true), true);
});

test("the table renders at most one page per click", () => {
  assert.equal(PASS_PAGE_SIZE, 200);
  assert.equal(visibleRows(35, 1), 35);
  assert.equal(visibleRows(1500, 1), 200);
  assert.equal(visibleRows(1500, 2), 400);
  assert.equal(visibleRows(1500, 8), 1500);
  assert.equal(visibleRows(1500, 0), 200);
});
