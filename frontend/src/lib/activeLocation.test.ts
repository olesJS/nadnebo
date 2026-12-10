import assert from "node:assert/strict";
import { test } from "node:test";
import { NO_CHOICE, parseChoice, resolveActiveLocation } from "./activeLocation.ts";
import { matchesMagnitude } from "./passFilter.ts";

const saved = [
  { id: 1, name: "Поле", lat: 49.95, lon: 23.8, is_default: false },
  { id: 2, name: "Дім", lat: 49.84, lon: 24.03, is_default: true },
];

test("saved locations: the chosen one, else the default", () => {
  assert.equal(resolveActiveLocation(saved, { locationId: 1, point: null }).name, "Поле");
  assert.equal(resolveActiveLocation(saved, NO_CHOICE).name, "Дім");
  assert.equal(resolveActiveLocation(saved, { locationId: 99, point: { lat: 1, lon: 2 } }).name, "Дім");
});

test("without saved locations: the typed point, else the demo location", () => {
  assert.deepEqual(resolveActiveLocation([], { locationId: null, point: { lat: 50.45, lon: 30.52 } }), {
    id: null,
    name: "Точка",
    lat: 50.45,
    lon: 30.52,
  });
  assert.equal(resolveActiveLocation([], NO_CHOICE).name, "Львів");
});

test("a damaged stored choice is ignored", () => {
  for (const raw of [null, "", "{", "null", '{"point":{"lat":91,"lon":0}}', '{"locationId":"1"}']) {
    assert.deepEqual(parseChoice(raw), NO_CHOICE, String(raw));
  }
});

test("the brightness filter keeps objects of unknown brightness", () => {
  assert.equal(matchesMagnitude(null, 1), true);
  assert.equal(matchesMagnitude(1, 1), true);
  assert.equal(matchesMagnitude(1.1, 1), false);
  assert.equal(matchesMagnitude(10, null), true);
});
