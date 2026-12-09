// Topocentric azimuth and elevation in the browser, for the "above the horizon" table.
// Same formulas as backend/app/astro_core/frames.py; pass predictions stay on the backend.

const WGS84_A_KM = 6378.137;
const WGS84_F = 1 / 298.257223563;
const WGS84_E2 = WGS84_F * (2 - WGS84_F);
const DEG = Math.PI / 180;

export type Observer = { lat: number; lon: number }; // degrees, at sea level
export type Vector = { x: number; y: number; z: number }; // km

/** Azimuth (0 = north, clockwise) and elevation in degrees of a TEME position; `gmst` in radians. */
export function lookAngles(rTeme: Vector, gmst: number, observer: Observer): { azDeg: number; elDeg: number } {
  // F4: r_ECEF = R_z(θ)·r_TEME
  const x = Math.cos(gmst) * rTeme.x + Math.sin(gmst) * rTeme.y;
  const y = -Math.sin(gmst) * rTeme.x + Math.cos(gmst) * rTeme.y;
  const z = rTeme.z;

  // F5: observer on the WGS-84 ellipsoid
  const sinLat = Math.sin(observer.lat * DEG);
  const cosLat = Math.cos(observer.lat * DEG);
  const sinLon = Math.sin(observer.lon * DEG);
  const cosLon = Math.cos(observer.lon * DEG);
  const n = WGS84_A_KM / Math.sqrt(1 - WGS84_E2 * sinLat ** 2);

  // F6: ρ = r_sat − r_obs, rotated into East-North-Up
  const dx = x - n * cosLat * cosLon;
  const dy = y - n * cosLat * sinLon;
  const dz = z - n * (1 - WGS84_E2) * sinLat;
  const east = -sinLon * dx + cosLon * dy;
  const north = -sinLat * cosLon * dx - sinLat * sinLon * dy + cosLat * dz;
  const up = cosLat * cosLon * dx + cosLat * sinLon * dy + sinLat * dz;

  const elDeg = Math.asin(up / Math.hypot(east, north, up)) / DEG;
  const azDeg = (Math.atan2(east, north) / DEG + 360) % 360;
  return { azDeg, elDeg };
}
