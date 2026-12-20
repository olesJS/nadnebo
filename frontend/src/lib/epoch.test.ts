import assert from "node:assert/strict";
import { test } from "node:test";
import { formatElementsAge, newestPastEpoch } from "./epoch.ts";

const now = new Date("2026-12-20T18:45:00Z");

test("the data freshness ignores epochs from the future", () => {
  const epochs = [new Date("2026-12-20T09:58:30Z"), new Date("2026-12-23T03:14:41Z"), new Date("2026-12-20T11:45:29Z")];
  assert.deepEqual(newestPastEpoch(epochs, now), new Date("2026-12-20T11:45:29Z"));
  assert.equal(newestPastEpoch([new Date("2026-12-23T00:00:00Z")], now), null);
  assert.equal(newestPastEpoch([], now), null);
});

test("the age of elements is never negative", () => {
  assert.equal(formatElementsAge(new Date("2026-12-20T13:45:00Z"), now), "5 год");
  assert.equal(formatElementsAge(new Date("2026-12-18T09:45:00Z"), now), "2,4 доби");
  assert.equal(formatElementsAge(new Date("2026-12-23T03:14:41Z"), now), "прогноз на 2,3 доби вперед");
  assert.equal(formatElementsAge(new Date("2026-12-20T21:45:00Z"), now), "прогноз на 3 год вперед");
  assert.equal(formatElementsAge(now, now), "0 год");
});
