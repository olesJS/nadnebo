import threading
import time
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, delete, func, select
from sqlalchemy.orm import Session

from app.models import Club, ClubMember, Event, EventRegistration, User
from app.models.enums import ClubRole, MembershipStatus, RegistrationStatus
from app.services import events
from tests.api.test_auth import make_user
from tests.api.test_clubs import create_club, join, notifications, sign_in

CLUBS = "/api/v1/clubs"
EVENTS = "/api/v1/events"
START = datetime.now(UTC) + timedelta(days=3)


def event_body(capacity: int = 2, **kw) -> dict:
    return {
        "title": "Спостереження МКС",
        "description": None,
        "starts_at": START.isoformat(),
        "ends_at": (START + timedelta(hours=3)).isoformat(),
        "place_name": "Високий Замок",
        "lat": 49.84861,
        "lon": 24.03917,
        "capacity": capacity,
        **kw,
    }


def setup_event(api: TestClient, db: Session, capacity: int, *emails: str) -> tuple[int, int]:
    """A club whose organizer is org@example.com, approved members and one event."""
    club_id = create_club(api, db)
    users = [join(api, db, club_id, email) for email in emails]
    sign_in(api, db, "org@example.com")
    for user in users:
        api.patch(f"{CLUBS}/{club_id}/members/{user.id}", json={"status": "approved"})
    response = api.post(f"{CLUBS}/{club_id}/events", json=event_body(capacity))
    assert response.status_code == 201
    return club_id, response.json()["id"]


def register(api: TestClient, db: Session, event_id: int, email: str) -> dict:
    sign_in(api, db, email)
    response = api.post(f"{EVENTS}/{event_id}/register")
    assert response.status_code == 201, response.json()
    return response.json()


def cancel(api: TestClient, db: Session, event_id: int, email: str) -> None:
    sign_in(api, db, email)
    assert api.delete(f"{EVENTS}/{event_id}/register").status_code == 204


def statuses(db: Session, event_id: int) -> dict[str, str]:
    rows = db.execute(
        select(User.display_name, EventRegistration.status)
        .join(User, User.id == EventRegistration.user_id)
        .where(EventRegistration.event_id == event_id)
    )
    return {name: status.value for name, status in rows}


def test_overflow_goes_to_the_waitlist(api: TestClient, db: Session) -> None:
    _, event_id = setup_event(api, db, 2, "a@example.com", "b@example.com", "c@example.com")
    sign_in(api, db, "d@example.com")  # not a member

    assert register(api, db, event_id, "a@example.com")["status"] == "registered"
    assert register(api, db, event_id, "org@example.com")["status"] == "registered"
    assert register(api, db, event_id, "b@example.com") == {
        "status": "waitlisted",
        "waitlist_position": 1,
    }
    assert register(api, db, event_id, "c@example.com")["waitlist_position"] == 2
    assert api.post(f"{EVENTS}/{event_id}/register").json()["code"] == "already_registered"

    body = api.get(f"{EVENTS}/{event_id}").json()
    assert (body["capacity"], body["taken"], body["waitlisted"]) == (2, 2, 2)
    assert body["organizer_name"] == "org"
    assert body["my_registration"] == {"status": "waitlisted", "waitlist_position": 2}


def test_cancel_promotes_the_first_waitlisted(api: TestClient, db: Session) -> None:
    emails = ("a@example.com", "b@example.com", "c@example.com")
    _, event_id = setup_event(api, db, 1, *emails)
    for email in emails:
        register(api, db, event_id, email)

    cancel(api, db, event_id, "a@example.com")
    assert statuses(db, event_id) == {"a": "cancelled", "b": "registered", "c": "waitlisted"}
    b, c = (db.scalar(select(User).where(User.email == e)) for e in emails[1:])
    assert notifications(db, b)[-1] == ("event_waitlist_promoted", f"/events/{event_id}")
    assert ("event_waitlist_promoted", f"/events/{event_id}") not in notifications(db, c)

    # Leaving the waitlist frees no seat; coming back puts you at its end.
    assert register(api, db, event_id, "a@example.com")["waitlist_position"] == 2
    cancel(api, db, event_id, "c@example.com")
    assert statuses(db, event_id) == {"a": "waitlisted", "b": "registered", "c": "cancelled"}
    assert api.delete(f"{EVENTS}/{event_id}/register").json()["code"] == "registration_not_found"


