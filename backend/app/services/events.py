"""Club events, registration and the FIFO waitlist (SPEC §3 М5, §5 «Лист очікування»).

Every change that depends on the seat count runs in one transaction that first takes
`SELECT … FROM events WHERE id = :id FOR UPDATE`. Concurrent registrations, cancellations
and capacity edits of one event are thus serialised, which keeps the invariant
count(seats held) ≤ capacity.
"""

from datetime import UTC, datetime

from sqlalchemy import func, select, tuple_
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.models import Club, ClubMember, Event, EventRegistration, Notification, User
from app.models.enums import EventStatus, MembershipStatus, RegistrationStatus
from app.schemas.events import (
    AttendanceMark,
    EventIn,
    EventOut,
    EventUpdate,
    MyRegistration,
    RegistrationOut,
)
from app.services import ical

# Statuses that hold a seat: attendance marks keep the seat of a registered user.
SEAT_HOLDING = (
    RegistrationStatus.registered,
    RegistrationStatus.attended,
    RegistrationStatus.no_show,
)
ACTIVE = (*SEAT_HOLDING, RegistrationStatus.waitlisted)


def _now() -> datetime:
    return datetime.now(UTC)


def get_event(db: Session, event_id: int, club_id: int | None = None) -> Event:
    event = db.get(Event, event_id)
    if event is None or (club_id is not None and event.club_id != club_id):
        raise ApiError(404, "event_not_found", "Подію не знайдено")
    return event


