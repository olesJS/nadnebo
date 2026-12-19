"""Club events, registration with a waitlist, attendance (SPEC §3 М5, §7 «Події»)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import (
    CurrentUser,
    DbSession,
    optional_user,
    require_club_organizer,
    require_event_organizer,
)
from app.models import User
from app.schemas.events import (
    AttendanceMark,
    EventIn,
    EventOut,
    EventUpdate,
    MyRegistration,
    RegistrationOut,
)
from app.services import events

club_events = APIRouter(prefix="/clubs/{club_id}/events", tags=["events"])
router = APIRouter(prefix="/events", tags=["events"])

OptionalUser = Annotated[User | None, Depends(optional_user)]
ClubOrganizer = Annotated[User, Depends(require_club_organizer)]
EventOrganizer = Annotated[User, Depends(require_event_organizer)]


@club_events.get("")
def list_events(club_id: int, db: DbSession, user: OptionalUser) -> list[EventOut]:
    return events.describe(db, events.list_events(db, club_id), user)


@club_events.post("", status_code=status.HTTP_201_CREATED)
def create_event(club_id: int, data: EventIn, db: DbSession, user: ClubOrganizer) -> EventOut:
    return events.describe(db, [events.create_event(db, club_id, data, user)], user)[0]


@club_events.put("/{event_id}")
def update_event(
    club_id: int, event_id: int, data: EventUpdate, db: DbSession, user: ClubOrganizer
) -> EventOut:
    return events.describe(db, [events.update_event(db, club_id, event_id, data)], user)[0]


@club_events.delete("/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_event(club_id: int, event_id: int, db: DbSession, _: ClubOrganizer) -> None:
    events.delete_event(db, club_id, event_id)


@router.get("/{event_id}.ics")
def event_ics(event_id: int, db: DbSession) -> Response:
    return Response(
        events.event_calendar(db, event_id),
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="event-{event_id}.ics"'},
    )


@router.get("/{event_id}")
def get_event(event_id: int, db: DbSession, user: OptionalUser) -> EventOut:
    return events.describe(db, [events.get_event(db, event_id)], user)[0]


@router.post("/{event_id}/register", status_code=status.HTTP_201_CREATED)
def register(event_id: int, db: DbSession, user: CurrentUser) -> MyRegistration:
    return events.my_registration(db, events.register(db, event_id, user))


@router.delete("/{event_id}/register", status_code=status.HTTP_204_NO_CONTENT)
def cancel_registration(event_id: int, db: DbSession, user: CurrentUser) -> None:
    events.cancel_registration(db, event_id, user)


@router.get("/{event_id}/registrations")
def list_registrations(event_id: int, db: DbSession, _: EventOrganizer) -> list[RegistrationOut]:
    return events.list_registrations(db, event_id)


@router.patch("/{event_id}/attendance")
def mark_attendance(
    event_id: int, marks: list[AttendanceMark], db: DbSession, _: EventOrganizer
) -> list[RegistrationOut]:
    events.mark_attendance(db, event_id, marks)
    return events.list_registrations(db, event_id)
