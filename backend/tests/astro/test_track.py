from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

from app.astro_core.frames import ecef_to_teme, look_angles, teme_to_ecef
from app.astro_core.passes import find_passes
from app.astro_core.propagation import propagate, satrec_from_omm
from app.astro_core.timescale import gmst82, julian_date
from app.astro_core.track import min_visible_magnitude, sample_track

START = datetime(2026, 12, 9, 3, 0, tzinfo=UTC)
LAT, LON = np.radians(49.8), np.radians(24.0)


def test_ecef_to_teme_inverts_teme_to_ecef() -> None:
    rng = np.random.default_rng(1)
    r = rng.uniform(-8000, 8000, size=(50, 3))
    theta = rng.uniform(0, 2 * np.pi, size=50)
    assert ecef_to_teme(teme_to_ecef(r, theta), theta) == pytest.approx(r, abs=1e-9)


@pytest.fixture
def iss_pass(omm_records):
    iss = satrec_from_omm(next(r for r in omm_records if r["NORAD_CAT_ID"] == 25544))
    visible = [p for p in find_passes([iss], LAT, LON, 0.0, START) if p.vis_start_at]
    assert visible, "the sample must contain a visible ISS pass"
    return iss, visible[0]


def test_track_samples_and_angles(iss_pass) -> None:
    iss, p = iss_pass
    t = sample_track(iss, -2.5, LAT, LON, 0.0, p.rise_at, p.set_at)
    assert t.times[0] == p.rise_at and t.times[-1] == p.set_at
    gaps = np.diff([x.timestamp() for x in t.times])
    assert np.all(gaps[:-1] == 10.0) and 0 < gaps[-1] <= 10.0

    # Az/El agree with a direct recomputation (F1, F4, F6)
    jd, fr = julian_date(p.rise_at)
    fr_t = fr + np.array([(x - p.rise_at).total_seconds() for x in t.times]) / 86400.0
    az, el, _ = look_angles(teme_to_ecef(propagate(iss, jd, fr_t), gmst82(jd, fr_t)), LAT, LON, 0.0)
    assert t.az == pytest.approx(az) and t.el == pytest.approx(el)
    assert t.el.max() == pytest.approx(p.max_el, abs=np.radians(0.2))
    assert t.el[0] == pytest.approx(np.radians(10.0), abs=np.radians(0.5))


def test_track_magnitude_rules(iss_pass) -> None:
    iss, p = iss_pass
    t = sample_track(iss, -2.5, LAT, LON, 0.0, p.rise_at, p.set_at)
    assert np.all(np.isfinite(t.mag[t.visible]))  # lit and brighter than "undefined"
    assert -6.0 < min_visible_magnitude(t) < 6.0
    assert min_visible_magnitude(t) == pytest.approx(t.mag[t.visible].min())

    unknown = sample_track(iss, None, LAT, LON, 0.0, p.rise_at, p.set_at)
    assert np.all(np.isnan(unknown.mag)) and min_visible_magnitude(unknown) is None
    assert np.array_equal(unknown.visible, t.visible)


def test_track_rejects_reversed_interval(iss_pass) -> None:
    iss, p = iss_pass
    with pytest.raises(ValueError):
        sample_track(iss, None, LAT, LON, 0.0, p.set_at, p.rise_at - timedelta(seconds=1))
