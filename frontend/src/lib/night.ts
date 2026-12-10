// Presentation of the night quality index (F13 is computed by the backend).

export const HEAT_LEVELS = 5;

/** Step of the heat scale for Q in [0, 100]: 0 is the worst fifth, 4 the best. */
export function heatLevel(q: number): number {
  return Math.min(HEAT_LEVELS - 1, Math.max(0, Math.floor(q / (100 / HEAT_LEVELS))));
}

/** Date of the night with the highest index; `null` if no night scores above zero. */
export function bestNightDate(nights: { date: string; q: number | null }[]): string | null {
  let best: { date: string; q: number } | null = null;
  for (const { date, q } of nights) {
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
