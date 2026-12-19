from datetime import UTC, datetime

import numpy as np
import pytest
from skyfield.api import wgs84

from app.astro_core.sun import sun_look_angles, sun_position_teme
from app.astro_core.timescale import julian_date

N_SAMPLES = 1000
TOLERANCE_DEG = 0.02  # SPEC §5 "Accuracy": Sun < 0.02°


def random_jd(rng, n):
    start, _ = julian_date(datetime(2020, 1, 1, tzinfo=UTC))
    end, _ = julian_date(datetime(2031, 1, 1, tzinfo=UTC))
    return rng.uniform(start, end, n)


def separation_deg(u, v):
    u = u / np.linalg.norm(u, axis=-1, keepdims=True)
    v = v / np.linalg.norm(v, axis=-1, keepdims=True)
    return np.degrees(np.arccos(np.clip(np.sum(u * v, axis=-1), -1.0, 1.0)))


def altaz_to_vec(az, el):
    return np.stack([np.cos(el) * np.sin(az), np.cos(el) * np.cos(az), np.sin(el)], axis=-1)


def test_sun_position_shape_and_distance():
    jd = np.array([2451545.0, 2460000.5, 2461000.25])
    r = sun_position_teme(jd)
    assert r.shape == (3, 3)
    dist_au = np.linalg.norm(r, axis=-1) / 149_597_870.7
    assert np.all((dist_au > 0.983) & (dist_au < 1.017))
    assert sun_position_teme(2451545.0).shape == (3,)


def test_sun_solstice_declination():
    jd, fr = julian_date(datetime(2026, 6, 21, 8, 24, tzinfo=UTC))  # June solstice 2026
    x, y, z = sun_position_teme(jd, fr)
    dec = np.degrees(np.arctan2(z, np.hypot(x, y)))
    assert dec == pytest.approx(23.436, abs=0.01)


def test_sun_geocentric_matches_skyfield(ts, eph):
    """F7 vs DE421 apparent equatorial position of date on 1000 random moments (2020–2030)."""
    jd = random_jd(np.random.default_rng(7), N_SAMPLES)
    ours = sun_position_teme(jd)

    t = ts.ut1_jd(jd)  # UT1 = UTC in this timescale, see conftest
    ra, dec, dist = eph["earth"].at(t).observe(eph["sun"]).apparent().radec(epoch="date")
    ref = np.stack(
        [
            np.cos(dec.radians) * np.cos(ra.radians),
            np.cos(dec.radians) * np.sin(ra.radians),
            np.sin(dec.radians),
        ],
        axis=-1,
    )
    sep = separation_deg(ours, ref)
    print(f"\nF7 geocentric vs DE421, {sep.size} cases: max {sep.max():.5f}°")
    assert np.max(sep) < TOLERANCE_DEG
    assert np.max(np.abs(np.linalg.norm(ours, axis=-1) - dist.km) / dist.km) < 1e-4


def test_sun_altaz_matches_skyfield(ts, eph):
    """F7 → F4 → F6 vs Skyfield topocentric apparent Az/El (no refraction), 1000 samples."""
    rng = np.random.default_rng(11)
    jd = random_jd(rng, N_SAMPLES)
    lat = np.degrees(np.arcsin(rng.uniform(-1, 1, N_SAMPLES)))
    lon = rng.uniform(-180, 180, N_SAMPLES)
    h_km = rng.uniform(0, 3, N_SAMPLES)

    az, el = sun_look_angles(jd, 0.0, np.radians(lat), np.radians(lon), h_km)
    assert az.shape == el.shape == (N_SAMPLES,)

    earth, sun = eph["earth"], eph["sun"]
    ref_az, ref_el = np.empty(N_SAMPLES), np.empty(N_SAMPLES)
    for i in range(N_SAMPLES):
        observer = earth + wgs84.latlon(lat[i], lon[i], elevation_m=h_km[i] * 1000)
        alt, azimuth, _ = observer.at(ts.ut1_jd(jd[i])).observe(sun).apparent().altaz()
        ref_az[i], ref_el[i] = azimuth.radians, alt.radians

    sep = separation_deg(altaz_to_vec(az, el), altaz_to_vec(ref_az, ref_el))
    print(f"\nF7 Az/El vs DE421, {sep.size} cases: max {sep.max():.5f}°")
    assert np.max(sep) < TOLERANCE_DEG
