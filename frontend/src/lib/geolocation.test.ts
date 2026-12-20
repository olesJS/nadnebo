import assert from "node:assert/strict";
import { test } from "node:test";
import { failureFromCode, roundPoint, roundToTenth } from "./geolocation.ts";

test("coordinates are rounded to 0.1°", () => {
  assert.deepEqual(roundPoint({ lat: 49.84193, lon: 24.03157 }), { lat: 49.8, lon: 24 });
  assert.equal(roundToTenth(-0.04), 0);
  assert.equal(roundToTenth(-33.86), -33.9);
  assert.equal(roundToTenth(179.96), 180);
});

test("browser error codes map to failures", () => {
  assert.equal(failureFromCode(1), "denied");
  assert.equal(failureFromCode(2), "unavailable");
  assert.equal(failureFromCode(3), "timeout");
  assert.equal(failureFromCode(0), "unavailable");
});
