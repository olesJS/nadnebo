from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Notification, User
from app.services.notifications import LIST_LIMIT
from tests.api.test_auth import make_user
from tests.api.test_clubs import sign_in

URL = "/api/v1/notifications"
START = datetime(2026, 12, 1, 18, 0, tzinfo=UTC)


def add(db: Session, user: User, title: str, minutes: int = 0) -> int:
    notification = Notification(
        user_id=user.id,
        type="club_join_approved",
        title=title,
        body="Клуб «Зоряний Лев»",
        link="/clubs/1",
        created_at=START + timedelta(minutes=minutes),
    )
    db.add(notification)
    db.commit()
    return notification.id


def titles(api: TestClient, params: str = "") -> list[str]:
    response = api.get(URL + params)
    assert response.status_code == 200
    return [n["title"] for n in response.json()]


def test_guest_gets_401(api: TestClient, db: Session) -> None:
    note = add(db, make_user(db, "a@example.com"), "x")
    assert api.get(URL).status_code == 401
    assert api.patch(f"{URL}/{note}/read").status_code == 401


def test_lists_only_own_newest_first(api: TestClient, db: Session) -> None:
    other = make_user(db, "b@example.com")
    user = sign_in(api, db, "a@example.com")
    add(db, user, "older", minutes=0)
    add(db, user, "newer", minutes=5)
    add(db, other, "not mine", minutes=10)

    assert titles(api) == ["newer", "older"]
    item = api.get(URL).json()[0]
    assert item["body"] == "Клуб «Зоряний Лев»"
    assert item["link"] == "/clubs/1"
    assert item["read_at"] is None


def test_mark_read_removes_from_unread_and_keeps_first_time(api: TestClient, db: Session) -> None:
    user = sign_in(api, db, "a@example.com")
    first = add(db, user, "first", minutes=0)
    add(db, user, "second", minutes=5)

    response = api.patch(f"{URL}/{first}/read")
    assert response.status_code == 200
    read_at = response.json()["read_at"]
    assert read_at is not None

    assert titles(api, "?unread=1") == ["second"]
    assert titles(api) == ["second", "first"]
    assert api.patch(f"{URL}/{first}/read").json()["read_at"] == read_at


def test_read_all_marks_only_own_unread(api: TestClient, db: Session) -> None:
    user = sign_in(api, db, "a@example.com")
    other = make_user(db, "b@example.com")
    first = add(db, user, "first")
    add(db, user, "second", minutes=5)
    add(db, other, "not mine")
    api.patch(f"{URL}/{first}/read")

    response = api.post(f"{URL}/read-all")
    assert response.status_code == 200
    assert response.json() == {"updated": 1}
    assert titles(api, "?unread=1") == []
    assert len(titles(api)) == 2
    assert api.post(f"{URL}/read-all").json() == {"updated": 0}
    foreign = db.query(Notification).filter(Notification.user_id == other.id).one()
    assert foreign.read_at is None


def test_read_all_guest_gets_401(api: TestClient) -> None:
    assert api.post(f"{URL}/read-all").status_code == 401


def test_cannot_mark_foreign_or_missing(api: TestClient, db: Session) -> None:
    other = make_user(db, "b@example.com")
    note = add(db, other, "not mine")
    sign_in(api, db, "a@example.com")

    for target in (note, note + 1):
        response = api.patch(f"{URL}/{target}/read")
        assert response.status_code == 404
        assert response.json()["code"] == "notification_not_found"
    assert db.get(Notification, note).read_at is None


def test_list_is_capped(api: TestClient, db: Session) -> None:
    user = sign_in(api, db, "a@example.com")
    for i in range(LIST_LIMIT + 1):
        add(db, user, str(i), minutes=i)

    shown = titles(api, "?unread=1")
    assert len(shown) == LIST_LIMIT
    assert shown[0] == str(LIST_LIMIT)
