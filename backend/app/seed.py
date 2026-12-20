"""Demo data (`make seed`): an administrator, the club «Зоряний Лев», events, gear, journal.

Safe to run again: the administrator is only created or promoted, and the demo data is
added once (the club name is the marker). Satellites and forecasts come from `make import`,
not from here. Every demo text is marked «демо».
"""

import secrets
import sys
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.security import hash_password
from app.db import SessionLocal
from app.models import (
    Club,
    ClubGear,
    ClubMember,
    Event,
    EventRegistration,
    GearBooking,
    Location,
    Notification,
    Observation,
    Satellite,
    SatelliteGroup,
    User,
)
from app.models.enums import (
    BookingStatus,
    ClubRole,
    EventStatus,
    MembershipStatus,
    ModerationStatus,
    ObservationVisibility,
    RegistrationStatus,
    UserRole,
)

CLUB_NAME = "Зоряний Лев"
KYIV = ZoneInfo("Europe/Kyiv")
DEMO_DOMAIN = "demo.example.com"
ISS = 25544

# (email local part, display name)
ORGANIZER = ("organizer", "Марія Коваль")
MEMBERS = [
    ("andriy", "Андрій Мельник"),
    ("olena", "Олена Шевчук"),
    ("taras", "Тарас Бойко"),
    ("iryna", "Ірина Кравець"),
    ("bohdan", "Богдан Лисенко"),
    ("sofiia", "Софія Гнатюк"),
    ("yurii", "Юрій Мороз"),
    ("kateryna", "Катерина Поліщук"),
]
PENDING = ("dmytro", "Дмитро Савчук")


def _local(day: datetime, hour: int, minute: int = 0) -> datetime:
    """A wall-clock time in Kyiv on the given day, as UTC (no hard-coded offset)."""
    kyiv_day = day.astimezone(KYIV)
    local = kyiv_day.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return local.astimezone(UTC)


# Groups added after the first release; the same rows the migration inserts (SPEC §4).
EXTRA_GROUPS = [
    ("gnss", "Навігаційні (GNSS)"),
    ("science", "Наукові"),
]


def ensure_groups(db: Session) -> list[str]:
    """Add the extra CelesTrak groups when missing; returns the codes added."""
    added = []
    for code, title in EXTRA_GROUPS:
        if db.scalar(select(SatelliteGroup.id).where(SatelliteGroup.code == code)) is None:
            db.add(SatelliteGroup(code=code, title=title, celestrak_group=code, refresh_hours=12))
            added.append(code)
    db.commit()
    return added


def ensure_admin(db: Session) -> str:
    settings = get_settings()
    if not settings.admin_email or not settings.admin_password:
        raise SystemExit("ADMIN_EMAIL and ADMIN_PASSWORD must be set in .env")
    admin = db.scalar(select(User).where(User.email == settings.admin_email))
    if admin is None:
        admin = User(
            email=settings.admin_email,
            password_hash=hash_password(settings.admin_password),
            display_name="Адміністратор",
            role=UserRole.admin,
        )
        db.add(admin)
        db.commit()
        return "created"
    if admin.role != UserRole.admin:
        admin.role = UserRole.admin
        db.commit()
        return "promoted"
    return "exists"


def _user(db: Session, local_part: str, name: str, password_hash: str) -> User:
    user = User(email=f"{local_part}@{DEMO_DOMAIN}", password_hash=password_hash, display_name=name)
    db.add(user)
    return user


def _location(user: User, name: str, lat: str, lon: str, elevation: int, bortle: int) -> Location:
    return Location(
        user_id=user.id,
        name=name,
        lat=Decimal(lat),
        lon=Decimal(lon),
        elevation_m=elevation,
        bortle=bortle,
        is_default=True,
    )


