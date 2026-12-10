from typing import Annotated

from fastapi import Cookie, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.security import COOKIE_NAME, decode_access_token
from app.db import get_db
from app.models import ClubMember, Event, User
from app.models.enums import ClubRole, MembershipStatus, UserRole

DbSession = Annotated[Session, Depends(get_db)]


def optional_user(
    db: DbSession,
    access_token: Annotated[str | None, Cookie(alias=COOKIE_NAME)] = None,
) -> User | None:
    """The signed-in user, or None for a guest. Blocked users are rejected."""
    if not access_token:
        return None
    user_id = decode_access_token(access_token)
    user = db.get(User, user_id) if user_id is not None else None
    if user is None:
        return None
    if user.is_blocked:
        raise ApiError(403, "user_blocked", "Обліковий запис заблоковано")
    return user


def current_user(user: Annotated[User | None, Depends(optional_user)]) -> User:
    if user is None:
        raise ApiError(401, "not_authenticated", "Потрібно увійти")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def require_admin(user: CurrentUser) -> User:
    if user.role != UserRole.admin:
        raise ApiError(403, "forbidden", "Потрібні права адміністратора")
    return user


def is_club_organizer(db: Session, club_id: int, user_id: int) -> bool:
    return (
        db.scalar(
            select(ClubMember.user_id).where(
                ClubMember.club_id == club_id,
                ClubMember.user_id == user_id,
                ClubMember.club_role == ClubRole.organizer,
                ClubMember.status == MembershipStatus.approved,
            )
        )
        is not None
    )


def require_club_organizer(club_id: int, user: CurrentUser, db: DbSession) -> User:
    """Allow only an approved organizer of the club given by the `club_id` path parameter."""
    if not is_club_organizer(db, club_id, user.id):
        raise ApiError(403, "forbidden", "Потрібні права організатора клубу")
    return user


def require_event_organizer(event_id: int, user: CurrentUser, db: DbSession) -> User:
    """Allow only an organizer of the club that holds the `event_id` event."""
    club_id = db.scalar(select(Event.club_id).where(Event.id == event_id))
    if club_id is None:
        raise ApiError(404, "event_not_found", "Подію не знайдено")
    if not is_club_organizer(db, club_id, user.id):
        raise ApiError(403, "forbidden", "Потрібні права організатора клубу")
    return user
