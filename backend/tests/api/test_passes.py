import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models import Location, OrbitalElements, PassPrediction, Satellite
from app.services import passes as service
from tests.api.test_auth import PASSWORD, login, make_user

OMM_SAMPLE = Path(__file__).resolve().parents[1] / "fixtures" / "omm_sample.json"
NOW = datetime(2026, 12, 9, 3, 0, tzinfo=UTC)  # after every fixture epoch
LVIV = (49.84, 24.03)  # cell "49.8:24.0"
CELL = "49.8:24.0"
STD_MAG = {25544: "-2.5", 20580: "1.5"}  # the rest stay unknown


class Counter:
    """Counts pass searches (the expensive part) by wrapping `find_passes`."""

    def __init__(self) -> None:
        self.calls = 0


@pytest.fixture
def computations(monkeypatch: pytest.MonkeyPatch) -> Counter:
    counter = Counter()
    real = service.find_passes

    def counting(*args, **kwargs):
        counter.calls += 1
        return real(*args, **kwargs)

    monkeypatch.setattr(service, "find_passes", counting)
    return counter


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> list[datetime]:
    """A controllable `utcnow`: change `clock[0]`."""
    now = [NOW]
    monkeypatch.setattr(service, "utcnow", lambda: now[0])
    return now


@pytest.fixture
def sky(db: Session, clock: list[datetime]) -> None:
    """Six real element sets (ISS, HST, CSS, TERRA, SL-16 R/B, ISIS 1)."""
    for rec in json.loads(OMM_SAMPLE.read_text()):
        norad = rec["NORAD_CAT_ID"]
        db.add(
            Satellite(
                norad_id=norad,
                name=rec["OBJECT_NAME"],
                std_magnitude=Decimal(STD_MAG[norad]) if norad in STD_MAG else None,
            )
        )
        db.flush()
        db.add(
            OrbitalElements(
                norad_id=norad,
                epoch=datetime.fromisoformat(rec["EPOCH"]).replace(tzinfo=UTC),
                mean_motion=rec["MEAN_MOTION"],
                eccentricity=rec["ECCENTRICITY"],
                inclination=rec["INCLINATION"],
                raan=rec["RA_OF_ASC_NODE"],
                arg_perigee=rec["ARG_OF_PERICENTER"],
                mean_anomaly=rec["MEAN_ANOMALY"],
                bstar=rec["BSTAR"],
                raw_omm=rec,
                fetched_at=NOW - timedelta(hours=1),
            )
        )
    db.commit()


def point(api: TestClient, lat: float = LVIV[0], lon: float = LVIV[1], **params):
    return api.get("/api/v1/passes/point", params={"lat": lat, "lon": lon, **params})


def test_grid_cell_matches_sql_rounding(db: Session) -> None:
    """The guest key must equal the generated `locations.grid_cell` (half away from zero)."""
    user = make_user(db, "cell@example.com")
    cases = [(49.84, 24.03), (49.85, 24.05), (-0.05, 0.04), (-0.04, -0.05), (-33.95, -179.95)]
    for lat, lon in cases:
        loc = Location(
            user_id=user.id, name="x", lat=Decimal(str(lat)), lon=Decimal(str(lon)), bortle=4
        )
        db.add(loc)
        db.flush()
        db.refresh(loc)
        assert service.grid_cell(lat, lon) == loc.grid_cell, (lat, lon)


def test_point_passes_and_cache(api: TestClient, sky: None, computations: Counter) -> None:
    resp = point(api)
    assert resp.status_code == 200
    body = resp.json()
    assert body["grid_cell"] == CELL
    items = body["items"]
    assert len(items) > 0 and computations.calls == 1

    rises = [i["rise_at"] for i in items]
    assert rises == sorted(rises)
    for i in items:
        assert i["vis_start_at"] is not None  # only visible passes are listed
        assert i["rise_at"] <= i["culm_at"] <= i["set_at"]
        assert 10 <= i["max_el"] <= 90 and 0 <= i["rise_az"] < 360 and 0 <= i["set_az"] < 360
    assert all(i["min_magnitude"] is None for i in items if i["norad_id"] not in STD_MAG)
    assert any(i["min_magnitude"] is not None for i in items if i["norad_id"] in STD_MAG)

    # the second request, even for another point in the same cell, is served from the cache
    again = point(api, 49.81, 24.04)
    assert again.json() == body and computations.calls == 1
    # another cell is computed once
    point(api, 50.45, 30.52)
    point(api, 50.45, 30.52)
    assert computations.calls == 2


def test_cache_expires_after_six_hours(
    api: TestClient, sky: None, computations: Counter, clock: list[datetime]
) -> None:
    point(api)
    clock[0] = NOW + timedelta(hours=5, minutes=59)
    point(api)
    assert computations.calls == 1
    clock[0] = NOW + timedelta(hours=6, minutes=1)
    point(api)
    assert computations.calls == 2


