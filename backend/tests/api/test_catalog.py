from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ingest import celestrak
from app.models import (
    ImportRun,
    OrbitalElements,
    Satellite,
    SatelliteGroup,
    SatelliteGroupMember,
)
from app.models.enums import ImportStatus, UserRole
from app.scheduler import TICK_JOB_ID, create_scheduler, job_id, sync_jobs
from tests.api.test_auth import PASSWORD, login, make_user
from tests.ingest.test_celestrak import omm

T = datetime(2026, 12, 9, 10, 0, tzinfo=UTC)


def add_elements(db: Session, norad: int, epoch: datetime) -> None:
    rec = omm(norad, epoch=epoch.strftime("%Y-%m-%dT%H:%M:%S"))
    db.add(
        OrbitalElements(
            norad_id=norad,
            epoch=epoch,
            mean_motion=rec["MEAN_MOTION"],
            eccentricity=rec["ECCENTRICITY"],
            inclination=rec["INCLINATION"],
            raan=rec["RA_OF_ASC_NODE"],
            arg_perigee=rec["ARG_OF_PERICENTER"],
            mean_anomaly=rec["MEAN_ANOMALY"],
            bstar=rec["BSTAR"],
            raw_omm=rec,
        )
    )


@pytest.fixture
def catalog_data(db: Session) -> None:
    stations = db.scalar(select(SatelliteGroup).where(SatelliteGroup.code == "stations"))
    visual = db.scalar(select(SatelliteGroup).where(SatelliteGroup.code == "visual"))
    assert stations and visual
    db.add_all(
        [
            Satellite(norad_id=25544, name="ISS (ZARYA)", intl_designator="1998-067A"),
            Satellite(norad_id=48274, name="CSS (TIANHE)"),
            Satellite(norad_id=20580, name="HST"),
        ]
    )
    db.flush()
    db.add_all(
        [
            SatelliteGroupMember(group_id=stations.id, norad_id=25544),
            SatelliteGroupMember(group_id=stations.id, norad_id=48274),
            SatelliteGroupMember(group_id=visual.id, norad_id=25544),
            SatelliteGroupMember(group_id=visual.id, norad_id=20580),
        ]
    )
    add_elements(db, 25544, T - timedelta(days=1))
    add_elements(db, 25544, T)  # newer epoch must win
    add_elements(db, 48274, T)
    db.commit()


def test_satellites_filter_search_page(api: TestClient, catalog_data: None) -> None:
    body = api.get("/api/v1/satellites").json()
    assert body["total"] == 3 and body["page"] == 1
    iss = next(s for s in body["items"] if s["norad_id"] == 25544)
    assert iss["groups"] == ["stations", "visual"]

    names = [s["name"] for s in api.get("/api/v1/satellites?group=stations").json()["items"]]
    assert names == ["CSS (TIANHE)", "ISS (ZARYA)"]
    assert api.get("/api/v1/satellites?q=hst").json()["total"] == 1
    assert api.get("/api/v1/satellites?q=25544").json()["items"][0]["name"] == "ISS (ZARYA)"
    assert api.get("/api/v1/satellites?q=%25").json()["total"] == 0  # wildcard is escaped
    assert api.get("/api/v1/satellites?page=2").json()["items"] == []
    assert api.get("/api/v1/satellites?group=nope").status_code == 404
    assert api.get("/api/v1/satellites?page=0").status_code == 422


def test_satellite_detail(api: TestClient, catalog_data: None) -> None:
    body = api.get("/api/v1/satellites/25544").json()
    assert body["name"] == "ISS (ZARYA)"
    assert body["elements"]["epoch"].startswith("2026-12-09T10:00:00")
    assert body["orbit_type"] == "LEO" and body["is_featured"] is True  # featured by default
    no_elements = api.get("/api/v1/satellites/20580").json()
    assert no_elements["elements"] is None and no_elements["orbit_type"] is None
    resp = api.get("/api/v1/satellites/1")
    assert resp.status_code == 404 and resp.json()["code"] == "satellite_not_found"


def test_current_elements_latest_per_group(api: TestClient, catalog_data: None) -> None:
    body = api.get("/api/v1/elements/current?group=stations").json()
    assert body["count"] == 2
    iss = next(i for i in body["items"] if i["norad_id"] == 25544)
    assert iss["epoch"].startswith("2026-12-09T10:00:00")
    assert iss["omm"]["NORAD_CAT_ID"] == 25544
    assert iss["orbit_type"] == "LEO" and iss["is_featured"] is True  # featured by default
    assert "stations" in iss["groups"]
    # HST has no elements, so only two satellites exist across all groups
    assert api.get("/api/v1/elements/current").json()["count"] == 2
    assert api.get("/api/v1/elements/current?group=nope").status_code == 404


