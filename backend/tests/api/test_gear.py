import threading
import time
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, delete, select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.localtime import format_local
from app.models import Club, ClubGear, ClubMember, GearBooking, Notification, User
from app.models.enums import BookingStatus, ClubRole, MembershipStatus
from app.schemas.gear import BookingIn
from app.services import gear
from tests.api.test_auth import make_user
from tests.api.test_clubs import create_club, join, notifications, sign_in

CLUBS = "/api/v1/clubs"
API = "/api/v1"
# 18:00 UTC in two days: hours below are offsets from it.
BASE = (datetime.now(UTC) + timedelta(days=2)).replace(hour=18, minute=0, second=0, microsecond=0)


def at(hour: float) -> str:
    return (BASE + timedelta(hours=hour - 18)).isoformat()


def setup_gear(api: TestClient, db: Session, *emails: str) -> tuple[int, int]:
    """A club with org@example.com as organizer, approved members and one telescope."""
    club_id = create_club(api, db)
    users = [join(api, db, club_id, email) for email in emails]
    sign_in(api, db, "org@example.com")
    for user in users:
        api.patch(f"{CLUBS}/{club_id}/members/{user.id}", json={"status": "approved"})
    response = api.post(
        f"{CLUBS}/{club_id}/gear", json={"name": "Добсон 200 мм", "spec": "f/6, 1200 мм"}
    )
    assert response.status_code == 201, response.json()
    return club_id, response.json()["id"]


def book(api: TestClient, db: Session, gear_id: int, email: str, start: float, end: float):
    sign_in(api, db, email)
    return api.post(
        f"{API}/gear/{gear_id}/bookings", json={"starts_at": at(start), "ends_at": at(end)}
    )


def set_status(api: TestClient, db: Session, booking_id: int, email: str, status: str):
    sign_in(api, db, email)
    return api.patch(f"{API}/bookings/{booking_id}", json={"status": status})


def test_overlap_is_rejected_with_the_conflicting_booking(api: TestClient, db: Session) -> None:
    _, gear_id = setup_gear(api, db, "a@example.com", "b@example.com")
    first = book(api, db, gear_id, "a@example.com", 18, 20)
    assert first.status_code == 201

    for start, end in ((19, 21), (17, 19), (18.5, 19.5), (17, 22)):
        response = book(api, db, gear_id, "b@example.com", start, end)
        assert response.status_code == 409
        body = response.json()
        assert body["code"] == "booking_conflict"
        conflict = body["conflict"]
        assert conflict["id"] == first.json()["id"]
        assert conflict["display_name"] == "a"
        assert datetime.fromisoformat(conflict["starts_at"]) == BASE
        assert datetime.fromisoformat(conflict["ends_at"]) == BASE + timedelta(hours=2)

    # The rejected attempts left nothing behind; the session is still usable.
    sign_in(api, db, "b@example.com")
    listed = api.get(f"{API}/gear/{gear_id}/bookings", params={"from": at(0), "to": at(48)})
    assert [b["id"] for b in listed.json()] == [first.json()["id"]]


def test_adjacent_intervals_are_allowed(api: TestClient, db: Session) -> None:
    _, gear_id = setup_gear(api, db, "a@example.com", "b@example.com")
    # F14: [18:00, 19:00) and [19:00, 20:00) share only the boundary point.
    assert book(api, db, gear_id, "a@example.com", 18, 19).status_code == 201
    assert book(api, db, gear_id, "b@example.com", 19, 20).status_code == 201
    assert book(api, db, gear_id, "b@example.com", 17, 18).status_code == 201


def test_other_gear_is_independent(api: TestClient, db: Session) -> None:
    club_id, gear_id = setup_gear(api, db, "a@example.com")
    other = api.post(f"{CLUBS}/{club_id}/gear", json={"name": "Рефрактор 102 мм"}).json()["id"]
    assert book(api, db, gear_id, "a@example.com", 18, 20).status_code == 201
    assert book(api, db, other, "a@example.com", 18, 20).status_code == 201


def test_cancelled_or_returned_booking_does_not_block(api: TestClient, db: Session) -> None:
    _, gear_id = setup_gear(api, db, "a@example.com", "b@example.com")

    first = book(api, db, gear_id, "a@example.com", 18, 20).json()
    assert set_status(api, db, first["id"], "a@example.com", "cancelled").status_code == 200
    second = book(api, db, gear_id, "b@example.com", 18, 20)
    assert second.status_code == 201

    assert (
        set_status(api, db, second.json()["id"], "org@example.com", "confirmed").status_code == 200
    )
    assert book(api, db, gear_id, "a@example.com", 19, 21).status_code == 409
    assert (
        set_status(api, db, second.json()["id"], "org@example.com", "returned").status_code == 200
    )
    assert book(api, db, gear_id, "a@example.com", 19, 21).status_code == 201


