"""Stars: equatorial → horizontal coordinates (SPEC §5, F12).

Catalogue positions (HYG) are J2000; they are first precessed to the mean equator and equinox
of date (IAU 1976, Meeus "Astronomical Algorithms" eq. 21.2–21.4), otherwise the 2026 error
would be ≈ 0.36°. Nutation (≤ 17″), annual aberration (≤ 20.5″), proper motion and refraction
are neglected: together < 0.02°, inside the 0.05° budget.
"""

import numpy as np
from numpy.typing import ArrayLike, NDArray

from app.astro_core.constants import JD_J2000
from app.astro_core.timescale import gmst82

Array = NDArray[np.float64]

ARCSEC = np.pi / (180.0 * 3600.0)


# F12 (precession step)
def precess_from_j2000(ra: ArrayLike, dec: ArrayLike, jd: ArrayLike, fr: ArrayLike = 0.0):
    """Mean place J2000 → mean place of date (IAU 1976 precession).

    Input: α, δ (J2000) in radians; Julian date ``jd + fr`` (UTC ≈ TT, 69 s is negligible here).
    Output: (α, δ) of date in radians, α in [0, 2π).
    ζ = 2306.2181″t + 0.30188″t² + 0.017998″t³; z = 2306.2181″t + 1.09468″t² + 0.018203″t³;
    θ = 2004.3109″t − 0.42665″t² − 0.041833″t³, t — Julian centuries since J2000.0;
    A = cos δ₀ sin(α₀+ζ); B = cos θ cos δ₀ cos(α₀+ζ) − sin θ sin δ₀;
    C = sin θ cos δ₀ cos(α₀+ζ) + cos θ sin δ₀; α = atan2(A, B) + z; δ = asin C.
    """
    t = ((np.asarray(jd, dtype=np.float64) - JD_J2000) + np.asarray(fr, dtype=np.float64)) / 36525
    zeta = (2306.2181 * t + 0.30188 * t**2 + 0.017998 * t**3) * ARCSEC
    z = (2306.2181 * t + 1.09468 * t**2 + 0.018203 * t**3) * ARCSEC
    theta = (2004.3109 * t - 0.42665 * t**2 - 0.041833 * t**3) * ARCSEC
    ra0 = np.asarray(ra, dtype=np.float64) + zeta
    dec0 = np.asarray(dec, dtype=np.float64)
    a = np.cos(dec0) * np.sin(ra0)
    b = np.cos(theta) * np.cos(dec0) * np.cos(ra0) - np.sin(theta) * np.sin(dec0)
    c = np.sin(theta) * np.cos(dec0) * np.cos(ra0) + np.cos(theta) * np.sin(dec0)
    ra_date = np.mod(np.arctan2(a, b) + z, 2.0 * np.pi)
    dec_date = np.arcsin(np.clip(c, -1.0, 1.0))
    return ra_date, dec_date


# F12
def hour_angle_to_horizontal(ha: ArrayLike, dec: ArrayLike, lat: ArrayLike) -> tuple[Array, Array]:
    """Hour angle and declination → (Az, El).

    Input: H, δ, φ in radians (broadcast).
    Output: (Az, El) in radians; Az in [0, 2π), 0 = north, clockwise.
    sin h = sin δ sin φ + cos δ cos φ cos H;
    Az = atan2(−cos δ sin H, sin δ cos φ − cos δ sin φ cos H).
    """
    ha = np.asarray(ha, dtype=np.float64)
    dec = np.asarray(dec, dtype=np.float64)
    lat = np.asarray(lat, dtype=np.float64)
    sin_el = np.sin(dec) * np.sin(lat) + np.cos(dec) * np.cos(lat) * np.cos(ha)
    el = np.arcsin(np.clip(sin_el, -1.0, 1.0))
    az = np.arctan2(
        -np.cos(dec) * np.sin(ha),
        np.sin(dec) * np.cos(lat) - np.cos(dec) * np.sin(lat) * np.cos(ha),
    )
    return np.mod(az, 2.0 * np.pi), el


# F12 (+ F3 for GMST)
def star_look_angles(
    ra: ArrayLike, dec: ArrayLike, jd: ArrayLike, fr: ArrayLike, lat: ArrayLike, lon: ArrayLike
) -> tuple[Array, Array]:
    """Azimuth and elevation of a star from its J2000 catalogue position.

    Input: α, δ (J2000) in radians; Julian date ``jd + fr`` (UTC ≈ UT1); observer φ, λ in
    radians, λ positive east (broadcast).
    Output: (Az, El) in radians, geometric (no refraction); Az 0 = north, clockwise.
    LST = GMST + λ; H = LST − α.
    """
    ra_date, dec_date = precess_from_j2000(ra, dec, jd, fr)
    lst = gmst82(jd, fr) + np.asarray(lon, dtype=np.float64)
    return hour_angle_to_horizontal(lst - ra_date, dec_date, lat)
