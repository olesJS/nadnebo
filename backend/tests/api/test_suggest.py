from datetime import UTC, date, datetime, time, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.astro_core.night import event_night_score
from app.models import OrbitalElements, PassPrediction, WeatherForecast
from app.services import night, suggest
from tests.api.test_auth import PASSWORD, login, make_user
from tests.api.test_passes import clock, sky  # noqa: F401  (fixtures: six real satellites)

NOW = datetime(2024, 1, 10, 12, 0, tzinfo=UTC)  # new moon 2024-01-11, the Moon hardly matters
CELL = "49.8:24.0"
PARAMS = {"from": "2024-01-10", "to": "2024-01-12", "lat": 49.84, "lon": 24.03}


@pytest.fixture(autouse=True)
def frozen(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(suggest, "utcnow", lambda: NOW)

    def no_network(*args, **kwargs):
        raise AssertionError("the forecast is fresh: Open-Meteo must not be called")

    monkeypatch.setattr(night.open_meteo, "import_cell", no_network)


def make_club(api: TestClient, db: Session) -> int:
    make_user(db, "org@example.com")
    assert login(api, "org@example.com", PASSWORD).status_code == 200
    return api.post("/api/v1/clubs", json={"name": "Зоряне поле"}).json()["id"]


def add_nights(db: Session, clouds: list[int]) -> None:
    """Constant low cloud for each night (local noon to noon) starting at NOW."""
    for i in range(24 * len(clouds)):
        cloud = clouds[i // 24]
        db.add(
            WeatherForecast(
                grid_cell=CELL,
                forecast_at=NOW + timedelta(hours=i),
                cloud_total=cloud,
                cloud_low=cloud,
                cloud_mid=0,
                cloud_high=0,
                fetched_at=NOW,
            )
        )
    db.flush()


def add_pass(db: Session, at: datetime, mag: float | None) -> None:
    elements = db.scalar(select(OrbitalElements).where(OrbitalElements.norad_id == 25544))
    end = at + timedelta(minutes=4)
    db.add(
        PassPrediction(
            grid_cell=CELL,
            norad_id=25544,
            elements_id=elements.id,
            rise_at=at,
            culm_at=at + timedelta(minutes=2),
            set_at=end,
            rise_az=270,
            set_az=90,
            max_el=45,
            vis_start_at=at,
            vis_end_at=end,
            min_magnitude=mag,
            computed_at=NOW,  # fresh cache: no pass search
        )
    )
    db.flush()


def test_score_formula() -> None:
    assert event_night_score(80.0, 0) == pytest.approx(56.0)
    assert event_night_score(50.0, 2) == pytest.approx(47.0)
    assert event_night_score(100.0, 9) == pytest.approx(100.0)  # passes saturate at 5


def test_window_follows_kyiv_time() -> None:
    assert suggest.event_window(date(2026, 1, 10), time(20), time(23)) == (
        datetime(2026, 1, 10, 18, tzinfo=UTC),
        datetime(2026, 1, 10, 21, tzinfo=UTC),
    )
    # summer time, past midnight
    assert suggest.event_window(date(2026, 7, 10), time(22), time(1)) == (
        datetime(2026, 7, 10, 19, tzinfo=UTC),
        datetime(2026, 7, 10, 22, tzinfo=UTC),
    )
    # a start after midnight belongs to the night of the previous evening
    assert suggest.event_window(date(2026, 1, 10), time(1), time(3))[0] == datetime(
        2026, 1, 10, 23, tzinfo=UTC
    )


def test_ranking(api: TestClient, db: Session, sky: None) -> None:  # noqa: F811
    club_id = make_club(api, db)
    add_nights(db, [0, 50, 100])
    # 11.01: five bright passes in the 18:00–21:00 UTC window outweigh the clouds
    for i in range(5):
        add_pass(db, datetime(2024, 1, 11, 18, 10, tzinfo=UTC) + timedelta(minutes=20 * i), -1.0)
    # none of these counts for 10.01: too faint, unknown brightness, outside the window
    add_pass(db, datetime(2024, 1, 10, 19, 0, tzinfo=UTC), 3.0)
    add_pass(db, datetime(2024, 1, 10, 19, 30, tzinfo=UTC), None)
    add_pass(db, datetime(2024, 1, 10, 22, 0, tzinfo=UTC), -2.0)

    r = api.get(f"/api/v1/clubs/{club_id}/suggest-dates", params=PARAMS)

    assert r.status_code == 200, r.text
    nights = r.json()
    assert [n["date"] for n in nights] == ["2024-01-11", "2024-01-10", "2024-01-12"]
    assert [n["bright_passes"] for n in nights] == [5, 0, 0]
    assert nights[1]["q"] > nights[0]["q"] > nights[2]["q"] == 0
    for n in nights:
        assert n["score"] == pytest.approx(event_night_score(n["q"], n["bright_passes"]), abs=0.1)
    assert nights[0]["starts_at"] == "2024-01-11T18:00:00Z"


def test_partly_forecast_night_goes_after_full_ones(
    api: TestClient,
    db: Session,
    sky: None,  # noqa: F811
) -> None:
    club_id = make_club(api, db)
    add_nights(db, [50])  # 10.01: half cloud, forecast for the whole night
    for h in range(8):  # 11.01: clear, but the forecast ends at 20:00 UTC, early in the night
        at = NOW + timedelta(hours=24 + h)
        db.add(
            WeatherForecast(
                grid_cell=CELL,
                forecast_at=at,
                cloud_total=0,
                cloud_low=0,
                cloud_mid=0,
                cloud_high=0,
                fetched_at=NOW,
            )
        )
    db.flush()

    r = api.get(f"/api/v1/clubs/{club_id}/suggest-dates", params=PARAMS | {"to": "2024-01-11"})

    nights = r.json()
    assert [n["date"] for n in nights] == ["2024-01-10", "2024-01-11"]
    assert nights[1]["score"] > nights[0]["score"]  # better on paper, but only partly forecast
    assert nights[0]["weather_share"] == 1
    assert nights[1]["weather_share"] < night.FULL_WEATHER_SHARE


def test_nights_without_forecast_or_past_are_left_out(
    api: TestClient,
    db: Session,
    sky: None,  # noqa: F811
) -> None:
    club_id = make_club(api, db)
    add_nights(db, [0, 0])
    add_pass(db, NOW, None)
    url = f"/api/v1/clubs/{club_id}/suggest-dates"
    nights = api.get(url, params=PARAMS | {"from": "2023-12-01", "to": "2024-03-01"}).json()
    assert {n["date"] for n in nights} == {"2024-01-10", "2024-01-11"}


def test_permissions_and_range(api: TestClient, db: Session) -> None:
    club_id = make_club(api, db)
    url = f"/api/v1/clubs/{club_id}/suggest-dates"
    r = api.get(url, params=PARAMS | {"to": "2024-01-09"})
    assert r.status_code == 422 and r.json()["code"] == "bad_date_range"
    make_user(db, "other@example.com")
    assert login(api, "other@example.com", PASSWORD).status_code == 200
    assert api.get(url, params=PARAMS).status_code == 403
    api.cookies.clear()
    assert api.get(url, params=PARAMS).status_code == 401
