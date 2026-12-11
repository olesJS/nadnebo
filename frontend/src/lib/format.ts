// Ukrainian wording for directions, magnitudes and countdowns.

// 16 compass points clockwise from north.
const COMPASS_SHORT = [
  "Пн", "ПнПнСх", "ПнСх", "СхПнСх", "Сх", "СхПдСх", "ПдСх", "ПдПдСх",
  "Пд", "ПдПдЗ", "ПдЗ", "ЗПдЗ", "З", "ЗПнЗ", "ПнЗ", "ПнПнЗ",
];
const COMPASS_LOCATIVE = [
  "на півночі", "на півночі-північному сході", "на північному сході", "на сході-північному сході",
  "на сході", "на сході-південному сході", "на південному сході", "на півдні-південному сході",
  "на півдні", "на півдні-південному заході", "на південному заході", "на заході-південному заході",
  "на заході", "на заході-північному заході", "на північному заході", "на півночі-північному заході",
];

const compassIndex = (azDeg: number) => Math.round((((azDeg % 360) + 360) % 360) / 22.5) % 16;

/** "247° ЗПдЗ". */
export function formatAzimuth(azDeg: number): string {
  return `${Math.round(azDeg) % 360}° ${COMPASS_SHORT[compassIndex(azDeg)]}`;
}

/** "на заході-південному заході". */
export function directionPhrase(azDeg: number): string {
  return COMPASS_LOCATIVE[compassIndex(azDeg)];
}

const magnitude = new Intl.NumberFormat("uk-UA", { minimumFractionDigits: 1, maximumFractionDigits: 1 });

/** "−3,4 mag"; `null` means the object's brightness is unknown. */
export function formatMagnitude(mag: number | null): string {
  return mag === null ? "невідома" : `${magnitude.format(mag).replace("-", "−")} mag`;
}

/** "00:02:23", with a day count in front for long waits. */
export function formatDuration(ms: number): string {
  const total = Math.max(0, Math.round(ms / 1000));
  const days = Math.floor(total / 86_400);
  const hms = [Math.floor((total % 86_400) / 3600), Math.floor((total % 3600) / 60), total % 60]
    .map((part) => String(part).padStart(2, "0"))
    .join(":");
  return days > 0 ? `${days} д ${hms}` : hms;
}

/** "49.840°N 024.030°E". */
export function formatCoordinates(lat: number, lon: number): string {
  const part = (value: number, width: number) => Math.abs(value).toFixed(3).padStart(width, "0");
  return `${part(lat, 6)}°${lat < 0 ? "S" : "N"} ${part(lon, 7)}°${lon < 0 ? "W" : "E"}`;
}

/** "640 КБ" or "1,2 МБ" (binary units, as in the upload limit). */
export function formatFileSize(bytes: number): string {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} КБ`;
  return `${(bytes / (1024 * 1024)).toFixed(1).replace(".", ",")} МБ`;
}