def test_status_transitions_and_notifications(api: TestClient, db: Session) -> None:
    _, gear_id = setup_gear(api, db, "a@example.com", "b@example.com")
    organizer = sign_in(api, db, "org@example.com")
    booker = sign_in(api, db, "a@example.com")

    booking = book(api, db, gear_id, "a@example.com", 18, 20).json()
    assert booking["status"] == "requested"
    link = notifications(db, organizer)[-1]
    assert link[0] == "gear_booking_requested"

    # The booker cannot confirm their own request; a stranger cannot touch it.
    response = set_status(api, db, booking["id"], "a@example.com", "confirmed")
    assert response.status_code == 409
    assert response.json()["code"] == "invalid_transition"
    assert set_status(api, db, booking["id"], "b@example.com", "cancelled").status_code == 403

    response = set_status(api, db, booking["id"], "org@example.com", "confirmed")
    assert response.json()["status"] == "confirmed"
    assert notifications(db, booker)[-1][0] == "gear_booking_confirmed"

    assert set_status(api, db, booking["id"], "org@example.com", "requested").status_code == 409
    assert set_status(api, db, booking["id"], "org@example.com", "returned").status_code == 200
    # Returned and cancelled are final.
    assert set_status(api, db, booking["id"], "a@example.com", "cancelled").status_code == 409
    assert set_status(api, db, 999_999, "org@example.com", "cancelled").status_code == 404

    rejected = book(api, db, gear_id, "a@example.com", 21, 22).json()
    assert set_status(api, db, rejected["id"], "org@example.com", "cancelled").status_code == 200
    assert notifications(db, booker)[-1][0] == "gear_booking_cancelled"


def last_body(db: Session, user: User) -> str | None:
    return db.scalars(
        select(Notification.body)
        .where(Notification.user_id == user.id)
        .order_by(Notification.id.desc())
        .limit(1)
    ).one()


def test_notifications_show_kyiv_time(api: TestClient, db: Session) -> None:
    _, gear_id = setup_gear(api, db, "a@example.com")
    organizer = sign_in(api, db, "org@example.com")
    booker = sign_in(api, db, "a@example.com")

    booking = book(api, db, gear_id, "a@example.com", 18, 20).json()
    when = format_local(BASE)  # BASE is 18:00 UTC, so never 18:00 in Kyiv
    assert "18:00" not in when
    assert last_body(db, organizer) == f"a: «Добсон 200 мм», {when}"

    set_status(api, db, booking["id"], "org@example.com", "confirmed")
    assert last_body(db, booker) == f"«Добсон 200 мм», {when}"


def test_organizer_queue_has_open_bookings_of_all_gear(api: TestClient, db: Session) -> None:
    club_id, gear_id = setup_gear(api, db, "a@example.com")
    url = f"{CLUBS}/{club_id}/bookings"
    sign_in(api, db, "org@example.com")
    second = api.post(f"{CLUBS}/{club_id}/gear", json={"name": "Бінокль"}).json()["id"]

    late = book(api, db, gear_id, "a@example.com", 22, 23).json()["id"]
    early = book(api, db, second, "a@example.com", 18, 19).json()["id"]
    # Far beyond the 62 days that one gear listing can cover.
    far = book(api, db, gear_id, "a@example.com", 18 + 90 * 24, 19 + 90 * 24).json()["id"]
    cancelled = book(api, db, second, "a@example.com", 20, 21).json()["id"]
    set_status(api, db, cancelled, "a@example.com", "cancelled")

    sign_in(api, db, "a@example.com")
    assert api.get(url).status_code == 403
    sign_in(api, db, "org@example.com")
    assert [b["id"] for b in api.get(url).json()] == [early, late, far]


def test_booking_rules(api: TestClient, db: Session) -> None:
    club_id, gear_id = setup_gear(api, db, "a@example.com")

    response = book(api, db, gear_id, "outsider@example.com", 18, 20)
    assert response.status_code == 403
    assert response.json()["code"] == "not_club_member"
    assert api.get(f"{API}/gear/{gear_id}/bookings").status_code == 403

    assert book(api, db, gear_id, "a@example.com", 20, 20).status_code == 422
    assert book(api, db, gear_id, "a@example.com", 18, 18 + 8 * 24).status_code == 422
    assert book(api, db, gear_id, "a@example.com", -60, -59).json()["code"] == "booking_in_past"
    assert book(api, db, 999_999, "a@example.com", 18, 20).status_code == 404

    sign_in(api, db, "org@example.com")
    api.put(f"{CLUBS}/{club_id}/gear/{gear_id}", json={"name": "Добсон 200 мм", "is_active": False})
    assert book(api, db, gear_id, "a@example.com", 18, 20).json()["code"] == "gear_inactive"


