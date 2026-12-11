import assert from "node:assert/strict";
import { test } from "node:test";
import { findOverlap, formatPeriod, pickSlot, selectedSlots, timelineSlots } from "./bookings.ts";
import { formatLocalTime } from "./time.ts";

const labels = (slots: { start: Date }[]) => slots.map((s) => formatLocalTime(s.start));

test("timelineSlots covers a Kyiv evening in half hours", () => {
  const slots = timelineSlots("2027-01-16");
  assert.equal(slots.length, 14);
  assert.equal(slots[0].start.toISOString(), "2027-01-16T15:00:00.000Z"); // 17:00 EET
  assert.equal(slots[13].end.toISOString(), "2027-01-16T22:00:00.000Z"); // 24:00 EET
  // Summer time moves the instants, not the wall clock.
  assert.equal(timelineSlots("2027-07-16")[0].start.toISOString(), "2027-07-16T14:00:00.000Z");
});

test("timelineSlots widens the window to an event past midnight or before 17:00", () => {
  const late = timelineSlots("2027-01-16", {
    start: new Date("2027-01-16T20:00:00Z"), // 22:00
    end: new Date("2027-01-16T23:15:00Z"), // 01:15
  });
  assert.equal(labels(late)[0], "17:00");
  assert.equal(labels(late).at(-1), "02:00");

  const early = timelineSlots("2027-01-16", {
    start: new Date("2027-01-16T10:00:00Z"), // 12:00
    end: new Date("2027-01-16T12:00:00Z"),
  });
  assert.equal(labels(early)[0], "11:00");

  const long = timelineSlots("2027-01-16", {
    start: new Date("2027-01-16T16:00:00Z"),
    end: new Date("2027-01-20T16:00:00Z"),
  });
  assert.equal(long.length, 48);
});

test("pickSlot takes a start, then an end, then starts over", () => {
  const first = pickSlot(null, 1, 5);
  assert.deepEqual(selectedSlots(first), { lo: 5, hi: 5 });
  const second = pickSlot(first, 1, 2); // clicked backwards
  assert.deepEqual(selectedSlots(second), { lo: 2, hi: 5 });
  assert.deepEqual(pickSlot(second, 1, 7), { gearId: 1, first: 7, second: null });
  assert.deepEqual(pickSlot(first, 2, 7), { gearId: 2, first: 7, second: null }); // other gear
});

test("findOverlap treats periods as half-open and skips freed ones", () => {
  const booking = { starts_at: "2027-01-16T16:00:00Z", ends_at: "2027-01-16T18:00:00Z", status: "requested" };
  const at = (start: string, end: string) => ({
    start: new Date(`2027-01-16T${start}:00Z`),
    end: new Date(`2027-01-16T${end}:00Z`),
  });
  assert.equal(findOverlap([booking], at("17:30", "19:00")), booking);
  assert.equal(findOverlap([booking], at("15:00", "16:30")), booking);
  assert.equal(findOverlap([booking], at("18:00", "19:00")), undefined);
  assert.equal(findOverlap([booking], at("15:00", "16:00")), undefined);
  for (const status of ["cancelled", "returned"]) {
    assert.equal(findOverlap([{ ...booking, status }], at("16:00", "18:00")), undefined);
  }
});

test("formatPeriod names the second date only when the period runs past midnight", () => {
  assert.equal(formatPeriod("2027-01-16T16:00:00Z", "2027-01-16T18:00:00Z"), "16.01 18:00–20:00");
  assert.equal(formatPeriod("2027-01-16T21:30:00Z", "2027-01-16T22:00:00Z"), "16.01 23:30–00:00");
  assert.equal(formatPeriod("2027-01-16T21:00:00Z", "2027-01-16T23:00:00Z"), "16.01 23:00 – 17.01 01:00");
});
