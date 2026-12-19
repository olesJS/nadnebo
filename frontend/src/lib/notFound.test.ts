import assert from "node:assert/strict";
import { test } from "node:test";
import { isNotFound, parseId } from "./notFound.ts";

test("parseId accepts only positive whole numbers", () => {
  assert.equal(parseId("7"), 7);
  assert.equal(parseId("120"), 120);
  for (const bad of [undefined, "", "0", "-3", "1.5", "abc", "12a", "007", " 4", "1e3"]) {
    assert.equal(parseId(bad), undefined, String(bad));
  }
});

test("isNotFound is true only for an error with status 404", () => {
  assert.equal(isNotFound(Object.assign(new Error("x"), { status: 404 })), true);
  assert.equal(isNotFound(Object.assign(new Error("x"), { status: 500 })), false);
  assert.equal(isNotFound(new Error("x")), false);
  assert.equal(isNotFound(null), false);
});
