from datetime import UTC, date, datetime, timedelta

import numpy as np
import pytest
from skyfield import almanac
from skyfield.api import wgs84

from app.astro_core.night import (
    Cloud,
    Coefficients,
    current_evening,
    dark_samples,
    effective_cloud,
    moon_state,
    night_quality,
    night_window,
    score_night,
)

COEF = Coefficients()
LVIV = (49.84, 24.03, 296.0)
NEW_MOON_EVENING = date(2024, 1, 10)  # new moon 2024-01-11 11:57 UTC
FULL_MOON_EVENING = date(2024, 1, 25)  # full moon 2024-01-25 17:54 UTC


def clouds_for(evening: date, lon: float, cloud: Cloud) -> dict[datetime, Cloud]:
    """The same forecast for every hour of the night window."""
    start, end = night_window(evening, lon)
    first = start.replace(minute=0, second=0, microsecond=0)
    return {first + timedelta(hours=i): cloud for i in range(26)}


CLEAR = Cloud(total=0, low=0, mid=0, high=0)
OVERCAST = Cloud(total=100, low=100, mid=40, high=0)


def test_effective_cloud_takes_strongest_layer_with_high_weighted() -> None:
    assert effective_cloud(10, 30, 80, 0.5) == 40.0  # 0.5·80 beats 30
    assert effective_cloud(70, 30, 100, 0.5) == 70.0
    np.testing.assert_allclose(effective_cloud([0, 50], [20, 0], [100, 0], 0.5), [50.0, 50.0])


def test_clear_moonless_dark_night_scores_100() -> None:
    qual = night_quality(0.0, 0.0, 0.0, bortle=1, dark_hours=10.0, coef=COEF)
    assert qual.q == pytest.approx(100.0)
    assert (qual.w_c, qual.w_m, qual.w_l, qual.w_d) == (1.0, 1.0, 1.0, 1.0)


def test_overcast_scores_zero_but_other_factors_stay() -> None:
    qual = night_quality(100.0, 0.0, 0.0, bortle=1, dark_hours=10.0, coef=COEF)
    assert qual.q == 0.0
    assert qual.w_c == 0.0
    assert qual.w_m == qual.w_l == qual.w_d == 1.0


def test_factors_follow_f13() -> None:
    qual = night_quality(30.0, 1.0, 0.5, bortle=7, dark_hours=3.0, coef=COEF)
    assert qual.w_c == pytest.approx(0.7)
    assert qual.w_m == pytest.approx(1 - 0.6 * 0.5)  # full Moon up half of the dark time
    assert qual.w_l == pytest.approx(1 - 6 / 12)
    assert qual.w_d == pytest.approx(0.5)
    assert qual.q == pytest.approx(100 * 0.7 * 0.7 * 0.5 * 0.5)


def test_no_darkness_is_zero_and_unknown_clouds_are_unknown() -> None:
    assert night_quality(None, 0.0, 0.0, 1, 0.0, COEF).q == 0.0
    unknown = night_quality(None, 0.0, 0.0, 1, 8.0, COEF)
    assert unknown.q is None
    assert unknown.w_c is None


def test_factors_are_clamped_for_odd_coefficients() -> None:
    qual = night_quality(0.0, 1.0, 1.0, 9, 8.0, Coefficients(k_m=2.0, k_l=4.0))
    assert qual.w_m == 0.0
    assert qual.w_l == 0.0


def test_current_evening_switches_at_six_local_solar_time() -> None:
    lon = 24.03  # local mean solar time = UTC + 1 h 36 min
    assert current_evening(datetime(2026, 12, 10, 4, 0, tzinfo=UTC), lon) == date(2026, 12, 9)
    assert current_evening(datetime(2026, 12, 10, 4, 30, tzinfo=UTC), lon) == date(2026, 12, 10)
    assert current_evening(datetime(2026, 12, 10, 20, 0, tzinfo=UTC), lon) == date(2026, 12, 10)


def skyfield_dark_interval(eph, ts, evening: date, lat: float, lon: float):
    """Start and end of astronomical darkness (state 0) in the night window, by Skyfield."""
    start, end = night_window(evening, lon)
    f = almanac.dark_twilight_day(eph, wgs84.latlon(lat, lon))
    times, states = almanac.find_discrete(ts.from_datetime(start), ts.from_datetime(end), f)
    events = list(zip(times.utc_datetime(), states, strict=True))
    begin = [t for t, s in events if s == 0]
    # end of darkness = the step 0 -> 1, not the evening step 2 -> 1
    finish = [t for (t, s), (_, prev) in zip(events[1:], events, strict=False) if prev == 0]
    return (begin[0] if begin else None), (finish[-1] if finish else None)


