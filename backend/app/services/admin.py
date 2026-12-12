"""Admin panel operations (SPEC §3 М8)."""

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.models import (
    ModelSetting,
    PassPrediction,
    Satellite,
    SatelliteGroup,
    SatelliteGroupMember,
    User,
)
from app.schemas.admin import (
    AdminSatellitePatch,
    AdminUserPatch,
    GroupCreate,
    GroupOut,
    GroupPatch,
)

USERS_PAGE_SIZE = 50
CLEARED_SOURCE = "прибрано адміністратором"

# F13 limits: k_h and k_m are weights in [0, 1]; k_l and T_ref are divisors, so above zero.
SETTING_LIMITS: dict[str, tuple[Decimal, Decimal]] = {
    "k_h": (Decimal(0), Decimal(1)),
    "k_m": (Decimal(0), Decimal(1)),
    "k_l": (Decimal(1), Decimal(1000)),
    "t_ref_hours": (Decimal("0.5"), Decimal(24)),
}


def list_users(db: Session, *, q: str | None, page: int) -> tuple[list[User], int]:
    query = select(User)
    if q:
        query = query.where(
            User.email.icontains(q, autoescape=True)
            | User.display_name.icontains(q, autoescape=True)
        )
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    users = db.scalars(
        query.order_by(User.id).limit(USERS_PAGE_SIZE).offset((page - 1) * USERS_PAGE_SIZE)
    ).all()
    return list(users), total


def update_user(db: Session, user_id: int, data: AdminUserPatch, admin: User) -> User:
    # Not changing yourself also guarantees that an active administrator always remains.
    if user_id == admin.id:
        raise ApiError(409, "self_change", "Не можна змінити власну роль чи блокування")
    user = db.get(User, user_id)
    if user is None:
        raise ApiError(404, "user_not_found", "Користувача не знайдено")
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(user, field, value)
    db.commit()
    return user


def update_satellite(db: Session, norad_id: int, data: AdminSatellitePatch) -> Satellite:
    sat = db.get(Satellite, norad_id)
    if sat is None:
        raise ApiError(404, "satellite_not_found", "Супутник не знайдено")
    if "std_magnitude" in data.model_fields_set:
        changed = sat.std_magnitude != data.std_magnitude
        sat.std_magnitude = data.std_magnitude
        if data.std_magnitude is not None:
            sat.std_mag_source = data.std_mag_source
        elif changed:
            sat.std_mag_source = CLEARED_SOURCE  # keeps the next import from filling it again
        if changed:
            # Cached passes hold magnitudes: mark them stale so that the next request recomputes.
            db.execute(update(PassPrediction).values(computed_at=datetime(1970, 1, 1, tzinfo=UTC)))
    if data.is_featured is not None:
        sat.is_featured = data.is_featured
    db.commit()
    return sat


def _group_out(db: Session, group: SatelliteGroup) -> GroupOut:
    count = db.scalar(
        select(func.count())
        .select_from(SatelliteGroupMember)
        .where(SatelliteGroupMember.group_id == group.id)
    )
    out = GroupOut.model_validate(group)
    out.satellite_count = count or 0
    return out


def list_groups(db: Session) -> list[GroupOut]:
    groups = db.scalars(select(SatelliteGroup).order_by(SatelliteGroup.id)).all()
    return [_group_out(db, g) for g in groups]


def _get_group(db: Session, group_id: int) -> SatelliteGroup:
    group = db.get(SatelliteGroup, group_id)
    if group is None:
        raise ApiError(404, "group_not_found", "Групу не знайдено")
    return group


def create_group(db: Session, data: GroupCreate) -> GroupOut:
    # code == celestrak_group: import_runs is keyed by it, so the 2 h rule (SPEC §4)
    # still holds after a group is deleted and added again.
    group = SatelliteGroup(code=data.celestrak_group, **data.model_dump())
    db.add(group)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ApiError(409, "group_exists", "Така група вже є") from None
    return _group_out(db, group)


def update_group(db: Session, group_id: int, data: GroupPatch) -> GroupOut:
    group = _get_group(db, group_id)
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(group, field, value)
    db.commit()
    return _group_out(db, group)


def delete_group(db: Session, group_id: int) -> None:
    """Remove the group and its membership; satellites and their elements stay."""
    db.delete(_get_group(db, group_id))
    db.commit()


def list_settings(db: Session) -> list[ModelSetting]:
    return list(db.scalars(select(ModelSetting).order_by(ModelSetting.key)).all())


def update_setting(db: Session, key: str, value: Decimal, admin: User) -> ModelSetting:
    setting = db.get(ModelSetting, key)
    if setting is None:
        raise ApiError(404, "setting_not_found", "Налаштування не знайдено")
    low, high = SETTING_LIMITS.get(key, (Decimal(0), Decimal(1000)))
    if not low <= value <= high:
        raise ApiError(422, "value_out_of_range", f"Значення {key} має бути від {low} до {high}")
    setting.value = value
    setting.updated_by = admin.id
    setting.updated_at = datetime.now(UTC)
    db.commit()
    return setting
