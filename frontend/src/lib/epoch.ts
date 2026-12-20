// Age of orbital elements (SPEC §3 М1). CelesTrak sometimes publishes element sets whose epoch
// is a few days ahead (high orbits such as Chandra, fitted to a predicted ephemeris), so an
// epoch can be later than "now": it must not show as a negative age or as the freshest data.

const HOUR_MS = 3_600_000;
const oneDigit = new Intl.NumberFormat("uk-UA", { minimumFractionDigits: 1, maximumFractionDigits: 1 });

/** The newest epoch that is not in the future: the real freshness of the data shown. */
export function newestPastEpoch(epochs: Date[], now: Date): Date | null {
  let newest: Date | null = null;
  for (const epoch of epochs) {
    if (epoch.getTime() <= now.getTime() && (!newest || epoch > newest)) newest = epoch;
  }
  return newest;
}

function span(hours: number): string {
  return hours < 48 ? `${hours} год` : `${oneDigit.format(hours / 24)} доби`;
}

/** "5 год", "2,3 доби"; an epoch ahead of `at` reads "прогноз на 2,3 доби вперед" (never negative). */
export function formatElementsAge(epoch: Date, at: Date): string {
  const hours = Math.round((at.getTime() - epoch.getTime()) / HOUR_MS);
  return hours >= 0 ? span(hours) : `прогноз на ${span(-hours)} вперед`;
}