def _lock_event(db: Session, event_id: int) -> Event:
    """Lock the event row until commit; reload it so the capacity is current."""
    event = db.scalar(
        select(Event)
        .where(Event.id == event_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if event is None:
        raise ApiError(404, "event_not_found", "Подію не знайдено")
    return event


def _seats_taken(db: Session, event_id: int) -> int:
    return db.scalar(
        select(func.count()).where(
            EventRegistration.event_id == event_id, EventRegistration.status.in_(SEAT_HOLDING)
        )
    )


def _is_open(event: Event) -> bool:
    return event.status == EventStatus.planned and event.starts_at > _now()


def _waitlist_position(db: Session, reg: EventRegistration) -> int:
    ahead = db.scalar(
        select(func.count()).where(
            EventRegistration.event_id == reg.event_id,
            EventRegistration.status == RegistrationStatus.waitlisted,
            tuple_(EventRegistration.created_at, EventRegistration.id)
            < tuple_(reg.created_at, reg.id),
        )
    )
    return ahead + 1


def my_registration(db: Session, reg: EventRegistration) -> MyRegistration:
    waitlisted = reg.status == RegistrationStatus.waitlisted
    return MyRegistration(
        status=reg.status, waitlist_position=_waitlist_position(db, reg) if waitlisted else None
    )


def describe(db: Session, events: list[Event], user: User | None) -> list[EventOut]:
    """Add club and organizer names, seat and waitlist counts and the caller's registration."""
    ids = [event.id for event in events]
    counts: dict[tuple[int, RegistrationStatus], int] = {
        (event_id, status): n
        for event_id, status, n in db.execute(
            select(EventRegistration.event_id, EventRegistration.status, func.count())
            .where(EventRegistration.event_id.in_(ids))
            .group_by(EventRegistration.event_id, EventRegistration.status)
        )
    }
    club_names: dict[int, str] = {
        club_id: name
        for club_id, name in db.execute(
            select(Club.id, Club.name).where(Club.id.in_({e.club_id for e in events}))
        )
    }
    creator_names: dict[int, str] = {
        user_id: name
        for user_id, name in db.execute(
            select(User.id, User.display_name).where(User.id.in_({e.created_by for e in events}))
        )
    }
    mine: dict[int, EventRegistration] = {}
    if user is not None:
        rows = db.scalars(
            select(EventRegistration).where(
                EventRegistration.event_id.in_(ids), EventRegistration.user_id == user.id
            )
        )
        mine = {row.event_id: row for row in rows}
    return [
        EventOut(
            id=event.id,
            club_id=event.club_id,
            club_name=club_names[event.club_id],
            organizer_name=creator_names[event.created_by],
            title=event.title,
            description=event.description,
            starts_at=event.starts_at,
            ends_at=event.ends_at,
            place_name=event.place_name,
            lat=float(event.lat),
            lon=float(event.lon),
            capacity=event.capacity,
            status=event.status,
            taken=sum(counts.get((event.id, s), 0) for s in SEAT_HOLDING),
            waitlisted=counts.get((event.id, RegistrationStatus.waitlisted), 0),
            my_registration=my_registration(db, reg)
            if (reg := mine.get(event.id)) and reg.status != RegistrationStatus.cancelled
            else None,
        )
        for event in events
    ]


def list_events(db: Session, club_id: int) -> list[Event]:
    if db.get(Club, club_id) is None:
        raise ApiError(404, "club_not_found", "Клуб не знайдено")
    return list(
        db.scalars(
            select(Event).where(Event.club_id == club_id).order_by(Event.starts_at, Event.id)
        )
    )


def create_event(db: Session, club_id: int, data: EventIn, user: User) -> Event:
    event = Event(club_id=club_id, created_by=user.id, **data.model_dump())
    db.add(event)
    db.commit()
    return event


def update_event(db: Session, club_id: int, event_id: int, data: EventUpdate) -> Event:
    """Edit an event; a capacity change keeps the invariant and fills new seats from the queue."""
    get_event(db, event_id, club_id)
    event = _lock_event(db, event_id)
    if data.capacity < _seats_taken(db, event_id):
        raise ApiError(
            409, "capacity_below_taken", "Місткість менша за кількість уже записаних учасників"
        )
    for field, value in data.model_dump().items():
        setattr(event, field, value)
    if _is_open(event):
        _promote_from_waitlist(db, event)
    db.commit()
    return event


def delete_event(db: Session, club_id: int, event_id: int) -> None:
    db.delete(get_event(db, event_id, club_id))  # registrations cascade in the database
    db.commit()


def _is_approved_member(db: Session, club_id: int, user_id: int) -> bool:
    member = db.get(ClubMember, (club_id, user_id))
    return member is not None and member.status == MembershipStatus.approved


def register(db: Session, event_id: int, user: User) -> EventRegistration:
    """Take a free seat or, when the event is full, join the end of the waitlist."""
    event = _lock_event(db, event_id)
    if not _is_open(event):
        raise ApiError(409, "registration_closed", "Запис на цю подію закрито")
    if not _is_approved_member(db, event.club_id, user.id):
        raise ApiError(403, "not_club_member", "Записатися можуть лише учасники клубу")
    reg = db.scalar(
        select(EventRegistration).where(
            EventRegistration.event_id == event_id, EventRegistration.user_id == user.id
        )
    )
    if reg is not None and reg.status in ACTIVE:
        raise ApiError(409, "already_registered", "Ви вже записані на подію")

    full = _seats_taken(db, event_id) >= event.capacity
    status = RegistrationStatus.waitlisted if full else RegistrationStatus.registered
    if reg is None:
        reg = EventRegistration(event_id=event_id, user_id=user.id)
        db.add(reg)
    reg.status = status
    # The wall-clock time, not the transaction start: the queue follows the lock order.
    reg.created_at = func.clock_timestamp()
    db.commit()
    return reg


def cancel_registration(db: Session, event_id: int, user: User) -> None:
    """Cancel the caller's registration; a freed seat goes to the head of the waitlist."""
    event = _lock_event(db, event_id)
    reg = db.scalar(
        select(EventRegistration)
        .where(EventRegistration.event_id == event_id, EventRegistration.user_id == user.id)
        .with_for_update()
    )
    if reg is None or reg.status not in (
        RegistrationStatus.registered,
        RegistrationStatus.waitlisted,
    ):
        raise ApiError(404, "registration_not_found", "Запису на подію не знайдено")
    if not _is_open(event):
        raise ApiError(409, "registration_closed", "Подія вже почалася або скасована")
    reg.status = RegistrationStatus.cancelled
    _promote_from_waitlist(db, event)
    db.commit()


def _promote_from_waitlist(db: Session, event: Event) -> None:
    """Move the first waitlisted users (FIFO by created_at) into free seats and notify them.

    The caller holds the lock on the event row (`_lock_event`).
    """
    db.flush()  # the session does not autoflush: count the caller's changes too
    free = event.capacity - _seats_taken(db, event.id)
    if free <= 0:
        return
    queue = db.scalars(
        select(EventRegistration)
        .where(
            EventRegistration.event_id == event.id,
            EventRegistration.status == RegistrationStatus.waitlisted,
        )
        .order_by(EventRegistration.created_at, EventRegistration.id)
        .limit(free)
    )
    for reg in queue:
        reg.status = RegistrationStatus.registered
        db.add(
            Notification(
                user_id=reg.user_id,
                type="event_waitlist_promoted",
                title="Вас переведено з листа очікування",
                body=f"Подія «{event.title}»: для вас звільнилося місце",
                link=f"/events/{event.id}",
            )
        )


def list_registrations(db: Session, event_id: int) -> list[RegistrationOut]:
    rows = db.execute(
        select(EventRegistration, User.display_name)
        .join(User, User.id == EventRegistration.user_id)
        .where(EventRegistration.event_id == event_id)
        .order_by(EventRegistration.created_at, EventRegistration.id)
    )
    return [
        RegistrationOut(
            user_id=reg.user_id, display_name=name, status=reg.status, created_at=reg.created_at
        )
        for reg, name in rows
    ]


def mark_attendance(db: Session, event_id: int, marks: list[AttendanceMark]) -> None:
    """Mark registered users as attended or no-show once the event has started; all or nothing."""
    event = _lock_event(db, event_id)
    if event.status == EventStatus.cancelled:
        raise ApiError(409, "event_cancelled", "Подію скасовано")
    if event.starts_at > _now():
        raise ApiError(409, "event_not_started", "Присутність відмічають після початку події")
    regs = {
        reg.user_id: reg
        for reg in db.scalars(
            select(EventRegistration).where(
                EventRegistration.event_id == event_id,
                EventRegistration.user_id.in_([m.user_id for m in marks]),
                EventRegistration.status.in_(SEAT_HOLDING),
            )
        )
    }
    if any(mark.user_id not in regs for mark in marks):
        raise ApiError(409, "not_registered", "Користувач не записаний на подію")
    for mark in marks:
        regs[mark.user_id].status = mark.status
    db.commit()


def event_calendar(db: Session, event_id: int) -> str:
    """The event as an .ics file (SPEC §3 М11)."""
    event = get_event(db, event_id)
    return ical.build_event(
        uid=f"event-{event.id}@nadnebo",
        start=event.starts_at,
        end=event.ends_at,
        summary=event.title,
        description=event.description,
        location=f"{event.place_name} ({float(event.lat):.5f}, {float(event.lon):.5f})",
    )