def seed_demo(db: Session, now: datetime, demo_password: str) -> None:
    password_hash = hash_password(demo_password)
    organizer = _user(db, *ORGANIZER, password_hash)
    members = [_user(db, *m, password_hash) for m in MEMBERS]
    pending = _user(db, *PENDING, password_hash)
    db.flush()

    db.add_all(
        [
            _location(organizer, "Львів, дім", "49.84160", "24.02970", 280, 8),
            _location(members[0], "Брюховичі", "49.90500", "23.95400", 310, 6),
            _location(members[1], "Львів, Сихів", "49.79000", "24.08000", 290, 8),
        ]
    )

    club = Club(
        name=CLUB_NAME,
        city="Львів",
        description=(
            "Демо-клуб аматорів астрономії. Виїзні спостереження супутників і планет, "
            "навчальні вечори для початківців, оренда клубних телескопів."
        ),
        created_by=organizer.id,
    )
    db.add(club)
    db.flush()

    db.add(
        ClubMember(
            club_id=club.id,
            user_id=organizer.id,
            club_role=ClubRole.organizer,
            status=MembershipStatus.approved,
        )
    )
    for member in members:
        db.add(
            ClubMember(
                club_id=club.id,
                user_id=member.id,
                club_role=ClubRole.member,
                status=MembershipStatus.approved,
            )
        )
    db.add(
        ClubMember(
            club_id=club.id,
            user_id=pending.id,
            club_role=ClubRole.member,
            status=MembershipStatus.pending,
        )
    )

    events = _seed_events(db, club, organizer, members, now)
    _seed_gear(db, club, organizer, members, now)
    _seed_journal(db, organizer, members, now)

    db.add(
        Notification(
            user_id=organizer.id,
            type="club_join_requested",
            title="Нова заявка в клуб",
            body=f"{pending.display_name} хоче приєднатися до «{CLUB_NAME}» (демо)",
            link=f"/clubs/{club.id}",
        )
    )
    db.add(
        Notification(
            user_id=members[0].id,
            type="event_waitlist_promoted",
            title="Для вас з'явилось місце",
            body=f"«{events[0].title}» (демо)",
            link=f"/events/{events[0].id}",
        )
    )
    db.commit()


def _seed_events(
    db: Session, club: Club, organizer: User, members: list[User], now: datetime
) -> list[Event]:
    def event(
        title: str,
        description: str,
        days: int,
        start_h: int,
        hours: int,
        place: str,
        lat: str,
        lon: str,
        capacity: int,
        status: EventStatus,
    ) -> Event:
        start = _local(now + timedelta(days=days), start_h)
        ev = Event(
            club_id=club.id,
            title=title,
            description=f"{description} (демо)",
            starts_at=start,
            ends_at=start + timedelta(hours=hours),
            place_name=place,
            lat=Decimal(lat),
            lon=Decimal(lon),
            capacity=capacity,
            status=status,
            created_by=organizer.id,
        )
        db.add(ev)
        return ev

    small = event(
        "Виїзд на Брюховицькі ліси: прольоти МКС",
        "Спостерігаємо найяскравіші прольоти МКС і станції «Тяньгун». Беріть теплий одяг "
        "і червоний ліхтарик.",
        4,
        20,
        4,
        "Брюховицькі ліси, галявина",
        "49.92000",
        "23.92500",
        5,
        EventStatus.planned,
    )
    big = event(
        "Навчальний вечір: як знайти супутник на небі",
        "Коротка лекція про орбіти та практика з бінокулями на даху.",
        11,
        19,
        3,
        "Львів, дах корпусу НУ «Львівська політехніка»",
        "49.83500",
        "24.01400",
        30,
        EventStatus.planned,
    )
    far = event(
        "Карпатська ніч: Славське",
        "Нічне спостереження в темному місці, Бортль 3. Дорога автобусом клубу.",
        24,
        21,
        6,
        "Славське, Тростян",
        "48.80000",
        "23.45000",
        12,
        EventStatus.planned,
    )
    done = event(
        "Минулий виїзд: Персеїди над Брюховичами",
        "Підсумковий вечір сезону.",
        -16,
        22,
        4,
        "Брюховичі, поле",
        "49.90500",
        "23.95400",
        10,
        EventStatus.finished,
    )
    db.flush()

    # `small`: all seats taken and two people waiting (shows the waitlist, SPEC §5).
    order = [*members[:5], *members[5:7]]
    for i, user in enumerate(order):
        held = i < small.capacity
        status = RegistrationStatus.registered if held else RegistrationStatus.waitlisted
        db.add(
            EventRegistration(
                event_id=small.id,
                user_id=user.id,
                status=status,
                created_at=now - timedelta(hours=40 - i),
            )
        )
    for user in members[:6]:
        db.add(
            EventRegistration(
                event_id=big.id, user_id=user.id, status=RegistrationStatus.registered
            )
        )
    for user in members[1:4]:
        db.add(
            EventRegistration(
                event_id=far.id, user_id=user.id, status=RegistrationStatus.registered
            )
        )
    for i, user in enumerate(members[:6]):
        db.add(
            EventRegistration(
                event_id=done.id,
                user_id=user.id,
                status=RegistrationStatus.no_show if i == 5 else RegistrationStatus.attended,
            )
        )
    return [small, big, far, done]