def test_filters(api: TestClient, sky: None) -> None:
    items = point(api).json()["items"]
    known = [i["min_magnitude"] for i in items if i["min_magnitude"] is not None]
    assert known, "the sample must contain a pass of a satellite with known brightness"
    limit = sorted(known)[0]  # only the brightest pass passes this filter among known ones
    bright = point(api, max_mag=limit).json()["items"]
    assert all(i["min_magnitude"] is None or i["min_magnitude"] <= limit for i in bright)
    assert any(i["min_magnitude"] is None for i in items) == any(
        i["min_magnitude"] is None for i in bright
    )  # unknown brightness is never filtered out
    assert len(bright) < len(items) or all(k <= limit for k in known)

    one_day = point(api, days=1).json()["items"]
    horizon = (NOW + timedelta(days=1)).isoformat().replace("+00:00", "Z")
    assert all(i["rise_at"] < horizon for i in one_day) and len(one_day) < len(items)


def test_validation(api: TestClient) -> None:
    assert point(api, lat=91).status_code == 422
    assert point(api, lon=181).status_code == 422
    assert point(api, days=0).status_code == 422
    assert point(api, days=8).status_code == 422


def test_location_passes_need_own_location(api: TestClient, db: Session, sky: None) -> None:
    assert api.get("/api/v1/passes?location_id=1").status_code == 401
    owner = make_user(db, "owner@example.com")
    other = make_user(db, "other@example.com")
    loc = Location(
        user_id=owner.id, name="Home", lat=Decimal("49.84"), lon=Decimal("24.03"), bortle=5
    )
    db.add(loc)
    db.commit()

    login(api, "other@example.com", PASSWORD)
    resp = api.get(f"/api/v1/passes?location_id={loc.id}")
    assert resp.status_code == 404 and resp.json()["code"] == "location_not_found"
    assert other.id != owner.id

    login(api, "owner@example.com", PASSWORD)
    body = api.get(f"/api/v1/passes?location_id={loc.id}").json()
    assert body["grid_cell"] == CELL and body["items"] == point(api).json()["items"]


def test_track(api: TestClient, sky: None) -> None:
    items = point(api).json()["items"]
    iss = next(i for i in items if i["norad_id"] == 25544)
    body = api.get(f"/api/v1/passes/{iss['id']}/track").json()
    pts = body["points"]
    assert body["step_s"] == 10 and body["name"] == "ISS (ZARYA)"
    assert pts[0]["t"] == iss["rise_at"] and pts[-1]["t"] == iss["set_at"]
    times = [datetime.fromisoformat(p["t"]) for p in pts]
    steps = [(b - a).total_seconds() for a, b in zip(times, times[1:], strict=False)]
    assert all(s == 10 for s in steps[:-1]) and 0 < steps[-1] <= 10
    assert all(0 <= p["az"] < 360 and p["el"] >= 9.9 for p in pts)
    assert max(p["el"] for p in pts) == pytest.approx(iss["max_el"], abs=0.1)
    # the cached minimum is taken over the visible part only (F8), the track covers rise..set
    in_visible = [
        p["mag"]
        for p in pts
        if iss["vis_start_at"] <= p["t"] <= iss["vis_end_at"] and p["mag"] is not None
    ]
    assert in_visible and min(in_visible) == pytest.approx(iss["min_magnitude"], abs=0.01)

    # the listed azimuths belong to the visible part: compare with the nearest 10 s samples
    for key in ("start", "end"):
        at = datetime.fromisoformat(iss[f"vis_{key}_at"])
        near = min(pts, key=lambda p: abs(datetime.fromisoformat(p["t"]) - at))
        diff = (iss[f"vis_{key}_az"] - near["az"] + 180) % 360 - 180
        assert abs(diff) < 10, (key, diff)

    unknown = next(i for i in items if i["norad_id"] not in STD_MAG)
    pts = api.get(f"/api/v1/passes/{unknown['id']}/track").json()["points"]
    assert all(p["mag"] is None for p in pts)

    missing = api.get("/api/v1/passes/999999999/track")
    assert missing.status_code == 404 and missing.json()["code"] == "pass_not_found"


def test_recompute_after_import_only_for_location_cells(
    db: Session, sky: None, computations: Counter
) -> None:
    user = make_user(db, "loc@example.com")
    db.add(
        Location(user_id=user.id, name="Home", lat=Decimal("49.84"), lon=Decimal("24.03"), bortle=5)
    )
    db.commit()

    assert service.recompute_location_cells(db, NOW) == 1
    assert computations.calls == 1
    assert db.scalar(select(PassPrediction.id).where(PassPrediction.grid_cell != CELL)) is None
    # the cache is newer than the elements: nothing to do
    assert service.recompute_location_cells(db, NOW + timedelta(hours=2)) == 0
    # new elements arrive: the cell is recomputed
    db.execute(text("UPDATE orbital_elements SET fetched_at = :t"), {"t": NOW + timedelta(hours=3)})
    db.commit()
    assert service.recompute_location_cells(db, NOW + timedelta(hours=4)) == 1
    assert computations.calls == 2


