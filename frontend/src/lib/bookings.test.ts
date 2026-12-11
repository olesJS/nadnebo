import assert from "node:assert/strict";
import { test } from "node:test";
import { bookingBlocks, findOverlap, formatPeriod, nightOf, pickSlot, selectedSlots, timelineSlots } from "./bookings.ts";
import { formatLocalTime } from "./time.ts";

const labels = (slots: { start: Date }[]) => slots.map((s) => formatLocalTime(s.start));

test("timelineSlots covers a Kyiv night in half hours, across midnight", () => {
  const slots = timelineSlots("2027-01-16");
  assert.equal(slots.length, 28);
  assert.equal(slots[0].start.toISOString(), "2027-01-16T15:00:00.000Z"); // 17:00 EET
  assert.equal(slots[27].end.toISOString(), "2027-01-17T05:00:00.000Z"); // 07:00 EET next day
  assert.deepEqual(labels(slots).slice(13, 15), ["23:30", "00:00"]);
  // Summer time moves the instants, not the wall clock.
  assert.equal(timelineSlots("2027-07-16")[0].start.toISOString(), "2027-07-16T14:00:00.000Z");
});

test("timelineSlots keeps 07:00 as the end on the nights the clocks change", () => {
  const spring = timelineSlots("2027-03-27"); // 03:00 jumps to 04:00
  assert.equal(spring.length, 26);
  assert.equal(formatLocalTime(spring.at(-1)!.end), "07:00");
  const autumn = timelineSlots("2027-10-30"); // 04:00 falls back to 03:00
  assert.equal(autumn.length, 30);
  assert.equal(formatLocalTime(autumn.at(-1)!.end), "07:00");
});

test("nightOf stays on the previous evening until 07:00", () => {
  assert.equal(nightOf(new Date("2027-01-16T22:30:00Z")), "2027-01-16"); // 00:30 on the 17th
  assert.equal(nightOf(new Date("2027-01-17T04:59:00Z")), "2027-01-16"); // 06:59
  assert.equal(nightOf(new Date("2027-01-17T05:00:00Z")), "2027-01-17"); // 07:00
  assert.equal(nightOf(new Date("2026-12-31T23:00:00Z")), "2026-12-31"); // 01:00 on New Year
});

test("bookingBlocks draws a booking across midnight as one block", () => {
  const slots = timelineSlots("2027-01-16");
  const booking = (from: string, to: string, status = "confirmed") => ({
    starts_at: `2027-01-${from}:00Z`,
    ends_at: `2027-01-${to}:00Z`,
    status,
  });
  const overMidnight = booking("16T21:00", "16T23:00"); // 23:00–01:00
  const next = booking("16T23:00", "17T00:00"); // 01:00–02:00, adjacent
  const fromBefore = booking("16T12:00", "16T16:00"); // 14:00–18:00, starts off screen
  const freed = booking("17T01:00", "17T02:00", "cancelled");
  assert.deepEqual(bookingBlocks([overMidnight, next, fromBefore, freed], slots), [
    { booking: overMidnight, first: 12, count: 4 },
    { booking: next, first: 16, count: 2 },
    { booking: fromBefore, first: 0, count: 2 },
  ]);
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
