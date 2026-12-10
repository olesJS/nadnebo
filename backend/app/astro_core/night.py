"""Night quality index (SPEC §5, F13).

A night is the local-mean-solar-time window from noon to the next noon, so it never splits the
dark period and needs no time-zone data. The window is sampled every 5 minutes (at the middle
of each step); only samples of astronomical darkness (Sun centre below −18°, F7) count. Cloud
cover comes from the hourly forecast nearest to each dark sample.

The Moon (altitude and illuminated fraction) is computed with Skyfield and JPL DE421: the single
runtime exception to "Skyfield only in tests" (SPEC §5, F13). The Sun stays on our own F7.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta

import numpy as np
from numpy.typing import ArrayLike, NDArray
from skyfield import almanac
from skyfield.api import wgs84
from skyfield.jpllib import SpiceKernel
from skyfield.timelib import Timescale

from app.astro_core.sun import sun_look_angles
from app.astro_core.timescale import julian_date

Array = NDArray[np.float64]

SAMPLE_STEP = timedelta(minutes=5)
ASTRO_DARK_EL = np.radians(-18.0)
# The night of an evening stays "current" until 06:00 local mean solar time.
MORNING_CUTOFF = timedelta(hours=6)


@dataclass(frozen=True)
class Coefficients:
    """F13 coefficients; the defaults are the SPEC values, the live ones are in `model_settings`."""

    k_h: float = 0.5
    k_m: float = 0.6
    k_l: float = 12.0
    t_ref_hours: float = 6.0


@dataclass(frozen=True)
class Quality:
    """Q in [0, 100] and its factors in [0, 1]; unknown cloud cover gives w_c = Q = None."""

    q: float | None
    w_c: float | None
    w_m: float
    w_l: float
    w_d: float


@dataclass(frozen=True)
class Cloud:
    """One forecast hour, percent; any layer may be missing."""

    total: int | None
    low: int | None
    mid: int | None
    high: int | None


@dataclass(frozen=True)
class HourCloud:
    at: datetime
    cloud: Cloud | None
    effective: float | None


@dataclass(frozen=True)
class NightScore:
    evening: date  # local mean solar date of the evening
    dark_start: datetime | None
    dark_end: datetime | None
    dark_hours: float
    mean_cloud_eff: float | None  # percent, over the dark samples that have a forecast
    weather_share: float  # share of dark samples that have a forecast
    moon_fraction: float | None  # mean illuminated fraction over the dark time
    moon_up_share: float | None  # τ_☾
    bortle: int
    quality: Quality
    hours: list[HourCloud]  # forecast hours that cover the dark time


def _clamp01(x: float) -> float:
    return min(1.0, max(0.0, x))


# F13
def effective_cloud(low: ArrayLike, mid: ArrayLike, high: ArrayLike, k_h: float) -> Array:
    """C_eff = max(C_low, C_mid, k_h·C_high): high cirrus dims the sky less than low cloud.

    Input/output: percent; arrays broadcast.
    """
    return np.maximum.reduce(
        [
            np.asarray(low, dtype=np.float64),
            np.asarray(mid, dtype=np.float64),
            k_h * np.asarray(high, dtype=np.float64),
        ]
    )


# F13
def night_quality(
    mean_cloud_eff: float | None,
    moon_fraction: float,
    moon_up_share: float,
    bortle: int,
    dark_hours: float,
    coef: Coefficients,
) -> Quality:
    """Q = 100·w_c·w_m·w_l·w_d.

    w_c = 1 − mean(C_eff)/100; w_m = 1 − k_m·f_☾·τ_☾; w_l = 1 − (B − 1)/k_l;
    w_d = min(1, T_dark/T_ref). Factors are clamped to [0, 1] because the coefficients are
    editable by the administrator. A night without darkness scores 0 whatever the weather.
    """
    w_c = None if mean_cloud_eff is None else _clamp01(1.0 - mean_cloud_eff / 100.0)
    w_m = _clamp01(1.0 - coef.k_m * moon_fraction * moon_up_share)
    w_l = _clamp01(1.0 - (bortle - 1) / coef.k_l)
    w_d = _clamp01(dark_hours / coef.t_ref_hours)
    if w_d == 0.0:
        q: float | None = 0.0
    elif w_c is None:
        q = None
    else:
        q = 100.0 * w_c * w_m * w_l * w_d
    return Quality(q=q, w_c=w_c, w_m=w_m, w_l=w_l, w_d=w_d)


# F15
def event_night_score(q: float, bright_passes: int) -> float:
    """score = 0.7·Q + 0.3·min(100, 20·P); Q in [0, 100], P = bright visible passes."""
    return 0.7 * q + 0.3 * min(100.0, 20.0 * bright_passes)


def solar_offset(lon_deg: float) -> timedelta:
    """Local mean solar time minus UTC: 4 minutes per degree east."""
    return timedelta(hours=lon_deg / 15.0)


def current_evening(now: datetime, lon_deg: float) -> date:
    """The evening whose night is in progress or next: switches at 06:00 local solar time."""
    return (now + solar_offset(lon_deg) - MORNING_CUTOFF).date()


def night_window(evening: date, lon_deg: float) -> tuple[datetime, datetime]:
    """[local solar noon of `evening`, next local solar noon) in UTC."""
    start = datetime.combine(evening, time(12), tzinfo=UTC) - solar_offset(lon_deg)
    return start, start + timedelta(days=1)


# F7 + F6 → dark samples
def dark_samples(
    evening: date, lat_deg: float, lon_deg: float, elevation_m: float
) -> list[datetime]:
    """Sample moments (middles of 5-minute steps) of the night with the Sun below −18°."""
    start, end = night_window(evening, lon_deg)
    n = int((end - start) / SAMPLE_STEP)
    jd, fr = julian_date(start)
    offsets = (np.arange(n) + 0.5) * SAMPLE_STEP.total_seconds()
    _, sun_el = sun_look_angles(
        jd,
        fr + offsets / 86400.0,
        np.radians(lat_deg),
        np.radians(lon_deg),
        elevation_m / 1000.0,
    )
    return [start + timedelta(seconds=float(s)) for s in offsets[sun_el < ASTRO_DARK_EL]]


def moon_state(
    times: list[datetime],
    lat_deg: float,
    lon_deg: float,
    elevation_m: float,
    ts: Timescale,
    eph: SpiceKernel,
) -> tuple[Array, Array]:
    """Moon altitude (deg, apparent, no refraction) and illuminated fraction at `times`.

    Skyfield + DE421 (the F13 exception). Returns two arrays of len(times).
    """
    t = ts.from_datetimes(times)
    observer = eph["earth"] + wgs84.latlon(lat_deg, lon_deg, elevation_m=elevation_m)
    alt, _, _ = observer.at(t).observe(eph["moon"]).apparent().altaz()
    fraction = almanac.fraction_illuminated(eph, "moon", t)
    return np.atleast_1d(alt.degrees), np.atleast_1d(np.asarray(fraction, dtype=np.float64))


# F13 (Moon through Skyfield)
def moon_crossings(
    evening: date,
    lat_deg: float,
    lon_deg: float,
    elevation_m: float,
    ts: Timescale,
    eph: SpiceKernel,
) -> tuple[datetime | None, datetime | None]:
    """First moonrise and moonset of the night window, UTC; None if there is none.

    The horizon is the same as for τ_☾ (altitude 0 of the apparent centre, no refraction),
    found on a 5-minute grid with linear interpolation.
    """
    start, end = night_window(evening, lon_deg)
    times = [start + i * SAMPLE_STEP for i in range(int((end - start) / SAMPLE_STEP) + 1)]
    alt, _ = moon_state(times, lat_deg, lon_deg, elevation_m, ts, eph)
    rise: datetime | None = None
    sett: datetime | None = None
    for i in range(len(times) - 1):
        a, b = float(alt[i]), float(alt[i + 1])
        if (a > 0.0) == (b > 0.0):
            continue
        at = times[i] + SAMPLE_STEP * (a / (a - b))
        if b > 0.0:
            rise = rise or at
        else:
            sett = sett or at
    return rise, sett


def _nearest_hour(t: datetime) -> datetime:
    return (t + timedelta(minutes=30)).replace(minute=0, second=0, microsecond=0)


def _effective(cloud: Cloud, k_h: float) -> float | None:
    layers = (cloud.low, cloud.mid, cloud.high)
    if any(x is None for x in layers):
        # Without layers fall back to the total, the best estimate of the cloud that matters.
        return None if cloud.total is None else float(cloud.total)
    return float(effective_cloud(cloud.low, cloud.mid, cloud.high, k_h))


# F13
def score_night(
    evening: date,
    lat_deg: float,
    lon_deg: float,
    elevation_m: float,
    bortle: int,
    clouds: Mapping[datetime, Cloud],
    coef: Coefficients,
    ts: Timescale,
    eph: SpiceKernel,
) -> NightScore:
    """F13 for one night. `clouds` maps whole UTC hours to the forecast for that hour."""
    dark = dark_samples(evening, lat_deg, lon_deg, elevation_m)
    dark_hours = len(dark) * SAMPLE_STEP.total_seconds() / 3600.0
    if not dark:
        quality = night_quality(None, 0.0, 0.0, bortle, 0.0, coef)
        return NightScore(evening, None, None, 0.0, None, 0.0, None, None, bortle, quality, [])

    hour_keys = sorted({_nearest_hour(t) for t in dark})
    hours = []
    eff_by_hour: dict[datetime, float | None] = {}
    for at in hour_keys:
        cloud = clouds.get(at)
        eff = None if cloud is None else _effective(cloud, coef.k_h)
        eff_by_hour[at] = eff
        hours.append(HourCloud(at=at, cloud=cloud, effective=eff))

    sample_eff = [eff_by_hour[_nearest_hour(t)] for t in dark]
    known = [e for e in sample_eff if e is not None]
    mean_eff = float(np.mean(known)) if known else None

    moon_alt, fraction = moon_state(dark, lat_deg, lon_deg, elevation_m, ts, eph)
    moon_fraction = float(np.mean(fraction))
    moon_up = float(np.mean(moon_alt > 0.0))

    half = SAMPLE_STEP / 2
    return NightScore(
        evening=evening,
        dark_start=dark[0] - half,
        dark_end=dark[-1] + half,
        dark_hours=dark_hours,
        mean_cloud_eff=mean_eff,
        weather_share=len(known) / len(dark),
        moon_fraction=moon_fraction,
        moon_up_share=moon_up,
        bortle=bortle,
        quality=night_quality(mean_eff, moon_fraction, moon_up, bortle, dark_hours, coef),
        hours=hours,
    )
