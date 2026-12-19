"""Orbit geometry helpers (SPEC §5, F17)."""

import math

# Mean Earth radius for the spherical footprint model (F17, error < 1 %)
FOOTPRINT_EARTH_RADIUS_KM = 6371.0
FOOTPRINT_MIN_ELEVATION_RAD = math.radians(10.0)  # as in F8


# F17
def footprint_radius_km(
    altitude_km: float, min_elevation_rad: float = FOOTPRINT_MIN_ELEVATION_RAD
) -> float:
    """Ground radius of the circle where the satellite is above the minimum elevation."""
    r = FOOTPRINT_EARTH_RADIUS_KM
    psi = math.acos(r / (r + altitude_km) * math.cos(min_elevation_rad)) - min_elevation_rad
    return r * psi
