"""Observation journal (SPEC §3 М7).

A record is `private` (the author only) or `public`; a public one enters the feed only
after an administrator approves it. Whatever was not yet seen by a moderator sends the
record back to `pending`: an edit of its fields or a new photo.
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.models import (
    Location,
    Notification,
    Observation,
    ObservationPhoto,
    Satellite,
    User,
)
from app.models.enums import ModerationStatus, ObservationVisibility, UserRole
from app.schemas.observations import (
    ModerationIn,
    ObservationIn,
    ObservationOut,
    PhotoOut,
    PublicObservationOut,
)
from app.services import photos

MAX_PHOTOS = 3
PAGE_SIZE = 20

PUBLISHED = (
    Observation.visibility == ObservationVisibility.public,
    Observation.moderation_status == ModerationStatus.approved,
)


def _not_found() -> ApiError:
    return ApiError(404, "observation_not_found", "Запис не знайдено")


def _own(db: Session, observation_id: int, user: User, lock: bool = False) -> Observation:
    observation = db.get(Observation, observation_id, with_for_update=lock, populate_existing=lock)
    if observation is None or observation.user_id != user.id:
        raise _not_found()  # someone else's record looks the same as a missing one
    return observation


def _resubmit(observation: Observation) -> None:
    """Reset moderation: public records wait in the queue, private ones are outside it."""
    public = observation.visibility == ObservationVisibility.public
    observation.moderation_status = ModerationStatus.pending if public else ModerationStatus.none
    observation.moderated_by = None
    observation.moderated_at = None
    observation.reject_reason = None


def describe(db: Session, observations: list[Observation]) -> list[ObservationOut]:
    ids = [o.id for o in observations]
    authors = dict(
        db.execute(
            select(User.id, User.display_name).where(User.id.in_({o.user_id for o in observations}))
        ).all()
    )
    satellites = dict(
        db.execute(
            select(Satellite.norad_id, Satellite.name).where(
                Satellite.norad_id.in_({o.norad_id for o in observations if o.norad_id})
            )
        ).all()
    )
    locations = dict(
        db.execute(
            select(Location.id, Location.name).where(
                Location.id.in_({o.location_id for o in observations if o.location_id})
            )
        ).all()
    )
    by_observation: dict[int, list[PhotoOut]] = {i: [] for i in ids}
    rows = db.scalars(
        select(ObservationPhoto)
        .where(ObservationPhoto.observation_id.in_(ids))
        .order_by(ObservationPhoto.id)
    )
    for photo in rows:
        by_observation[photo.observation_id].append(
            PhotoOut(
                id=photo.id,
                url=f"/api/v1/observations/{photo.observation_id}/photos/{photo.id}",
                width=photo.width,
                height=photo.height,
            )
        )
    return [
        ObservationOut(
            id=o.id,
            author=authors[o.user_id],
            norad_id=o.norad_id,
            satellite_name=satellites.get(o.norad_id),
            object_text=o.object_text,
            observed_at=o.observed_at,
            location_id=o.location_id,
            location_name=locations.get(o.location_id),
            rating=o.rating,
            notes=o.notes,
            visibility=o.visibility,
            moderation_status=o.moderation_status,
            reject_reason=o.reject_reason,
            photos=by_observation[o.id],
        )
        for o in observations
    ]


def list_own(db: Session, user: User) -> list[ObservationOut]:
    rows = db.scalars(
        select(Observation)
        .where(Observation.user_id == user.id)
        .order_by(Observation.observed_at.desc(), Observation.id.desc())
    )
    return describe(db, list(rows))


def get_own(db: Session, observation_id: int, user: User) -> ObservationOut:
    return describe(db, [_own(db, observation_id, user)])[0]


def list_public(db: Session, page: int) -> tuple[list[PublicObservationOut], int]:
    total = db.scalar(select(func.count()).select_from(Observation).where(*PUBLISHED)) or 0
    rows = db.scalars(
        select(Observation)
        .where(*PUBLISHED)
        .order_by(Observation.observed_at.desc(), Observation.id.desc())
        .offset((page - 1) * PAGE_SIZE)
        .limit(PAGE_SIZE)
    )
    items = [PublicObservationOut.model_validate(o.model_dump()) for o in describe(db, list(rows))]
    return items, total


def moderation_queue(db: Session) -> list[ObservationOut]:
    """Public records waiting for a decision, oldest first."""
    rows = db.scalars(
        select(Observation)
        .where(
            Observation.visibility == ObservationVisibility.public,
            Observation.moderation_status == ModerationStatus.pending,
        )
        .order_by(Observation.id)
    )
    return describe(db, list(rows))


def moderate(
    db: Session, observation_id: int, data: ModerationIn, moderator: User
) -> ObservationOut:
    """Approve or reject a pending record and notify its author."""
    # The row lock keeps two moderators from deciding (and notifying) twice.
    observation = db.get(Observation, observation_id, with_for_update=True, populate_existing=True)
    if observation is None or observation.visibility != ObservationVisibility.public:
        raise _not_found()  # private records are none of the moderator's business
    if observation.moderation_status != ModerationStatus.pending:
        raise ApiError(409, "already_moderated", "Запис уже розглянуто")

    approved = data.decision == ModerationStatus.approved
    observation.moderation_status = data.decision
    observation.moderated_by = moderator.id
    observation.moderated_at = func.now()
    observation.reject_reason = None if approved else data.reason

    result = describe(db, [observation])[0]
    name = result.satellite_name or result.object_text
    db.add(
        Notification(
            user_id=observation.user_id,
            type="observation_approved" if approved else "observation_rejected",
            title="Спостереження опубліковано" if approved else "Спостереження відхилено",
            body=f"«{name}»" if approved else f"«{name}». Причина: {data.reason}",
            link="/journal",
        )
    )
    db.commit()
    return result


def _check_references(db: Session, data: ObservationIn, user: User) -> None:
    if data.norad_id is not None and db.get(Satellite, data.norad_id) is None:
        raise ApiError(422, "satellite_not_found", "Такого супутника немає в каталозі")
    if data.location_id is not None:
        location = db.get(Location, data.location_id)
        if location is None or location.user_id != user.id:
            raise ApiError(422, "location_not_found", "Локацію не знайдено")


def create(db: Session, data: ObservationIn, user: User) -> ObservationOut:
    _check_references(db, data, user)
    observation = Observation(user_id=user.id, **data.model_dump())
    _resubmit(observation)
    db.add(observation)
    db.commit()
    return describe(db, [observation])[0]


def update(db: Session, observation_id: int, data: ObservationIn, user: User) -> ObservationOut:
    observation = _own(db, observation_id, user, lock=True)
    _check_references(db, data, user)
    changes = {k: v for k, v in data.model_dump().items() if getattr(observation, k) != v}
    for field, value in changes.items():
        setattr(observation, field, value)
    if changes:
        _resubmit(observation)
    db.commit()
    return describe(db, [observation])[0]


def delete(db: Session, observation_id: int, user: User) -> None:
    observation = _own(db, observation_id, user, lock=True)
    files = list(
        db.scalars(
            select(ObservationPhoto.file_path).where(
                ObservationPhoto.observation_id == observation_id
            )
        )
    )
    db.delete(observation)  # photo rows cascade in the database
    db.commit()
    photos.remove(files)  # only after the commit: a rollback must not lose files


def add_photo(db: Session, observation_id: int, data: bytes, user: User) -> ObservationOut:
    # The row lock makes parallel uploads count each other against the limit.
    observation = _own(db, observation_id, user, lock=True)
    count = db.scalar(
        select(func.count())
        .select_from(ObservationPhoto)
        .where(ObservationPhoto.observation_id == observation_id)
    )
    if count >= MAX_PHOTOS:
        raise ApiError(409, "too_many_photos", f"Не більше {MAX_PHOTOS} фото на запис")
    stored = photos.store(data)
    try:
        db.add(
            ObservationPhoto(
                observation_id=observation_id,
                file_path=stored.file_name,
                mime=stored.mime,
                size_bytes=stored.size_bytes,
                width=stored.width,
                height=stored.height,
            )
        )
        _resubmit(observation)
        db.commit()
    except Exception:
        photos.remove([stored.file_name])
        raise
    return describe(db, [observation])[0]


def delete_photo(db: Session, observation_id: int, photo_id: int, user: User) -> None:
    _own(db, observation_id, user, lock=True)
    photo = db.get(ObservationPhoto, photo_id)
    if photo is None or photo.observation_id != observation_id:
        raise ApiError(404, "photo_not_found", "Фото не знайдено")
    file_name = photo.file_path
    db.delete(photo)
    db.commit()
    photos.remove([file_name])


def visible_photo(
    db: Session, observation_id: int, photo_id: int, user: User | None
) -> ObservationPhoto:
    """The photo, if this viewer may see it: the author always; others only public records,
    and before approval only an administrator (the moderator)."""
    photo = db.get(ObservationPhoto, photo_id)
    if photo is None or photo.observation_id != observation_id:
        raise _not_found()
    observation = db.get_one(Observation, observation_id)
    if user is not None and observation.user_id == user.id:
        return photo
    public = observation.visibility == ObservationVisibility.public
    approved = observation.moderation_status == ModerationStatus.approved
    admin = user is not None and user.role == UserRole.admin
    if public and (approved or admin):
        return photo
    raise _not_found()
