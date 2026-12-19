// Visibility footprint of a satellite (SPEC §5, F17), display only.

const EARTH_RADIUS_KM = 6371; // mean radius: the sphere model of F17
const MIN_ELEVATION_RAD = (10 * Math.PI) / 180; // as in F8

/** Angular radius ψ of the visibility circle, radians. */
// F17
export function footprintAngleRad(altKm: number, minElevationRad = MIN_ELEVATION_RAD): number {
  const cosine = (EARTH_RADIUS_KM / (EARTH_RADIUS_KM + altKm)) * Math.cos(minElevationRad);
  return Math.acos(Math.min(1, cosine)) - minElevationRad;
}

/** Ground radius of the visibility circle, km. */
// F17
export function footprintRadiusKm(altKm: number, minElevationRad = MIN_ELEVATION_RAD): number {
  return EARTH_RADIUS_KM * Math.max(0, footprintAngleRad(altKm, minElevationRad));
}

/** Points of a small circle of angular radius `angleRad` around a surface point, degrees. */
export function footprintCircle(
  latDeg: number,
  lonDeg: number,
  angleRad: number,
  count = 72,
): { lat: number; lon: number }[] {
  const lat0 = (latDeg * Math.PI) / 180;
  const lon0 = (lonDeg * Math.PI) / 180;
  const points: { lat: number; lon: number }[] = [];
  for (let i = 0; i < count; i++) {
    const bearing = (2 * Math.PI * i) / count;
    const lat = Math.asin(
      Math.sin(lat0) * Math.cos(angleRad) + Math.cos(lat0) * Math.sin(angleRad) * Math.cos(bearing),
    );
    const lon =
      lon0 +
      Math.atan2(
        Math.sin(bearing) * Math.sin(angleRad) * Math.cos(lat0),
        Math.cos(angleRad) - Math.sin(lat0) * Math.sin(lat),
      );
    points.push({ lat: (lat * 180) / Math.PI, lon: ((((lon * 180) / Math.PI + 540) % 360) - 180) });
  }
  return points;
}
