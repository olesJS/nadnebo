"""Orbit geometry helpers (SPEC §5, F17)."""

import math
from typing import Literal

from app.astro_core.propagation import orbit_parameters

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


# F16
def orbit_type(
    period_min: float, eccentricity: float, inclination_deg: float, perigee_km: float
) -> Literal["GEO", "HEO", "LEO", "MEO"]:
    """Orbit class from F2 parameters; the checks run in this order."""
    if abs(period_min - 1436.0) <= 10.0 and eccentricity < 0.01 and inclination_deg < 5.0:
        return "GEO"
    if eccentricity > 0.25:
        return "HEO"
    if perigee_km < 2000.0:
        return "LEO"
    return "MEO"


def orbit_type_of_elements(
    mean_motion: float, eccentricity: float, inclination_deg: float
) -> Literal["GEO", "HEO", "LEO", "MEO"]:
    """F16 from OMM mean elements (n in rev/day), with T and h_p from F2."""
    p = orbit_parameters(mean_motion, eccentricity)
    return orbit_type(float(p.period_min), eccentricity, inclination_deg, float(p.perigee_km))
