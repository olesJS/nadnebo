"""Sampled track of a satellite over an interval: Az, El, magnitude, visibility (SPEC §5).

Combines F1 (propagation), F3–F6 (frames), F7–F9 (Sun, shadow, visibility) and F11 (magnitude).
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

import numpy as np
from numpy.typing import NDArray
from sgp4.api import Satrec

from app.astro_core.constants import SECONDS_PER_DAY
from app.astro_core.frames import ecef_to_teme, geodetic_to_ecef, look_angles, teme_to_ecef
from app.astro_core.magnitude import apparent_magnitude, phase_angle
from app.astro_core.propagation import propagate
from app.astro_core.sun import sun_look_angles, sun_position_teme
from app.astro_core.timescale import ensure_utc, gmst82, julian_date
from app.astro_core.visibility import is_sunlit, is_visible

Array = NDArray[np.float64]

TRACK_STEP_S = 10.0  # same step as the F10 visibility sampling


@dataclass(frozen=True, slots=True)
class Track:
    """Samples at ``times``; angles in radians; ``mag`` is NaN where undefined.

    ``mag`` is undefined when m_std is unknown, the satellite is in Earth's shadow, or the
    phase angle leaves no lit side (β = 180°). ``visible`` is F8.
    """

    times: list[datetime]
    az: Array
    el: Array
    mag: Array
    visible: Array


# F10 + F8 + F11
def sample_track(
    sat: Satrec,
    std_mag: float | None,
    lat: float,
    lon: float,
    h: float,
    start: datetime,
    end: datetime,
    step_s: float = TRACK_STEP_S,
) -> Track:
    """Az, El, F11 magnitude and F8 visibility every ``step_s`` seconds from ``start`` to ``end``.

    Input: satellite (F1); observer φ, λ in radians, h in km; aware ``start`` ≤ ``end``;
    m_std (None if unknown). The last sample is exactly ``end``.
    """
    start, end = ensure_utc(start), ensure_utc(end)
    if end < start:
        raise ValueError("end must not precede start")
    span = (end - start).total_seconds()
    s = np.append(np.arange(0.0, span, step_s), span)
    jd0, fr0 = julian_date(start)
    fr = fr0 + s / SECONDS_PER_DAY

    r_teme = propagate(sat, jd0, fr)
    theta = gmst82(jd0, fr)
    az, el, rng = look_angles(teme_to_ecef(r_teme, theta), lat, lon, h)
    r_sun = sun_position_teme(jd0, fr)
    sunlit = is_sunlit(r_teme, r_sun)
    _, el_sun = sun_look_angles(jd0, fr, lat, lon, h)
    visible = is_visible(el, el_sun, sunlit)

    r_obs = ecef_to_teme(geodetic_to_ecef(lat, lon, h), theta)
    m = apparent_magnitude(std_mag, rng, phase_angle(r_teme, r_obs, r_sun))
    mag = np.full(s.shape, np.nan) if m is None else np.where(sunlit & np.isfinite(m), m, np.nan)
    return Track(
        times=[start + timedelta(seconds=float(x)) for x in s],
        az=az,
        el=el,
        mag=mag,
        visible=visible,
    )


def min_visible_magnitude(track: Track) -> float | None:
    """Brightest (smallest) magnitude among the visible samples; None if unknown."""
    values = track.mag[track.visible & np.isfinite(track.mag)]
    return float(values.min()) if values.size else None
