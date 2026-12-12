from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import select

from app.api.deps import DbSession, require_admin
from app.core.errors import ApiError
from app.ingest import open_meteo
from app.ingest.celestrak import import_all
from app.models import ImportRun, SatelliteGroup, User
from app.scheduler import sync_jobs
from app.schemas.admin import (
    AdminSatelliteOut,
    AdminSatellitePage,
    AdminSatellitePatch,
    AdminUserOut,
    AdminUserPage,
    AdminUserPatch,
    GroupCreate,
    GroupOut,
    GroupPatch,
    ModelSettingOut,
    ModelSettingPatch,
)
from app.schemas.catalog import ImportRunOut
from app.services import admin, catalog

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])

Admin = Annotated[User, Depends(require_admin)]
Page = Annotated[int, Query(ge=1, le=10_000)]
Search = Annotated[str | None, Query(max_length=100)]


def _reschedule(request: Request, db: DbSession) -> None:
    """Apply group changes to the running scheduler (absent when it is disabled)."""
    scheduler = getattr(request.app.state, "scheduler", None)
    if scheduler is not None:
        sync_jobs(scheduler, db)


@router.get("/users")
def list_users(db: DbSession, q: Search = None, page: Page = 1) -> AdminUserPage:
    users, total = admin.list_users(db, q=q, page=page)
    items = [AdminUserOut.model_validate(u) for u in users]
    return AdminUserPage(items=items, total=total, page=page, page_size=admin.USERS_PAGE_SIZE)


@router.patch("/users/{user_id}")
def update_user(user_id: int, data: AdminUserPatch, db: DbSession, me: Admin) -> AdminUserOut:
    return AdminUserOut.model_validate(admin.update_user(db, user_id, data, me))


@router.get("/satellites")
def list_satellites(db: DbSession, q: Search = None, page: Page = 1) -> AdminSatellitePage:
    rows, total = catalog.list_satellites(db, group=None, q=q, page=page)
    items = [AdminSatelliteOut.model_validate(s) for s, _ in rows]
    return AdminSatellitePage(items=items, total=total, page=page, page_size=catalog.PAGE_SIZE)


@router.patch("/satellites/{norad_id}")
def update_satellite(norad_id: int, data: AdminSatellitePatch, db: DbSession) -> AdminSatelliteOut:
    return AdminSatelliteOut.model_validate(admin.update_satellite(db, norad_id, data))


@router.get("/groups")
def list_groups(db: DbSession) -> list[GroupOut]:
    return admin.list_groups(db)


@router.post("/groups", status_code=201)
def create_group(data: GroupCreate, request: Request, db: DbSession) -> GroupOut:
    group = admin.create_group(db, data)
    _reschedule(request, db)
    return group


@router.patch("/groups/{group_id}")
def update_group(group_id: int, data: GroupPatch, request: Request, db: DbSession) -> GroupOut:
    group = admin.update_group(db, group_id, data)
    _reschedule(request, db)
    return group


@router.delete("/groups/{group_id}", status_code=204)
def delete_group(group_id: int, request: Request, db: DbSession) -> Response:
    admin.delete_group(db, group_id)
    _reschedule(request, db)
    return Response(status_code=204)


@router.get("/model-settings")
def list_settings(db: DbSession) -> list[ModelSettingOut]:
    return [ModelSettingOut.model_validate(s) for s in admin.list_settings(db)]


@router.patch("/model-settings/{key}")
def update_setting(key: str, data: ModelSettingPatch, db: DbSession, me: Admin) -> ModelSettingOut:
    return ModelSettingOut.model_validate(admin.update_setting(db, key, data.value, me))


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
