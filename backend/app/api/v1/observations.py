"""Observation journal and public feed (SPEC §3 М7, §7 «Журнал»)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, UploadFile, status
from fastapi.responses import FileResponse

from app.api.deps import CurrentUser, DbSession, optional_user
from app.core.errors import ApiError
from app.models import User
from app.schemas.observations import ObservationIn, ObservationOut, PublicObservationPage
from app.services import observations, photos

router = APIRouter(prefix="/observations", tags=["observations"])

OptionalUser = Annotated[User | None, Depends(optional_user)]


@router.get("/public")
def public_feed(db: DbSession, page: Annotated[int, Query(ge=1)] = 1) -> PublicObservationPage:
    """Approved public records, newest first; open to guests."""
    items, total = observations.list_public(db, page)
    return PublicObservationPage(
        items=items, total=total, page=page, page_size=observations.PAGE_SIZE
    )


@router.get("")
def list_observations(db: DbSession, user: CurrentUser) -> list[ObservationOut]:
    return observations.list_own(db, user)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_observation(data: ObservationIn, db: DbSession, user: CurrentUser) -> ObservationOut:
    return observations.create(db, data, user)


@router.get("/{observation_id}")
def get_observation(observation_id: int, db: DbSession, user: CurrentUser) -> ObservationOut:
    return observations.get_own(db, observation_id, user)


@router.put("/{observation_id}")
def update_observation(
    observation_id: int, data: ObservationIn, db: DbSession, user: CurrentUser
) -> ObservationOut:
    return observations.update(db, observation_id, data, user)


@router.delete("/{observation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_observation(observation_id: int, db: DbSession, user: CurrentUser) -> None:
    observations.delete(db, observation_id, user)


@router.post("/{observation_id}/photos", status_code=status.HTTP_201_CREATED)
def upload_photo(
    observation_id: int, file: UploadFile, db: DbSession, user: CurrentUser
) -> ObservationOut:
    """One photo per request, in the multipart field `file`."""
    # One byte over the limit is enough for the service to reject the file.
    return observations.add_photo(db, observation_id, file.file.read(photos.MAX_BYTES + 1), user)


@router.get("/{observation_id}/photos/{photo_id}", response_class=FileResponse)
def get_photo(
    observation_id: int, photo_id: int, db: DbSession, user: OptionalUser
) -> FileResponse:
    """The image itself. Served by the API, not as static files, to enforce visibility."""
    photo = observations.visible_photo(db, observation_id, photo_id, user)
    path = photos.media_path(photo.file_path)
    if not path.is_file():
        raise ApiError(404, "photo_not_found", "Фото не знайдено")
    return FileResponse(
        path,
        media_type=photo.mime,
        headers={"Cache-Control": "private, no-cache", "X-Content-Type-Options": "nosniff"},
    )


@router.delete("/{observation_id}/photos/{photo_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_photo(observation_id: int, photo_id: int, db: DbSession, user: CurrentUser) -> None:
    observations.delete_photo(db, observation_id, photo_id, user)
