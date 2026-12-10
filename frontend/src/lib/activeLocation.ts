// Which point the pages show: one of the user's saved locations, a point typed in by hand,
// or the demo location.
import { DEMO_LOCATION } from "./demoLocation.ts";

export type ActiveLocation = { id: number | null; name: string; lat: number; lon: number };
export type SavedPoint = { id: number; name: string; lat: number; lon: number; is_default: boolean };
export type LocationChoice = { locationId: number | null; point: { lat: number; lon: number } | null };

export const NO_CHOICE: LocationChoice = { locationId: null, point: null };

/** Reads the stored choice; anything unexpected counts as "nothing chosen". */
export function parseChoice(raw: string | null): LocationChoice {
  if (!raw) return NO_CHOICE;
  try {
    const value = JSON.parse(raw) as Partial<LocationChoice> | null;
    const point = value?.point;
    const validPoint =
      !!point && Number.isFinite(point.lat) && Number.isFinite(point.lon) && Math.abs(point.lat) <= 90 && Math.abs(point.lon) <= 180;
    return {
      locationId: typeof value?.locationId === "number" ? value.locationId : null,
      point: validPoint ? { lat: point.lat, lon: point.lon } : null,
    };
  } catch {
    return NO_CHOICE;
  }
}

/** Saved locations (signed-in user) win over a hand-typed point (guest). */
export function resolveActiveLocation(saved: SavedPoint[], choice: LocationChoice): ActiveLocation {
  const own = saved.find((x) => x.id === choice.locationId) ?? saved.find((x) => x.is_default) ?? saved[0];
  if (own) return { id: own.id, name: own.name, lat: own.lat, lon: own.lon };
  if (choice.point) return { id: null, name: "Точка", ...choice.point };
  return { id: null, ...DEMO_LOCATION };
}
