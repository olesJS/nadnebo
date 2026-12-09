from datetime import timedelta

import numpy as np
import pytest
from sgp4 import omm
from sgp4.api import Satrec
from skyfield.api import EarthSatellite, wgs84

from app.astro_core.frames import geodetic_to_ecef, teme_to_ecef
from app.astro_core.magnitude import apparent_magnitude, phase_angle
from app.astro_core.sun import sun_position_teme
from app.astro_core.timescale import gmst82, julian_date

N_SAMPLES = 1000
MAX_BETA_ERROR_DEG = 0.05  # SPEC §5 "Accuracy": angles < 0.05°
SUN_FAR = np.array([1.496e8, 0.0, 0.0])
HALF_PI = np.pi / 2


def test_half_phase_at_1000_km_gives_std_magnitude():
    for m_std in (-2.5, 0.0, 1.5, 7.5):
        assert apparent_magnitude(m_std, 1000.0, HALF_PI) == pytest.approx(m_std, abs=1e-3)


def test_full_phase_and_range_terms():
    assert apparent_magnitude(2.0, 1000.0, 0.0) == pytest.approx(2.0 - 0.753)
    # 5·lg(2) ≈ 1.505 mag fainter at twice the distance, 5 mag at ten times
    assert apparent_magnitude(2.0, 2000.0, HALF_PI) == pytest.approx(2.0 + 1.505, abs=1e-3)
    assert apparent_magnitude(2.0, 10_000.0, HALF_PI) == pytest.approx(7.0, abs=1e-3)
    assert apparent_magnitude(2.0, 100.0, HALF_PI) == pytest.approx(-3.0, abs=1e-3)


def test_unlit_side_is_infinitely_faint_and_phase_dims_monotonically():
    assert apparent_magnitude(2.0, 1000.0, np.pi) == np.inf
    m = apparent_magnitude(2.0, 1000.0, np.radians([0.0, 45.0, 90.0, 135.0, 179.0]))
    assert np.all(np.diff(m) > 0)


def test_unknown_std_magnitude_returns_none():
    assert apparent_magnitude(None, 1000.0, HALF_PI) is None


def test_vectorised_shapes_broadcast():
    m = apparent_magnitude(1.0, np.full((3, 4), 1000.0), np.full(4, HALF_PI))
    assert m.shape == (3, 4)
    np.testing.assert_allclose(m, 1.0, atol=1e-3)


def test_phase_angle_geometry():
    sat = np.zeros(3)
    obs = np.array(
        [
            [500.0, 0.0, 0.0],  # observer on the Sun side → full phase
            [0.0, 500.0, 0.0],  # quadrature
            [-500.0, 0.0, 0.0],  # behind the satellite → β = π
            [300.0, 300.0, 0.0],
        ]
    )
    np.testing.assert_allclose(
        phase_angle(sat, obs, SUN_FAR), [0.0, HALF_PI, np.pi, np.pi / 4], atol=1e-6
    )


def test_phase_angle_matches_skyfield(ts, eph, omm_records):
    """F1 + F4 + F5 + F7 + β vs Skyfield (DE421) on 1000 random moments, satellites, sites."""
    rng = np.random.default_rng(11)
    sats = []
    for fields in omm_records:
        satrec = Satrec()
        omm.initialize(satrec, fields)
        sats.append((satrec, EarthSatellite.from_omm(ts, fields)))
    sat_idx = rng.integers(0, len(sats), N_SAMPLES)
    offsets_s = rng.uniform(-3 * 86400, 3 * 86400, N_SAMPLES)
    lat = np.arcsin(rng.uniform(-1.0, 1.0, N_SAMPLES))
    lon = rng.uniform(-np.pi, np.pi, N_SAMPLES)
    earth, sun = eph["earth"], eph["sun"]

    ours, ref = np.empty(N_SAMPLES), np.empty(N_SAMPLES)
    for i in range(N_SAMPLES):
        satrec, sky_sat = sats[sat_idx[i]]
        moment = sky_sat.epoch.utc_datetime() + timedelta(seconds=float(offsets_s[i]))
        jd, fr = julian_date(moment)
        err, r_teme, _ = satrec.sgp4(jd, fr)
        assert err == 0
        theta = gmst82(jd, fr)
        ours[i] = phase_angle(
            teme_to_ecef(r_teme, theta),
            geodetic_to_ecef(lat[i], lon[i]),
            teme_to_ecef(sun_position_teme(jd, fr), theta),
        )

        t = ts.from_datetime(moment)
        site = wgs84.latlon(np.degrees(lat[i]), np.degrees(lon[i]))
        ref[i] = phase_angle(
            sky_sat.at(t).position.km,
            site.at(t).position.km,
            (sun - earth).at(t).position.km,
        )

    max_err = np.degrees(np.max(np.abs(ours - ref)))
    print(f"phase angle vs Skyfield: max |dβ| = {max_err:.5f} deg over {N_SAMPLES} samples")
    assert max_err < MAX_BETA_ERROR_DEG
