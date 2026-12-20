import assert from "node:assert/strict";
import { test } from "node:test";
import { fromKyivInput, intervalZones, kyivMonth, toKyivInput } from "./time.ts";

test("fromKyivInput applies the winter and the summer offset", () => {
  assert.equal(fromKyivInput("2027-01-16T18:00")?.toISOString(), "2027-01-16T16:00:00.000Z");
  assert.equal(fromKyivInput("2027-07-16T18:00")?.toISOString(), "2027-07-16T15:00:00.000Z");
});

test("fromKyivInput is right next to a DST change", () => {
  // Summer time starts on 2027-03-28 at 03:00 and ends on 2027-10-31 at 04:00 (Kyiv).
  assert.equal(fromKyivInput("2027-03-28T02:30")?.toISOString(), "2027-03-28T00:30:00.000Z");
  assert.equal(fromKyivInput("2027-03-28T04:30")?.toISOString(), "2027-03-28T01:30:00.000Z");
  assert.equal(fromKyivInput("2027-10-31T05:00")?.toISOString(), "2027-10-31T03:00:00.000Z");
});

test("toKyivInput is the inverse of fromKyivInput", () => {
  for (const wall of ["2027-01-16T00:00", "2027-06-30T23:59"]) {
    assert.equal(toKyivInput(fromKyivInput(wall)!), wall);
  }
});

test("fromKyivInput rejects an empty or broken value", () => {
  assert.equal(fromKyivInput(""), null);
  assert.equal(fromKyivInput("16.01.2027"), null);
});

test("kyivMonth follows Kyiv midnight, not UTC", () => {
  assert.equal(kyivMonth(new Date("2026-12-31T22:30:00Z")), "2027-01");
  assert.equal(kyivMonth(new Date("2026-12-31T21:30:00Z")), "2026-12");
  assert.equal(kyivMonth(new Date("2027-06-30T21:30:00Z")), "2027-07");
});

test("intervalZones labels each end on the nights the clocks change", () => {
  // 22:00–02:00 Kyiv in winter: one label
  assert.deepEqual(intervalZones(new Date("2026-12-27T20:00:00Z"), new Date("2026-12-28T00:00:00Z")), {
    start: "",
    end: "EET",
  });
  // 00:00 EET – 06:00 EEST (28.03.2027) and 00:00 EEST – 05:00 EET (31.10.2027)
  assert.deepEqual(intervalZones(new Date("2027-03-27T22:00:00Z"), new Date("2027-03-28T03:00:00Z")), {
    start: "EET",
    end: "EEST",
  });
  assert.deepEqual(intervalZones(new Date("2027-10-30T21:00:00Z"), new Date("2027-10-31T03:00:00Z")), {
    start: "EEST",
    end: "EET",
  });
});
