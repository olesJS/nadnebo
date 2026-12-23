import assert from "node:assert/strict";
import { test } from "node:test";
import {
  bestNightDate,
  eveningOf,
  heatLevel,
  moonNote,
  nightShortDate,
  nightTitle,
  nightWeekday,
  passDuring,
} from "./night.ts";

test("heatLevel splits 0..100 into five steps", () => {
  assert.deepEqual([0, 19.9, 20, 59.9, 60, 80, 100].map(heatLevel), [0, 0, 1, 2, 3, 4, 4]);
});

test("bestNightDate skips nights without a forecast and without darkness", () => {
  const nights = [
    { date: "2026-12-10", q: 41, weather_share: 1 },
    { date: "2026-12-11", q: null, weather_share: 0 },
    { date: "2026-12-12", q: 73, weather_share: 1 },
    { date: "2026-12-13", q: 73, weather_share: 1 },
  ];
  assert.equal(bestNightDate(nights), "2026-12-12");
  assert.equal(bestNightDate([{ date: "2026-06-21", q: 0, weather_share: 1 }]), null);
  assert.equal(bestNightDate([]), null);
});

test("bestNightDate passes over a night the forecast covers only in part", () => {
  const nights = [
    { date: "2026-12-23", q: 20, weather_share: 1 },
    { date: "2026-12-29", q: 60, weather_share: 0.59 },
  ];
  assert.equal(bestNightDate(nights), "2026-12-23");
  assert.equal(bestNightDate([{ date: "2026-12-29", q: 60, weather_share: 0.89 }]), null);
});

test("a night is named by its evening and the next morning", () => {
  assert.equal(nightShortDate("2026-12-31"), "31.12");
  assert.equal(nightWeekday("2026-12-10"), "чт");
  assert.equal(nightTitle("2026-12-31"), "Ніч 31 грудня → 1 січня");
});

test("eveningOf assigns an early-hours start to the previous evening", () => {
  assert.equal(eveningOf("2027-01-16T18:00"), "2027-01-16");
  assert.equal(eveningOf("2027-01-01T01:30"), "2026-12-31");
});

test("moonNote tells what the Moon does from the event start on", () => {
  const start = "2027-01-16T16:00:00Z";
  const set = "2027-01-16T17:40:00Z";
  assert.deepEqual(moonNote(null, set, start), { text: "зайде", at: set });
  assert.deepEqual(moonNote("2027-01-17T01:00:00Z", "2027-01-16T13:00:00Z", start), {
    text: "зійде",
    at: "2027-01-17T01:00:00Z",
  });
  assert.deepEqual(moonNote(null, "2027-01-16T13:00:00Z", start), { text: "зайшов", at: null });
  assert.deepEqual(moonNote("2027-01-16T13:00:00Z", null, start), { text: "над горизонтом", at: null });
  assert.equal(moonNote(null, null, start), null);
});

test("passDuring picks a pass of the satellite that overlaps the event", () => {
  const pass = (norad_id: number, from: string, to: string) => ({
    norad_id,
    vis_start_at: `2027-01-16T${from}:00Z`,
    vis_end_at: `2027-01-16T${to}:00Z`,
  });
  const list = [pass(25544, "14:00", "14:05"), pass(20580, "16:10", "16:14"), pass(25544, "16:25", "16:30")];
  assert.equal(passDuring(list, 25544, "2027-01-16T16:00:00Z", "2027-01-16T19:00:00Z"), list[2]);
  assert.equal(passDuring(list, 25544, "2027-01-16T17:00:00Z", "2027-01-16T19:00:00Z"), undefined);
});
