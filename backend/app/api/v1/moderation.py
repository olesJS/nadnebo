"""Moderation of public observations (SPEC §3 М7, §7 «Модерація»); administrators only."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import DbSession, require_admin
from app.models import User
from app.schemas.observations import ModerationIn, ObservationOut
from app.services import observations

router = APIRouter(prefix="/moderation", tags=["moderation"], dependencies=[Depends(require_admin)])

Admin = Annotated[User, Depends(require_admin)]


@router.get("/queue")
def queue(db: DbSession) -> list[ObservationOut]:
    return observations.moderation_queue(db)


@router.post("/observations/{observation_id}")
def moderate_observation(
    observation_id: int, data: ModerationIn, db: DbSession, admin: Admin
) -> ObservationOut:
    return observations.moderate(db, observation_id, data, admin)