def test_capacity_change_keeps_the_invariant(api: TestClient, db: Session) -> None:
    emails = ("a@example.com", "b@example.com", "c@example.com")
    club_id, event_id = setup_event(api, db, 1, *emails)
    for email in emails:
        register(api, db, event_id, email)

    sign_in(api, db, "org@example.com")
    url = f"{CLUBS}/{club_id}/events/{event_id}"
    response = api.put(url, json=event_body(3))
    assert response.json()["taken"] == 3
    assert statuses(db, event_id) == {"a": "registered", "b": "registered", "c": "registered"}
    assert api.put(url, json=event_body(2)).json()["code"] == "capacity_below_taken"
    assert api.put(url, json=event_body(3, status="cancelled")).json()["status"] == "cancelled"
    sign_in(api, db, "a@example.com")
    assert api.delete(f"{EVENTS}/{event_id}/register").json()["code"] == "registration_closed"


def test_permissions(api: TestClient, db: Session) -> None:
    club_id, event_id = setup_event(api, db, 2, "member@example.com")
    url = f"{CLUBS}/{club_id}/events/{event_id}"
    other_club = api.post(CLUBS, json={"name": "Інший клуб"}).json()["id"]
    assert api.put(f"{CLUBS}/{other_club}/events/{event_id}", json=event_body()).status_code == 404
    bad = event_body(ends_at=START.isoformat())
    assert api.post(f"{CLUBS}/{club_id}/events", json=bad).status_code == 422
    naive = event_body(starts_at="2027-01-01T20:00:00")
    assert api.post(f"{CLUBS}/{club_id}/events", json=naive).status_code == 422

    api.cookies.clear()
    assert [e["id"] for e in api.get(f"{CLUBS}/{club_id}/events").json()] == [event_id]
    assert api.get(f"{EVENTS}/{event_id}").json()["my_registration"] is None
    assert api.post(f"{EVENTS}/{event_id}/register").status_code == 401

    sign_in(api, db, "stranger@example.com")
    assert api.post(f"{EVENTS}/{event_id}/register").json()["code"] == "not_club_member"
    for email in ("member@example.com", "stranger@example.com"):
        sign_in(api, db, email)
        assert api.post(f"{CLUBS}/{club_id}/events", json=event_body()).status_code == 403
        assert api.put(url, json=event_body()).status_code == 403
        assert api.delete(url).status_code == 403
        assert api.get(f"{EVENTS}/{event_id}/registrations").status_code == 403
        assert api.patch(f"{EVENTS}/{event_id}/attendance", json=[]).status_code == 403

    sign_in(api, db, "org@example.com")
    assert api.delete(url).status_code == 204
    assert api.get(f"{EVENTS}/{event_id}").status_code == 404


