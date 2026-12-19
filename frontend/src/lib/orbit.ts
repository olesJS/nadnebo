// Satellite positions for the globe: SGP4 in the browser (satellite.js), display only.
// Pass predictions are computed by the backend (astro_core).
import { eciToGeodetic, gstime, json2satrec, propagate, type SatRec } from "satellite.js";
import type { CurrentElement, OrbitType } from "../api/catalog";
import { lookAngles, type Observer } from "./lookAngles";

export const ISS_NORAD_ID = 25544;

const DAY_MS = 86_400_000;
const MU_EARTH_KM3_S2 = 398600.4418;
const STALE_AFTER_DAYS = 14; // F1

export type TrackedSatellite = {
  noradId: number;
  name: string;
  epoch: Date;
  inclinationDeg: number;
  periodMin: number;
  orbitType: OrbitType;
  isFeatured: boolean;
  groups: string[];
  satrec: SatRec;
};

/** Geodetic position: degrees and km above the WGS-84 ellipsoid; speed in the inertial frame. */
export type SatelliteState = { lat: number; lon: number; altKm: number; speedKmS: number };

// F2
export function orbitParameters(meanMotionRevPerDay: number): { periodMin: number; semiMajorAxisKm: number } {
  const nRadS = (meanMotionRevPerDay * 2 * Math.PI) / (DAY_MS / 1000);
  return { periodMin: 1440 / meanMotionRevPerDay, semiMajorAxisKm: Math.cbrt(MU_EARTH_KM3_S2 / nRadS ** 2) };
}

/** SGP4 models for the catalog; records SGP4 cannot initialise are skipped. The ISS comes first. */
export function trackedSatellites(elements: CurrentElement[]): TrackedSatellite[] {
  const result: TrackedSatellite[] = [];
  for (const item of elements) {
    const satrec = json2satrec(item.omm); // F1
    if (satrec.error) continue;
    result.push({
      noradId: item.norad_id,
      name: item.name,
      epoch: new Date(item.epoch),
      inclinationDeg: Number(item.omm.INCLINATION),
      periodMin: orbitParameters(Number(item.omm.MEAN_MOTION)).periodMin,
      orbitType: item.orbit_type,
      isFeatured: item.is_featured,
      groups: item.groups,
      satrec,
    });
  }
  // Modules docked to the ISS share its position: the station itself wins a click.
  return result.sort((a, b) => Number(b.noradId === ISS_NORAD_ID) - Number(a.noradId === ISS_NORAD_ID));
}

/** Position at `at`, or `null` when SGP4 fails (e.g. a decayed orbit). */
export function stateAt(satellite: TrackedSatellite, at: Date): SatelliteState | null {
  const state = propagate(satellite.satrec, at); // F1
  if (!state) return null;
  const geodetic = eciToGeodetic(state.position, gstime(at));
  const { x, y, z } = state.velocity;
  const result = {
    lat: (geodetic.latitude * 180) / Math.PI,
    lon: (geodetic.longitude * 180) / Math.PI,
    altKm: geodetic.height,
    speedKmS: Math.hypot(x, y, z),
  };
  return Number.isFinite(result.altKm) ? result : null;
}

export type SkyObject = { noradId: number; name: string; altKm: number; azDeg: number; elDeg: number };

/** Satellites above the observer's horizon at `at`, highest first. */
export function aboveHorizon(satellites: TrackedSatellite[], observer: Observer, at: Date): SkyObject[] {
  const gmst = gstime(at); // F3
  const result: SkyObject[] = [];
  for (const satellite of satellites) {
    const state = propagate(satellite.satrec, at); // F1
    if (!state) continue;
    const { azDeg, elDeg } = lookAngles(state.position, gmst, observer);
    if (!(elDeg > 0)) continue;
    const altKm = eciToGeodetic(state.position, gmst).height;
    result.push({ noradId: satellite.noradId, name: satellite.name, altKm, azDeg, elDeg });
  }
  return result.sort((a, b) => b.elDeg - a.elDeg);
}

/** Path over the rotating Earth from `at − halfSpanMin` to `at + halfSpanMin`. */
export function trackAround(
  satellite: TrackedSatellite,
  at: Date,
  halfSpanMin = 45,
  stepS = 30,
): SatelliteState[] {
  const points: SatelliteState[] = [];
  for (let offsetS = -halfSpanMin * 60; offsetS <= halfSpanMin * 60; offsetS += stepS) {
    const state = stateAt(satellite, new Date(at.getTime() + offsetS * 1000));
    if (state) points.push(state);
  }
  return points;
}

export function elementsAgeDays(epoch: Date, at: Date): number {
  return (at.getTime() - epoch.getTime()) / DAY_MS;
}

// F1: element sets older than 14 days are flagged as stale
export function isStale(epoch: Date, at: Date): boolean {
  return elementsAgeDays(epoch, at) > STALE_AFTER_DAYS;
}