@pytest.mark.parametrize(
    ("evening", "lat", "lon"),
    [
        (date(2026, 12, 10), 49.84, 24.03),  # Lviv, long winter night
        (date(2026, 3, 20), 50.45, 30.52),  # Kyiv, equinox
        (date(2026, 9, 1), 46.48, 30.73),  # Odesa
        (date(2026, 1, 15), -33.87, 151.21),  # Sydney, summer
    ],
)
def test_dark_window_matches_skyfield(ts, eph, evening, lat, lon) -> None:
    dark = dark_samples(evening, lat, lon, 0.0)
    ref_start, ref_end = skyfield_dark_interval(eph, ts, evening, lat, lon)
    # Samples are 5 min apart, so the first/last dark sample lies within one step of the
    # crossing; 30 s more covers the Sun position error (≈ 0.01° of a Sun sinking ≈ 0.1°/min).
    low, high = timedelta(seconds=-30), timedelta(minutes=5, seconds=30)
    assert low <= dark[0] - ref_start < high
    assert low <= ref_end - dark[-1] < high


def test_lviv_has_no_astronomical_darkness_at_midsummer(ts, eph) -> None:
    evening = date(2026, 6, 21)
    assert dark_samples(evening, *LVIV) == []
    assert skyfield_dark_interval(eph, ts, evening, 49.84, 24.03) == (None, None)
    score = score_night(evening, *LVIV, 1, clouds_for(evening, 24.03, CLEAR), COEF, ts, eph)
    assert score.quality.q == 0.0
    assert score.dark_hours == 0.0


def test_moon_phase_at_known_new_and_full_moon(ts, eph) -> None:
    times = [datetime(2024, 1, 11, 12, tzinfo=UTC), datetime(2024, 1, 25, 18, tzinfo=UTC)]
    _, fraction = moon_state(times, 49.84, 24.03, 296.0, ts, eph)
    assert fraction[0] < 0.01
    assert fraction[1] > 0.99


def test_clear_night_without_moon_scores_high(ts, eph) -> None:
    evening = NEW_MOON_EVENING
    score = score_night(evening, *LVIV, 1, clouds_for(evening, 24.03, CLEAR), COEF, ts, eph)
    assert score.dark_hours > 11  # January in Lviv
    assert score.weather_share == 1.0
    assert score.mean_cloud_eff == 0.0
    assert score.moon_fraction < 0.02
    assert score.quality.q > 98


def test_overcast_night_scores_about_zero(ts, eph) -> None:
    evening = NEW_MOON_EVENING
    score = score_night(evening, *LVIV, 1, clouds_for(evening, 24.03, OVERCAST), COEF, ts, eph)
    assert score.mean_cloud_eff == 100.0
    assert score.quality.q == pytest.approx(0.0, abs=1e-9)


def test_full_moon_all_night_costs_up_to_k_m(ts, eph) -> None:
    evening = FULL_MOON_EVENING
    score = score_night(evening, *LVIV, 1, clouds_for(evening, 24.03, CLEAR), COEF, ts, eph)
    assert score.moon_fraction > 0.97
    assert score.moon_up_share > 0.9  # a winter full Moon is up the whole night
    assert score.quality.w_m == pytest.approx(1 - 0.6 * score.moon_fraction * score.moon_up_share)
    assert 38 < score.quality.q < 46


def test_hours_and_partial_forecast(ts, eph) -> None:
    evening = NEW_MOON_EVENING
    dark = dark_samples(evening, *LVIV)
    cut = dark[len(dark) // 2]
    # Forecast only for the first half of the night, and only the total (no layers).
    clouds = {
        at: Cloud(60, None, None, None) for at in clouds_for(evening, 24.03, CLEAR) if at < cut
    }
    score = score_night(evening, *LVIV, 1, clouds, COEF, ts, eph)
    assert 0.4 < score.weather_share < 0.6
    assert score.mean_cloud_eff == 60.0
    assert score.quality.w_c == pytest.approx(0.4)
    assert score.hours[0].effective == 60.0
    assert score.hours[-1].cloud is None
    assert all(h.at.minute == 0 for h in score.hours)
