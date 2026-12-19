"""In-app notifications of the signed-in user (SPEC §3 М9)."""

from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.models import Notification, User

LIST_LIMIT = 50


def list_notifications(db: Session, user: User, unread: bool) -> list[Notification]:
    query = select(Notification).where(Notification.user_id == user.id)
    if unread:
        query = query.where(Notification.read_at.is_(None))
    query = query.order_by(Notification.created_at.desc(), Notification.id.desc())
    return list(db.scalars(query.limit(LIST_LIMIT)))


def mark_read(db: Session, user: User, notification_id: int) -> Notification:
    notification = db.get(Notification, notification_id)
    # Someone else's notification looks the same as a missing one.
    if notification is None or notification.user_id != user.id:
        raise ApiError(404, "notification_not_found", "Сповіщення не знайдено")
    if notification.read_at is None:
        notification.read_at = datetime.now(UTC)
        db.commit()
    return notification


def mark_all_read(db: Session, user: User) -> int:
    """Marks every unread notification of the user as read; returns how many changed."""
    result = db.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
        .values(read_at=datetime.now(UTC))
    )
    db.commit()
    return result.rowcount
