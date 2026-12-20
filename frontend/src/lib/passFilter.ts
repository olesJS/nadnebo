/** "Only brighter than N mag" (SPEC §3 М2); objects of unknown brightness are handled by `matchesKnown`. */
export function matchesMagnitude(mag: number | null, maxMag: number | null): boolean {
  return maxMag === null || mag === null || mag <= maxMag;
}

/** Objects of unknown brightness are hidden unless the "show unknown" switch is on (SPEC §3 М2). */
export function matchesKnown(mag: number | null, showUnknown: boolean): boolean {
  return showUnknown || mag !== null;
}

/** Rows rendered at once: a long table would freeze the page; "Показати ще" adds the next page. */
export const PASS_PAGE_SIZE = 200;

/** How many of `total` rows to render for `pages` pages. */
export function visibleRows(total: number, pages: number): number {
  return Math.min(total, Math.max(1, pages) * PASS_PAGE_SIZE);
}

export const MIN_ELEVATIONS = [0, 20, 40, 60] as const;
export type PassWindow = "today" | "3d" | "7d";
export const PASS_WINDOWS: PassWindow[] = ["today", "3d", "7d"];
const DAY_MS = 86_400_000;

export function matchesElevation(maxEl: number, minEl: number): boolean {
  return maxEl >= minEl;
}

/** Kyiv calendar date of an instant, `YYYY-MM-DD` (the zone comes from `Intl`, no fixed offset). */
function kyivDate(d: Date): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Kyiv" }).format(d);
}

/** "Today" is the Kyiv calendar day; "3 days" is the next 72 hours; "7 days" is everything. */
export function matchesWindow(startAt: Date, window: PassWindow, now: Date): boolean {
  if (window === "7d") return true;
  if (window === "3d") return startAt.getTime() < now.getTime() + 3 * DAY_MS;
  return kyivDate(startAt) === kyivDate(now);
}

export function parseWindow(value: string | null): PassWindow {
  return (PASS_WINDOWS as string[]).includes(value ?? "") ? (value as PassWindow) : "7d";
}

export function parseMinElevation(value: string | null): number {
  const n = Number(value);
  return (MIN_ELEVATIONS as readonly number[]).includes(n) ? n : 0;
}

/** The URL keys of the `/passes` filters; "Скинути фільтри" removes exactly these. */
export const PASS_FILTER_KEYS = ["mag", "minEl", "days", "unknown", "group", "q"] as const;

type CatalogEntry = { norad_id: number; orbit_type: string; groups: string[] };

/** Groups of the objects passes are predicted for (LEO only, F16): the group filter offers only these. */
export function leoGroups(catalog: CatalogEntry[]): string[] {
  return [...new Set(catalog.filter((e) => e.orbit_type === "LEO").flatMap((e) => e.groups))].sort();
}

/** NORAD id → groups, to filter passes by group (the pass itself does not carry them). */
export function groupsByNorad(catalog: CatalogEntry[]): Map<number, string[]> {
  return new Map(catalog.map((e) => [e.norad_id, e.groups]));
}

/** Until the catalog is loaded the group filter hides nothing. */
export function matchesGroup(noradId: number, group: string, groups: Map<number, string[]> | undefined): boolean {
  return !group || !groups || (groups.get(noradId) ?? []).includes(group);
}
