"""Reference frames: TEME → ECEF → topocentric ENU → (Az, El) (SPEC §5, F4–F6).

Vectors are numpy arrays with the last axis of length 3 (km); leading axes broadcast.
Angles are radians. Polar motion is neglected (F4).
"""

import numpy as np
from numpy.typing import ArrayLike, NDArray

from app.astro_core.constants import WGS84_A_KM, WGS84_E2

Array = NDArray[np.float64]


# F4
def teme_to_ecef(r_teme: ArrayLike, theta: ArrayLike) -> Array:
    """Rotate TEME position(s) into the Earth-fixed frame: r_ECEF = R_z(θ)·r_TEME.

    Input: ``r_teme`` (..., 3) km; ``theta`` — GMST (F3) in radians, shape broadcastable to (...).
    Output: ``r_ecef`` (..., 3) km.
    """
    r = np.asarray(r_teme, dtype=np.float64)
    theta = np.asarray(theta, dtype=np.float64)
    c, s = np.cos(theta), np.sin(theta)
    x, y, z = r[..., 0], r[..., 1], r[..., 2]
    return np.stack(np.broadcast_arrays(c * x + s * y, -s * x + c * y, z), axis=-1)


# F4
def ecef_to_teme(r_ecef: ArrayLike, theta: ArrayLike) -> Array:
    """Inverse of ``teme_to_ecef``: r_TEME = R_z(−θ)·r_ECEF (same shapes and units)."""
    r = np.asarray(r_ecef, dtype=np.float64)
    theta = np.asarray(theta, dtype=np.float64)
    c, s = np.cos(theta), np.sin(theta)
    x, y, z = r[..., 0], r[..., 1], r[..., 2]
    return np.stack(np.broadcast_arrays(c * x - s * y, s * x + c * y, z), axis=-1)


# F5
def geodetic_to_ecef(lat: ArrayLike, lon: ArrayLike, h: ArrayLike = 0.0) -> Array:
    """WGS-84 geodetic coordinates to ECEF.

    Input: geodetic latitude φ and longitude λ in radians, height h above the ellipsoid in km.
    Output: (..., 3) km.
    N = a/√(1 − e²sin²φ); x = (N+h)cosφcosλ; y = (N+h)cosφsinλ; z = (N(1−e²)+h)sinφ.
    """
    lat = np.asarray(lat, dtype=np.float64)
    lon = np.asarray(lon, dtype=np.float64)
    h = np.asarray(h, dtype=np.float64)
    sin_lat, cos_lat = np.sin(lat), np.cos(lat)
    n = WGS84_A_KM / np.sqrt(1.0 - WGS84_E2 * sin_lat**2)
    x = (n + h) * cos_lat * np.cos(lon)
    y = (n + h) * cos_lat * np.sin(lon)
    z = (n * (1.0 - WGS84_E2) + h) * sin_lat
    return np.stack(np.broadcast_arrays(x, y, z), axis=-1)


# F6
def ecef_to_enu(rho: ArrayLike, lat: ArrayLike, lon: ArrayLike) -> Array:
    """Rotate an ECEF vector into the local East-North-Up frame of a geodetic point.

    Input: ``rho`` (..., 3) km; φ, λ in radians.
    Output: (..., 3) km as (E, N, U).
    """
    rho = np.asarray(rho, dtype=np.float64)
    lat = np.asarray(lat, dtype=np.float64)
    lon = np.asarray(lon, dtype=np.float64)
    sin_lat, cos_lat = np.sin(lat), np.cos(lat)
    sin_lon, cos_lon = np.sin(lon), np.cos(lon)
    x, y, z = rho[..., 0], rho[..., 1], rho[..., 2]
    e = -sin_lon * x + cos_lon * y
    n = -sin_lat * cos_lon * x - sin_lat * sin_lon * y + cos_lat * z
    u = cos_lat * cos_lon * x + cos_lat * sin_lon * y + sin_lat * z
    return np.stack(np.broadcast_arrays(e, n, u), axis=-1)


# F6
def look_angles(
    r_sat_ecef: ArrayLike, lat: ArrayLike, lon: ArrayLike, h: ArrayLike = 0.0
) -> tuple[Array, Array, Array]:
    """Topocentric azimuth, elevation and range of ECEF position(s) seen from an observer.

    Input: ``r_sat_ecef`` (..., 3) km; observer φ, λ in radians, h in km.
    Output: (Az, El, range): Az in [0, 2π), 0 = north, clockwise; El in [−π/2, π/2]; range km.
    ρ = r_sat − r_obs (F5); El = asin(U/|ρ|); Az = atan2(E, N).
    """
    rho = np.asarray(r_sat_ecef, dtype=np.float64) - geodetic_to_ecef(lat, lon, h)
    enu = ecef_to_enu(rho, lat, lon)
    rng = np.linalg.norm(enu, axis=-1)
    el = np.arcsin(np.clip(enu[..., 2] / rng, -1.0, 1.0))
    az = np.mod(np.arctan2(enu[..., 0], enu[..., 1]), 2.0 * np.pi)
    return az, el, rng