def _seed_gear(
    db: Session, club: Club, organizer: User, members: list[User], now: datetime
) -> None:
    dobson = ClubGear(
        club_id=club.id,
        name="Добсон 8″ (демо)",
        spec="Дзеркало 203 мм, фокус 1200 мм, ручне наведення",
    )
    refractor = ClubGear(
        club_id=club.id,
        name="Рефрактор 80/400 на монтуванні (демо)",
        spec="Апертура 80 мм, азимутальна голова, окуляри 10 і 25 мм",
    )
    binoculars = ClubGear(
        club_id=club.id,
        name="Бінокль 15×70 зі штативом (демо)",
        spec="Для прольотів супутників і яскравих комет",
    )
    db.add_all([dobson, refractor, binoculars])
    db.flush()

    def booking(
        gear: ClubGear, user: User, days: int, start_h: int, hours: int, status: BookingStatus
    ) -> None:
        # Kyiv wall time on the hour, so a booking fills whole 30-minute timeline slots.
        start = _local(now + timedelta(days=days), start_h)
        db.add(
            GearBooking(
                gear_id=gear.id,
                user_id=user.id,
                period=Range(start, start + timedelta(hours=hours), bounds="[)"),
                status=status,
            )
        )

    booking(dobson, members[0], 4, 20, 4, BookingStatus.confirmed)  # the night of the first event
    booking(dobson, members[2], 6, 18, 6, BookingStatus.requested)
    booking(dobson, members[1], 8, 19, 5, BookingStatus.cancelled)
    booking(refractor, members[3], 3, 18, 10, BookingStatus.confirmed)  # through midnight
    booking(refractor, members[4], -20, 18, 10, BookingStatus.returned)
    booking(binoculars, members[5], 11, 19, 3, BookingStatus.requested)
    db.add(
        Notification(
            user_id=organizer.id,
            type="gear_booking_requested",
            title="Нова заявка на обладнання",
            body=f"{members[2].display_name}: «{dobson.name}» (демо)",
            link=f"/clubs/{club.id}",
        )
    )


def _seed_journal(db: Session, organizer: User, members: list[User], now: datetime) -> None:
    iss = ISS if db.get(Satellite, ISS) is not None else None
    own = [organizer.id, members[0].id]
    locations = {
        loc.user_id: loc.id for loc in db.scalars(select(Location).where(Location.user_id.in_(own)))
    }

    def record(
        user: User,
        days_ago: float,
        object_text: str,
        rating: int,
        notes: str,
        visibility: ObservationVisibility,
        moderation: ModerationStatus,
        norad_id: int | None = None,
        reason: str | None = None,
    ) -> None:
        db.add(
            Observation(
                user_id=user.id,
                norad_id=norad_id,
                object_text=object_text,
                observed_at=now - timedelta(days=days_ago),
                location_id=locations.get(user.id),
                rating=rating,
                notes=f"{notes} (демо)",
                visibility=visibility,
                moderation_status=moderation,
                moderated_by=None,
                reject_reason=reason,
            )
        )

    record(
        members[0],
        2.3,
        "МКС",
        5,
        "Яскравий проліт майже через зеніт, видно без бінокля.",
        ObservationVisibility.public,
        ModerationStatus.approved,
        iss,
    )
    record(
        organizer,
        5.1,
        "Тяньгун",
        4,
        "Видно з балкона, ясне небо після дощу.",
        ObservationVisibility.public,
        ModerationStatus.approved,
    )
    record(
        members[0],
        9,
        "Спалах Iridium",
        3,
        "Короткий спалах, перевірити за таблицею.",
        ObservationVisibility.public,
        ModerationStatus.pending,
    )
    record(
        members[0],
        12,
        "Проліт Starlink-потяга",
        4,
        "Ланцюжок з десятка точок.",
        ObservationVisibility.private,
        ModerationStatus.none,
    )
    record(
        organizer,
        20,
        "Невідомий об'єкт",
        2,
        "Нечіткий запис, без деталей.",
        ObservationVisibility.public,
        ModerationStatus.rejected,
        reason="Замало деталей для публікації",
    )


def main() -> int:
    settings = get_settings()
    now = datetime.now(UTC)
    with SessionLocal() as db:
        print(f"admin {settings.admin_email}: {ensure_admin(db)}")
        print(f"groups added: {', '.join(ensure_groups(db)) or 'none'}")
        if db.scalar(select(Club.id).where(Club.name == CLUB_NAME)) is not None:
            print(f"demo data already present (club «{CLUB_NAME}»); nothing to add")
            return 0
        password = settings.demo_password or secrets.token_urlsafe(9)
        seed_demo(db, now, password)
    print(f"demo data added; sign in as organizer@{DEMO_DOMAIN} / andriy@{DEMO_DOMAIN}")
    if not settings.demo_password:
        print(f"demo accounts password (shown once): {password}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
