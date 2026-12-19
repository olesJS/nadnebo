import type { OrbitType } from "../api/catalog";
import type { TrackedSatellite } from "./orbit";

export const ORBIT_TYPES: OrbitType[] = ["LEO", "MEO", "GEO", "HEO"];

/** Globe filters (SPEC §3 М1); they live in the URL as `?group=&orbit=&q=&featured=1`. */
export type GlobeFilter = { group: string; orbit: OrbitType | ""; q: string; featured: boolean };

export const NO_FILTER: GlobeFilter = { group: "", orbit: "", q: "", featured: false };

export function parseGlobeFilter(params: URLSearchParams): GlobeFilter {
  const orbit = params.get("orbit") ?? "";
  return {
    group: params.get("group") ?? "",
    orbit: (ORBIT_TYPES as string[]).includes(orbit) ? (orbit as OrbitType) : "",
    q: (params.get("q") ?? "").slice(0, 100),
    featured: params.get("featured") === "1",
  };
}

/** Writes the filter into `params`, dropping empty values so the default view has a clean URL. */
export function writeGlobeFilter(params: URLSearchParams, filter: GlobeFilter): URLSearchParams {
  const next = new URLSearchParams(params);
  const set = (key: string, value: string) => (value ? next.set(key, value) : next.delete(key));
  set("group", filter.group);
  set("orbit", filter.orbit);
  set("q", filter.q.trim());
  set("featured", filter.featured ? "1" : "");
  return next;
}

export function isFiltered(filter: GlobeFilter): boolean {
  return Boolean(filter.group || filter.orbit || filter.q.trim() || filter.featured);
}

/** Search by a part of the name (case-insensitive) or by a NORAD id prefix. */
function matchesQuery(satellite: TrackedSatellite, q: string): boolean {
  const needle = q.trim().toLowerCase();
  if (!needle) return true;
  return satellite.name.toLowerCase().includes(needle) || String(satellite.noradId).startsWith(needle);
}

/** Satellites that pass the filter; while searching, featured ones come first. */
export function applyGlobeFilter(satellites: TrackedSatellite[], filter: GlobeFilter): TrackedSatellite[] {
  const result = satellites.filter(
    (s) =>
      (!filter.group || s.groups.includes(filter.group)) &&
      (!filter.orbit || s.orbitType === filter.orbit) &&
      (!filter.featured || s.isFeatured) &&
      matchesQuery(s, filter.q),
  );
  if (!filter.q.trim()) return result;
  return result.sort((a, b) => Number(b.isFeatured) - Number(a.isFeatured)); // stable: keeps the rest in order
}

const GROUP_TITLES: Record<string, string> = {
  stations: "Космічні станції",
  visual: "Найяскравіші",
  gnss: "Навігаційні (GNSS)",
  science: "Наукові",
};

export const groupTitle = (code: string): string => GROUP_TITLES[code] ?? code;
