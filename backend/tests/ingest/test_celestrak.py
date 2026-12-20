from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ingest.celestrak import OmmError, import_group, parse_omm
from app.models import (
    ImportRun,
    OrbitalElements,
    Satellite,
    SatelliteGroup,
    SatelliteGroupMember,
)
from app.models.enums import ImportStatus

T0 = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)


def omm(norad: int = 25544, epoch: str = "2026-12-09T10:00:00.000000", **kw: Any) -> dict[str, Any]:
    rec = {
        "OBJECT_NAME": "ISS (ZARYA)" if norad == 25544 else f"SAT {norad}",
        "OBJECT_ID": "1998-067A",
        "EPOCH": epoch,
        "MEAN_MOTION": 15.5,
        "ECCENTRICITY": 0.0006,
        "INCLINATION": 51.64,
        "RA_OF_ASC_NODE": 100.5,
        "ARG_OF_PERICENTER": 80.2,
        "MEAN_ANOMALY": 280.1,
        "NORAD_CAT_ID": norad,
        "BSTAR": 0.0001,
    }
    return rec | kw


class FakeCelestrak:
    """httpx client backed by a scripted list of responses; records requests."""

    def __init__(self, *responses: httpx.Response | Exception) -> None:
        self.responses = list(responses)
        self.requests: list[httpx.Request] = []
        self.client = httpx.Client(transport=httpx.MockTransport(self._handle))

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def ok(records: list[dict[str, Any]]) -> httpx.Response:
    return httpx.Response(200, json=records)


@pytest.fixture
def group(db: Session) -> SatelliteGroup:
    return db.scalars(select(SatelliteGroup).where(SatelliteGroup.code == "stations")).one()


def run_import(db: Session, group: SatelliteGroup, fake: FakeCelestrak, now: datetime = T0):
    sleeps: list[float] = []
    run = import_group(db, group, fake.client, now=now, sleep=sleeps.append)
    return run, sleeps


def count(db: Session, model: type) -> int:
    return db.scalar(select(func.count()).select_from(model)) or 0


def test_parse_omm_makes_epoch_utc() -> None:
    parsed = parse_omm(omm())
    assert parsed["epoch"] == datetime(2026, 12, 9, 10, 0, tzinfo=UTC)
    assert parsed["norad_id"] == 25544
    assert parsed["raan"] == 100.5


def test_parse_omm_rejects_missing_field() -> None:
    rec = omm()
    del rec["BSTAR"]
    with pytest.raises(OmmError):
        parse_omm(rec)


def test_success_stores_satellites_elements_and_membership(
    db: Session, group: SatelliteGroup
) -> None:
    fake = FakeCelestrak(ok([omm(25544), omm(48274, name="x")]))
    run, _ = run_import(db, group, fake)

    assert run.status == ImportStatus.ok
    assert (run.records_in, run.records_upserted, run.http_status) == (2, 2, 200)
    assert run.finished_at is not None
    assert fake.requests[0].url.params["GROUP"] == "stations"
    assert fake.requests[0].url.params["FORMAT"] == "json"
    assert db.get(Satellite, 25544).name == "ISS (ZARYA)"
    assert count(db, OrbitalElements) == 2
    members = db.scalars(
        select(SatelliteGroupMember.norad_id).where(SatelliteGroupMember.group_id == group.id)
    ).all()
    assert sorted(members) == [25544, 48274]


def test_import_features_the_default_six_and_keeps_admin_choices(
    db: Session, group: SatelliteGroup
) -> None:
    """Migration d5e2a9c7f310: a featured satellite that appears later is flagged; a re-import
    never resets the flag either way (the upsert does not write `is_featured`)."""
    fake = FakeCelestrak(ok([omm(25544), omm(99001)]))
    run_import(db, group, fake)
    assert (db.get(Satellite, 25544).is_featured, db.get(Satellite, 99001).is_featured) == (
        True,
        False,
    )

    db.get(Satellite, 25544).is_featured = False  # an admin clears ISS and flags another one
    db.get(Satellite, 99001).is_featured = True
    db.commit()
    later = T0 + timedelta(hours=3)
    epoch = "2026-12-09T13:00:00.000000"
    again, _ = run_import(
        db, group, FakeCelestrak(ok([omm(25544, epoch), omm(99001, epoch)])), now=later
    )
    assert (again.status, again.records_upserted) == (ImportStatus.ok, 2)
    db.expire_all()
    assert (db.get(Satellite, 25544).is_featured, db.get(Satellite, 99001).is_featured) == (
        False,
        True,
    )


