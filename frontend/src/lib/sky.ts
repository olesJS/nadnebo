// Star positions in the browser for the sky dome (SPEC §5, F3 and F12).
// A port of backend/app/astro_core/timescale.py (gmst82) and stars.py; both sides are checked
// against the same Skyfield reference case (backend/tests/fixtures/sky_reference_lviv.json).
// Kept free of imports so that `node --test` can run it without a bundler.

const DEG = Math.PI / 180;
const ARCSEC = DEG / 3600;
const TWO_PI = 2 * Math.PI;
const SECONDS_PER_DAY = 86_400;
const JD_UNIX_EPOCH = 2440587.5;
const JD_J2000 = 2451545.0;

const mod2pi = (x: number) => ((x % TWO_PI) + TWO_PI) % TWO_PI;

/** Days since J2000.0 (UTC ≈ UT1 ≈ TT, as on the backend). */
function daysSinceJ2000(at: Date): number {
  return at.getTime() / 86_400_000 + JD_UNIX_EPOCH - JD_J2000;
}

// F3
/** Greenwich mean sidereal time (IAU-82) in radians, [0, 2π). */
export function gmst82(at: Date): number {
  const t = daysSinceJ2000(at) / 36525;
  const seconds = 67310.54841 + (876600 * 3600 + 8640184.812866) * t + 0.093104 * t ** 2 - 6.2e-6 * t ** 3;
  return ((((seconds % SECONDS_PER_DAY) + SECONDS_PER_DAY) % SECONDS_PER_DAY) * TWO_PI) / SECONDS_PER_DAY;
}

// F12 (precession step)
/**
 * Mean place J2000 → mean place of date (IAU 1976), radians in and out.
 * ζ, z, θ — polynomials in Julian centuries since J2000.0 (Meeus eq. 21.2–21.4).
 */
export function precessFromJ2000(ra: number, dec: number, at: Date): { ra: number; dec: number } {
  const t = daysSinceJ2000(at) / 36525;
  const zeta = (2306.2181 * t + 0.30188 * t ** 2 + 0.017998 * t ** 3) * ARCSEC;
  const z = (2306.2181 * t + 1.09468 * t ** 2 + 0.018203 * t ** 3) * ARCSEC;
  const theta = (2004.3109 * t - 0.42665 * t ** 2 - 0.041833 * t ** 3) * ARCSEC;
  const ra0 = ra + zeta;
  const a = Math.cos(dec) * Math.sin(ra0);
  const b = Math.cos(theta) * Math.cos(dec) * Math.cos(ra0) - Math.sin(theta) * Math.sin(dec);
  const c = Math.sin(theta) * Math.cos(dec) * Math.cos(ra0) + Math.cos(theta) * Math.sin(dec);
  return { ra: mod2pi(Math.atan2(a, b) + z), dec: Math.asin(Math.min(1, Math.max(-1, c))) };
}

// F12
/**
 * Hour angle H, declination δ, latitude φ (radians) → azimuth (0 = north, clockwise) and elevation.
 * sin h = sin δ sin φ + cos δ cos φ cos H; Az = atan2(−cos δ sin H, sin δ cos φ − cos δ sin φ cos H).
 */
export function hourAngleToHorizontal(ha: number, dec: number, lat: number): { az: number; el: number } {
  const sinEl = Math.sin(dec) * Math.sin(lat) + Math.cos(dec) * Math.cos(lat) * Math.cos(ha);
  const az = Math.atan2(
    -Math.cos(dec) * Math.sin(ha),
    Math.sin(dec) * Math.cos(lat) - Math.cos(dec) * Math.sin(lat) * Math.cos(ha),
  );
  return { az: mod2pi(az), el: Math.asin(Math.min(1, Math.max(-1, sinEl))) };
}

/** Local sidereal time context for many stars at one moment and place (degrees in). */
export type SkyFrame = { lst: number; lat: number; at: Date };

export function skyFrame(at: Date, latDeg: number, lonDeg: number): SkyFrame {
  return { lst: gmst82(at) + lonDeg * DEG, lat: latDeg * DEG, at }; // LST = GMST + λ
}

// F12 (+ F3)
/** Az/El in degrees of a star given by its J2000 catalogue α, δ in degrees. Geometric, no refraction. */
export function starAltAz(raDeg: number, decDeg: number, frame: SkyFrame): { azDeg: number; elDeg: number } {
  const p = precessFromJ2000(raDeg * DEG, decDeg * DEG, frame.at);
  const { az, el } = hourAngleToHorizontal(frame.lst - p.ra, p.dec, frame.lat); // H = LST − α
  return { azDeg: az / DEG, elDeg: el / DEG };
}
