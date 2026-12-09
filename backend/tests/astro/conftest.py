import json
from pathlib import Path

import pytest
from skyfield.api import Loader, load

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"

# TT − UT1 fixed at 32.184 s + 37 leap seconds, i.e. UT1 = UTC after 2017: the reference then
# uses the same time scale as astro_core (UT1 ≈ UTC, see timescale.py) and the tests check the
# math, not the IERS tables.
DELTA_T_UT1_EQ_UTC = 69.184


@pytest.fixture(scope="session")
def ts():
    return load.timescale(delta_t=DELTA_T_UT1_EQ_UTC)


@pytest.fixture(scope="session")
def omm_records() -> list[dict]:
    return json.loads((FIXTURES / "omm_sample.json").read_text())


# JPL DE421, the reference for the Sun and the Earth shadow. Downloaded once into the gitignored
# backend/data/ephemeris/ (SPEC §4: one-time download, cached locally).
EPHEMERIS_DIR = Path(__file__).resolve().parents[2] / "data" / "ephemeris"


@pytest.fixture(scope="session")
def eph():
    return Loader(str(EPHEMERIS_DIR), verbose=False)("de421.bsp")
