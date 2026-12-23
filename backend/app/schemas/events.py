from datetime import date, datetime
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, BaseModel, Field, StringConstraints, model_validator

from app.models.enums import EventStatus, RegistrationStatus

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
PlaceName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)]


class EventIn(BaseModel):
    title: Title
    description: Description | None = None
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    place_name: PlaceName
    lat: Annotated[float, Field(ge=-90, le=90)]
    lon: Annotated[float, Field(ge=-180, le=180)]
    capacity: Annotated[int, Field(ge=1, le=1000)]

    @model_validator(mode="after")
    def _ends_after_start(self) -> Self:
        if self.ends_at <= self.starts_at:
            raise ValueError("ends_at must be later than starts_at")
        return self


class EventUpdate(EventIn):
    status: EventStatus = EventStatus.planned


class SuggestedNight(BaseModel):
    """One candidate night for an event (F15)."""

    date: date  # evening
    starts_at: datetime  # event window of that night, UTC
    ends_at: datetime
    q: float  # night quality F13
    weather_share: float  # share of the dark time covered by the forecast
    bright_passes: int  # P: visible passes brighter than 3.0 mag within the window
    score: float


class MyRegistration(BaseModel):
    status: RegistrationStatus
    waitlist_position: int | None  # 1-based, only while waitlisted


class EventOut(BaseModel):
    id: int
    club_id: int
    club_name: str
    organizer_name: str  # the organizer who created the event
    title: str
    description: str | None
    starts_at: datetime
    ends_at: datetime
    place_name: str
    lat: float
    lon: float
    capacity: int
    status: EventStatus
    taken: int  # seats held: registered, attended or no_show
    waitlisted: int
    my_registration: MyRegistration | None  # null for guests and non-registered users


class RegistrationOut(BaseModel):
    user_id: int
    display_name: str
    status: RegistrationStatus
    created_at: datetime  # place in the waitlist queue (FIFO)


class AttendanceMark(BaseModel):
    user_id: int
    status: Literal[RegistrationStatus.attended, RegistrationStatus.no_show]
