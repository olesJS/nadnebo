/** "Only brighter than N mag" (SPEC §3 М2): objects of unknown brightness are never dropped. */
export function matchesMagnitude(mag: number | null, maxMag: number | null): boolean {
  return maxMag === null || mag === null || mag <= maxMag;
}
