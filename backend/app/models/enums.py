import enum

from sqlalchemy import Enum


class UserRole(enum.StrEnum):
    observer = "observer"
    admin = "admin"


class ImportStatus(enum.StrEnum):
    ok = "ok"
    error = "error"
    skipped = "skipped"


class ClubRole(enum.StrEnum):
    member = "member"
    organizer = "organizer"


class MembershipStatus(enum.StrEnum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class EventStatus(enum.StrEnum):
    planned = "planned"
    cancelled = "cancelled"
    finished = "finished"


class RegistrationStatus(enum.StrEnum):
    registered = "registered"
    waitlisted = "waitlisted"
    cancelled = "cancelled"
    attended = "attended"
    no_show = "no_show"


class BookingStatus(enum.StrEnum):
    requested = "requested"
    confirmed = "confirmed"
    returned = "returned"
    cancelled = "cancelled"


class ObservationVisibility(enum.StrEnum):
    private = "private"
    public = "public"


class ModerationStatus(enum.StrEnum):
    none = "none"
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


def pg_enum(cls: type[enum.StrEnum], name: str) -> Enum:
    """Native PostgreSQL enum that stores the member values (lower-case strings)."""
    return Enum(cls, name=name, values_callable=lambda e: [m.value for m in e])
