import assert from "node:assert/strict";
import { test } from "node:test";
import { footprintAngleRad, footprintCircle, footprintRadiusKm } from "./footprint.ts";

test("F17 reference example: h = 420 km, El_min = 10° gives d ≈ 1390 km", () => {
  assert.ok(Math.abs(footprintRadiusKm(420) - 1390) <= 5);
  assert.ok(Math.abs((footprintAngleRad(420) * 180) / Math.PI - 12.48) < 0.05);
});

test("footprintCircle keeps every point at the same angular distance", () => {
  const psi = footprintAngleRad(420);
  const points = footprintCircle(50, 30, psi);
  assert.equal(points.length, 72);
  const rad = (d: number) => (d * Math.PI) / 180;
  for (const p of points) {
    const cos =
      Math.sin(rad(50)) * Math.sin(rad(p.lat)) +
      Math.cos(rad(50)) * Math.cos(rad(p.lat)) * Math.cos(rad(p.lon - 30));
    assert.ok(Math.abs(Math.acos(cos) - psi) < 1e-9);
  }
});
