"""Notifications (SPEC §3 М9, §7 «Сповіщення»)."""

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.schemas.notifications import NotificationOut
from app.services import notifications

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
def list_notifications(
    db: DbSession, user: CurrentUser, unread: bool = False
) -> list[NotificationOut]:
    return notifications.list_notifications(db, user, unread)


# Declared before the parametrised route so the path is never read as an id.
@router.post("/read-all")
def mark_all_read(db: DbSession, user: CurrentUser) -> dict[str, int]:
    return {"updated": notifications.mark_all_read(db, user)}


@router.patch("/{notification_id}/read")
def mark_read(notification_id: int, db: DbSession, user: CurrentUser) -> NotificationOut:
    return notifications.mark_read(db, user, notification_id)
