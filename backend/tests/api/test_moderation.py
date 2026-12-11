import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Notification, Observation, User
from app.models.enums import UserRole
from tests.api.test_auth import make_user
from tests.api.test_clubs import sign_in
from tests.api.test_observations import RECORD, URL, create, feed

QUEUE = "/api/v1/moderation/queue"
APPROVE = {"decision": "approved"}
REJECT = {"decision": "rejected", "reason": "Це не астрономія"}


def decide_url(observation_id: int) -> str:
    return f"/api/v1/moderation/observations/{observation_id}"


def sign_in_admin(api: TestClient, db: Session) -> User:
    admin = make_user(db, "admin@example.com", UserRole.admin)
    sign_in(api, db, "admin@example.com")
    return admin


def notifications(db: Session) -> list[Notification]:
    return list(db.scalars(select(Notification).order_by(Notification.id)))


def test_only_admin_can_moderate(api: TestClient, db: Session) -> None:
    record = create(api, db, "a@example.com", visibility="public")
    # The author, still signed in.
    assert api.get(QUEUE).status_code == 403
    assert api.post(decide_url(record["id"]), json=APPROVE).status_code == 403
    api.cookies.clear()
    assert api.get(QUEUE).status_code == 401
    assert api.post(decide_url(record["id"]), json=APPROVE).status_code == 401
    assert feed(api) == []
    assert notifications(db) == []


def test_queue_holds_only_pending_public_records(api: TestClient, db: Session) -> None:
    first = create(api, db, "a@example.com", visibility="public")
    create(api, db, "a@example.com")  # private
    second = create(api, db, "b@example.com", visibility="public")

    sign_in_admin(api, db)
    assert [o["id"] for o in api.get(QUEUE).json()] == [first["id"], second["id"]]
    api.post(decide_url(first["id"]), json=APPROVE)
    api.post(decide_url(second["id"]), json=REJECT)
    assert api.get(QUEUE).json() == []


def test_approval_publishes_and_notifies(api: TestClient, db: Session) -> None:
    record = create(api, db, "a@example.com", visibility="public")
    admin = sign_in_admin(api, db)

    response = api.post(decide_url(record["id"]), json=APPROVE)
    assert response.status_code == 200
    assert response.json()["moderation_status"] == "approved"
    assert feed(api) == [record["id"]]
    stored = db.get_one(Observation, record["id"])
    db.refresh(stored)
    assert stored.moderated_by == admin.id
    assert stored.moderated_at is not None
    [note] = notifications(db)
    assert (note.user_id, note.type, note.link) == (
        stored.user_id,
        "observation_approved",
        "/journal",
    )

    again = api.post(decide_url(record["id"]), json=REJECT)
    assert (again.status_code, again.json()["code"]) == (409, "already_moderated")
    assert len(notifications(db)) == 1


def test_rejection_keeps_reason_until_resubmitted(api: TestClient, db: Session) -> None:
    record = create(api, db, "a@example.com", visibility="public")
    sign_in_admin(api, db)
    api.post(decide_url(record["id"]), json=REJECT)
    assert feed(api) == []
    [note] = notifications(db)
    assert note.type == "observation_rejected"
    assert REJECT["reason"] in note.body

    sign_in(api, db, "a@example.com")
    url = f"{URL}/{record['id']}"
    assert api.get(url).json()["reject_reason"] == REJECT["reason"]
    edited = api.put(url, json={**RECORD, "visibility": "public", "notes": "Виправлено"}).json()
    assert (edited["moderation_status"], edited["reject_reason"]) == ("pending", None)


@pytest.mark.parametrize(
    "body",
    [
        {"decision": "rejected"},
        {"decision": "rejected", "reason": "   "},
        {"decision": "pending"},
        {},
    ],
)
def test_invalid_decisions_are_rejected(api: TestClient, db: Session, body: dict) -> None:
    record = create(api, db, "a@example.com", visibility="public")
    sign_in_admin(api, db)
    assert api.post(decide_url(record["id"]), json=body).status_code == 422


def test_private_and_missing_records_cannot_be_moderated(api: TestClient, db: Session) -> None:
    record = create(api, db, "a@example.com")
    sign_in_admin(api, db)
    assert api.post(decide_url(record["id"]), json=APPROVE).status_code == 404
    assert api.post(decide_url(999_999), json=APPROVE).status_code == 404
