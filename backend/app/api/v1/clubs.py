"""Clubs: public catalogue, management by organizers, join requests (SPEC §3 М5)."""

from datetime import date, time
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import CurrentUser, DbSession, optional_user, require_club_organizer
from app.core.errors import ApiError
from app.models import User
from app.models.enums import MembershipStatus
from app.schemas.clubs import ClubIn, ClubOut, MemberOut, MembershipDecision, MembershipOut
from app.schemas.events import SuggestedNight
from app.services import clubs, suggest

router = APIRouter(prefix="/clubs", tags=["clubs"])

OptionalUser = Annotated[User | None, Depends(optional_user)]
Organizer = Annotated[User, Depends(require_club_organizer)]


@router.get("")
def list_clubs(db: DbSession, user: OptionalUser) -> list[ClubOut]:
    return clubs.list_clubs(db, user)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_club(data: ClubIn, db: DbSession, user: CurrentUser) -> ClubOut:
    return clubs.describe(db, [clubs.create_club(db, data, user)], user)[0]


@router.get("/{club_id}")
def get_club(club_id: int, db: DbSession, user: OptionalUser) -> ClubOut:
    return clubs.describe(db, [clubs.get_club(db, club_id)], user)[0]


@router.put("/{club_id}")
def update_club(club_id: int, data: ClubIn, db: DbSession, user: Organizer) -> ClubOut:
    return clubs.describe(db, [clubs.update_club(db, club_id, data)], user)[0]


@router.delete("/{club_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_club(club_id: int, db: DbSession, _: Organizer) -> None:
    clubs.delete_club(db, club_id)


@router.post("/{club_id}/join", status_code=status.HTTP_201_CREATED)
def join_club(club_id: int, db: DbSession, user: CurrentUser) -> MembershipOut:
    member = clubs.request_to_join(db, club_id, user)
    return MembershipOut(club_role=member.club_role, status=member.status)


@router.get("/{club_id}/members")
def list_members(
    club_id: int, db: DbSession, _: Organizer, status: MembershipStatus | None = None
) -> list[MemberOut]:
    return clubs.list_members(db, club_id, status)


@router.patch("/{club_id}/members/{user_id}")
def decide_request(
    club_id: int, user_id: int, data: MembershipDecision, db: DbSession, _: Organizer
) -> MemberOut:
    return clubs.decide_request(db, club_id, user_id, data.status)


@router.get("/{club_id}/suggest-dates")
def suggest_dates(
    db: DbSession,
    user: Organizer,
    first: Annotated[date, Query(alias="from")],
    last: Annotated[date, Query(alias="to")],
    lat: Annotated[float, Query(ge=-90, le=90)],
    lon: Annotated[float, Query(ge=-180, le=180)],
    start: time = time(20),
    end: time = time(23),
) -> list[SuggestedNight]:
    """Nights of [from, to] ranked for an event at the point (F15), best first.

    `start`/`end` are the Kyiv wall-clock hours of the event. Nights that already started or lie
    beyond the 7-day forecast are left out.
    """
    if last < first:
        raise ApiError(422, "bad_date_range", "Кінець діапазону раніше за початок")
    # Aware times would contradict the Kyiv wall clock.
    start, end = start.replace(tzinfo=None), end.replace(tzinfo=None)
    return suggest.suggest_dates(db, user.id, lat, lon, first, last, start, end)
