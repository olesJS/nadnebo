// Display helpers. All data is UTC; local display is always Europe/Kyiv via Intl.
export const LOCAL_TZ = "Europe/Kyiv";

const hm = (timeZone: string) =>
  new Intl.DateTimeFormat("uk-UA", { timeZone, hour: "2-digit", minute: "2-digit", hourCycle: "h23" });

const localHm = hm(LOCAL_TZ);
const utcHm = hm("UTC");
const localZoneName = new Intl.DateTimeFormat("en-GB", { timeZone: LOCAL_TZ, timeZoneName: "short" });

export function formatLocalTime(d: Date): string {
  return localHm.format(d);
}

export function formatUtcTime(d: Date): string {
  return utcHm.format(d);
}

/** "EET" in winter, "EEST" in summer: taken from Intl, never hardcoded. */
export function localZoneAbbr(d: Date): string {
  return localZoneName.formatToParts(d).find((p) => p.type === "timeZoneName")?.value ?? "";
}

/** Zone labels for an interval: one at the end if both moments share it ("22:00–02:00 EET"),
 * else each moment its own ("00:00 EET–06:00 EEST" on the night the clocks change). */
export function intervalZones(start: Date, end: Date): { start: string; end: string } {
  const [a, b] = [localZoneAbbr(start), localZoneAbbr(end)];
  return a === b ? { start: "", end: b } : { start: a, end: b };
}

const localHms = new Intl.DateTimeFormat("uk-UA", {
  timeZone: LOCAL_TZ,
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
  hourCycle: "h23",
});
const localDayKey = new Intl.DateTimeFormat("en-CA", { timeZone: LOCAL_TZ }); // YYYY-MM-DD
const localDayMonth = new Intl.DateTimeFormat("uk-UA", { timeZone: LOCAL_TZ, day: "numeric", month: "long" });
const localShortDate = new Intl.DateTimeFormat("uk-UA", { timeZone: LOCAL_TZ, day: "2-digit", month: "2-digit" });
const utcShortDate = new Intl.DateTimeFormat("uk-UA", { timeZone: "UTC", day: "2-digit", month: "2-digit" });

/** "16.01", the calendar date in Kyiv. */
export function formatLocalDate(d: Date): string {
  return localShortDate.format(d);
}

export function formatLocalTimeSeconds(d: Date): string {
  return localHms.format(d);
}

/** "сьогодні", "завтра" or "14 січня", by the calendar day in Kyiv. */
export function formatLocalDay(d: Date, now: Date): string {
  // Calendar dates, not 24 h steps: a day with a DST change is not 24 h long.
  const days = (Date.parse(localDayKey.format(d)) - Date.parse(localDayKey.format(now))) / 86_400_000;
  if (days === 0) return "сьогодні";
  if (days === 1) return "завтра";
  return localDayMonth.format(d);
}

/** "08.12 21:09 UTC". */
export function formatUtcStamp(d: Date): string {
  return `${utcShortDate.format(d)} ${formatUtcTime(d)} UTC`;
}

/** "16.01 18:28", local time in Kyiv. */
export function formatLocalStamp(d: Date): string {
  return `${localShortDate.format(d)} ${formatLocalTime(d)}`;
}

const localFullDate = new Intl.DateTimeFormat("uk-UA", {
  timeZone: LOCAL_TZ,
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
});
const localWall = new Intl.DateTimeFormat("en-CA", {
  timeZone: LOCAL_TZ,
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});

/** "16.01.2027", the calendar date in Kyiv. */
export function formatLocalFullDate(d: Date): string {
  return localFullDate.format(d);
}

/** The Kyiv wall clock of `d` as the value of `<input type="datetime-local">`. */
export function toKyivInput(d: Date): string {
  const p = Object.fromEntries(localWall.formatToParts(d).map((x) => [x.type, x.value]));
  return `${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}`;
}

/** The instant of a Kyiv wall-clock time "YYYY-MM-DDTHH:mm", whatever zone the browser is in. */
export function fromKyivInput(value: string): Date | null {
  const wall = Date.parse(`${value}Z`); // the wall clock read as if it were UTC
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(value) || Number.isNaN(wall)) return null;
  const offset = (t: number) => Date.parse(`${toKyivInput(new Date(t))}Z`) - t;
  // The second pass corrects a first guess that fell on the other side of a DST change.
  return new Date(wall - offset(wall - offset(wall)));
}

const kyivYearMonth = new Intl.DateTimeFormat("en-CA", { timeZone: LOCAL_TZ, year: "numeric", month: "2-digit" });

/** The calendar month of the moment in Kyiv as "YYYY-MM" (the format of `<input type="month">`). */
export function kyivMonth(d: Date): string {
  const part = (type: string) => kyivYearMonth.formatToParts(d).find((p) => p.type === type)?.value ?? "";
  return `${part("year")}-${part("month")}`;
}
