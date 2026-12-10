"""Clubs and membership requests (SPEC §3 М5, §6 `clubs`, `club_members`)."""

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.models import Club, ClubMember, Notification, User
from app.models.enums import ClubRole, MembershipStatus
from app.schemas.clubs import ClubIn, ClubOut, MemberOut, MembershipOut


def get_club(db: Session, club_id: int) -> Club:
    club = db.get(Club, club_id)
    if club is None:
        raise ApiError(404, "club_not_found", "Клуб не знайдено")
    return club


def describe(db: Session, clubs: list[Club], user: User | None) -> list[ClubOut]:
    """Add the member count and the caller's own membership to each club."""
    ids = [club.id for club in clubs]
    counts: dict[int, int] = dict(
        db.execute(
            select(ClubMember.club_id, func.count())
            .where(ClubMember.club_id.in_(ids), ClubMember.status == MembershipStatus.approved)
            .group_by(ClubMember.club_id)
        ).all()
    )
    mine: dict[int, ClubMember] = {}
    if user is not None:
        rows = db.scalars(
            select(ClubMember).where(ClubMember.club_id.in_(ids), ClubMember.user_id == user.id)
        )
        mine = {row.club_id: row for row in rows}
    return [
        ClubOut(
            id=club.id,
            name=club.name,
            city=club.city,
            description=club.description,
            created_at=club.created_at,
            member_count=counts.get(club.id, 0),
            my_membership=MembershipOut(club_role=m.club_role, status=m.status)
            if (m := mine.get(club.id))
            else None,
        )
        for club in clubs
    ]


def list_clubs(db: Session, user: User | None) -> list[ClubOut]:
    return describe(db, list(db.scalars(select(Club).order_by(Club.name))), user)


def _commit_unique_name(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, "club_name_taken", "Клуб з такою назвою вже існує") from exc


def create_club(db: Session, data: ClubIn, user: User) -> Club:
    """Create a club; its creator becomes the organizer (SPEC §2)."""
    club = Club(created_by=user.id, **data.model_dump())
    db.add(club)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, "club_name_taken", "Клуб з такою назвою вже існує") from exc
    db.add(
        ClubMember(
            club_id=club.id,
            user_id=user.id,
            club_role=ClubRole.organizer,
            status=MembershipStatus.approved,
        )
    )
    db.commit()
    return club


def update_club(db: Session, club_id: int, data: ClubIn) -> Club:
    club = get_club(db, club_id)
    for field, value in data.model_dump().items():
        setattr(club, field, value)
    _commit_unique_name(db)
    return club


def delete_club(db: Session, club_id: int) -> None:
    db.delete(get_club(db, club_id))  # members, events and gear cascade in the database
    db.commit()


def request_to_join(db: Session, club_id: int, user: User) -> ClubMember:
    """File a membership request; a rejected user may ask again."""
    get_club(db, club_id)
    member = db.get(ClubMember, (club_id, user.id), with_for_update=True)
    if member is None:
        member = ClubMember(club_id=club_id, user_id=user.id, status=MembershipStatus.pending)
        db.add(member)
    elif member.status == MembershipStatus.rejected:
        member.status = MembershipStatus.pending
        member.joined_at = func.now()
    elif member.status == MembershipStatus.pending:
        raise ApiError(409, "request_pending", "Заявку вже подано")
    else:
        raise ApiError(409, "already_member", "Ви вже учасник клубу")
    try:
        db.commit()
    except IntegrityError as exc:  # two simultaneous first requests
        db.rollback()
        raise ApiError(409, "request_pending", "Заявку вже подано") from exc
    return member


def list_members(
    db: Session, club_id: int, status: MembershipStatus | None = None
) -> list[MemberOut]:
    query = (
        select(ClubMember, User.display_name)
        .join(User, User.id == ClubMember.user_id)
        .where(ClubMember.club_id == club_id)
        .order_by(ClubMember.joined_at, ClubMember.user_id)
    )
    if status is not None:
        query = query.where(ClubMember.status == status)
    return [_member_out(member, name) for member, name in db.execute(query)]


def _member_out(member: ClubMember, display_name: str) -> MemberOut:
    return MemberOut(
        user_id=member.user_id,
        display_name=display_name,
        club_role=member.club_role,
        status=member.status,
        joined_at=member.joined_at,
    )


def decide_request(db: Session, club_id: int, user_id: int, status: MembershipStatus) -> MemberOut:
    """Approve or reject a pending request and notify the applicant."""
    club = get_club(db, club_id)
    # The row lock keeps two organizers from deciding (and notifying) twice.
    member = db.get(ClubMember, (club_id, user_id), with_for_update=True)
    if member is None:
        raise ApiError(404, "request_not_found", "Заявку не знайдено")
    if member.status != MembershipStatus.pending:
        raise ApiError(409, "request_decided", "Заявку вже розглянуто")
    member.status = status
    approved = status == MembershipStatus.approved
    if approved:
        member.joined_at = func.now()
    db.add(
        Notification(
            user_id=user_id,
            type="club_join_approved" if approved else "club_join_rejected",
            title="Заявку в клуб прийнято" if approved else "Заявку в клуб відхилено",
            body=f"Клуб «{club.name}»",
            link=f"/clubs/{club.id}",
        )
    )
    db.commit()
    return _member_out(member, db.get_one(User, user_id).display_name)
