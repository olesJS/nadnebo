from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models import ImportRun, Location, ModelSetting, User, WeatherForecast
from app.models.enums import ImportStatus
from app.services import night as service
from tests.api.test_auth import PASSWORD, login, make_user

URL = "/api/v1/night-scores"
NOW = datetime(2024, 1, 10, 12, 0, tzinfo=UTC)  # new moon 2024-01-11 11:57 UTC
CELL = "49.8:24.0"


@pytest.fixture(autouse=True)
def clock(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "utcnow", lambda: NOW)


class FakeImport:
    """Stands in for the Open-Meteo request: records calls, writes an `import_runs` row."""

    def __init__(self) -> None:
        self.cells: list[str] = []

    def __call__(self, db: Session, cell: str, client, *, now: datetime) -> ImportRun:
        self.cells.append(cell)
        run = ImportRun(source=f"open-meteo:{cell}", started_at=now, status=ImportStatus.error)
        db.add(run)
        db.commit()
        return run


@pytest.fixture
def fake_import(monkeypatch: pytest.MonkeyPatch) -> FakeImport:
    fake = FakeImport()
    monkeypatch.setattr(service.open_meteo, "import_cell", fake)
    return fake


def signed_in(api: TestClient, db: Session, email: str = "night@example.com") -> User:
    user = make_user(db, email)
    assert login(api, email, PASSWORD).status_code == 200
    return user


def add_location(db: Session, user: User, bortle: int = 1) -> Location:
    loc = Location(
        user_id=user.id, name="Поле", lat=Decimal("49.84"), lon=Decimal("24.03"), bortle=bortle
    )
    db.add(loc)
    db.flush()
    return loc


def add_weather(db: Session, low: int, high: int = 0, hours: int = 48) -> None:
    for i in range(hours):
        db.add(
            WeatherForecast(
                grid_cell=CELL,
                forecast_at=NOW + timedelta(hours=i),
                cloud_total=max(low, high),
                cloud_low=low,
                cloud_mid=0,
                cloud_high=high,
            )
        )
    db.flush()


def test_guest_and_foreign_location_are_refused(api: TestClient, db: Session) -> None:
    owner = make_user(db, "owner@example.com")
    loc = add_location(db, owner)
    assert api.get(URL, params={"location_id": loc.id}).status_code == 401
    signed_in(api, db)
    r = api.get(URL, params={"location_id": loc.id})
    assert r.status_code == 404
    assert r.json()["code"] == "location_not_found"


def test_clear_moonless_night_is_high_and_factors_are_separate(
    api: TestClient, db: Session, fake_import: FakeImport
) -> None:
    loc = add_location(db, signed_in(api, db))
    add_weather(db, low=0)
    r = api.get(URL, params={"location_id": loc.id, "days": 1})
    assert r.status_code == 200
    body = r.json()
    assert body["grid_cell"] == CELL
    assert body["coefficients"] == {"k_h": 0.5, "k_m": 0.6, "k_l": 12.0, "t_ref_hours": 6.0}
    (night,) = body["nights"]
    assert night["date"] == "2024-01-10"
    assert night["q"] > 98
    for factor in ("w_c", "w_m", "w_l", "w_d"):
        assert 0.98 <= night[factor] <= 1.0
    assert night["dark_hours"] > 11
    assert night["moon_fraction"] < 0.02
    assert night["weather_share"] == 1.0
    assert night["hours"][0]["cloud_eff"] == 0.0
    assert fake_import.cells == []  # the forecast was there


def test_overcast_night_is_about_zero(api: TestClient, db: Session) -> None:
    loc = add_location(db, signed_in(api, db))
    add_weather(db, low=100)
    night = api.get(URL, params={"location_id": loc.id, "days": 1}).json()["nights"][0]
    assert night["q"] == 0.0
    assert night["w_c"] == 0.0
    assert night["w_m"] > 0.98  # other factors are still reported


def test_seven_nights_and_unknown_weather(api: TestClient, db: Session) -> None:
    loc = add_location(db, signed_in(api, db))
    add_weather(db, low=0, high=60)  # covers only the first night
    nights = api.get(URL, params={"location_id": loc.id}).json()["nights"]
    assert [n["date"] for n in nights] == [f"2024-01-{d}" for d in range(10, 17)]
    assert nights[0]["mean_cloud_eff"] == 30.0  # k_h·C_high
    assert nights[-1]["q"] is None
    assert nights[-1]["w_c"] is None
    assert nights[-1]["weather_share"] == 0.0


def test_coefficients_come_from_model_settings(api: TestClient, db: Session) -> None:
    loc = add_location(db, signed_in(api, db), bortle=9)
    add_weather(db, low=0)
    db.execute(update(ModelSetting).where(ModelSetting.key == "k_l").values(value=16))
    body = api.get(URL, params={"location_id": loc.id, "days": 1}).json()
    assert body["coefficients"]["k_l"] == 16.0
    assert body["nights"][0]["w_l"] == 0.5  # 1 − (9 − 1)/16


def test_missing_forecast_is_fetched_once_an_hour(
    api: TestClient, db: Session, fake_import: FakeImport
) -> None:
    loc = add_location(db, signed_in(api, db))
    params = {"location_id": loc.id, "days": 1}
    assert api.get(URL, params=params).json()["nights"][0]["q"] is None
    assert fake_import.cells == [CELL]
    api.get(URL, params=params)  # the failed try was just now: no new request
    assert fake_import.cells == [CELL]


POINT_URL = f"{URL}/point"
POINT = {"lat": 49.84, "lon": 24.03, "date": "2024-01-10"}


def test_point_night_matches_the_location_scores(
    api: TestClient, db: Session, fake_import: FakeImport
) -> None:
    loc = add_location(db, signed_in(api, db), bortle=4)
    add_weather(db, low=20)
    db.execute(update(WeatherForecast).values(fetched_at=NOW))
    expected = api.get(URL, params={"location_id": loc.id, "days": 1}).json()["nights"][0]

    r = api.get(POINT_URL, params=POINT)

    assert r.status_code == 200, r.text
    night = r.json()
    assert {k: night[k] for k in expected} == expected
    assert night["mean_cloud_eff"] == 20.0
    # a day before the new moon the thin crescent rises in the morning and sets in the afternoon
    assert night["moonrise"].startswith("2024-01-11T0")
    assert night["moonset"].startswith("2024-01-10T1")
    assert fake_import.cells == []


def test_point_night_without_own_location_and_beyond_the_forecast(
    api: TestClient, db: Session, fake_import: FakeImport
) -> None:
    assert api.get(POINT_URL, params=POINT).status_code == 401
    signed_in(api, db)

    near = api.get(POINT_URL, params=POINT).json()
    assert near["bortle"] == 4 and near["q"] is None and near["dark_hours"] > 0
    assert fake_import.cells == [CELL]  # a night within the forecast is fetched on demand

    far = api.get(POINT_URL, params=POINT | {"lat": 50.45, "date": "2024-03-01"})
    assert far.status_code == 200 and far.json()["q"] is None
    assert fake_import.cells == [CELL]  # nothing to fetch for a night no forecast reaches

    r = api.get(POINT_URL, params=POINT | {"date": "2060-01-01"})
    assert r.status_code == 422 and r.json()["code"] == "date_out_of_range"
