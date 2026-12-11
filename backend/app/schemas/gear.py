from datetime import datetime, timedelta
from typing import Annotated, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, StringConstraints, model_validator

from app.models.enums import BookingStatus

GearName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
GearSpec = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]

MAX_BOOKING = timedelta(days=7)


class GearIn(BaseModel):
    name: GearName
    spec: GearSpec | None = None
    is_active: bool = True


class GearOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    club_id: int
    name: str
    spec: str | None
    is_active: bool


class BookingIn(BaseModel):
    """A half-open interval [starts_at, ends_at) (F14)."""

    starts_at: AwareDatetime
    ends_at: AwareDatetime

    @model_validator(mode="after")
    def _valid_interval(self) -> Self:
        if self.ends_at <= self.starts_at:
            raise ValueError("ends_at must be later than starts_at")
        if self.ends_at - self.starts_at > MAX_BOOKING:
            raise ValueError("a booking cannot be longer than 7 days")
        return self


class BookingStatusChange(BaseModel):
    status: BookingStatus


class BookingOut(BaseModel):
    id: int
    gear_id: int
    user_id: int
    display_name: str
    starts_at: datetime
    ends_at: datetime
    status: BookingStatus
    created_at: datetime
