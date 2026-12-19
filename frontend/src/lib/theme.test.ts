import assert from "node:assert/strict";
import { test } from "node:test";
import { parseTheme } from "./theme.ts";

test("parseTheme accepts only the stored night value", () => {
  assert.equal(parseTheme("night"), "night");
  assert.equal(parseTheme("graphite"), "graphite");
  assert.equal(parseTheme(null), "graphite");
  assert.equal(parseTheme("red"), "graphite");
});
