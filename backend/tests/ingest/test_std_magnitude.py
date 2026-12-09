from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ingest.std_magnitude import SOURCE, STD_MAGNITUDES, apply_std_magnitudes
from app.models import Satellite, SatelliteGroup
from tests.ingest.test_celestrak import FakeCelestrak, ok, omm, run_import


def test_seed_list_size_and_values() -> None:
    assert 20 <= len(STD_MAGNITUDES) <= 30
    for mag, _name in STD_MAGNITUDES.values():
        assert -5 < Decimal(mag) < 10


def test_apply_fills_known_and_leaves_unknown_null(db: Session) -> None:
    db.add_all(
        [
            Satellite(norad_id=25544, name="ISS (ZARYA)"),
            Satellite(norad_id=20580, name="HST", std_magnitude=Decimal("2.2"), std_mag_source="x"),
            Satellite(norad_id=99999, name="UNKNOWN"),
        ]
    )
    db.flush()

    assert apply_std_magnitudes(db) == 1
    db.expire_all()
    iss, hst, unknown = (db.get(Satellite, n) for n in (25544, 20580, 99999))
    assert (iss.std_magnitude, iss.std_mag_source) == (Decimal("-2.50"), SOURCE)
    assert (hst.std_magnitude, hst.std_mag_source) == (Decimal("2.20"), "x")  # not overwritten
    assert (unknown.std_magnitude, unknown.std_mag_source) == (None, None)
    assert apply_std_magnitudes(db) == 0  # idempotent


def test_import_applies_seed_to_new_satellites(db: Session) -> None:
    group = db.scalars(select(SatelliteGroup).where(SatelliteGroup.code == "stations")).one()
    run_import(db, group, FakeCelestrak(ok([omm(25544), omm(48274)])))

    assert db.get(Satellite, 25544).std_magnitude == Decimal("-2.50")
    assert db.get(Satellite, 48274).std_magnitude is None  # CSS: no value in quicksat.mag


def test_satellite_api_returns_null_without_value(db: Session, api) -> None:
    db.add(Satellite(norad_id=99999, name="UNKNOWN"))
    db.flush()
    body = api.get("/api/v1/satellites/99999").json()
    assert body["std_magnitude"] is None
    assert body["std_mag_source"] is None
