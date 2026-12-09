from datetime import UTC, datetime

import numpy as np
import pytest
from skyfield.api import Star, wgs84

from app.astro_core.stars import hour_angle_to_horizontal, precess_from_j2000, star_look_angles
from app.astro_core.timescale import gmst82, julian_date

N_MOMENTS = 200
STARS_PER_MOMENT = 5  # 200 × 5 = 1000 random (moment, place, star) cases
TOLERANCE_DEG = 0.05  # SPEC §5 "Accuracy": F12 < 0.05°


def altaz_to_vec(az, el):
    return np.stack([np.cos(el) * np.sin(az), np.cos(el) * np.cos(az), np.sin(el)], axis=-1)


def separation_deg(u, v):
    return np.degrees(np.arccos(np.clip(np.sum(u * v, axis=-1), -1.0, 1.0)))


def test_pole_star_elevation_equals_latitude():
    lat = np.radians(49.84)
    _, el = hour_angle_to_horizontal(np.linspace(0, 2 * np.pi, 7), np.pi / 2, lat)
    assert np.allclose(el, lat)


def test_meridian_transit():
    lat, dec = np.radians(49.84), np.radians(20.0)
    az, el = hour_angle_to_horizontal(0.0, dec, lat)  # upper transit south of the zenith
    assert np.degrees(az) == pytest.approx(180.0)
    assert np.degrees(el) == pytest.approx(90.0 - 49.84 + 20.0)
    az, el = hour_angle_to_horizontal(0.0, lat, lat)
    assert np.degrees(el) == pytest.approx(90.0)


def test_rising_in_the_east():
    # A celestial-equator star 6 h before transit is on the horizon due east.
    az, el = hour_angle_to_horizontal(-np.pi / 2, 0.0, np.radians(49.84))
    assert np.degrees(az) == pytest.approx(90.0)
    assert np.degrees(el) == pytest.approx(0.0, abs=1e-9)


def test_precession_identity_at_j2000_and_drift():
    ra, dec = np.radians([10.0, 250.0]), np.radians([5.0, -40.0])
    ra0, dec0 = precess_from_j2000(ra, dec, 2451545.0)
    assert np.allclose(ra0, ra) and np.allclose(dec0, dec)
    # About 50.3″/yr along the ecliptic: an equatorial star at α = 0 gains ~3.07 s/yr in α.
    ra1, _ = precess_from_j2000(0.0, 0.0, 2451545.0 + 36525.0)
    assert np.degrees(ra1) * 240.0 / 100 == pytest.approx(3.075, abs=0.01)


def test_star_altaz_matches_skyfield(ts, eph):
    """F12 with J2000 catalogue input vs Skyfield apparent Az/El (no refraction)."""
    rng = np.random.default_rng(12)
    start, _ = julian_date(datetime(2020, 1, 1, tzinfo=UTC))
    end, _ = julian_date(datetime(2031, 1, 1, tzinfo=UTC))
    earth = eph["earth"]
    errors, errors_no_precession = [], []
    for _ in range(N_MOMENTS):
        jd = rng.uniform(start, end)
        lat = np.degrees(np.arcsin(rng.uniform(-1, 1)))
        lon = rng.uniform(-180, 180)
        ra = rng.uniform(0, 360, STARS_PER_MOMENT)
        dec = np.degrees(np.arcsin(rng.uniform(-1, 1, STARS_PER_MOMENT)))

        t = ts.ut1_jd(jd)
        observer = earth + wgs84.latlon(lat, lon)
        star = Star(ra_hours=ra / 15.0, dec_degrees=dec)
        alt, az, _ = observer.at(t).observe(star).apparent().altaz()
        ref = altaz_to_vec(az.radians, alt.radians)

        ours_az, ours_el = star_look_angles(
            np.radians(ra), np.radians(dec), jd, 0.0, np.radians(lat), np.radians(lon)
        )
        errors.append(separation_deg(altaz_to_vec(ours_az, ours_el), ref))

        # Same formula without the precession step, for THESIS_NOTES §2.2.
        h = gmst82(jd) + np.radians(lon) - np.radians(ra)
        raw_az, raw_el = hour_angle_to_horizontal(h, np.radians(dec), np.radians(lat))
        errors_no_precession.append(separation_deg(altaz_to_vec(raw_az, raw_el), ref))

    errors = np.concatenate(errors)
    raw = np.concatenate(errors_no_precession)
    print(
        f"\nF12 vs Skyfield, {errors.size} cases: max {errors.max():.4f}°, "
        f"mean {errors.mean():.4f}°; without precession max {raw.max():.3f}°"
    )
    assert errors.max() < TOLERANCE_DEG
