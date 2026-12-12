"""Club report download (SPEC §3 М10, §7 «Звіти»)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.api.deps import DbSession, require_club_organizer
from app.models import User
from app.services import reports

router = APIRouter(prefix="/reports", tags=["reports"])

ClubOrganizer = Annotated[User, Depends(require_club_organizer)]


@router.get("/club/{club_id}.xlsx")
def club_report(
    club_id: int,
    db: DbSession,
    _: ClubOrganizer,
    month: Annotated[str, Query(description="YYYY-MM")],
) -> Response:
    content, filename = reports.club_report(db, club_id, month)
    return Response(
        content,
        media_type=reports.MEDIA_TYPE,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
