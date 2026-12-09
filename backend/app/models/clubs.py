from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Numeric, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import TSTZRANGE, ExcludeConstraint, Range
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, created_at, id_pk
from app.models.enums import (
    BookingStatus,
    ClubRole,
    EventStatus,
    MembershipStatus,
    RegistrationStatus,
    pg_enum,
)


class Club(Base):
    __tablename__ = "clubs"

    id: Mapped[int] = id_pk()
    name: Mapped[str] = mapped_column(unique=True)
    city: Mapped[str | None]
    description: Mapped[str | None]
    created_by: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    created_at: Mapped[datetime] = created_at()


class ClubMember(Base):
    __tablename__ = "club_members"

    club_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("clubs.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    club_role: Mapped[ClubRole] = mapped_column(
        pg_enum(ClubRole, "club_role"), server_default=ClubRole.member.value
    )
    status: Mapped[MembershipStatus] = mapped_column(
        pg_enum(MembershipStatus, "membership_status"),
        server_default=MembershipStatus.pending.value,
    )
    joined_at: Mapped[datetime] = created_at()


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint("ends_at > starts_at", name="ends_after_starts"),
        CheckConstraint("capacity > 0", name="capacity_positive"),
        CheckConstraint("lat BETWEEN -90 AND 90", name="lat_range"),
        CheckConstraint("lon BETWEEN -180 AND 180", name="lon_range"),
    )

    id: Mapped[int] = id_pk()
    club_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("clubs.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str]
    description: Mapped[str | None]
    starts_at: Mapped[datetime]
    ends_at: Mapped[datetime]
    place_name: Mapped[str]
    lat: Mapped[Decimal] = mapped_column(Numeric(8, 5))
    lon: Mapped[Decimal] = mapped_column(Numeric(8, 5))
    capacity: Mapped[int]
    status: Mapped[EventStatus] = mapped_column(
        pg_enum(EventStatus, "event_status"), server_default=EventStatus.planned.value
    )
    created_by: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))


class EventRegistration(Base):
    __tablename__ = "event_registrations"
    __table_args__ = (UniqueConstraint("event_id", "user_id"),)

    id: Mapped[int] = id_pk()
    event_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("events.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    status: Mapped[RegistrationStatus] = mapped_column(
        pg_enum(RegistrationStatus, "registration_status"),
        server_default=RegistrationStatus.registered.value,
    )
    created_at: Mapped[datetime] = created_at()


class ClubGear(Base):
    __tablename__ = "club_gear"

    id: Mapped[int] = id_pk()
    club_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("clubs.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str]
    spec: Mapped[str | None]
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))


class GearBooking(Base):
    __tablename__ = "gear_bookings"
    __table_args__ = (
        # F14: [s1, e1) and [s2, e2) overlap <=> s1 < e2 and s2 < e1 (`&&` on tstzrange).
        # The database, not only the code, rejects overlapping active bookings.
        ExcludeConstraint(
            ("gear_id", "="),
            ("period", "&&"),
            name="ex_gear_bookings_no_overlap",
            using="gist",
            where=text("status IN ('requested', 'confirmed')"),
        ),
        CheckConstraint(
            "NOT isempty(period) AND NOT lower_inf(period) AND NOT upper_inf(period)",
            name="period_bounded",
        ),
    )

    id: Mapped[int] = id_pk()
    gear_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("club_gear.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    period: Mapped[Range[datetime]] = mapped_column(TSTZRANGE)
    status: Mapped[BookingStatus] = mapped_column(
        pg_enum(BookingStatus, "booking_status"), server_default=BookingStatus.requested.value
    )
    created_at: Mapped[datetime] = created_at()
