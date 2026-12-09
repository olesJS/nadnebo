"""Physical constants (SPEC §5)."""

# WGS-84 ellipsoid
WGS84_A_KM = 6378.137
WGS84_F = 1.0 / 298.257223563
WGS84_E2 = WGS84_F * (2.0 - WGS84_F)

JD_J2000 = 2451545.0
SECONDS_PER_DAY = 86400.0

# Earth radius for the cylindrical shadow model (F9): equatorial WGS-84 radius
EARTH_RADIUS_KM = WGS84_A_KM

# Astronomical unit (IAU 2012)
AU_KM = 149_597_870.7

# Earth gravitational parameter μ, km³/s² (F2)
MU_EARTH_KM3_S2 = 398600.4418
