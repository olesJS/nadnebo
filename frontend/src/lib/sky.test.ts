// Run with `node --test` (Node 24 strips the types). Same cases as backend/tests/astro/test_stars.py.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { hourAngleToHorizontal, precessFromJ2000, skyFrame, starAltAz } from "./sky.ts";

type Reference = {
  at: string;
  lat: number;
  lon: number;
  tolerance_deg: number;
  stars: { name: string; ra: number; dec: number; az: number; el: number }[];
};

const DEG = Math.PI / 180;
const reference: Reference = JSON.parse(
  readFileSync(new URL("../../../backend/tests/fixtures/sky_reference_lviv.json", import.meta.url), "utf8"),
);

const vec = (azDeg: number, elDeg: number) => [
  Math.cos(elDeg * DEG) * Math.sin(azDeg * DEG),
  Math.cos(elDeg * DEG) * Math.cos(azDeg * DEG),
  Math.sin(elDeg * DEG),
];
const separationDeg = (a: number[], b: number[]) =>
  Math.acos(Math.min(1, a.reduce((sum, x, i) => sum + x * b[i], 0))) / DEG;
const close = (actual: number, expected: number, eps = 1e-9) =>
  assert.ok(Math.abs(actual - expected) < eps, `${actual} != ${expected}`);

test("pole star elevation equals latitude", () => {
  for (let i = 0; i < 7; i++) close(hourAngleToHorizontal(i, Math.PI / 2, 49.84 * DEG).el, 49.84 * DEG);
});

test("meridian transit", () => {
  const south = hourAngleToHorizontal(0, 20 * DEG, 49.84 * DEG);
  close(south.az / DEG, 180);
  close(south.el / DEG, 90 - 49.84 + 20);
  close(hourAngleToHorizontal(0, 49.84 * DEG, 49.84 * DEG).el / DEG, 90, 1e-6);
});

test("rising in the east", () => {
  const p = hourAngleToHorizontal(-Math.PI / 2, 0, 49.84 * DEG);
  close(p.az / DEG, 90);
  close(p.el / DEG, 0);
});

test("precession: identity at J2000 and ~3.07 s/yr drift", () => {
  const j2000 = new Date("2000-01-01T12:00:00Z");
  const p = precessFromJ2000(10 * DEG, 5 * DEG, j2000);
  close(p.ra, 10 * DEG, 1e-12);
  close(p.dec, 5 * DEG, 1e-12);
  const century = new Date(j2000.getTime() + 36525 * 86_400_000);
  close(((precessFromJ2000(0, 0, century).ra / DEG) * 240) / 100, 3.075, 0.01);
});

test("reference case: Lviv, Big Dipper and Orion vs Skyfield", () => {
  const frame = skyFrame(new Date(reference.at), reference.lat, reference.lon);
  for (const s of reference.stars) {
    const ours = starAltAz(s.ra, s.dec, frame);
    const error = separationDeg(vec(ours.azDeg, ours.elDeg), vec(s.az, s.el));
    assert.ok(error < reference.tolerance_deg, `${s.name}: ${error.toFixed(4)}°`);
  }
});
