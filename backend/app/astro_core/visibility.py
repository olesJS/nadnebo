"""Earth shadow and visual observability of a satellite (SPEC §5, F8–F9)."""

import numpy as np
from numpy.typing import ArrayLike, NDArray

from app.astro_core.constants import EARTH_RADIUS_KM

# F8 thresholds
MIN_SAT_ELEVATION = np.radians(10.0)
MAX_SUN_ELEVATION = np.radians(-6.0)  # end of civil twilight


# F9
def is_sunlit(r_teme: ArrayLike, sun_teme: ArrayLike) -> NDArray[np.bool_]:
    """Whether a satellite is outside the Earth's cylindrical shadow.

    Input: satellite position ``r_teme`` (..., 3) km; Sun position ``sun_teme`` (..., 3) km
    in the same frame (F7); only its direction ŝ☉ is used. Shapes broadcast.
    Output: bool array (...): True — illuminated.
    s = r·ŝ☉; in shadow ⇔ s < 0 ∧ |r − s·ŝ☉| < R_E.
    """
    r = np.asarray(r_teme, dtype=np.float64)
    sun = np.asarray(sun_teme, dtype=np.float64)
    s_hat = sun / np.linalg.norm(sun, axis=-1, keepdims=True)
    s = np.sum(r * s_hat, axis=-1)
    perp = np.linalg.norm(r - s[..., None] * s_hat, axis=-1)
    return ~((s < 0.0) & (perp < EARTH_RADIUS_KM))


# F8
def is_visible(el_sat: ArrayLike, el_sun: ArrayLike, sunlit: ArrayLike) -> NDArray[np.bool_]:
    """Whether a satellite can be seen with the naked eye.

    Input: satellite elevation El_sat and Sun elevation El_☉ in radians, ``sunlit`` (F9).
    Output: bool array: El_sat ≥ 10° ∧ El_☉ ≤ −6° ∧ sunlit.
    """
    return (
        (np.asarray(el_sat) >= MIN_SAT_ELEVATION)
        & (np.asarray(el_sun) <= MAX_SUN_ELEVATION)
        & np.asarray(sunlit, dtype=bool)
    )
