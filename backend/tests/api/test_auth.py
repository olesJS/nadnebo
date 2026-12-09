from datetime import UTC, datetime, timedelta

import pytest
from fastapi import APIRouter, Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.deps import require_admin, require_club_organizer
from app.core.rate_limit import RateLimiter
from app.core.security import COOKIE_NAME, create_access_token, decode_access_token, hash_password
from app.models import Club, ClubMember, User
from app.models.enums import ClubRole, MembershipStatus, UserRole

PASSWORD = "correct-horse-1"


def make_user(db: Session, email: str, role: UserRole = UserRole.observer, **kw) -> User:
    user = User(
        email=email,
        password_hash=hash_password(PASSWORD),
        display_name=email.split("@")[0],
        role=role,
        **kw,
    )
    db.add(user)
    db.commit()
    return user


def login(api: TestClient, email: str, password: str = PASSWORD):
    return api.post("/api/v1/auth/login", json={"email": email, "password": password})


@pytest.fixture
def guarded_api(api: TestClient) -> TestClient:
    """Add test-only endpoints protected by the permission dependencies."""
    app = api.app
    assert isinstance(app, FastAPI)
    router = APIRouter(prefix="/api/v1/_test")

    @router.get("/admin", dependencies=[Depends(require_admin)])
    def admin_only() -> dict[str, bool]:
        return {"ok": True}

    @router.get("/clubs/{club_id}", dependencies=[Depends(require_club_organizer)])
    def organizer_only(club_id: int) -> dict[str, int]:
        return {"club_id": club_id}

    app.include_router(router)
    return api


def test_register_sets_cookie_and_me_returns_user(api: TestClient) -> None:
    r = api.post(
        "/api/v1/auth/register",
        json={"email": "Ann@Example.com", "password": PASSWORD, "display_name": "  Ann "},
    )
    assert r.status_code == 201
    body = r.json()
    assert body["display_name"] == "Ann"
    assert body["role"] == "observer"
    assert "password_hash" not in body

    cookie = r.headers["set-cookie"].lower()
    assert f"{COOKIE_NAME}=" in cookie
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert f"max-age={7 * 24 * 3600}" in cookie

    me = api.get("/api/v1/me")
    assert me.status_code == 200
    assert me.json()["id"] == body["id"]


def test_register_duplicate_email_case_insensitive(api: TestClient, db: Session) -> None:
    make_user(db, "bob@example.com")
    r = api.post(
        "/api/v1/auth/register",
        json={"email": "BOB@example.com", "password": PASSWORD, "display_name": "Bob"},
    )
    assert r.status_code == 409
    assert r.json() == {"detail": "Цей email уже зареєстровано", "code": "email_taken"}


@pytest.mark.parametrize(
    "payload",
    [
        {"email": "not-an-email", "password": PASSWORD, "display_name": "X"},
        {"email": "x@example.com", "password": "short", "display_name": "X"},
        {"email": "x@example.com", "password": PASSWORD, "display_name": "   "},
    ],
)
def test_register_validation(api: TestClient, payload: dict[str, str]) -> None:
    assert api.post("/api/v1/auth/register", json=payload).status_code == 422


def test_password_is_stored_as_argon2_hash(api: TestClient, db: Session) -> None:
    api.post(
        "/api/v1/auth/register",
        json={"email": "hash@example.com", "password": PASSWORD, "display_name": "H"},
    )
    user = db.query(User).filter_by(email="hash@example.com").one()
    assert user.password_hash.startswith("$argon2id$")
    assert PASSWORD not in user.password_hash


def test_login_ok_then_logout(api: TestClient, db: Session) -> None:
    make_user(db, "carol@example.com")
    r = login(api, "CAROL@example.com")
    assert r.status_code == 200
    assert r.json()["email"] == "carol@example.com"
    assert api.get("/api/v1/me").status_code == 200

    out = api.post("/api/v1/auth/logout")
    assert out.status_code == 204
    assert api.get("/api/v1/me").status_code == 401


def test_login_wrong_password(api: TestClient, db: Session) -> None:
    make_user(db, "dave@example.com")
    r = login(api, "dave@example.com", "wrong-password")
    assert r.status_code == 401
    assert r.json()["code"] == "invalid_credentials"
    assert COOKIE_NAME not in r.headers.get("set-cookie", "")


