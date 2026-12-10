import assert from "node:assert/strict";
import { test } from "node:test";
import { registrationState, seatCells, type RegistrationInput } from "./events.ts";

test("seatCells shows one cell per seat for a small event", () => {
  assert.deepEqual(seatCells(9, 12), { cells: 12, filled: 9 });
  assert.deepEqual(seatCells(1, 2), { cells: 2, filled: 1 });
});

test("seatCells scales a large event without hiding free or taken seats", () => {
  assert.deepEqual(seatCells(0, 100), { cells: 12, filled: 0 });
  assert.deepEqual(seatCells(1, 100), { cells: 12, filled: 1 });
  assert.deepEqual(seatCells(99, 100), { cells: 12, filled: 11 });
  assert.deepEqual(seatCells(100, 100), { cells: 12, filled: 12 });
});

const now = new Date("2027-01-10T12:00:00Z");
const base: RegistrationInput = {
  status: "planned",
  startsAt: new Date("2027-01-16T16:00:00Z"),
  taken: 1,
  capacity: 2,
  mine: null,
  signedIn: true,
  approvedMember: true,
};
const state = (patch: Partial<RegistrationInput>) => registrationState({ ...base, ...patch }, now);

test("registrationState follows the seats and the visitor", () => {
  assert.equal(state({}), "open");
  assert.equal(state({ taken: 2 }), "full");
  assert.equal(state({ taken: 2, mine: "registered" }), "registered");
  assert.equal(state({ taken: 2, mine: "waitlisted" }), "waitlisted");
  assert.equal(state({ signedIn: false }), "guest");
  assert.equal(state({ approvedMember: false }), "not_member");
});

test("registrationState closes a cancelled, finished or started event", () => {
  assert.equal(state({ status: "cancelled", mine: "registered" }), "cancelled");
  assert.equal(state({ status: "finished" }), "closed");
  assert.equal(state({ startsAt: now }), "closed");
});
