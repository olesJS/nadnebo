from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import COOKIE_NAME, create_access_token
from app.models import ClubMember, Notification, User
from tests.api.test_auth import make_user

URL = "/api/v1/clubs"
CLUB = {"name": "Зоряний Лев", "city": "Львів", "description": "Спостереження за містом"}


def sign_in(api: TestClient, db: Session, email: str) -> User:
    user = db.scalar(select(User).where(User.email == email)) or make_user(db, email)
    # Set the cookie directly: repeated logins would hit the login rate limit.
    api.cookies.set(COOKIE_NAME, create_access_token(user.id))
    return user


def create_club(api: TestClient, db: Session) -> int:
    sign_in(api, db, "org@example.com")
    response = api.post(URL, json=CLUB)
    assert response.status_code == 201
    return response.json()["id"]


def join(api: TestClient, db: Session, club_id: int, email: str) -> User:
    user = sign_in(api, db, email)
    assert api.post(f"{URL}/{club_id}/join").status_code == 201
    return user


def notifications(db: Session, user: User) -> list[tuple[str, str | None]]:
    rows = db.scalars(
        select(Notification).where(Notification.user_id == user.id).order_by(Notification.id)
    )
    return [(n.type, n.link) for n in rows]


def test_creator_becomes_organizer(api: TestClient, db: Session) -> None:
    sign_in(api, db, "org@example.com")
    body = api.post(URL, json=CLUB).json()
    assert body["member_count"] == 1
    assert body["my_membership"] == {"club_role": "organizer", "status": "approved"}
    assert api.post(URL, json=CLUB).json()["code"] == "club_name_taken"


def test_guest_reads_clubs_but_cannot_change_them(api: TestClient, db: Session) -> None:
    club_id = create_club(api, db)
    api.cookies.clear()
    assert [c["name"] for c in api.get(URL).json()] == [CLUB["name"]]
    assert api.get(f"{URL}/{club_id}").json()["my_membership"] is None
    assert api.get(f"{URL}/{club_id + 1}").status_code == 404
    assert api.post(URL, json=CLUB).status_code == 401
    assert api.post(f"{URL}/{club_id}/join").status_code == 401
    assert api.get(f"{URL}/{club_id}/members").status_code == 401


def test_only_organizer_manages_the_club(api: TestClient, db: Session) -> None:
    club_id = create_club(api, db)
    applicant = join(api, db, club_id, "applicant@example.com")
    member = join(api, db, club_id, "member@example.com")
    sign_in(api, db, "org@example.com")
    api.patch(f"{URL}/{club_id}/members/{member.id}", json={"status": "approved"})
    # An organizer of another club has no rights here either.
    sign_in(api, db, "other-org@example.com")
    api.post(URL, json={"name": "Інший клуб"})

    decision = f"{URL}/{club_id}/members/{applicant.id}"
    for email in ("applicant@example.com", "member@example.com", "other-org@example.com"):
        sign_in(api, db, email)
        assert api.patch(decision, json={"status": "approved"}).status_code == 403, email
        assert api.get(f"{URL}/{club_id}/members").status_code == 403, email
        assert api.put(f"{URL}/{club_id}", json=CLUB).status_code == 403, email
        assert api.delete(f"{URL}/{club_id}").status_code == 403, email
    assert db.get_one(ClubMember, (club_id, applicant.id)).status == "pending"
    assert notifications(db, applicant) == []


def test_organizer_decides_requests_and_applicants_are_notified(
    api: TestClient, db: Session
) -> None:
    club_id = create_club(api, db)
    yes = join(api, db, club_id, "yes@example.com")
    no = join(api, db, club_id, "no@example.com")
    assert api.post(f"{URL}/{club_id}/join").json()["code"] == "request_pending"

    sign_in(api, db, "org@example.com")
    pending = api.get(f"{URL}/{club_id}/members", params={"status": "pending"}).json()
    assert [m["display_name"] for m in pending] == ["yes", "no"]
    members = f"{URL}/{club_id}/members"
    assert api.patch(f"{members}/{yes.id}", json={"status": "approved"}).status_code == 200
    assert api.patch(f"{members}/{no.id}", json={"status": "rejected"}).status_code == 200
    # A decision is made once; "pending" is not a decision.
    assert api.patch(f"{members}/{yes.id}", json={"status": "rejected"}).status_code == 409
    assert api.patch(f"{members}/{no.id}", json={"status": "pending"}).status_code == 422
    assert api.patch(f"{members}/999999", json={"status": "approved"}).status_code == 404

    assert api.get(f"{URL}/{club_id}").json()["member_count"] == 2
    assert notifications(db, yes) == [("club_join_approved", f"/clubs/{club_id}")]
    assert notifications(db, no) == [("club_join_rejected", f"/clubs/{club_id}")]

    sign_in(api, db, "yes@example.com")
    assert api.post(f"{URL}/{club_id}/join").json()["code"] == "already_member"
    sign_in(api, db, "no@example.com")
    assert api.post(f"{URL}/{club_id}/join").json() == {"club_role": "member", "status": "pending"}


def test_organizer_edits_and_deletes(api: TestClient, db: Session) -> None:
    club_id = create_club(api, db)
    api.post(URL, json={"name": "Інший"})
    changed = api.put(f"{URL}/{club_id}", json={**CLUB, "city": "Стрий"})
    assert changed.json()["city"] == "Стрий"
    assert api.put(f"{URL}/{club_id}", json={"name": "Інший"}).status_code == 409
    assert api.delete(f"{URL}/{club_id}").status_code == 204
    assert api.get(f"{URL}/{club_id}").status_code == 404