def test_login_unknown_email_same_error(api: TestClient) -> None:
    r = login(api, "nobody@example.com")
    assert r.status_code == 401
    assert r.json()["code"] == "invalid_credentials"


def test_blocked_user_cannot_login(api: TestClient, db: Session) -> None:
    make_user(db, "eve@example.com", is_blocked=True)
    r = login(api, "eve@example.com")
    assert r.status_code == 403
    assert r.json()["code"] == "user_blocked"


def test_blocked_user_token_stops_working(api: TestClient, db: Session) -> None:
    user = make_user(db, "frank@example.com")
    assert login(api, "frank@example.com").status_code == 200
    user.is_blocked = True
    db.commit()
    r = api.get("/api/v1/me")
    assert r.status_code == 403
    assert r.json()["code"] == "user_blocked"


def test_me_without_cookie_is_401(api: TestClient) -> None:
    r = api.get("/api/v1/me")
    assert r.status_code == 401
    assert r.json() == {"detail": "Потрібно увійти", "code": "not_authenticated"}


def test_me_with_garbage_or_expired_token_is_401(api: TestClient, db: Session) -> None:
    user = make_user(db, "gina@example.com")
    api.cookies.set(COOKIE_NAME, "garbage")
    assert api.get("/api/v1/me").status_code == 401

    old = create_access_token(user.id, now=datetime.now(UTC) - timedelta(days=8))
    api.cookies.set(COOKIE_NAME, old)
    assert api.get("/api/v1/me").status_code == 401


def test_token_roundtrip_and_tamper() -> None:
    token = create_access_token(42)
    assert decode_access_token(token) == 42
    assert decode_access_token(token[:-2] + ("aa" if token[-2:] != "aa" else "bb")) is None


def test_login_rate_limited_after_five_attempts(api: TestClient) -> None:
    codes = [login(api, "nobody@example.com", "x").status_code for _ in range(6)]
    assert codes[:5] == [401] * 5
    assert codes[5] == 429
    assert login(api, "nobody@example.com").json()["code"] == "rate_limited"


def test_rate_limiter_window_slides() -> None:
    limiter = RateLimiter(limit=2, window_seconds=60)
    assert limiter.allow("ip", now=0) and limiter.allow("ip", now=1)
    assert not limiter.allow("ip", now=59)
    assert limiter.allow("other", now=59)
    assert limiter.allow("ip", now=60.5)


def test_observer_gets_403_on_admin_endpoint(guarded_api: TestClient, db: Session) -> None:
    make_user(db, "obs@example.com")
    login(guarded_api, "obs@example.com")
    r = guarded_api.get("/api/v1/_test/admin")
    assert r.status_code == 403
    assert r.json()["code"] == "forbidden"


def test_guest_gets_401_on_admin_endpoint(guarded_api: TestClient) -> None:
    assert guarded_api.get("/api/v1/_test/admin").status_code == 401


def test_admin_passes_admin_endpoint(guarded_api: TestClient, db: Session) -> None:
    make_user(db, "root@example.com", role=UserRole.admin)
    login(guarded_api, "root@example.com")
    assert guarded_api.get("/api/v1/_test/admin").status_code == 200


def test_require_club_organizer(guarded_api: TestClient, db: Session) -> None:
    org = make_user(db, "org@example.com")
    member = make_user(db, "member@example.com")
    club = Club(name="Lviv Sky", created_by=org.id)
    other = Club(name="Kyiv Sky", created_by=org.id)
    db.add_all([club, other])
    db.flush()
    db.add_all(
        [
            ClubMember(
                club_id=club.id,
                user_id=org.id,
                club_role=ClubRole.organizer,
                status=MembershipStatus.approved,
            ),
            ClubMember(
                club_id=club.id,
                user_id=member.id,
                club_role=ClubRole.member,
                status=MembershipStatus.approved,
            ),
        ]
    )
    db.commit()

    login(guarded_api, "member@example.com")
    assert guarded_api.get(f"/api/v1/_test/clubs/{club.id}").status_code == 403

    login(guarded_api, "org@example.com")
    assert guarded_api.get(f"/api/v1/_test/clubs/{club.id}").status_code == 200
    # Organizer of one club has no rights in another.
    assert guarded_api.get(f"/api/v1/_test/clubs/{other.id}").status_code == 403
