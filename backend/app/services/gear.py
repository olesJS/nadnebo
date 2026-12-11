"""Club gear and its bookings (SPEC §3 М6, F14).

Overlapping active bookings are rejected by the database itself: the
`ex_gear_bookings_no_overlap` EXCLUDE constraint on `gear_bookings`. The code does not
pre-check the interval; it inserts and translates an exclusion violation into a 409
that carries the conflicting booking. Status changes never turn an inactive booking
back into an active one, so only the insert can violate the constraint.
"""

from datetime import UTC, datetime

from psycopg.errors import ExclusionViolation
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.localtime import format_local
from app.models import ClubGear, ClubMember, GearBooking, Notification, User
from app.models.enums import BookingStatus, ClubRole, MembershipStatus
from app.schemas.gear import BookingIn, BookingOut, GearIn

ACTIVE = (BookingStatus.requested, BookingStatus.confirmed)

# Allowed status changes: (from, to) for the club organizer and for the booker.
ORGANIZER_MOVES = {
    (BookingStatus.requested, BookingStatus.confirmed),
    (BookingStatus.requested, BookingStatus.cancelled),
    (BookingStatus.confirmed, BookingStatus.cancelled),
    (BookingStatus.confirmed, BookingStatus.returned),
}
BOOKER_MOVES = {
    (BookingStatus.requested, BookingStatus.cancelled),
    (BookingStatus.confirmed, BookingStatus.cancelled),
}


def _now() -> datetime:
    return datetime.now(UTC)


def _period(start: datetime, end: datetime) -> Range[datetime]:
    return Range(start, end, bounds="[)")  # F14: half-open [s, e)


# --- Gear (organizer CRUD) ---


def get_gear(db: Session, gear_id: int, club_id: int | None = None) -> ClubGear:
    gear = db.get(ClubGear, gear_id)
    if gear is None or (club_id is not None and gear.club_id != club_id):
        raise ApiError(404, "gear_not_found", "Обладнання не знайдено")
    return gear


def list_gear(db: Session, club_id: int, include_inactive: bool) -> list[ClubGear]:
    query = select(ClubGear).where(ClubGear.club_id == club_id)
    if not include_inactive:
        query = query.where(ClubGear.is_active)
    return list(db.scalars(query.order_by(ClubGear.name, ClubGear.id)))


def create_gear(db: Session, club_id: int, data: GearIn) -> ClubGear:
    gear = ClubGear(club_id=club_id, **data.model_dump())
    db.add(gear)
    db.commit()
    return gear


def update_gear(db: Session, club_id: int, gear_id: int, data: GearIn) -> ClubGear:
    """Edit the gear; deactivated gear keeps its bookings but takes no new ones."""
    gear = get_gear(db, gear_id, club_id)
    for field, value in data.model_dump().items():
        setattr(gear, field, value)
    db.commit()
    return gear


def delete_gear(db: Session, club_id: int, gear_id: int) -> None:
    db.delete(get_gear(db, gear_id, club_id))  # bookings cascade in the database
    db.commit()


# --- Bookings ---


def _is_approved_member(db: Session, club_id: int, user_id: int) -> bool:
    member = db.get(ClubMember, (club_id, user_id))
    return member is not None and member.status == MembershipStatus.approved


def require_member_of_gear_club(db: Session, gear: ClubGear, user: User) -> None:
    if not _is_approved_member(db, gear.club_id, user.id):
        raise ApiError(403, "not_club_member", "Обладнання доступне лише учасникам клубу")


def _describe(db: Session, bookings: list[GearBooking]) -> list[BookingOut]:
    names: dict[int, str] = {
        user_id: name
        for user_id, name in db.execute(
            select(User.id, User.display_name).where(User.id.in_({b.user_id for b in bookings}))
        )
    }
    return [
        BookingOut(
            id=b.id,
            gear_id=b.gear_id,
            user_id=b.user_id,
            display_name=names[b.user_id],
            starts_at=b.period.lower,
            ends_at=b.period.upper,
            status=b.status,
            created_at=b.created_at,
        )
        for b in bookings
    ]


def list_bookings(
    db: Session, gear_id: int, start: datetime, end: datetime, user: User
) -> list[BookingOut]:
    """Bookings of every status whose period overlaps [start, end), by start time."""
    gear = get_gear(db, gear_id)
    require_member_of_gear_club(db, gear, user)
    rows = db.scalars(
        select(GearBooking)
        .where(GearBooking.gear_id == gear_id, GearBooking.period.overlaps(_period(start, end)))
        .order_by(GearBooking.period, GearBooking.id)
    )
    return _describe(db, list(rows))


