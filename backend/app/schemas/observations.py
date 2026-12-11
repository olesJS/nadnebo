from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal, Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.models.enums import ModerationStatus, ObservationVisibility

ObjectText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
Notes = Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)]

RejectReason = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]

# Tolerated difference between the browser clock and the server clock.
CLOCK_SKEW = timedelta(minutes=5)


class ObservationIn(BaseModel):
    """A journal record: the object is a catalogue satellite and/or free text."""

    norad_id: int | None = Field(default=None, ge=1, le=999_999_999)
    object_text: ObjectText | None = None
    observed_at: AwareDatetime
    location_id: int | None = None
    rating: int | None = Field(default=None, ge=1, le=5)
    notes: Notes | None = None
    visibility: ObservationVisibility = ObservationVisibility.private

    @field_validator("object_text", "notes")
    @classmethod
    def _blank_is_none(cls, value: str | None) -> str | None:
        return value or None

    @field_validator("observed_at")
    @classmethod
    def _not_in_future(cls, value: datetime) -> datetime:
        if value > datetime.now(UTC) + CLOCK_SKEW:
            raise ValueError("observed_at cannot be in the future")
        return value

    @model_validator(mode="after")
    def _has_object(self) -> Self:
        if self.norad_id is None and self.object_text is None:
            raise ValueError("either norad_id or object_text is required")
        return self


class PhotoOut(BaseModel):
    id: int
    url: str
    width: int
    height: int


class PublicObservationOut(BaseModel):
    """What everyone sees in the feed: no coordinates and no moderation details."""

    id: int
    author: str
    norad_id: int | None
    satellite_name: str | None
    object_text: str | None
    observed_at: datetime
    location_name: str | None
    rating: int | None
    notes: str | None
    photos: list[PhotoOut]


class ObservationOut(PublicObservationOut):
    """The author's own view of a record."""

    location_id: int | None
    visibility: ObservationVisibility
    moderation_status: ModerationStatus
    reject_reason: str | None


class ModerationIn(BaseModel):
    """A moderator's decision; a rejection must say why."""

    decision: Literal[ModerationStatus.approved, ModerationStatus.rejected]
    reason: RejectReason | None = None

    @model_validator(mode="after")
    def _reason_for_rejection(self) -> Self:
        if self.decision == ModerationStatus.rejected and not self.reason:
            raise ValueError("reason is required to reject a record")
        return self


class PublicObservationPage(BaseModel):
    items: list[PublicObservationOut]
    total: int
    page: int
    page_size: int
