"""Apparent visual magnitude of a satellite (SPEC §5, F11).

Standard magnitude m_std follows the McCants convention: range 1000 km, half phase (β = 90°).
"""

import numpy as np
from numpy.typing import ArrayLike, NDArray

Array = NDArray[np.float64]

STD_RANGE_KM = 1000.0
HALF_PHASE_TERM = 0.753  # ≈ −2.5·lg(1/2): cancels the phase term at β = 90°


# F11 (phase angle)
def phase_angle(r_sat: ArrayLike, r_obs: ArrayLike, r_sun: ArrayLike) -> Array:
    """Phase angle β at the satellite: angle between the directions to the Sun and the observer.

    Input: positions (..., 3) km of satellite, observer and Sun in one frame. Shapes broadcast.
    Output: β in radians, [0, π]; 0 — fully lit side faces the observer.
    """
    sat = np.asarray(r_sat, dtype=np.float64)
    to_sun = np.asarray(r_sun, dtype=np.float64) - sat
    to_obs = np.asarray(r_obs, dtype=np.float64) - sat
    cos_beta = np.sum(to_sun * to_obs, axis=-1) / (
        np.linalg.norm(to_sun, axis=-1) * np.linalg.norm(to_obs, axis=-1)
    )
    return np.arccos(np.clip(cos_beta, -1.0, 1.0))


# F11
def apparent_magnitude(std_mag: float | None, range_km: ArrayLike, beta: ArrayLike) -> Array | None:
    """Apparent magnitude of a satellite.

    Input: standard magnitude m_std (None if unknown), range ρ km, phase angle β radians.
    Output: m = m_std + 5·lg(ρ/1000 km) − 2.5·lg((1 + cos β)/2) − 0.753;
    None if m_std is unknown; +inf at β = π (unlit side only).
    """
    if std_mag is None:
        return None
    rng = np.asarray(range_km, dtype=np.float64)
    lit = (1.0 + np.cos(np.asarray(beta, dtype=np.float64))) / 2.0
    with np.errstate(divide="ignore"):
        phase_term = -2.5 * np.log10(np.maximum(lit, 0.0))
    return std_mag + 5.0 * np.log10(rng / STD_RANGE_KM) + phase_term - HALF_PHASE_TERM