def test_same_epoch_is_not_duplicated_but_new_epoch_is_added(
    db: Session, group: SatelliteGroup
) -> None:
    run_import(db, group, FakeCelestrak(ok([omm()])))
    later = T0 + timedelta(hours=3)

    again, _ = run_import(db, group, FakeCelestrak(ok([omm()])), later)
    assert again.status == ImportStatus.ok
    assert again.records_in == 1
    assert again.records_upserted == 0
    assert count(db, OrbitalElements) == 1

    fake = FakeCelestrak(ok([omm(epoch="2026-12-09T14:00:00.000000")]))
    newer, _ = run_import(db, group, fake, later + timedelta(hours=3))
    assert newer.records_upserted == 1
    assert count(db, OrbitalElements) == 2  # history is kept


def test_membership_follows_the_latest_payload(db: Session, group: SatelliteGroup) -> None:
    run_import(db, group, FakeCelestrak(ok([omm(1), omm(2)])))
    run_import(db, group, FakeCelestrak(ok([omm(2)])), T0 + timedelta(hours=3))
    members = db.scalars(
        select(SatelliteGroupMember.norad_id).where(SatelliteGroupMember.group_id == group.id)
    ).all()
    assert members == [2]
    assert count(db, Satellite) == 2  # the satellite itself stays


def test_second_request_within_two_hours_is_skipped(db: Session, group: SatelliteGroup) -> None:
    run_import(db, group, FakeCelestrak(ok([omm()])))
    fake = FakeCelestrak()  # any request would raise IndexError
    run, _ = run_import(db, group, fake, T0 + timedelta(hours=1, minutes=59))
    assert run.status == ImportStatus.skipped
    assert fake.requests == []


def test_error_does_not_start_the_two_hour_window(db: Session, group: SatelliteGroup) -> None:
    run_import(db, group, FakeCelestrak(*[httpx.Response(500)] * 3))
    run, _ = run_import(db, group, FakeCelestrak(ok([omm()])), T0 + timedelta(minutes=10))
    assert run.status == ImportStatus.ok


@pytest.mark.parametrize("code", [403, 404])
def test_non_200_retries_three_times_then_errors(
    db: Session, group: SatelliteGroup, code: int
) -> None:
    fake = FakeCelestrak(*[httpx.Response(code)] * 3)
    run, sleeps = run_import(db, group, fake)

    assert run.status == ImportStatus.error
    assert run.http_status == code
    assert run.error == f"HTTP {code}"
    assert len(fake.requests) == 3
    assert len(sleeps) == 2
    assert count(db, Satellite) == 0


def test_retry_succeeds_after_a_failure(db: Session, group: SatelliteGroup) -> None:
    fake = FakeCelestrak(httpx.Response(503), httpx.ConnectError("boom"), ok([omm()]))
    run, _ = run_import(db, group, fake)
    assert run.status == ImportStatus.ok
    assert len(fake.requests) == 3


def test_200_with_text_body_is_an_error_without_retry(db: Session, group: SatelliteGroup) -> None:
    fake = FakeCelestrak(httpx.Response(200, text="No GP data found"))
    run, _ = run_import(db, group, fake)
    assert run.status == ImportStatus.error
    assert run.http_status == 200
    assert len(fake.requests) == 1


def test_bad_record_rolls_back_and_logs_error(db: Session, group: SatelliteGroup) -> None:
    bad = omm(2)
    del bad["EPOCH"]
    run, _ = run_import(db, group, FakeCelestrak(ok([omm(1), bad])))
    assert run.status == ImportStatus.error
    assert count(db, Satellite) == 0
    assert count(db, ImportRun) == 1