def test_admin_endpoints_need_admin(api: TestClient, db: Session) -> None:
    assert api.get("/api/v1/admin/imports").status_code == 401
    make_user(db, "obs@example.com")
    assert login(api, "obs@example.com").status_code == 200
    assert api.get("/api/v1/admin/imports").status_code == 403
    assert api.post("/api/v1/admin/imports/celestrak/run").status_code == 403


def test_admin_run_and_list_imports(
    api: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.params["GROUP"])
        return httpx.Response(200, json=[omm(25544)])

    monkeypatch.setattr(
        celestrak, "make_client", lambda: httpx.Client(transport=httpx.MockTransport(handler))
    )
    make_user(db, "admin@example.com", UserRole.admin)
    login(api, "admin@example.com", PASSWORD)

    resp = api.post("/api/v1/admin/imports/celestrak:stations/run")
    assert resp.status_code == 200
    assert [r["status"] for r in resp.json()] == ["ok"] and calls == ["stations"]
    # the 2 h rule still applies to manual runs
    again = api.post("/api/v1/admin/imports/celestrak:stations/run").json()
    assert [r["status"] for r in again] == ["skipped"] and calls == ["stations"]

    listed = api.get("/api/v1/admin/imports").json()
    assert [r["status"] for r in listed] == ["skipped", "ok"]
    assert api.get("/api/v1/admin/imports?source=celestrak:visual").json() == []
    assert api.post("/api/v1/admin/imports/celestrak:nope/run").status_code == 404
    assert api.post("/api/v1/admin/imports/nope/run").status_code == 404
    # no locations in this test, so the weather import has nothing to request
    assert api.post("/api/v1/admin/imports/open-meteo/run").json() == []
    assert db.scalar(select(ImportRun.id).where(ImportRun.status == ImportStatus.ok)) is not None


def test_sync_jobs_is_idempotent(db: Session) -> None:
    """Re-running the setup (e.g. after a restart or reload) never duplicates jobs."""
    scheduler = create_scheduler()
    scheduler.start(paused=True)  # running (so ids are enforced) but never fires jobs
    sync_jobs(scheduler, db)
    sync_jobs(scheduler, db)
    jobs = scheduler.get_jobs()
    assert {j.id: j.trigger.interval for j in jobs} == {
        job_id("stations"): timedelta(hours=6),
        job_id("visual"): timedelta(hours=6),
        job_id("gnss"): timedelta(hours=12),
        job_id("science"): timedelta(hours=12),
        "open-meteo": timedelta(hours=3),
        TICK_JOB_ID: timedelta(minutes=1),
    }
    assert len(jobs) == 6

    visual = db.scalar(select(SatelliteGroup).where(SatelliteGroup.code == "visual"))
    assert visual
    visual.refresh_hours, visual.is_active = 12, False
    db.commit()
    sync_jobs(scheduler, db)
    assert sorted(j.id for j in scheduler.get_jobs()) == [
        job_id("gnss"),
        job_id("science"),
        job_id("stations"),
        "open-meteo",
        TICK_JOB_ID,
    ]
    scheduler.shutdown(wait=False)


def test_app_lifespan_starts_one_job_per_group(
    monkeypatch: pytest.MonkeyPatch, db: Session
) -> None:
    from app import main

    monkeypatch.setattr(main, "SessionLocal", lambda: db)
    monkeypatch.setattr(db, "close", lambda: None)  # the shared test session must stay open
    for _ in range(2):  # two "restarts" of the app
        with TestClient(main.create_app()) as client:
            jobs = client.app.state.scheduler.get_jobs()  # type: ignore[attr-defined]
            expected = [
                job_id("stations"),
                job_id("visual"),
                job_id("gnss"),
                job_id("science"),
                "open-meteo",
                TICK_JOB_ID,
            ]
            assert sorted(j.id for j in jobs) == sorted(expected)


def test_new_groups_are_seeded_and_scheduled(db: Session) -> None:
    for code in ("gnss", "science"):
        group = db.scalar(select(SatelliteGroup).where(SatelliteGroup.code == code))
        assert group is not None
        assert group.refresh_hours == 12 and group.is_active
        assert group.celestrak_group == code
    # the seed script finds them and adds nothing
    from app import seed

    assert seed.ensure_groups(db) == []
