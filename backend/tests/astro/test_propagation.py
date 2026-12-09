from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

from app.astro_core.propagation import (
    is_stale,
    orbit_parameters,
    propagate,
    propagate_many,
    satrec_from_omm,
)
from app.astro_core.timescale import julian_date

WGS72_RADIUS_KM = 6378.135  # sgp4 reports a, alta, altp in WGS-72 Earth radii


def test_orbit_parameters_geostationary():
    # Sidereal day: n = 1.00273791 rev/day → T = 1436.07 min, a = 42 164 km.
    p = orbit_parameters(1.00273791, 0.0)
    assert p.period_min == pytest.approx(1436.07, abs=0.01)
    assert p.semi_major_axis_km == pytest.approx(42164.17, abs=0.5)
    assert p.apogee_km == pytest.approx(p.perigee_km)


def test_orbit_parameters_match_sgp4(omm_records):
    for fields in omm_records:
        sat = satrec_from_omm(fields)
        p = orbit_parameters(fields["MEAN_MOTION"], fields["ECCENTRICITY"])
        assert p.period_min == pytest.approx(1440.0 / fields["MEAN_MOTION"])
        # sgp4 uses the un-Kozai'd mean motion and WGS-72; the difference is a few km.
        assert p.semi_major_axis_km == pytest.approx(sat.a * WGS72_RADIUS_KM, abs=15)
        assert p.apogee_km == pytest.approx(sat.alta * WGS72_RADIUS_KM, abs=15)
        assert p.perigee_km == pytest.approx(sat.altp * WGS72_RADIUS_KM, abs=15)


def test_orbit_parameters_vectorised(omm_records):
    n = np.array([f["MEAN_MOTION"] for f in omm_records])
    e = np.array([f["ECCENTRICITY"] for f in omm_records])
    p = orbit_parameters(n, e)
    assert p.apogee_km.shape == (len(omm_records),)
    assert np.all(p.apogee_km >= p.perigee_km)


def test_propagate_many_matches_single(omm_records):
    sats = [satrec_from_omm(f) for f in omm_records]
    jd, fr = julian_date(datetime(2026, 12, 9, tzinfo=UTC))
    frs = fr + np.linspace(0, 7, 50)
    many = propagate_many(sats, jd, frs)
    assert many.shape == (len(sats), 50, 3)
    for i, sat in enumerate(sats):
        np.testing.assert_allclose(many[i], propagate(sat, jd, frs), atol=1e-9)
        # LEO radius sanity check
        radius = np.linalg.norm(many[i], axis=-1)
        assert np.all((radius > 6500) & (radius < 12000))


def test_propagate_error_gives_nan(omm_records):
    fields = dict(omm_records[3], BSTAR=0.05)  # ISS with a huge drag term decays quickly
    sat = satrec_from_omm(fields)
    jd, fr = julian_date(datetime(2026, 12, 9, tzinfo=UTC))
    r = propagate(sat, jd, np.array([fr, fr + 365]))
    assert np.all(np.isfinite(r[0]))
    assert np.all(np.isnan(r[1]))


def test_is_stale():
    epoch = datetime(2026, 12, 1, tzinfo=UTC)
    assert not is_stale(epoch, epoch + timedelta(days=14))
    assert is_stale(epoch, epoch + timedelta(days=14, seconds=1))
    with pytest.raises(ValueError):
        is_stale(datetime(2026, 12, 1), epoch)
