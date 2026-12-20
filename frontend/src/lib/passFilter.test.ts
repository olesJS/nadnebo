import assert from "node:assert/strict";
import { test } from "node:test";
import { groupsByNorad, leoGroups, matchesGroup, matchesKnown, PASS_PAGE_SIZE, visibleRows } from "./passFilter.ts";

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

test("pass filters: groups come from LEO objects only", () => {
  const catalog = [
    { norad_id: 25544, orbit_type: "LEO", groups: ["stations", "visual"] },
    { norad_id: 40294, orbit_type: "MEO", groups: ["gnss"] },
    { norad_id: 20580, orbit_type: "LEO", groups: ["science"] },
  ];
  assert.deepEqual(leoGroups(catalog), ["science", "stations", "visual"]);
  const groups = groupsByNorad(catalog);
  assert.equal(matchesGroup(25544, "visual", groups), true);
  assert.equal(matchesGroup(20580, "visual", groups), false);
  assert.equal(matchesGroup(99999, "visual", groups), false);
  assert.equal(matchesGroup(20580, "", groups), true);
  assert.equal(matchesGroup(20580, "visual", undefined), true);
});
