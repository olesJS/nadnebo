import assert from "node:assert/strict";
import { test } from "node:test";
import { formatError, requirementShare } from "./accuracy.ts";

test("requirementShare is max over requirement", () => {
  assert.ok(Math.abs(requirementShare(0.01, 0.02) - 0.5) < 1e-12);
  assert.equal(requirementShare(1, 0), 0);
});

test("formatError uses plain digits for ordinary values", () => {
  assert.equal(formatError(0.5301), "0,53");
  assert.equal(formatError(0), "0");
});

test("formatError uses powers of ten for tiny values", () => {
  assert.equal(formatError(2.841e-9), "2,8·10⁻⁹");
});
