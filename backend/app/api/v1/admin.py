from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select

from app.api.deps import DbSession, require_admin
from app.core.errors import ApiError
from app.ingest import open_meteo
from app.ingest.celestrak import import_all
from app.models import ImportRun, SatelliteGroup
from app.schemas.catalog import ImportRunOut

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("/imports")
def list_imports(
    db: DbSession,
    source: str | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[ImportRunOut]:
    query = select(ImportRun).order_by(ImportRun.started_at.desc(), ImportRun.id.desc())
    if source:
        query = query.where(ImportRun.source == source)
    runs = db.scalars(query.limit(limit)).all()
    return [ImportRunOut.model_validate(r) for r in runs]


@router.post("/imports/{source}/run")
def run_import(source: str, db: DbSession) -> list[ImportRunOut]:
    """Run an import now. `celestrak` = all active groups, `celestrak:<code>` = one group,
    `open-meteo` = every cell that holds a location.

    The importers' own rules still apply (minimum interval, 3 attempts): may be `skipped`.
    """
    if source == open_meteo.SOURCE:
        return [ImportRunOut.model_validate(r) for r in open_meteo.import_forecasts(db)]
    name, _, code = source.partition(":")
    if name != "celestrak":
        raise ApiError(404, "source_not_found", "Невідоме джерело імпорту")
    if code and db.scalar(select(SatelliteGroup.id).where(SatelliteGroup.code == code)) is None:
        raise ApiError(404, "group_not_found", "Групу не знайдено")
    runs = import_all(db, group_codes=[code] if code else None)
    return [ImportRunOut.model_validate(r) for r in runs]
