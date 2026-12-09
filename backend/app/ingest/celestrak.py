"""CelesTrak GP importer (SPEC §4): OMM JSON per group into the catalog tables."""

import logging
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.config import get_settings
from app.ingest.std_magnitude import apply_std_magnitudes
from app.models import (
    ImportRun,
    OrbitalElements,
    Satellite,
    SatelliteGroup,
    SatelliteGroupMember,
)
from app.models.enums import ImportStatus
from app.services.passes import recompute_location_cells

log = logging.getLogger(__name__)

MIN_INTERVAL = timedelta(hours=2)  # CelesTrak: at most one request per group per 2 h
MAX_ATTEMPTS = 3
RETRY_DELAYS = (5.0, 15.0)  # seconds to wait before the 2nd and 3rd attempt
TIMEOUT_SECONDS = 30.0


class OmmError(ValueError):
    """A record that cannot be used as an OMM element set."""


def source_name(group: SatelliteGroup) -> str:
    return f"celestrak:{group.code}"


def parse_omm(record: dict[str, Any]) -> dict[str, Any]:
    """Pick the fields we store from one OMM JSON record; the epoch becomes aware UTC."""
    try:
        epoch = datetime.fromisoformat(record["EPOCH"])
        if epoch.tzinfo is None:
            epoch = epoch.replace(tzinfo=UTC)  # CelesTrak epochs are UTC without a suffix
        return {
            "norad_id": int(record["NORAD_CAT_ID"]),
            "name": str(record["OBJECT_NAME"]).strip(),
            "intl_designator": record.get("OBJECT_ID") or None,
            "epoch": epoch.astimezone(UTC),
            "mean_motion": float(record["MEAN_MOTION"]),
            "eccentricity": float(record["ECCENTRICITY"]),
            "inclination": float(record["INCLINATION"]),
            "raan": float(record["RA_OF_ASC_NODE"]),
            "arg_perigee": float(record["ARG_OF_PERICENTER"]),
            "mean_anomaly": float(record["MEAN_ANOMALY"]),
            "bstar": float(record["BSTAR"]),
            "raw_omm": record,
        }
    except (KeyError, TypeError, ValueError) as exc:
        raise OmmError(f"bad OMM record: {exc!r}") from exc


def _recently_fetched(db: Session, group: SatelliteGroup, now: datetime) -> bool:
    """True if this group had a successful request less than 2 h ago."""
    last_ok = db.scalar(
        select(ImportRun.started_at)
        .where(ImportRun.source == source_name(group), ImportRun.status == ImportStatus.ok)
        .order_by(ImportRun.started_at.desc())
        .limit(1)
    )
    return last_ok is not None and now - last_ok < MIN_INTERVAL


def _fetch(
    client: httpx.Client, group: SatelliteGroup, sleep: Callable[[float], None]
) -> tuple[int | None, str | None, Any]:
    """GET the group; only HTTP 200 is success. Returns (http_status, error, json)."""
    status: int | None = None
    error: str | None = None
    for attempt in range(MAX_ATTEMPTS):
        if attempt:
            sleep(RETRY_DELAYS[attempt - 1])
        try:
            resp = client.get(
                get_settings().celestrak_base_url,
                params={"GROUP": group.celestrak_group, "FORMAT": "json"},
            )
        except httpx.HTTPError as exc:
            status, error = None, f"request failed: {exc!r}"
            continue
        status = resp.status_code
        if status != 200:
            error = f"HTTP {status}"
            continue
        try:
            return status, None, resp.json()
        except ValueError:
            # 200 with a text body (e.g. "No GP data found"): retrying will not help
            return status, "response is not valid JSON", None
    return status, error, None


def import_group(
    db: Session,
    group: SatelliteGroup,
    client: httpx.Client,
    *,
    now: datetime | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> ImportRun:
    """Import one group and record the outcome in `import_runs` (committed)."""
    now = now or datetime.now(UTC)
    run = ImportRun(source=source_name(group), started_at=now, status=ImportStatus.skipped)
    db.add(run)

    if _recently_fetched(db, group, now):
        run.finished_at = now
        run.error = "last successful request was less than 2 hours ago"
        db.commit()
        return run

    http_status, error, payload = _fetch(client, group, sleep)
    run.http_status = http_status
    if error is None and not isinstance(payload, list):
        error = "unexpected response shape"

    if error is not None:
        run.status = ImportStatus.error
        run.error = error
    else:
        try:
            run.records_in = len(payload)
            run.records_upserted = _store(db, group, payload)
            run.status = ImportStatus.ok
        except OmmError as exc:
            db.rollback()
            db.add(run)
            run.status, run.error = ImportStatus.error, str(exc)
    run.finished_at = datetime.now(UTC)
    db.commit()
    return run


def _store(db: Session, group: SatelliteGroup, payload: list[dict[str, Any]]) -> int:
    """Upsert satellites, add new element epochs, sync membership. Returns new epochs stored."""
    parsed = [parse_omm(rec) for rec in payload]
    # one row per satellite in a payload; keep the newest epoch if duplicated
    latest: dict[int, dict[str, Any]] = {}
    for item in parsed:
        known = latest.get(item["norad_id"])
        if known is None or item["epoch"] > known["epoch"]:
            latest[item["norad_id"]] = item
    if not latest:
        return 0

    sat_rows = [
        {"norad_id": i["norad_id"], "name": i["name"], "intl_designator": i["intl_designator"]}
        for i in latest.values()
    ]
    stmt = insert(Satellite).values(sat_rows)
    db.execute(
        stmt.on_conflict_do_update(
            index_elements=[Satellite.norad_id],
            set_={"name": stmt.excluded.name, "intl_designator": stmt.excluded.intl_designator},
        )
    )
    apply_std_magnitudes(db)

    elem_keys = ("norad_id", "epoch", "mean_motion", "eccentricity", "inclination", "raan")
    elem_keys += ("arg_perigee", "mean_anomaly", "bstar", "raw_omm")
    elem_rows = [{k: i[k] for k in elem_keys} for i in latest.values()]
    inserted = db.execute(
        insert(OrbitalElements)
        .values(elem_rows)
        .on_conflict_do_nothing(index_elements=["norad_id", "epoch"])  # same epoch = same data
        .returning(OrbitalElements.id)
    ).all()

    # membership mirrors the group as CelesTrak lists it now
    db.query(SatelliteGroupMember).filter(SatelliteGroupMember.group_id == group.id).delete()
    db.execute(
        insert(SatelliteGroupMember).values([{"group_id": group.id, "norad_id": n} for n in latest])
    )
    return len(inserted)


def make_client() -> httpx.Client:
    headers = {"User-Agent": get_settings().http_user_agent}
    return httpx.Client(timeout=TIMEOUT_SECONDS, headers=headers)


def import_all(db: Session, *, group_codes: list[str] | None = None) -> list[ImportRun]:
    """Import every active group (or the given codes) with one shared HTTP client."""
    query = select(SatelliteGroup).where(SatelliteGroup.is_active).order_by(SatelliteGroup.id)
    if group_codes:
        query = query.where(SatelliteGroup.code.in_(group_codes))
    with make_client() as client:
        runs = [import_group(db, g, client) for g in db.scalars(query).all()]
    if any(r.status == ImportStatus.ok for r in runs):
        _refresh_pass_cache(db)
    return runs


def _refresh_pass_cache(db: Session) -> None:
    """Recompute cached passes of cells that hold a location; never fails the import."""
    try:
        recompute_location_cells(db)
    except Exception:
        db.rollback()
        log.exception("pass cache refresh after import failed")
