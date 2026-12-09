"""Time scales: Julian date and Greenwich mean sidereal time (SPEC §5, F3).

UTC is used as UT1: |UT1 - UTC| < 0.9 s by definition, and the resulting error is part of
the accuracy budget documented in THESIS_NOTES §2.2.
"""

from datetime import UTC, datetime

import numpy as np
from numpy.typing import ArrayLike, NDArray

from app.astro_core.constants import JD_J2000, SECONDS_PER_DAY

TWO_PI = 2.0 * np.pi


def ensure_utc(dt: datetime) -> datetime:
    """Return ``dt`` converted to UTC; a naive datetime is rejected with ``ValueError``."""
    if dt.tzinfo is None or dt.tzinfo.utcoffset(dt) is None:
        raise ValueError("naive datetime is not allowed, pass tzinfo=UTC")
    return dt.astimezone(UTC)


# F3
def julian_date(dt: datetime) -> tuple[float, float]:
    """Julian date of a timezone-aware moment, split as (jd, fr) for precision.

    Input: aware ``datetime`` (converted to UTC).
    Output: ``jd`` — Julian date of the preceding 0h UTC (ends in .5), ``fr`` — day fraction
    in [0, 1). ``jd + fr`` is the full Julian date in days.
    Gregorian calendar algorithm (Fliegel & Van Flandern, 1968), valid for 1901–2099 and beyond.
    """
    dt = ensure_utc(dt)
    y, m, d = dt.year, dt.month, dt.day
    a = (14 - m) // 12
    yy = y + 4800 - a
    mm = m + 12 * a - 3
    jdn = d + (153 * mm + 2) // 5 + 365 * yy + yy // 4 - yy // 100 + yy // 400 - 32045
    seconds = dt.hour * 3600 + dt.minute * 60 + dt.second + dt.microsecond / 1e6
    return jdn - 0.5, seconds / SECONDS_PER_DAY


# F3
def gmst82(jd: ArrayLike, fr: ArrayLike = 0.0) -> NDArray[np.float64]:
    """Greenwich mean sidereal time, IAU-82 model.

    Input: Julian date (UT1 ≈ UTC) as ``jd + fr`` in days; scalars or arrays (broadcast).
    Output: GMST angle θ in radians, in [0, 2π).
    θ = 67310.54841 + (876600·3600 + 8640184.812866)·T + 0.093104·T² − 6.2·10⁻⁶·T³ [s],
    T — Julian centuries of UT1 since J2000.0.
    """
    days = (np.asarray(jd, dtype=np.float64) - JD_J2000) + np.asarray(fr, dtype=np.float64)
    t = days / 36525.0
    seconds = (
        67310.54841 + (876600.0 * 3600.0 + 8640184.812866) * t + 0.093104 * t**2 - 6.2e-6 * t**3
    )
    return np.mod(seconds, SECONDS_PER_DAY) * (TWO_PI / SECONDS_PER_DAY)
