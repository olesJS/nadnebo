import math

import pytest

from app.astro_core.orbit import footprint_radius_km


def test_footprint_reference_example():
    # SPEC §5 F17: h = 420 km, El_min = 10° → ψ ≈ 12.48°, d ≈ 1390 km
    assert footprint_radius_km(420.0) == pytest.approx(1390.0, abs=5.0)


def test_footprint_grows_with_altitude_and_shrinks_with_elevation():
    assert footprint_radius_km(20_200.0) > footprint_radius_km(420.0)
    assert footprint_radius_km(420.0, math.radians(30)) < footprint_radius_km(420.0)


def test_footprint_at_zero_altitude_is_zero():
    assert footprint_radius_km(0.0) == pytest.approx(0.0, abs=1e-6)
