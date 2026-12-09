from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Integer, SmallInteger
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, id_pk
from app.models.enums import ModerationStatus, ObservationVisibility, pg_enum


class Observation(Base):
    __tablename__ = "observations"
    __table_args__ = (
        CheckConstraint("rating BETWEEN 1 AND 5", name="rating_range"),
        CheckConstraint("norad_id IS NOT NULL OR object_text IS NOT NULL", name="has_object"),
    )

    id: Mapped[int] = id_pk()
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    norad_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("satellites.norad_id"))
    object_text: Mapped[str | None]
    observed_at: Mapped[datetime]
    location_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("locations.id", ondelete="SET NULL")
    )
    rating: Mapped[int | None] = mapped_column(SmallInteger)
    notes: Mapped[str | None]
    visibility: Mapped[ObservationVisibility] = mapped_column(
        pg_enum(ObservationVisibility, "observation_visibility"),
        server_default=ObservationVisibility.private.value,
    )
    moderation_status: Mapped[ModerationStatus] = mapped_column(
        pg_enum(ModerationStatus, "moderation_status"),
        server_default=ModerationStatus.none.value,
    )
    moderated_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="SET NULL")
    )
    moderated_at: Mapped[datetime | None]
    reject_reason: Mapped[str | None]


class ObservationPhoto(Base):
    __tablename__ = "observation_photos"

    id: Mapped[int] = id_pk()
    observation_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("observations.id", ondelete="CASCADE"), index=True
    )
    file_path: Mapped[str]
    mime: Mapped[str]
    size_bytes: Mapped[int]
    width: Mapped[int]
    height: Mapped[int]
