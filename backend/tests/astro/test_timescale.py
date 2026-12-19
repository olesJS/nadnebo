from datetime import UTC, datetime, timedelta, timezone

import numpy as np
import pytest
from sgp4.api import jday
from skyfield.sgp4lib import theta_GMST1982

from app.astro_core.timescale import gmst82, julian_date

RNG_SEED = 8


def random_moments(n: int, seed: int = RNG_SEED) -> list[datetime]:
    rng = np.random.default_rng(seed)
    start = datetime(1950, 1, 1, tzinfo=UTC)
    span = (datetime(2090, 1, 1, tzinfo=UTC) - start).total_seconds()
    return [start + timedelta(seconds=float(s)) for s in rng.uniform(0, span, n)]


def test_j2000_epoch():
    assert julian_date(datetime(2000, 1, 1, 12, tzinfo=UTC)) == (2451544.5, 0.5)


def test_naive_datetime_rejected():
    with pytest.raises(ValueError):
        julian_date(datetime(2026, 12, 9, 20, 0))


def test_aware_non_utc_converted():
    kyiv_winter = timezone(timedelta(hours=2))
    local = datetime(2026, 12, 9, 22, 0, tzinfo=kyiv_winter)
    assert julian_date(local) == julian_date(datetime(2026, 12, 9, 20, 0, tzinfo=UTC))


def test_julian_date_matches_vallado_jday():
    for dt in random_moments(1000):
        jd, fr = julian_date(dt)
        ref_jd, ref_fr = jday(
            dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second + dt.microsecond / 1e6
        )
        assert abs((jd - ref_jd) + (fr - ref_fr)) * 86400 < 1e-6


def test_gmst_vallado_example_3_5():
    # Vallado, "Fundamentals of Astrodynamics", Example 3-5: 1992-08-20 12:14 UT1.
    # The book rounds T, hence 1e-6° (0.004″) rather than float precision.
    jd, fr = julian_date(datetime(1992, 8, 20, 12, 14, tzinfo=UTC))
    assert np.degrees(gmst82(jd, fr)) == pytest.approx(152.578787886, abs=1e-6)


def test_gmst_matches_skyfield_and_is_vectorized():
    pairs = np.array([julian_date(dt) for dt in random_moments(1000)])
    ours = gmst82(pairs[:, 0], pairs[:, 1])
    ref, _ = theta_GMST1982(pairs[:, 0], pairs[:, 1])
    diff = np.angle(np.exp(1j * (ours - ref)))
    print(f"\nF3 GMST vs sgp4/Skyfield, 1000 cases: max {np.max(np.abs(diff)):.2e} rad")
    assert ours.shape == (1000,)
    assert np.all((ours >= 0) & (ours < 2 * np.pi))
    assert np.max(np.abs(diff)) < 1e-9
