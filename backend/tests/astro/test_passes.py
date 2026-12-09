import time
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest
from skyfield.api import EarthSatellite, wgs84

from app.astro_core.passes import find_passes
from app.astro_core.propagation import satrec_from_omm

TOLERANCE_S = 2.0  # SPEC §5 "Accuracy": rise/set < 2 s
START = datetime(2026, 12, 9, tzinfo=UTC)  # fixture epochs are 2026-12-08…09
DAYS = 7

OBSERVERS = {  # lat°, lon°, h km
    "Kyiv": (50.45, 30.52, 0.18),
    "Quito": (-0.18, -78.47, 2.85),
    "Tromso": (69.65, 18.96, 0.0),
    "Cape Town": (-33.92, 18.42, 0.0),
}


def skyfield_passes(sat, observer, ts):
    t0, t1 = ts.from_datetime(START), ts.from_datetime(START + timedelta(days=DAYS))
    times, events = sat.find_events(observer, t0, t1, altitude_degrees=10.0)
    passes, current = [], None
    for t, ev in zip(times, events, strict=True):
        if ev == 0:
            current = [t.utc_datetime()]
        elif ev == 1 and current is not None and len(current) == 1:
            current.append(t.utc_datetime())
        elif ev == 2 and current is not None and len(current) == 2:
            passes.append((*current, t.utc_datetime()))
            current = None
        else:  # incomplete pass at the window edge or a second culmination
            current = None
    return passes


def seconds(a, b):
    return abs((a - b).total_seconds())


@pytest.mark.parametrize("place", OBSERVERS)
def test_passes_match_skyfield(ts, omm_records, place):
    lat, lon, h = OBSERVERS[place]
    observer = wgs84.latlon(lat, lon, elevation_m=h * 1000)
    sats = [satrec_from_omm(f) for f in omm_records]
    ours = find_passes(sats, np.radians(lat), np.radians(lon), h, START, timedelta(days=DAYS))
    worst = 0.0
    total = 0
    for fields, sat in zip(omm_records, sats, strict=True):
        ref = skyfield_passes(EarthSatellite.from_omm(ts, fields), observer, ts)
        mine = [p for p in ours if p.norad_id == sat.satnum]
        assert len(mine) == len(ref), fields["OBJECT_NAME"]
        for p, (rise, culm, set_) in zip(mine, ref, strict=True):
            diffs = (seconds(p.rise_at, rise), seconds(p.culm_at, culm), seconds(p.set_at, set_))
            assert max(diffs) < TOLERANCE_S, (fields["OBJECT_NAME"], p, diffs)
            worst = max(worst, *diffs)
        total += len(ref)
    print(f"\n{place}: {total} passes, max |Δt| = {worst:.2f} s")
    assert total > 0


def test_pass_fields_are_consistent(omm_records):
    lat, lon, h = OBSERVERS["Kyiv"]
    sats = [satrec_from_omm(f) for f in omm_records]
    passes = find_passes(sats, np.radians(lat), np.radians(lon), h, START, timedelta(days=DAYS))
    assert passes == sorted(passes, key=lambda p: (p.rise_at, p.norad_id))
    for p in passes:
        assert START <= p.rise_at < p.culm_at < p.set_at <= START + timedelta(days=DAYS)
        assert np.radians(10) <= p.max_el <= np.radians(90)
        assert 0 <= p.rise_az < 2 * np.pi and 0 <= p.set_az < 2 * np.pi
        if p.vis_start_at is not None:
            assert p.rise_at <= p.vis_start_at <= p.vis_end_at <= p.set_at
    # In December evenings over Kyiv the ISS is visible at least once a week.
    assert any(p.norad_id == 25544 and p.vis_start_at for p in passes)


def test_rejects_long_horizon_and_naive_time(omm_records):
    sats = [satrec_from_omm(omm_records[0])]
    with pytest.raises(ValueError):
        find_passes(sats, 0.9, 0.5, 0.0, START, timedelta(days=8))
    with pytest.raises(ValueError):
        find_passes(sats, 0.9, 0.5, 0.0, datetime(2026, 12, 9))


def test_benchmark_150_objects_7_days(omm_records, capsys):
    """SPEC F10: 150 objects × 7 days must take < 30 s."""
    sats = []
    for k in range(150):
        fields = dict(omm_records[k % len(omm_records)])
        fields["NORAD_CAT_ID"] = 90000 + k
        fields["RA_OF_ASC_NODE"] = (fields["RA_OF_ASC_NODE"] + 7.3 * k) % 360
        fields["MEAN_ANOMALY"] = (fields["MEAN_ANOMALY"] + 13.7 * k) % 360
        sats.append(satrec_from_omm(fields))
    lat, lon, h = OBSERVERS["Kyiv"]
    t0 = time.perf_counter()
    passes = find_passes(sats, np.radians(lat), np.radians(lon), h, START, timedelta(days=DAYS))
    elapsed = time.perf_counter() - t0
    with capsys.disabled():
        print(f"\nfind_passes: 150 objects × 7 days → {len(passes)} passes in {elapsed:.2f} s")
    assert elapsed < 30