def test_stale_elements_are_not_predicted(db: Session, sky: None, computations: Counter) -> None:
    later = NOW + timedelta(days=15)  # every sample epoch is now older than 14 days
    assert service.compute_cell(db, CELL, later) == 0


def test_import_triggers_cache_refresh_and_survives_its_failure(
    db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    import httpx

    from app.ingest import celestrak
    from tests.ingest.test_celestrak import omm

    monkeypatch.setattr(
        celestrak,
        "make_client",
        lambda: httpx.Client(
            transport=httpx.MockTransport(lambda request: httpx.Response(200, json=[omm(25544)]))
        ),
    )
    calls: list[int] = []

    def boom(_: Session) -> int:
        calls.append(1)
        raise RuntimeError("cache broke")

    monkeypatch.setattr(celestrak, "recompute_location_cells", boom)
    runs = celestrak.import_all(db, group_codes=["stations"])
    assert [r.status.value for r in runs] == ["ok"] and calls == [1]  # import result unaffected

    runs = celestrak.import_all(db, group_codes=["stations"])  # skipped by the 2 h rule
    assert [r.status.value for r in runs] == ["skipped"] and calls == [1]


def test_pass_ics(api: TestClient, sky: None) -> None:
    items = point(api).json()["items"]
    iss = next(i for i in items if i["norad_id"] == 25544)
    resp = api.get(f"/api/v1/passes/{iss['id']}.ics")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/calendar")
    body = resp.content.decode()
    stamp = lambda s: datetime.fromisoformat(s).strftime("%Y%m%dT%H%M%SZ")  # noqa: E731
    assert f"DTSTART:{stamp(iss['vis_start_at'])}\r\n" in body
    assert f"DTEND:{stamp(iss['vis_end_at'])}\r\n" in body
    assert "SUMMARY:Проліт ISS (ZARYA)\r\n" in body and "UID:pass-" in body
    assert "Макс. висота" not in body and "UTC" not in body
    assert "Кульмінація: " in body
    assert "LOCATION:49.8\\, 24.0\r\n" in body

    missing = api.get("/api/v1/passes/999999999.ics")
    assert missing.status_code == 404 and missing.json()["code"] == "pass_not_found"


def test_only_leo_objects_are_predicted(db: Session, sky: None) -> None:
    """F16: GNSS (MEO) and GEO objects stay on the globe but get no passes."""
    iss = next(r for r in json.loads(OMM_SAMPLE.read_text()) if r["NORAD_CAT_ID"] == 25544)
    others = {
        90001: {"MEAN_MOTION": 2.00563, "ECCENTRICITY": 0.005, "INCLINATION": 55.0},  # MEO
        90002: {"MEAN_MOTION": 1.00271, "ECCENTRICITY": 0.0002, "INCLINATION": 0.05},  # GEO
    }
    for norad, orbit in others.items():
        rec = {**iss, **orbit, "NORAD_CAT_ID": norad, "OBJECT_NAME": f"TEST {norad}"}
        db.add(Satellite(norad_id=norad, name=rec["OBJECT_NAME"], std_magnitude=Decimal("1.0")))
        db.flush()
        db.add(
            OrbitalElements(
                norad_id=norad,
                epoch=datetime.fromisoformat(rec["EPOCH"]).replace(tzinfo=UTC),
                mean_motion=rec["MEAN_MOTION"],
                eccentricity=rec["ECCENTRICITY"],
                inclination=rec["INCLINATION"],
                raan=rec["RA_OF_ASC_NODE"],
                arg_perigee=rec["ARG_OF_PERICENTER"],
                mean_anomaly=rec["MEAN_ANOMALY"],
                bstar=rec["BSTAR"],
                raw_omm=rec,
                fetched_at=NOW - timedelta(hours=1),
            )
        )
    db.commit()

    assert service.compute_cell(db, CELL, NOW) > 0
    predicted = set(
        db.scalars(select(PassPrediction.norad_id).where(PassPrediction.grid_cell == CELL))
    )
    assert predicted and predicted.isdisjoint(others)


def test_only_visible_passes_are_stored(db: Session, sky: None) -> None:
    service.compute_cell(db, CELL, NOW)
    rows = db.scalars(select(PassPrediction).where(PassPrediction.grid_cell == CELL)).all()
    assert rows and all(p.vis_start_at is not None for p in rows)


def test_cell_without_visible_passes_keeps_its_cache_time(
    db: Session, sky: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E.g. a polar summer: one invisible pass is kept so the cell is not recomputed each time."""
    real = service.find_passes
    calls = Counter()

    def no_visible(*args, **kwargs):
        calls.calls += 1
        return [replace(p, vis_start_at=None, vis_end_at=None) for p in real(*args, **kwargs)]

    monkeypatch.setattr(service, "find_passes", no_visible)
    assert service.compute_cell(db, CELL, NOW) == 1
    service.ensure_cell(db, CELL, NOW + timedelta(hours=1))
    assert calls.calls == 1
    assert service.list_passes(db, CELL, NOW, days=7, max_mag=None)[0] == []
