import assert from "node:assert/strict";
import { test } from "node:test";
import type { TrackedSatellite } from "./orbit.ts";
import {
  activeFilters,
  applyGlobeFilter,
  horizonRows,
  matchesQuery,
  NO_FILTER,
  parseGlobeFilter,
  writeGlobeFilter,
} from "./globeFilter.ts";
import { matchesElevation, matchesWindow, parseMinElevation, parseWindow } from "./passFilter.ts";

const sat = (noradId: number, name: string, over: Partial<TrackedSatellite> = {}) =>
  ({ noradId, name, orbitType: "LEO", isFeatured: false, groups: ["active"], ...over }) as TrackedSatellite;

const all = [
  sat(25544, "ISS (ZARYA)", { isFeatured: true, groups: ["stations"] }),
  sat(48274, "CSS (TIANHE)", { groups: ["stations"] }),
  sat(40294, "GPS BIIF-10", { orbitType: "MEO", groups: ["gnss"] }),
  sat(36516, "SES-1", { orbitType: "GEO" }),
  sat(99999, "ISS DEBRIS", { isFeatured: false }),
];
const ids = (list: TrackedSatellite[]) => list.map((s) => s.noradId);

test("globe filter: group, orbit type, featured", () => {
  assert.deepEqual(ids(applyGlobeFilter(all, { ...NO_FILTER, group: "stations" })), [25544, 48274]);
  assert.deepEqual(ids(applyGlobeFilter(all, { ...NO_FILTER, orbit: "MEO" })), [40294]);
  assert.deepEqual(ids(applyGlobeFilter(all, { ...NO_FILTER, featured: true })), [25544]);
  assert.equal(applyGlobeFilter(all, NO_FILTER).length, 5);
});

test("globe filter: search by name part or NORAD, featured first", () => {
  assert.deepEqual(ids(applyGlobeFilter(all, { ...NO_FILTER, q: "zarya" })), [25544]);
  assert.deepEqual(ids(applyGlobeFilter(all, { ...NO_FILTER, q: "4827" })), [48274]);
  const iss = applyGlobeFilter([all[4], all[0]], { ...NO_FILTER, q: "iss" });
  assert.deepEqual(ids(iss), [25544, 99999]);
});

test("globe filter: URL round trip, junk ignored", () => {
  const filter = { group: "gnss", orbit: "MEO" as const, q: "gps", featured: true, minEl: 30 };
  const params = writeGlobeFilter(new URLSearchParams("at=1"), filter);
  assert.equal(params.toString(), "at=1&group=gnss&orbit=MEO&q=gps&featured=1&minEl=30");
  assert.deepEqual(parseGlobeFilter(params), filter);
  assert.deepEqual(parseGlobeFilter(new URLSearchParams("orbit=XYZ&featured=yes&minEl=20")), NO_FILTER);
  assert.equal(writeGlobeFilter(params, NO_FILTER).toString(), "at=1");
});

test("pass filters: elevation and window", () => {
  assert.equal(matchesElevation(35, 40), false);
  assert.equal(matchesElevation(40, 40), true);
  assert.equal(parseMinElevation("45"), 0);
  assert.equal(parseMinElevation("40"), 40);
  assert.equal(parseWindow("bad"), "7d");
  const now = new Date("2026-12-19T10:00:00Z"); // 12:00 in Kyiv
  assert.equal(matchesWindow(new Date("2026-12-19T20:00:00Z"), "today", now), true);
  assert.equal(matchesWindow(new Date("2026-12-19T22:30:00Z"), "today", now), false); // 00:30 Kyiv, next day
  assert.equal(matchesWindow(new Date("2026-12-22T09:00:00Z"), "3d", now), true);
  assert.equal(matchesWindow(new Date("2026-12-22T11:00:00Z"), "3d", now), false);
  assert.equal(matchesWindow(new Date("2026-12-25T11:00:00Z"), "7d", now), true);
});

test("above the horizon: the globe filters plus a minimum elevation", () => {
  const sky = [
    { noradId: 25544, name: "ISS (ZARYA)", altKm: 420, azDeg: 10, elDeg: 45 },
    { noradId: 48274, name: "CSS (TIANHE)", altKm: 390, azDeg: 90, elDeg: 12 },
    { noradId: 36516, name: "SES-1", altKm: 35786, azDeg: 180, elDeg: 5 },
  ];
  const stations = applyGlobeFilter(all, { ...NO_FILTER, group: "stations" });
  assert.deepEqual(horizonRows(sky, all, 0).length, 3);
  assert.deepEqual(ids2(horizonRows(sky, stations, 0)), [25544, 48274]);
  assert.deepEqual(ids2(horizonRows(sky, all, 10)), [25544, 48274]);
  assert.deepEqual(ids2(horizonRows(sky, stations, 30)), [25544]);
  assert.deepEqual(horizonRows(sky, [], 0), []);
});

const ids2 = (rows: { noradId: number }[]) => rows.map((r) => r.noradId);

test("shared search and the count of active filters", () => {
  assert.equal(matchesQuery("ISS (ZARYA)", 25544, " Zar "), true);
  assert.equal(matchesQuery("ISS (ZARYA)", 25544, "255"), true);
  assert.equal(matchesQuery("ISS (ZARYA)", 25544, "544"), false);
  assert.equal(matchesQuery("NOAA 19", 33591, ""), true);
  assert.equal(activeFilters(NO_FILTER), 0);
  assert.equal(activeFilters({ ...NO_FILTER, group: "gnss", q: "  ", minEl: 10 }), 2);
});
