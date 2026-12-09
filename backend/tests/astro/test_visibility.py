from datetime import timedelta

import numpy as np
from sgp4 import omm
from sgp4.api import Satrec
from skyfield.api import EarthSatellite

from app.astro_core.constants import EARTH_RADIUS_KM
from app.astro_core.sun import sun_position_teme
from app.astro_core.timescale import julian_date
from app.astro_core.visibility import is_sunlit, is_visible

N_SAMPLES = 1000
MIN_AGREEMENT = 0.99  # SPEC §5 "Accuracy": illumination agrees on ≥ 99 % of moments
SUN = np.array([1.496e8, 0.0, 0.0])


def test_shadow_cylinder_geometry():
    r = np.array(
        [
            [-7000.0, 0.0, 0.0],  # behind the Earth on the anti-Sun axis → shadow
            [-7000.0, EARTH_RADIUS_KM - 1, 0.0],  # just inside the cylinder → shadow
            [-7000.0, 0.0, EARTH_RADIUS_KM + 1],  # just outside the cylinder → lit
            [7000.0, 0.0, 0.0],  # Sun side → lit
            [0.0, 7000.0, 0.0],  # terminator plane (s = 0) → lit
            [-400_000.0, 0.0, 0.0],  # far behind: the cylinder has no apex → shadow
        ]
    )
    np.testing.assert_array_equal(is_sunlit(r, SUN), [False, False, True, True, True, False])


def test_shadow_broadcasts_and_ignores_sun_distance():
    r = np.random.default_rng(3).normal(size=(4, 5, 3)) * 7000
    lit = is_sunlit(r, SUN)
    assert lit.shape == (4, 5)
    np.testing.assert_array_equal(lit, is_sunlit(r, SUN / 1000))


def test_visibility_truth_table():
    d = np.radians
    el_sat = d(np.array([10.0, 9.99, 45.0, 45.0, 45.0, 80.0]))
    el_sun = d(np.array([-6.0, -20.0, -5.99, -12.0, -12.0, -30.0]))
    sunlit = np.array([True, True, True, False, True, True])
    np.testing.assert_array_equal(
        is_visible(el_sat, el_sun, sunlit), [True, False, False, False, True, True]
    )


def test_sunlit_matches_skyfield(ts, eph, omm_records):
    """F7 + F9 vs Skyfield ``is_sunlit`` (DE421) on 1000 random moments and satellites."""
    rng = np.random.default_rng(21)
    sats = []
    for fields in omm_records:
        satrec = Satrec()
        omm.initialize(satrec, fields)
        sats.append((satrec, EarthSatellite.from_omm(ts, fields)))
    sat_idx = rng.integers(0, len(sats), N_SAMPLES)
    offsets_s = rng.uniform(-3 * 86400, 3 * 86400, N_SAMPLES)

    ours, ref = np.empty(N_SAMPLES, bool), np.empty(N_SAMPLES, bool)
    for i in range(N_SAMPLES):
        satrec, sky_sat = sats[sat_idx[i]]
        moment = sky_sat.epoch.utc_datetime() + timedelta(seconds=float(offsets_s[i]))
        jd, fr = julian_date(moment)
        err, r_teme, _ = satrec.sgp4(jd, fr)  # F1
        assert err == 0
        ours[i] = is_sunlit(r_teme, sun_position_teme(jd, fr))
        ref[i] = sky_sat.at(ts.from_datetime(moment)).is_sunlit(eph)

    assert np.mean(ours == ref) >= MIN_AGREEMENT
    assert 0.1 < np.mean(~ref) < 0.6  # the sample really contains both lit and shadowed cases
