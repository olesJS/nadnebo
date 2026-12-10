"""The signed-in user's observing sites (SPEC §3 М2, §6 `locations`).

A user with at least one location has exactly one default.
"""

from fastapi import APIRouter, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbSession
from app.core.errors import ApiError
from app.models import Location, User
from app.schemas.locations import LocationIn, LocationOut

router = APIRouter(prefix="/me/locations", tags=["locations"])


def _all(db: Session, user: User) -> list[Location]:
    return list(
        db.scalars(select(Location).where(Location.user_id == user.id).order_by(Location.id))
    )


def _own(db: Session, user: User, location_id: int) -> Location:
    location = db.scalar(
        select(Location).where(Location.id == location_id, Location.user_id == user.id)
    )
    if location is None:  # someone else's location looks the same as a missing one
        raise ApiError(404, "location_not_found", "Локацію не знайдено")
    return location


def _clear_default(db: Session, user: User) -> None:
    db.execute(update(Location).where(Location.user_id == user.id).values(is_default=False))


@router.get("")
def list_locations(db: DbSession, user: CurrentUser) -> list[LocationOut]:
    return [LocationOut.model_validate(x) for x in _all(db, user)]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_location(data: LocationIn, db: DbSession, user: CurrentUser) -> LocationOut:
    is_default = data.is_default or not _all(db, user)
    if is_default:
        _clear_default(db, user)
    location = Location(user_id=user.id, **data.model_dump(exclude={"is_default"}))
    location.is_default = is_default
    db.add(location)
    db.commit()
    return LocationOut.model_validate(location)


@router.put("/{location_id}")
def update_location(
    location_id: int, data: LocationIn, db: DbSession, user: CurrentUser
) -> LocationOut:
    location = _own(db, user, location_id)
    is_default = data.is_default or location.is_default  # move the default, never drop it
    if is_default:
        _clear_default(db, user)
    for field, value in data.model_dump(exclude={"is_default"}).items():
        setattr(location, field, value)
    location.is_default = is_default
    db.commit()
    return LocationOut.model_validate(location)


@router.delete("/{location_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_location(location_id: int, db: DbSession, user: CurrentUser) -> None:
    location = _own(db, user, location_id)
    was_default = location.is_default
    db.delete(location)
    db.flush()
    if was_default and (remaining := _all(db, user)):
        remaining[0].is_default = True
    db.commit()
