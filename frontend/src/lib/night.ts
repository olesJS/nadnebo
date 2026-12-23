// Presentation of the night quality index (F13 is computed by the backend).

export const HEAT_LEVELS = 5;

/** Step of the heat scale for Q in [0, 100]: 0 is the worst fifth, 4 the best. */
export function heatLevel(q: number): number {
  return Math.min(HEAT_LEVELS - 1, Math.max(0, Math.floor(q / (100 / HEAT_LEVELS))));
}

/** Below this share of the dark time under forecast a night's index is only approximate (F13). */
export const FULL_WEATHER_SHARE = 0.9;

/** Date of the night with the highest index; `null` if no night scores above zero. A night the
 * forecast covers only in part cannot be the best. */
export function bestNightDate(nights: { date: string; q: number | null; weather_share: number }[]): string | null {
  let best: { date: string; q: number } | null = null;
  for (const { date, q, weather_share } of nights) {
    if (weather_share < FULL_WEATHER_SHARE) continue;
    if (q !== null && q > 0 && (best === null || q > best.q)) best = { date, q };
  }
  return best?.date ?? null;
}

// A night's date is a plain calendar date, so it is formatted in UTC to stay as it is.
const noon = (date: string) => new Date(`${date}T12:00:00Z`);
const format = (options: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat("uk-UA", { timeZone: "UTC", ...options });
const weekday = format({ weekday: "short" });
const dayMonth = format({ day: "2-digit", month: "2-digit" });
const dayMonthLong = format({ day: "numeric", month: "long" });

/** "чт". */
export function nightWeekday(date: string): string {
  return weekday.format(noon(date));
}

/** "10.12". */
export function nightShortDate(date: string): string {
  return dayMonth.format(noon(date));
}

/** "Ніч 10 грудня → 11 грудня". */
export function nightTitle(date: string): string {
  const next = new Date(noon(date).getTime() + 86_400_000);
  return `Ніч ${dayMonthLong.format(noon(date))} → ${dayMonthLong.format(next)}`;
}

/** "62 %". */
export function formatShare(share: number): string {
  return `${Math.round(share * 100)} %`;
}

/**
 * Evening of the night an event belongs to, from its Kyiv wall-clock start
 * "YYYY-MM-DDTHH:mm": a start before noon is the night of the previous date.
 */
export function eveningOf(kyivStart: string): string {
  const day = Date.parse(`${kyivStart.slice(0, 10)}T00:00:00Z`);
  const shift = Number(kyivStart.slice(11, 13)) < 12 ? 86_400_000 : 0;
  return new Date(day - shift).toISOString().slice(0, 10);
}

export type MoonNote = { text: "зайде" | "зійде"; at: string } | { text: "зайшов" | "над горизонтом"; at: null };

/** What the Moon does from the event start on; `null` if it neither rises nor sets that night. */
export function moonNote(rise: string | null, set: string | null, start: string): MoonNote | null {
  const events = [
    ...(rise ? [{ at: rise, next: "зійде" as const, past: "над горизонтом" as const }] : []),
    ...(set ? [{ at: set, next: "зайде" as const, past: "зайшов" as const }] : []),
  ].sort((a, b) => Date.parse(a.at) - Date.parse(b.at));
  const next = events.find((e) => Date.parse(e.at) >= Date.parse(start));
  if (next) return { text: next.next, at: next.at };
  const last = events.at(-1);
  return last ? { text: last.past, at: null } : null;
}

/** First pass of the satellite that is visible at some moment of [start, end). */
export function passDuring<T extends { norad_id: number; vis_start_at: string; vis_end_at: string }>(
  passes: T[],
  noradId: number,
  start: string,
  end: string,
): T | undefined {
  return passes.find(
    (p) => p.norad_id === noradId && Date.parse(p.vis_start_at) < Date.parse(end) && Date.parse(p.vis_end_at) > Date.parse(start),
  );
}
