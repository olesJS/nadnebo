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
