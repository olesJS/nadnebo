from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import seed
from app.config import get_settings
from app.models import (
    Club,
    ClubMember,
    Event,
    EventRegistration,
    GearBooking,
    Observation,
    User,
)
from app.models.enums import (
    MembershipStatus,
    ModerationStatus,
    RegistrationStatus,
    UserRole,
)
from tests.api.test_auth import login

PASSWORD = "demo-pass-123"
NOW = datetime(2026, 12, 12, 10, 0, tzinfo=UTC)


def count(db: Session, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


def test_seed_fills_the_site(db: Session, api: TestClient) -> None:
    seed.seed_demo(db, NOW, PASSWORD)

    club = db.scalar(select(Club).where(Club.name == seed.CLUB_NAME))
    assert club is not None
    assert count(db, Event) == 4
    assert count(db, GearBooking) == 6
    assert (
        db.scalar(
            select(func.count()).where(
                ClubMember.club_id == club.id, ClubMember.status == MembershipStatus.pending
            )
        )
        == 1
    )

    # The small event is full with a waitlist; seats never exceed capacity.
    small = db.scalar(select(Event).where(Event.title.like("Виїзд%")))
    statuses = db.scalars(
        select(EventRegistration.status).where(EventRegistration.event_id == small.id)
    ).all()
    assert statuses.count(RegistrationStatus.registered) == small.capacity
    assert statuses.count(RegistrationStatus.waitlisted) == 2

    # Every observation is marked as demo; the moderation queue is not empty.
    notes = db.scalars(select(Observation.notes)).all()
    assert notes and all("(демо)" in n for n in notes)
    assert (
        db.scalar(
            select(func.count()).where(Observation.moderation_status == ModerationStatus.pending)
        )
        == 1
    )

    # The seeded organizer can sign in and sees the club through the API.
    assert login(api, f"organizer@{seed.DEMO_DOMAIN}", PASSWORD).status_code == 200
    clubs = api.get("/api/v1/clubs").json()
    assert [c["name"] for c in clubs] == [seed.CLUB_NAME]


def test_seed_events_use_kyiv_wall_time(db: Session) -> None:
    seed.seed_demo(db, NOW, PASSWORD)
    starts = db.scalars(select(Event.starts_at)).all()
    # Evening in Kyiv is 17:00–20:00 UTC in winter and 16:00–19:00 UTC in summer.
    assert all(s.tzinfo is not None for s in starts)
    assert {s.astimezone(seed.KYIV).hour for s in starts} == {19, 20, 21, 22}


def test_seed_bookings_fill_whole_timeline_slots(db: Session) -> None:
    seed.seed_demo(db, NOW, PASSWORD)
    periods = db.scalars(select(GearBooking.period)).all()
    for period in periods:
        for bound in (period.lower, period.upper):
            local = bound.astimezone(seed.KYIV)
            assert (local.minute % 30, local.second, local.microsecond) == (0, 0, 0)
    # The confirmed Dobson booking covers the evening of the first event.
    first = db.scalar(select(Event).order_by(Event.starts_at).where(Event.starts_at > NOW))
    assert any(p.lower == first.starts_at and p.upper == first.ends_at for p in periods)


def test_ensure_admin_creates_then_promotes(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ADMIN_EMAIL", "boss@example.com")
    monkeypatch.setenv("ADMIN_PASSWORD", "long-enough-pass")
    get_settings.cache_clear()
    try:
        assert seed.ensure_admin(db) == "created"
        assert seed.ensure_admin(db) == "exists"
        user = db.scalar(select(User).where(User.email == "boss@example.com"))
        user.role = UserRole.observer
        db.commit()
        assert seed.ensure_admin(db) == "promoted"
    finally:
        get_settings.cache_clear()
