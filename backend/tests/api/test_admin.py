from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ingest.std_magnitude import apply_std_magnitudes
from app.models import ModelSetting, Satellite, SatelliteGroup
from app.models.enums import UserRole
from app.scheduler import create_scheduler, job_id, sync_jobs
from app.services.admin import CLEARED_SOURCE
from app.services.night import coefficients
from tests.api.test_auth import make_user
from tests.api.test_clubs import sign_in
from tests.api.test_moderation import sign_in_admin

URL = "/api/v1/admin"


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/users"),
        ("PATCH", "/users/1"),
        ("GET", "/satellites"),
        ("PATCH", "/satellites/25544"),
        ("GET", "/groups"),
        ("POST", "/groups"),
        ("PATCH", "/groups/1"),
        ("DELETE", "/groups/1"),
        ("GET", "/model-settings"),
        ("PATCH", "/model-settings/k_h"),
    ],
)
def test_only_admin(api: TestClient, db: Session, method: str, path: str) -> None:
    assert api.request(method, URL + path, json={}).status_code == 401
    make_user(db, "a@example.com")
    sign_in(api, db, "a@example.com")
    assert api.request(method, URL + path, json={}).status_code == 403


def test_role_and_blocking(api: TestClient, db: Session) -> None:
    user = make_user(db, "olha@example.com")
    admin = sign_in_admin(api, db)

    found = api.get(f"{URL}/users", params={"q": "olha"}).json()
    assert (found["total"], found["items"][0]["id"]) == (1, user.id)
    assert "password_hash" not in found["items"][0]

    changed = api.patch(f"{URL}/users/{user.id}", json={"role": "admin", "is_blocked": True})
    assert (changed.json()["role"], changed.json()["is_blocked"]) == ("admin", True)
    db.refresh(user)
    assert (user.role, user.is_blocked) == (UserRole.admin, True)

    own = api.patch(f"{URL}/users/{admin.id}", json={"is_blocked": True})
    assert (own.status_code, own.json()["code"]) == (409, "self_change")
    assert api.patch(f"{URL}/users/999999", json={}).status_code == 404


def test_satellite_magnitude_and_featured(api: TestClient, db: Session) -> None:
    db.add(Satellite(norad_id=99001, name="TESTSAT"))
    db.commit()
    sign_in_admin(api, db)
    url = f"{URL}/satellites/99001"

    assert api.patch(url, json={"std_magnitude": 3.5}).status_code == 422  # no source
    assert api.patch(url, json={"std_magnitude": 99, "std_mag_source": "x"}).status_code == 422
    set_ = api.patch(url, json={"std_magnitude": -1.8, "std_mag_source": "McCants"}).json()
    assert (set_["std_magnitude"], set_["std_mag_source"]) == (-1.8, "McCants")
    # a flag alone leaves the magnitude as it was
    flagged = api.patch(url, json={"is_featured": True}).json()
    assert (flagged["std_magnitude"], flagged["is_featured"]) == (-1.8, True)
    cleared = api.patch(url, json={"std_magnitude": None}).json()
    assert (cleared["std_magnitude"], cleared["std_mag_source"]) == (None, CLEARED_SOURCE)

    listed = api.get(f"{URL}/satellites", params={"q": "99001"}).json()
    assert [s["norad_id"] for s in listed["items"]] == [99001]


def test_cleared_magnitude_survives_import(api: TestClient, db: Session) -> None:
    db.add(Satellite(norad_id=25544, name="ISS (ZARYA)"))
    db.commit()
    apply_std_magnitudes(db)  # runs on every CelesTrak import
    sign_in_admin(api, db)
    api.patch(f"{URL}/satellites/25544", json={"std_magnitude": None})
    apply_std_magnitudes(db)
    sat = db.get_one(Satellite, 25544)
    db.refresh(sat)
    assert sat.std_magnitude is None


def test_group_crud(api: TestClient, db: Session) -> None:
    sign_in_admin(api, db)
    new = {"celestrak_group": "Starlink", "title": "Starlink", "refresh_hours": 12}

    assert api.post(f"{URL}/groups", json={**new, "refresh_hours": 1}).status_code == 422
    created = api.post(f"{URL}/groups", json=new)
    assert created.status_code == 201
    group = created.json()
    assert (group["code"], group["celestrak_group"]) == ("starlink", "starlink")
    again = api.post(f"{URL}/groups", json=new)
    assert (again.status_code, again.json()["code"]) == (409, "group_exists")

    patched = api.patch(
        f"{URL}/groups/{group['id']}", json={"is_active": False, "celestrak_group": "x"}
    ).json()
    assert (patched["is_active"], patched["celestrak_group"]) == (False, "starlink")
    assert api.delete(f"{URL}/groups/{group['id']}").status_code == 204
    assert [g["code"] for g in api.get(f"{URL}/groups").json()] == [
        "stations",
        "visual",
        "gnss",
        "science",
    ]


def test_group_change_reschedules_only_that_group(api: TestClient, db: Session) -> None:
    scheduler = create_scheduler()
    scheduler.start(paused=True)
    sync_jobs(scheduler, db)
    api.app.state.scheduler = scheduler  # type: ignore[attr-defined]
    untouched = scheduler.get_job(job_id("stations")).next_run_time
    sign_in_admin(api, db)

    visual = db.scalar(select(SatelliteGroup.id).where(SatelliteGroup.code == "visual"))
    api.patch(f"{URL}/groups/{visual}", json={"refresh_hours": 24})
    assert scheduler.get_job(job_id("visual")).trigger.interval == timedelta(hours=24)
    assert scheduler.get_job(job_id("stations")).next_run_time == untouched
    api.delete(f"{URL}/groups/{visual}")
    assert scheduler.get_job(job_id("visual")) is None
    scheduler.shutdown(wait=False)


def test_model_settings(api: TestClient, db: Session) -> None:
    admin = sign_in_admin(api, db)
    keys = [s["key"] for s in api.get(f"{URL}/model-settings").json()]
    assert keys == ["k_h", "k_l", "k_m", "t_ref_hours"]

    assert api.patch(f"{URL}/model-settings/k_h", json={"value": 0.7}).json()["value"] == 0.7
    assert coefficients(db).k_h == 0.7  # used by the night index right away
    assert db.get_one(ModelSetting, "k_h").updated_by == admin.id

    for key, value in (("k_h", 1.5), ("t_ref_hours", 0), ("k_l", 0)):
        bad = api.patch(f"{URL}/model-settings/{key}", json={"value": value})
        assert (bad.status_code, bad.json()["code"]) == (422, "value_out_of_range")
    assert api.patch(f"{URL}/model-settings/nope", json={"value": 1}).status_code == 404
