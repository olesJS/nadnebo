import math

import pytest

from app.astro_core.orbit import footprint_radius_km, orbit_type, orbit_type_of_elements


def test_footprint_reference_example():
    # SPEC §5 F17: h = 420 km, El_min = 10° → ψ ≈ 12.48°, d ≈ 1390 km
    assert footprint_radius_km(420.0) == pytest.approx(1390.0, abs=5.0)


def test_footprint_grows_with_altitude_and_shrinks_with_elevation():
    assert footprint_radius_km(20_200.0) > footprint_radius_km(420.0)
    assert footprint_radius_km(420.0, math.radians(30)) < footprint_radius_km(420.0)


def test_footprint_at_zero_altitude_is_zero():
    assert footprint_radius_km(0.0) == pytest.approx(0.0, abs=1e-6)


@pytest.mark.parametrize(
    ("n", "e", "i", "expected"),
    [
        (15.5, 0.0005, 51.6, "LEO"),  # ISS
        (2.0056, 0.0003, 55.0, "MEO"),  # GPS, T ≈ 718 min
        (1.0027, 0.0002, 0.05, "GEO"),  # geostationary
        (2.0058, 0.72, 63.4, "HEO"),  # Molniya
    ],
)
def test_orbit_type_examples(n, e, i, expected):
    assert orbit_type_of_elements(n, e, i) == expected


def test_orbit_type_boundaries():
    # GEO period window ±10 min around 1436 min, inclusive
    assert orbit_type(1446.0, 0.0, 0.0, 35786.0) == "GEO"
    assert orbit_type(1446.1, 0.0, 0.0, 35786.0) == "MEO"
    assert orbit_type(1426.0, 0.0, 0.0, 35786.0) == "GEO"
    # GEO needs e < 0.01 and i < 5°
    assert orbit_type(1436.0, 0.01, 0.0, 35000.0) == "MEO"
    assert orbit_type(1436.0, 0.0, 5.0, 35000.0) == "MEO"
    # HEO wins over LEO for a low perigee; e = 0.25 is not HEO
    assert orbit_type(700.0, 0.26, 60.0, 500.0) == "HEO"
    assert orbit_type(700.0, 0.25, 60.0, 500.0) == "LEO"
    # LEO/MEO split at a 2000 km perigee
    assert orbit_type(120.0, 0.0, 50.0, 1999.9) == "LEO"
    assert orbit_type(120.0, 0.0, 50.0, 2000.0) == "MEO"