def test_list_bookings_in_range(api: TestClient, db: Session) -> None:
    _, gear_id = setup_gear(api, db, "a@example.com")
    ids = [
        book(api, db, gear_id, "a@example.com", s, e).json()["id"] for s, e in ((22, 23), (18, 19))
    ]

    url = f"{API}/gear/{gear_id}/bookings"
    assert [b["id"] for b in api.get(url, params={"from": at(0), "to": at(48)}).json()] == ids[::-1]
    assert [b["id"] for b in api.get(url, params={"from": at(19), "to": at(22)}).json()] == []
    assert [b["id"] for b in api.get(url, params={"from": at(18.5), "to": at(22.5)}).json()] == ids[
        ::-1
    ]
    assert api.get(url, params={"from": at(20), "to": at(19)}).status_code == 422


def test_gear_crud_is_for_organizers(api: TestClient, db: Session) -> None:
    club_id, gear_id = setup_gear(api, db, "a@example.com")
    url = f"{CLUBS}/{club_id}/gear"

    sign_in(api, db, "a@example.com")
    assert api.post(url, json={"name": "Бінокль"}).status_code == 403
    assert api.put(f"{url}/{gear_id}", json={"name": "Х"}).status_code == 403
    assert api.delete(f"{url}/{gear_id}").status_code == 403

    sign_in(api, db, "org@example.com")
    updated = api.put(f"{url}/{gear_id}", json={"name": "Добсон 200", "is_active": False})
    assert updated.json() == {
        "id": gear_id,
        "club_id": club_id,
        "name": "Добсон 200",
        "spec": None,
        "is_active": False,
    }
    assert [g["id"] for g in api.get(url).json()] == [gear_id]  # organizers see inactive gear

    api.cookies.clear()
    assert api.get(url).json() == []  # guests see only active gear
    assert api.get(f"{CLUBS}/999999/gear").status_code == 404

    sign_in(api, db, "org@example.com")
    assert api.delete(f"{url}/{gear_id}").status_code == 204
    assert api.put(f"{url}/{gear_id}", json={"name": "Х"}).status_code == 404


def test_parallel_overlapping_bookings(engine: Engine, monkeypatch: pytest.MonkeyPatch) -> None:
    """Two transactions book overlapping intervals at once: the EXCLUDE constraint lets one in.

    The code does no overlap check of its own. A pause after the insert and before COMMIT
    keeps the first transaction open, so the second insert must wait for it and then fail.
    """
    organizer_ids = gear._organizer_ids

    def slow_organizer_ids(db: Session, club_id: int) -> list[int]:
        time.sleep(0.3)
        return organizer_ids(db, club_id)

    with Session(engine, expire_on_commit=False) as s:
        org, a, b = (make_user(s, f"gear-race-{n}@example.com") for n in ("org", "a", "b"))
        club = Club(name="Перегони за телескоп", created_by=org.id)
        s.add(club)
        s.flush()
        for user in (org, a, b):
            role = ClubRole.organizer if user is org else ClubRole.member
            s.add(
                ClubMember(
                    club_id=club.id,
                    user_id=user.id,
                    club_role=role,
                    status=MembershipStatus.approved,
                )
            )
        telescope = ClubGear(club_id=club.id, name="Добсон 200 мм")
        s.add(telescope)
        s.commit()
    monkeypatch.setattr(gear, "_organizer_ids", slow_organizer_ids)
    try:
        barrier = threading.Barrier(2)
        results: dict[int, str] = {}
        intervals = {a.id: (18, 20), b.id: (19, 21)}

        def worker(user: User) -> None:
            start, end = intervals[user.id]
            data = BookingIn(starts_at=at(start), ends_at=at(end))
            with Session(engine, expire_on_commit=False) as session:
                barrier.wait()
                try:
                    gear.create_booking(session, telescope.id, data, user)
                    results[user.id] = "created"
                except ApiError as exc:
                    results[user.id] = exc.code

        threads = [threading.Thread(target=worker, args=(user,)) for user in (a, b)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)

        assert sorted(results.values()) == ["booking_conflict", "created"]
        with Session(engine) as s:
            active = s.scalars(
                select(GearBooking.status).where(GearBooking.gear_id == telescope.id)
            ).all()
        assert active == [BookingStatus.requested]
    finally:
        with Session(engine) as s:
            s.execute(delete(Club).where(Club.id == club.id))
            s.execute(delete(User).where(User.id.in_([org.id, a.id, b.id])))
            s.commit()
