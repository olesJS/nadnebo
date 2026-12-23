import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ingest import open_meteo
from app.ingest.open_meteo import ForecastError, import_cell, import_forecasts, parse_forecast
from app.models import ImportRun, Location, User, WeatherForecast
from app.models.enums import ImportStatus

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "open_meteo_sample.json"
T0 = datetime(2026, 12, 10, 0, 30, tzinfo=UTC)
CELL = "49.8:24.0"


def sample() -> dict[str, Any]:
    return json.loads(FIXTURE.read_text())


class FakeOpenMeteo:
    """httpx client backed by a scripted list of responses; records requests."""

    def __init__(self, *responses: httpx.Response) -> None:
        self.responses = list(responses)
        self.requests: list[httpx.Request] = []
        self.client = httpx.Client(transport=httpx.MockTransport(self._handle))

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self.responses.pop(0)


def run(db: Session, fake: FakeOpenMeteo, now: datetime = T0) -> ImportRun:
    return import_cell(db, CELL, fake.client, now=now, sleep=lambda _: None)


def forecasts(db: Session) -> list[WeatherForecast]:
    query = select(WeatherForecast).order_by(WeatherForecast.grid_cell, WeatherForecast.forecast_at)
    return list(db.scalars(query).all())


def test_parse_forecast_gives_utc_hours_and_keeps_gaps() -> None:
    rows = parse_forecast(sample())
    assert len(rows) == 6
    assert rows[1] == {
        "forecast_at": datetime(2026, 12, 10, 1, tzinfo=UTC),
        "cloud_total": 12,
        "cloud_low": 0,
        "cloud_mid": 5,
        "cloud_high": 10,
    }
    assert rows[5]["cloud_total"] is None


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"hourly": {"time": []}},
        {"hourly": sample()["hourly"] | {"cloud_cover": [1]}},
        {"hourly": sample()["hourly"] | {"time": ["not a date"] * 6}},
    ],
)
def test_parse_forecast_rejects_bad_payload(payload: dict[str, Any]) -> None:
    with pytest.raises(ForecastError):
        parse_forecast(payload)


def test_import_stores_hours_and_records_the_run(db: Session) -> None:
    fake = FakeOpenMeteo(httpx.Response(200, json=sample()))
    result = run(db, fake)

    assert (result.source, result.status) == (f"open-meteo:{CELL}", ImportStatus.ok)
    assert (result.records_in, result.records_upserted, result.http_status) == (6, 6, 200)
    assert [f.cloud_total for f in forecasts(db)] == [0, 12, 45, 78, 100, None]
    params = fake.requests[0].url.params
    assert (params["latitude"], params["longitude"]) == ("49.8", "24.0")
    assert params["hourly"] == "cloud_cover,cloud_cover_low,cloud_cover_mid,cloud_cover_high"
    assert (params["forecast_days"], params["timezone"]) == ("8", "UTC")  # 7 nights + 1 morning


def test_newer_forecast_overwrites_the_same_hours(db: Session) -> None:
    run(db, FakeOpenMeteo(httpx.Response(200, json=sample())))
    newer = sample()
    newer["hourly"]["cloud_cover"] = [99] * 6
    later = T0 + timedelta(hours=3)
    run(db, FakeOpenMeteo(httpx.Response(200, json=newer)), later)

    rows = forecasts(db)
    assert len(rows) == 6
    assert {(r.cloud_total, r.fetched_at) for r in rows} == {(99, later)}


def test_repeat_within_an_hour_makes_no_request(db: Session) -> None:
    run(db, FakeOpenMeteo(httpx.Response(200, json=sample())))
    fake = FakeOpenMeteo()
    result = run(db, fake, T0 + timedelta(minutes=59))
    assert result.status == ImportStatus.skipped
    assert fake.requests == []


def test_errors_stop_after_three_attempts(db: Session) -> None:
    fake = FakeOpenMeteo(*[httpx.Response(429)] * 3)
    result = run(db, fake)
    assert len(fake.requests) == 3
    assert (result.status, result.http_status) == (ImportStatus.error, 429)
    assert forecasts(db) == []


def test_unreadable_body_is_an_error(db: Session) -> None:
    result = run(db, FakeOpenMeteo(httpx.Response(200, json={"error": True})))
    assert result.status == ImportStatus.error
    assert forecasts(db) == []


def test_only_location_cells_are_requested_once_each(
    db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = User(email="weather@example.com", password_hash="x", display_name="W")
    db.add(user)
    db.flush()
    # the first two share a grid cell
    for lat, lon in [(49.81, 24.01), (49.84, 23.96), (50.45, 30.52)]:
        db.add(Location(user_id=user.id, name="spot", lat=lat, lon=lon, bortle=4))
    db.flush()
    fake = FakeOpenMeteo(*[httpx.Response(200, json=sample()) for _ in range(2)])
    monkeypatch.setattr(open_meteo, "make_client", lambda: fake.client)

    runs = import_forecasts(db)

    assert [r.source for r in runs] == ["open-meteo:49.8:24.0", "open-meteo:50.5:30.5"]
    assert {r.status for r in runs} == {ImportStatus.ok}
    assert db.scalar(select(func.count()).select_from(WeatherForecast)) == 12
