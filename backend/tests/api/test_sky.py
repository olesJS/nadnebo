from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.api.v1 import sky


def test_subsolar_point_at_june_solstice(client: TestClient):
    # June solstice 2026 at 08:24 UTC: δ☉ ≈ +23.44°, equation of time ≈ −1.8 min, so the Sun
    # is over λ = (12 h − 8.4 h − EoT)·15° ≈ 54.45° E.
    r = client.get("/api/v1/sky/sun", params={"at": "2026-06-21T08:24:00Z"})
    assert r.status_code == 200
    body = r.json()
    assert body["at"].startswith("2026-06-21T08:24:00")
    assert body["lat"] == pytest.approx(23.44, abs=0.02)
    assert body["lon"] == pytest.approx(54.45, abs=0.1)


def test_subsolar_point_equinox_noon_greenwich(client: TestClient):
    # March equinox 2026 is 20 Mar 14:46 UTC; at 12:07 UTC (EoT ≈ −7.5 min) the Sun is near 0°.
    r = client.get("/api/v1/sky/sun", params={"at": "2026-03-20T12:07:30+00:00"})
    body = r.json()
    assert body["lat"] == pytest.approx(0.0, abs=0.1)
    assert body["lon"] == pytest.approx(0.0, abs=0.1)


def test_subsolar_point_defaults_to_now(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    now = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
    monkeypatch.setattr(sky, "utcnow", lambda: now)
    body = client.get("/api/v1/sky/sun").json()
    assert body["at"].startswith("2026-12-09T12:00:00")
    assert -23.5 < body["lat"] < -22.5  # December, southern tropic


def test_subsolar_point_rejects_naive_time(client: TestClient):
    r = client.get("/api/v1/sky/sun", params={"at": "2026-06-21T08:24:00"})
    assert r.status_code == 422


def test_subsolar_point_converts_offset_to_utc(client: TestClient):
    r = client.get("/api/v1/sky/sun", params={"at": "2026-06-21T11:24:00+03:00"})
    assert r.json()["at"].startswith("2026-06-21T08:24:00")
