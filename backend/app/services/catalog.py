from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from app.astro_core.orbit import orbit_type_of_elements
from app.core.errors import ApiError
from app.models import (
    OrbitalElements,
    Satellite,
    SatelliteGroup,
    SatelliteGroupMember,
)

PAGE_SIZE = 50


def _group_id(db: Session, code: str) -> int:
    group_id = db.scalar(select(SatelliteGroup.id).where(SatelliteGroup.code == code))
    if group_id is None:
        raise ApiError(404, "group_not_found", "Групу не знайдено")
    return group_id


def groups_of(db: Session, norad_ids: list[int]) -> dict[int, list[str]]:
    rows = db.execute(
        select(SatelliteGroupMember.norad_id, SatelliteGroup.code)
        .join(SatelliteGroup, SatelliteGroup.id == SatelliteGroupMember.group_id)
        .where(SatelliteGroupMember.norad_id.in_(norad_ids))
        .order_by(SatelliteGroup.code)
    ).all()
    result: dict[int, list[str]] = {n: [] for n in norad_ids}
    for norad_id, code in rows:
        result[norad_id].append(code)
    return result


def list_satellites(
    db: Session, *, group: str | None, q: str | None, page: int
) -> tuple[list[tuple[Satellite, list[str]]], int]:
    query = select(Satellite)
    if group:
        query = query.where(
            Satellite.norad_id.in_(
                select(SatelliteGroupMember.norad_id).where(
                    SatelliteGroupMember.group_id == _group_id(db, group)
                )
            )
        )
    if q:
        pattern = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        conds = [Satellite.name.ilike(pattern)]
        if q.isdigit():
            conds.append(Satellite.norad_id == int(q))
        query = query.where(conds[0] if len(conds) == 1 else conds[0] | conds[1])
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    sats = db.scalars(
        query.order_by(Satellite.name, Satellite.norad_id)
        .limit(PAGE_SIZE)
        .offset((page - 1) * PAGE_SIZE)
    ).all()
    groups = groups_of(db, [s.norad_id for s in sats])
    return [(s, groups[s.norad_id]) for s in sats], total


def latest_elements(db: Session, norad_id: int) -> OrbitalElements | None:
    return db.scalar(
        select(OrbitalElements)
        .where(OrbitalElements.norad_id == norad_id)
        .order_by(OrbitalElements.epoch.desc())
        .limit(1)
    )


def orbit_type_of(el: OrbitalElements) -> str:
    return orbit_type_of_elements(el.mean_motion, el.eccentricity, el.inclination)  # F16


def current_elements(db: Session, group: str | None) -> list[tuple[Satellite, OrbitalElements]]:
    """The newest element set of every satellite (of the group, if given)."""
    query = (
        select(Satellite, OrbitalElements)
        .join(OrbitalElements, OrbitalElements.norad_id == Satellite.norad_id)
        .ext(distinct_on(Satellite.norad_id))
        .order_by(Satellite.norad_id, OrbitalElements.epoch.desc())
    )
    if group:
        query = query.where(
            Satellite.norad_id.in_(
                select(SatelliteGroupMember.norad_id).where(
                    SatelliteGroupMember.group_id == _group_id(db, group)
                )
            )
        )
    return [(sat, el) for sat, el in db.execute(query).all()]
