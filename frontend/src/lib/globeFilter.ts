import type { OrbitType } from "../api/catalog";
import type { SkyObject, TrackedSatellite } from "./orbit";

export const ORBIT_TYPES: OrbitType[] = ["LEO", "MEO", "GEO", "HEO"];

/** Minimum elevation of the "above the horizon" table on the home page. */
export const HORIZON_MIN_ELEVATIONS = [0, 10, 30] as const;

/** Home page filters (SPEC §3 М1), shared by the globe and the "above the horizon" table; they live
 * in the URL as `?group=&orbit=&q=&featured=1&minEl=`. `minEl` applies to the table only. */
export type GlobeFilter = { group: string; orbit: OrbitType | ""; q: string; featured: boolean; minEl: number };

export const NO_FILTER: GlobeFilter = { group: "", orbit: "", q: "", featured: false, minEl: 0 };

export function parseGlobeFilter(params: URLSearchParams): GlobeFilter {
  const orbit = params.get("orbit") ?? "";
  return {
    group: params.get("group") ?? "",
    orbit: (ORBIT_TYPES as string[]).includes(orbit) ? (orbit as OrbitType) : "",
    q: (params.get("q") ?? "").slice(0, 100),
    featured: params.get("featured") === "1",
    minEl: parseHorizonElevation(params.get("minEl")),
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
  set("minEl", filter.minEl ? String(filter.minEl) : "");
  return next;
}

function parseHorizonElevation(value: string | null): number {
  const n = Number(value);
  return (HORIZON_MIN_ELEVATIONS as readonly number[]).includes(n) ? n : 0;
}

/** Filters that change which satellites are shown (the globe); `minEl` is counted by `activeFilters`. */
export function isFiltered(filter: GlobeFilter): boolean {
  return Boolean(filter.group || filter.orbit || filter.q.trim() || filter.featured);
}

/** How many filters differ from the defaults (the badge of the folded filter panel). */
export function activeFilters(filter: GlobeFilter): number {
  return [filter.group, filter.orbit, filter.q.trim(), filter.featured, filter.minEl].filter(Boolean).length;
}

/** Search by a part of the name (case-insensitive) or by a NORAD id prefix; shared with `/passes`. */
export function matchesQuery(name: string, noradId: number, q: string): boolean {
  const needle = q.trim().toLowerCase();
  if (!needle) return true;
  return name.toLowerCase().includes(needle) || String(noradId).startsWith(needle);
}

/** Satellites that pass the filter; while searching, featured ones come first. */
export function applyGlobeFilter(satellites: TrackedSatellite[], filter: GlobeFilter): TrackedSatellite[] {
  const result = satellites.filter(
    (s) =>
      (!filter.group || s.groups.includes(filter.group)) &&
      (!filter.orbit || s.orbitType === filter.orbit) &&
      (!filter.featured || s.isFeatured) &&
      matchesQuery(s.name, s.noradId, filter.q),
  );
  if (!filter.q.trim()) return result;
  return result.sort((a, b) => Number(b.isFeatured) - Number(a.isFeatured)); // stable: keeps the rest in order
}

/** Rows of the "above the horizon" table: objects the globe shows, at least `minEl` high. */
export function horizonRows(rows: SkyObject[], shown: TrackedSatellite[], minEl: number): SkyObject[] {
  const ids = new Set(shown.map((s) => s.noradId));
  return rows.filter((r) => ids.has(r.noradId) && r.elDeg >= minEl);
}

const GROUP_TITLES: Record<string, string> = {
  stations: "Космічні станції",
  visual: "Найяскравіші",
  gnss: "Навігаційні (GNSS)",
  science: "Наукові",
};

export const groupTitle = (code: string): string => GROUP_TITLES[code] ?? code;
