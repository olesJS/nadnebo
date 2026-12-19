from datetime import timedelta

import numpy as np
import pytest
from sgp4 import omm
from sgp4.api import Satrec
from skyfield.api import EarthSatellite, wgs84

from app.astro_core.frames import ecef_to_enu, geodetic_to_ecef, look_angles, teme_to_ecef
from app.astro_core.timescale import gmst82, julian_date

N_SAMPLES = 1000
TOLERANCE_DEG = 0.05  # SPEC §5 "Accuracy": Az/El < 0.05°


def satrec_from_omm(fields: dict) -> Satrec:
    sat = Satrec()
    omm.initialize(sat, fields)
    return sat


def random_observers(rng, n):
    lat = np.degrees(np.arcsin(rng.uniform(-1, 1, n)))  # uniform over the sphere
    lon = rng.uniform(-180, 180, n)
    h_km = rng.uniform(0, 3, n)
    return lat, lon, h_km


def test_geodetic_to_ecef_matches_skyfield():
    rng = np.random.default_rng(5)
    lat, lon, h_km = random_observers(rng, N_SAMPLES)
    ours = geodetic_to_ecef(np.radians(lat), np.radians(lon), h_km)
    ref = wgs84.latlon(lat, lon, elevation_m=h_km * 1000).itrs_xyz.km.T
    assert ours.shape == (N_SAMPLES, 3)
    err_km = np.max(np.linalg.norm(ours - ref, axis=-1))
    print(f"\nF5 vs Skyfield, {N_SAMPLES} cases: max {err_km * 1e6:.1e} mm")
    assert err_km < 1e-6  # 1 mm


def test_geodetic_to_ecef_poles_and_equator():
    np.testing.assert_allclose(geodetic_to_ecef(0.0, 0.0), [6378.137, 0, 0], atol=1e-9)
    b = 6378.137 * (1 - 1 / 298.257223563)
    np.testing.assert_allclose(geodetic_to_ecef(np.pi / 2, 0.0), [0, 0, b], atol=1e-9)


def test_enu_axes():
    # At φ = 0, λ = 90°: east = −x, north = +z, up = +y.
    lat, lon = 0.0, np.pi / 2
    np.testing.assert_allclose(ecef_to_enu([-1, 0, 0], lat, lon), [1, 0, 0], atol=1e-12)
    np.testing.assert_allclose(ecef_to_enu([0, 0, 1], lat, lon), [0, 1, 0], atol=1e-12)
    np.testing.assert_allclose(ecef_to_enu([0, 1, 0], lat, lon), [0, 0, 1], atol=1e-12)


def test_teme_to_ecef_rotation():
    # θ = 90°: TEME +y points to Greenwich (+x in ECEF).
    np.testing.assert_allclose(teme_to_ecef([0, 7000, 0], np.pi / 2), [7000, 0, 0], atol=1e-9)
    r = np.random.default_rng(1).normal(size=(10, 3)) * 7000
    theta = np.linspace(0, 2 * np.pi, 10)
    out = teme_to_ecef(r, theta)
    np.testing.assert_allclose(np.linalg.norm(out, axis=-1), np.linalg.norm(r, axis=-1))
    np.testing.assert_allclose(out[:, 2], r[:, 2])


def test_look_angles_zenith_and_north():
    lat, lon = np.radians(49.84), np.radians(24.03)
    obs = geodetic_to_ecef(lat, lon, 0.3)
    normal = np.array([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)])
    _, el, rng = look_angles(obs + 500 * normal, lat, lon, 0.3)
    assert np.degrees(el) == pytest.approx(90, abs=1e-6)
    assert rng == pytest.approx(500)
    north = np.array([-np.sin(lat) * np.cos(lon), -np.sin(lat) * np.sin(lon), np.cos(lat)])
    az, el, _ = look_angles(obs + 100 * north, lat, lon, 0.3)
    assert np.degrees(el) == pytest.approx(0, abs=1e-9)
    assert np.degrees(az) % 360 == pytest.approx(0, abs=1e-9)


def test_az_el_match_skyfield(ts, omm_records):
    """F3–F6 chain vs Skyfield on 1000 random moments and observers."""
    rng = np.random.default_rng(42)
    sats = [(satrec_from_omm(f), EarthSatellite.from_omm(ts, f)) for f in omm_records]
    lat, lon, h_km = random_observers(rng, N_SAMPLES)
    sat_idx = rng.integers(0, len(sats), N_SAMPLES)
    offsets_s = rng.uniform(-3 * 86400, 3 * 86400, N_SAMPLES)

    d_el, d_az, d_rng = [], [], []
    for i in range(N_SAMPLES):
        satrec, sky_sat = sats[sat_idx[i]]
        epoch = sky_sat.epoch.utc_datetime()
        moment = epoch + timedelta(seconds=float(offsets_s[i]))

        jd, fr = julian_date(moment)
        err, r_teme, _ = satrec.sgp4(jd, fr)  # F1
        assert err == 0
        r_ecef = teme_to_ecef(r_teme, gmst82(jd, fr))
        az, el, rng_km = look_angles(r_ecef, np.radians(lat[i]), np.radians(lon[i]), h_km[i])

        topos = wgs84.latlon(lat[i], lon[i], elevation_m=h_km[i] * 1000)
        ref_alt, ref_az, ref_dist = (sky_sat - topos).at(ts.from_datetime(moment)).altaz()

        d_el.append(abs(np.degrees(el) - ref_alt.degrees))
        d_rng.append(abs(rng_km - ref_dist.km))
        if abs(ref_alt.degrees) < 85:  # azimuth is ill-defined near zenith and nadir
            d_az.append(abs((np.degrees(az) - ref_az.degrees + 180) % 360 - 180))

    print(
        f"\nF6 vs Skyfield, {len(d_el)} cases: max dEl {max(d_el):.1e}°, "
        f"max dAz {max(d_az):.1e}°, max dRange {max(d_rng) * 1e6:.1f} mm"
    )
    assert max(d_el) < TOLERANCE_DEG
    assert max(d_az) < TOLERANCE_DEG
    assert max(d_rng) < 1.0
