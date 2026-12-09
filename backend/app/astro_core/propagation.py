"""SGP4 propagation and derived orbit parameters (SPEC §5, F1–F2).

The ``sgp4`` library is the only third-party math used at runtime (F1). Output positions are
TEME, km; times are given as a Julian date split into ``jd + fr`` days (F3).
"""

from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from typing import Any, NamedTuple

import numpy as np
from numpy.typing import ArrayLike, NDArray
from sgp4 import omm
from sgp4.api import Satrec, SatrecArray

from app.astro_core.constants import EARTH_RADIUS_KM, MU_EARTH_KM3_S2, SECONDS_PER_DAY
from app.astro_core.timescale import ensure_utc

Array = NDArray[np.float64]

# F1: never predict further than this from the current moment
MAX_HORIZON = timedelta(days=7)
# F1: element sets older than this are flagged as stale
STALE_AFTER = timedelta(days=14)


# F1
def satrec_from_omm(fields: Mapping[str, Any]) -> Satrec:
    """Initialise an SGP4 model from a CelesTrak OMM record (JSON fields, WGS-72 constants)."""
    sat = Satrec()
    omm.initialize(sat, dict(fields))
    return sat


# F1
def is_stale(epoch: datetime, at: datetime) -> bool:
    """Whether elements with ``epoch`` are older than 14 days at moment ``at``."""
    return ensure_utc(at) - ensure_utc(epoch) > STALE_AFTER


# F1
def propagate_many(sats: Sequence[Satrec], jd: float, fr: ArrayLike) -> Array:
    """Positions of many satellites at many moments, vectorised with ``SatrecArray``.

    Input: satellites; one ``jd`` and an array of ``fr`` (days, may exceed 1) — the moments
    are ``jd + fr``.
    Output: (n_sat, n_time, 3) km TEME; NaN where SGP4 reports an error (e.g. decayed orbit).
    """
    fr = np.ascontiguousarray(np.atleast_1d(fr), dtype=np.float64)
    jd_arr = np.full_like(fr, jd)
    err, r, _ = SatrecArray(list(sats)).sgp4(jd_arr, fr)
    r[err != 0] = np.nan
    return r


# F1
def propagate(sat: Satrec, jd: float, fr: ArrayLike) -> Array:
    """Positions of one satellite at moments ``jd + fr``: (n_time, 3) km TEME, NaN on error."""
    fr = np.ascontiguousarray(np.atleast_1d(fr), dtype=np.float64)
    err, r, _ = sat.sgp4_array(np.full_like(fr, jd), fr)
    r[err != 0] = np.nan
    return r


class OrbitParameters(NamedTuple):
    period_min: Array
    semi_major_axis_km: Array
    apogee_km: Array
    perigee_km: Array


# F2
def orbit_parameters(mean_motion: ArrayLike, eccentricity: ArrayLike) -> OrbitParameters:
    """Period, semi-major axis and apogee/perigee heights from OMM mean elements.

    Input: mean motion n in revolutions per day, eccentricity e.
    Output: T = 1440 / n [min]; a = (μ/n²)^(1/3) with n in rad/s [km];
    h_a = a(1+e) − R_E; h_p = a(1−e) − R_E [km].
    """
    n_rev_day = np.asarray(mean_motion, dtype=np.float64)
    e = np.asarray(eccentricity, dtype=np.float64)
    n_rad_s = n_rev_day * 2.0 * np.pi / SECONDS_PER_DAY
    a = np.cbrt(MU_EARTH_KM3_S2 / n_rad_s**2)
    return OrbitParameters(
        period_min=1440.0 / n_rev_day,
        semi_major_axis_km=a,
        apogee_km=a * (1.0 + e) - EARTH_RADIUS_KM,
        perigee_km=a * (1.0 - e) - EARTH_RADIUS_KM,
    )