def list_open_bookings(db: Session, club_id: int) -> list[BookingOut]:
    """Requested and confirmed bookings of all gear of the club, by start time."""
    rows = db.scalars(
        select(GearBooking)
        .join(ClubGear, ClubGear.id == GearBooking.gear_id)
        .where(ClubGear.club_id == club_id, GearBooking.status.in_(ACTIVE))
        .order_by(GearBooking.period, GearBooking.id)
    )
    return _describe(db, list(rows))


def _organizer_ids(db: Session, club_id: int) -> list[int]:
    return list(
        db.scalars(
            select(ClubMember.user_id).where(
                ClubMember.club_id == club_id,
                ClubMember.club_role == ClubRole.organizer,
                ClubMember.status == MembershipStatus.approved,
            )
        )
    )


def _conflict(db: Session, gear_id: int, period: Range[datetime]) -> BookingOut | None:
    """The active booking that the database found overlapping (F14), if it still exists."""
    booking = db.scalar(
        select(GearBooking)
        .where(
            GearBooking.gear_id == gear_id,
            GearBooking.status.in_(ACTIVE),
            GearBooking.period.overlaps(period),
        )
        .order_by(GearBooking.period)
        .limit(1)
    )
    return _describe(db, [booking])[0] if booking is not None else None


def create_booking(db: Session, gear_id: int, data: BookingIn, user: User) -> BookingOut:
    """Request the gear for [starts_at, ends_at); notify the club organizers."""
    gear = get_gear(db, gear_id)
    require_member_of_gear_club(db, gear, user)
    if not gear.is_active:
        raise ApiError(409, "gear_inactive", "Це обладнання зараз не видається")
    if data.starts_at <= _now():
        raise ApiError(422, "booking_in_past", "Бронювання має починатися в майбутньому")

    period = _period(data.starts_at, data.ends_at)
    booking = GearBooking(gear_id=gear_id, user_id=user.id, period=period)
    try:
        # A savepoint: the exclusion violation rolls back only this insert.
        with db.begin_nested():
            db.add(booking)
    except IntegrityError as exc:
        if not isinstance(exc.orig, ExclusionViolation):
            raise
        raise ApiError(
            409,
            "booking_conflict",
            "Обладнання на цей час уже заброньовано",
            {"conflict": _conflict(db, gear_id, period)},
        ) from exc

    when = format_local(data.starts_at)
    for organizer_id in _organizer_ids(db, gear.club_id):
        if organizer_id != user.id:
            db.add(
                Notification(
                    user_id=organizer_id,
                    type="gear_booking_requested",
                    title="Нова заявка на обладнання",
                    body=f"{user.display_name}: «{gear.name}», {when}",
                    link=f"/clubs/{gear.club_id}",
                )
            )
    db.commit()
    return _describe(db, [booking])[0]


def change_status(db: Session, booking_id: int, status: BookingStatus, user: User) -> BookingOut:
    """Move a booking along requested → confirmed → returned, or cancel it.

    The row lock keeps two concurrent changes (e.g. confirm and cancel) from both applying.
    """
    booking = db.get(GearBooking, booking_id, with_for_update=True, populate_existing=True)
    if booking is None:
        raise ApiError(404, "booking_not_found", "Бронювання не знайдено")
    gear = db.get_one(ClubGear, booking.gear_id)
    organizer = user.id in _organizer_ids(db, gear.club_id)
    booker = booking.user_id == user.id
    if not organizer and not booker:
        raise ApiError(403, "forbidden", "Немає прав змінювати це бронювання")

    move = (booking.status, status)
    if move not in (ORGANIZER_MOVES if organizer else set()) | (BOOKER_MOVES if booker else set()):
        raise ApiError(
            409, "invalid_transition", f"Не можна змінити статус {booking.status} на {status}"
        )
    booking.status = status

    if organizer and not booker and status in (BookingStatus.confirmed, BookingStatus.cancelled):
        confirmed = status == BookingStatus.confirmed
        db.add(
            Notification(
                user_id=booking.user_id,
                type="gear_booking_confirmed" if confirmed else "gear_booking_cancelled",
                title="Бронювання підтверджено" if confirmed else "Бронювання скасовано",
                body=f"«{gear.name}», {format_local(booking.period.lower)}",
                link=f"/clubs/{gear.club_id}",
            )
        )
    db.commit()
    return _describe(db, [booking])[0]
