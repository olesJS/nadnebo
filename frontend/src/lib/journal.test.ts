import assert from "node:assert/strict";
import { test } from "node:test";
import { MAX_PHOTO_BYTES, observedAt, photoProblem, statusText } from "./journal.ts";

const jpeg = (name: string, size = 1000, type = "image/jpeg") => ({ name, size, type });

test("photoProblem limits the number, type and size of photos", () => {
  assert.equal(photoProblem([jpeg("a.jpg"), jpeg("b.jpg")], 1), null);
  assert.match(photoProblem([jpeg("a.jpg"), jpeg("b.jpg")], 2) ?? "", /Не більше 3/);
  assert.match(photoProblem([jpeg("a.gif", 1000, "image/gif")], 0) ?? "", /JPEG/);
  assert.equal(photoProblem([jpeg("a.jpg", MAX_PHOTO_BYTES)], 0), null);
  assert.match(photoProblem([jpeg("a.jpg", MAX_PHOTO_BYTES + 1)], 0) ?? "", /8 МБ/);
});

test("observedAt keeps the stored instant while the field is untouched", () => {
  const stored = "2027-01-16T16:28:42Z"; // 18:28 in Kyiv
  assert.equal(observedAt("2027-01-16T18:28", stored), stored);
  assert.equal(observedAt("2027-01-16T18:29", stored), "2027-01-16T16:29:00.000Z");
  assert.equal(observedAt("", stored), null);
});

test("statusText tells the author where the record stands", () => {
  assert.equal(statusText({ visibility: "private", moderation_status: "none" }), "приватний");
  assert.equal(statusText({ visibility: "public", moderation_status: "pending" }), "на модерації");
  assert.equal(statusText({ visibility: "public", moderation_status: "approved" }), "опубліковано");
  assert.equal(statusText({ visibility: "public", moderation_status: "rejected" }), "відхилено");
});