def test_attendance_after_the_start(api: TestClient, db: Session) -> None:
    emails = ("a@example.com", "b@example.com", "c@example.com")
    _, event_id = setup_event(api, db, 2, *emails)
    for email in emails:
        register(api, db, event_id, email)
    a, b, c = (db.scalar(select(User).where(User.email == email)) for email in emails)
    attendance = f"{EVENTS}/{event_id}/attendance"
    marks = [{"user_id": a.id, "status": "attended"}, {"user_id": b.id, "status": "no_show"}]

    sign_in(api, db, "org@example.com")
    assert api.patch(attendance, json=marks).json()["code"] == "event_not_started"

    event = db.get_one(Event, event_id)
    event.starts_at = datetime.now(UTC) - timedelta(hours=1)
    event.ends_at = datetime.now(UTC) + timedelta(hours=1)
    db.commit()
    # c is still waitlisted: nothing is marked when one mark is invalid.
    waitlisted = [*marks, {"user_id": c.id, "status": "attended"}]
    assert api.patch(attendance, json=waitlisted).json()["code"] == "not_registered"
    assert statuses(db, event_id) == {"a": "registered", "b": "registered", "c": "waitlisted"}

    rows = api.patch(attendance, json=marks).json()
    assert [(r["display_name"], r["status"]) for r in rows] == [
        ("a", "attended"),
        ("b", "no_show"),
        ("c", "waitlisted"),
    ]
    sign_in(api, db, "c@example.com")
    assert api.post(f"{EVENTS}/{event_id}/register").json()["code"] == "registration_closed"


def test_parallel_registration_for_the_last_seat(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two transactions race for the last seat: the event row lock lets only one take it.

    A pause between counting the seats and committing widens the race window, so without
    `FOR UPDATE` both transactions would see a free seat and both would register.
    """
    count_seats = events._seats_taken

    def slow_count(db: Session, event_id: int) -> int:
        taken = count_seats(db, event_id)
        time.sleep(0.3)
        return taken

    with Session(engine, expire_on_commit=False) as s:
        org, first, a, b = (make_user(s, f"race-{n}@example.com") for n in ("org", "1", "a", "b"))
        club = Club(name="Перегони за місце", created_by=org.id)
        s.add(club)
        s.flush()
        for user in (org, first, a, b):
            s.add(
                ClubMember(
                    club_id=club.id,
                    user_id=user.id,
                    club_role=ClubRole.organizer if user is org else ClubRole.member,
                    status=MembershipStatus.approved,
                )
            )
        event = Event(club_id=club.id, created_by=org.id, capacity=2, **_event_columns())
        s.add(event)
        s.commit()
        events.register(s, event.id, first)
    monkeypatch.setattr(events, "_seats_taken", slow_count)
    try:
        barrier = threading.Barrier(2)
        results: dict[int, RegistrationStatus] = {}

        def worker(user: User) -> None:
            with Session(engine, expire_on_commit=False) as session:
                barrier.wait()
                results[user.id] = events.register(session, event.id, user).status

        threads = [threading.Thread(target=worker, args=(user,)) for user in (a, b)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)

        assert sorted(results.values()) == [
            RegistrationStatus.registered,
            RegistrationStatus.waitlisted,
        ]
        with Session(engine) as s:
            registered = s.scalar(
                select(func.count()).where(
                    EventRegistration.event_id == event.id,
                    EventRegistration.status == RegistrationStatus.registered,
                )
            )
        assert registered == 2
    finally:
        with Session(engine) as s:
            s.execute(delete(Club).where(Club.id == club.id))
            s.execute(delete(User).where(User.id.in_([org.id, first.id, a.id, b.id])))
            s.commit()


def _event_columns() -> dict:
    body = event_body()
    body.pop("capacity")
    body["starts_at"] = START
    body["ends_at"] = START + timedelta(hours=3)
    return body


def test_event_ics(api: TestClient, db: Session) -> None:
    _, event_id = setup_event(api, db, 2)
    api.post("/api/v1/auth/logout")  # the file is as public as the event itself
    resp = api.get(f"{EVENTS}/{event_id}.ics")
    assert resp.status_code == 200 and resp.headers["content-type"].startswith("text/calendar")
    body = resp.content.decode()
    assert "SUMMARY:Спостереження МКС\r\n" in body
    assert f"UID:event-{event_id}@nadnebo\r\n" in body
    assert "LOCATION:Високий Замок (49.84861\\, 24.03917)\r\n" in body
    assert f"DTSTART:{START.astimezone(UTC).strftime('%Y%m%dT%H%M%SZ')}\r\n" in body
    assert api.get(f"{EVENTS}/999999999.ics").status_code == 404
