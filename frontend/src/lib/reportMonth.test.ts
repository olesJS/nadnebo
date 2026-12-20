import assert from "node:assert/strict";
import { test } from "node:test";
import { isReportMonth } from "./reportMonth.ts";

test("report months are limited to 2000–2100", () => {
  for (const ok of ["2000-01", "2026-12", "2100-12"]) assert.equal(isReportMonth(ok), true, ok);
  for (const bad of ["", "1999-12", "2101-01", "0000-01", "9999-12", "10000-01", "2026-13", "2026-00"])
    assert.equal(isReportMonth(bad), false, bad);
});
