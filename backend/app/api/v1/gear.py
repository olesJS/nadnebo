"""Club gear and bookings (SPEC §3 М6, §7 «Оренда»)."""

from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from pydantic import AwareDatetime

from app.api.deps import (
    CurrentUser,
    DbSession,
    is_club_organizer,
    optional_user,
    require_club_organizer,
)
from app.core.errors import ApiError
from app.models import User
from app.schemas.gear import BookingIn, BookingOut, BookingStatusChange, GearIn, GearOut
from app.services import clubs, gear

club_gear = APIRouter(prefix="/clubs/{club_id}/gear", tags=["gear"])
router = APIRouter(tags=["gear"])

OptionalUser = Annotated[User | None, Depends(optional_user)]
ClubOrganizer = Annotated[User, Depends(require_club_organizer)]

DEFAULT_RANGE = timedelta(days=7)
MAX_RANGE = timedelta(days=62)


@club_gear.get("")
def list_gear(club_id: int, db: DbSession, user: OptionalUser) -> list[GearOut]:
    """Active gear; organizers also see deactivated items."""
    clubs.get_club(db, club_id)
    organizer = user is not None and is_club_organizer(db, club_id, user.id)
    return [GearOut.model_validate(g) for g in gear.list_gear(db, club_id, organizer)]


@club_gear.post("", status_code=status.HTTP_201_CREATED)
def create_gear(club_id: int, data: GearIn, db: DbSession, _: ClubOrganizer) -> GearOut:
    return GearOut.model_validate(gear.create_gear(db, club_id, data))


@club_gear.put("/{gear_id}")
def update_gear(
    club_id: int, gear_id: int, data: GearIn, db: DbSession, _: ClubOrganizer
) -> GearOut:
    return GearOut.model_validate(gear.update_gear(db, club_id, gear_id, data))


@club_gear.delete("/{gear_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_gear(club_id: int, gear_id: int, db: DbSession, _: ClubOrganizer) -> None:
    gear.delete_gear(db, club_id, gear_id)


@router.get("/clubs/{club_id}/bookings")
def list_open_bookings(club_id: int, db: DbSession, _: ClubOrganizer) -> list[BookingOut]:
    """The organizer's queue: bookings still requested or confirmed."""
    return gear.list_open_bookings(db, club_id)


@router.get("/gear/{gear_id}/bookings")
def list_bookings(
    gear_id: int,
    db: DbSession,
    user: CurrentUser,
    start: Annotated[AwareDatetime | None, Query(alias="from")] = None,
    end: Annotated[AwareDatetime | None, Query(alias="to")] = None,
) -> list[BookingOut]:
    """Bookings overlapping [from, to); by default the next 7 days."""
    start = start or datetime.now(UTC)
    end = end or start + DEFAULT_RANGE
    if not timedelta(0) < end - start <= MAX_RANGE:
        raise ApiError(422, "invalid_range", "Некоректний проміжок часу")
    return gear.list_bookings(db, gear_id, start, end, user)


@router.post("/gear/{gear_id}/bookings", status_code=status.HTTP_201_CREATED)
def create_booking(gear_id: int, data: BookingIn, db: DbSession, user: CurrentUser) -> BookingOut:
    return gear.create_booking(db, gear_id, data, user)


@router.patch("/bookings/{booking_id}")
def change_booking_status(
    booking_id: int, data: BookingStatusChange, db: DbSession, user: CurrentUser
) -> BookingOut:
    return gear.change_status(db, booking_id, data.status, user)
