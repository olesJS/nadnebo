from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import DbSession
from app.core.errors import ApiError
from app.models import Satellite
from app.schemas.catalog import (
    CurrentElement,
    CurrentElements,
    ElementsOut,
    SatelliteDetail,
    SatelliteOut,
    SatellitePage,
)
from app.services import catalog

router = APIRouter(tags=["catalog"])


def _out(sat: Satellite, groups: list[str]) -> SatelliteOut:
    return SatelliteOut(
        norad_id=sat.norad_id,
        name=sat.name,
        intl_designator=sat.intl_designator,
        std_magnitude=sat.std_magnitude,
        is_featured=sat.is_featured,
        groups=groups,
    )


@router.get("/satellites")
def list_satellites(
    db: DbSession,
    group: str | None = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
) -> SatellitePage:
    rows, total = catalog.list_satellites(db, group=group, q=q, page=page)
    return SatellitePage(
        items=[_out(s, g) for s, g in rows], total=total, page=page, page_size=catalog.PAGE_SIZE
    )


@router.get("/satellites/{norad_id}")
def get_satellite(norad_id: int, db: DbSession) -> SatelliteDetail:
    sat = db.get(Satellite, norad_id)
    if sat is None:
        raise ApiError(404, "satellite_not_found", "Супутник не знайдено")
    elements = catalog.latest_elements(db, norad_id)
    return SatelliteDetail(
        **_out(sat, catalog.groups_of(db, [norad_id])[norad_id]).model_dump(),
        std_mag_source=sat.std_mag_source,
        description=sat.description,
        orbit_type=catalog.orbit_type_of(elements) if elements else None,
        elements=ElementsOut.model_validate(elements, from_attributes=True) if elements else None,
    )


@router.get("/elements/current")
def current_elements(db: DbSession, group: str | None = None) -> CurrentElements:
    rows = catalog.current_elements(db, group)
    groups = catalog.groups_of(db, [sat.norad_id for sat, _ in rows])
    return CurrentElements(
        group=group,
        count=len(rows),
        items=[
            CurrentElement(
                norad_id=sat.norad_id,
                name=sat.name,
                epoch=el.epoch,
                omm=el.raw_omm,
                orbit_type=catalog.orbit_type_of(el),
                is_featured=sat.is_featured,
                groups=groups[sat.norad_id],
            )
            for sat, el in rows
        ],
    )
