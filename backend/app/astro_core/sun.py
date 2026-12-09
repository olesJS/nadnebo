"""Low-precision Sun position (SPEC §5, F7).

Astronomical Almanac formula, accuracy ≈ 0.01° for 1950–2050. The result is equatorial
coordinates of date; the difference from TEME (mean equinox vs true equinox, ≤ 1.1″) is
neglected, so the vector is used directly together with SGP4 output (F9) and rotated by
GMST into ECEF (F4).
"""

import numpy as np
from numpy.typing import ArrayLike, NDArray

from app.astro_core.constants import AU_KM, JD_J2000
from app.astro_core.frames import look_angles, teme_to_ecef
from app.astro_core.timescale import gmst82

Array = NDArray[np.float64]


# F7
def sun_position_teme(jd: ArrayLike, fr: ArrayLike = 0.0) -> Array:
    """Geocentric Sun position in the equatorial frame of date (≈ TEME).

    Input: Julian date as ``jd + fr`` in days (UTC); scalars or arrays (broadcast).
    Output: (..., 3) km.
    D = JD − 2451545.0; L = 280.460° + 0.9856474°D; g = 357.528° + 0.9856003°D;
    λ = L + 1.915°sin g + 0.020°sin 2g; ε = 23.439° − 0.0000004°D;
    R = 1.00014 − 0.01671 cos g − 0.00014 cos 2g [AU];
    r = R·(cos λ, cos ε sin λ, sin ε sin λ).
    """
    d = (np.asarray(jd, dtype=np.float64) - JD_J2000) + np.asarray(fr, dtype=np.float64)
    mean_lon = np.radians(280.460 + 0.9856474 * d)
    g = np.radians(357.528 + 0.9856003 * d)
    ecl_lon = mean_lon + np.radians(1.915) * np.sin(g) + np.radians(0.020) * np.sin(2.0 * g)
    obliquity = np.radians(23.439 - 0.0000004 * d)
    dist_km = (1.00014 - 0.01671 * np.cos(g) - 0.00014 * np.cos(2.0 * g)) * AU_KM
    x = dist_km * np.cos(ecl_lon)
    y = dist_km * np.cos(obliquity) * np.sin(ecl_lon)
    z = dist_km * np.sin(obliquity) * np.sin(ecl_lon)
    return np.stack(np.broadcast_arrays(x, y, z), axis=-1)


# F7 + F4 + F6
def sun_look_angles(
    jd: ArrayLike, fr: ArrayLike, lat: ArrayLike, lon: ArrayLike, h: ArrayLike = 0.0
) -> tuple[Array, Array]:
    """Topocentric azimuth and elevation of the Sun (geometric, no refraction).

    Input: Julian date ``jd + fr`` (UTC); observer φ, λ in radians, h in km (broadcast).
    Output: (Az, El) in radians; Az 0 = north, clockwise. Parallax is included.
    """
    r_ecef = teme_to_ecef(sun_position_teme(jd, fr), gmst82(jd, fr))
    az, el, _ = look_angles(r_ecef, lat, lon, h)
    return az, el


# F7 + F3 + F4
def subsolar_point(jd: ArrayLike, fr: ArrayLike = 0.0) -> tuple[Array, Array]:
    """Point on the Earth where the Sun is at the zenith (for the day/night globe).

    Input: Julian date ``jd + fr`` (UTC); scalars or arrays (broadcast).
    Output: (φ, λ) in radians; φ — geodetic latitude, equal to the Sun's declination (the
    ellipsoid normal points at the Sun), λ in (−π, π], positive east.
    """
    x, y, z = np.moveaxis(teme_to_ecef(sun_position_teme(jd, fr), gmst82(jd, fr)), -1, 0)
    return np.arctan2(z, np.hypot(x, y)), np.arctan2(y, x)
