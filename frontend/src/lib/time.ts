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
