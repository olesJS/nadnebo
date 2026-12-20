"""NUL (U+0000) in any request text is answered with 422, never 500 (QA report V4)."""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.nul_guard import contains_nul
from app.models import Club, User
from tests.api.test_auth import login, make_user

NUL = "\x00"


def assert_rejected(response) -> None:
    assert response.status_code == 422
    assert response.json() == {
        "detail": "Текст містить недопустимий символ (NUL)",
        "code": "nul_character",
    }


def test_contains_nul_walks_nested_json() -> None:
    assert contains_nul({"a": [1, {"b": f"x{NUL}"}]})
    assert contains_nul({f"k{NUL}": 1})
    assert not contains_nul({"a": ["x", 1, None, True, {"b": "\\u0000"}]})


def test_nul_in_json_bodies_is_rejected(api: TestClient, db: Session) -> None:
    assert_rejected(
        api.post(
            "/api/v1/auth/register",
            json={
                "email": "nul@example.com",
                "password": "long-enough-1",
                "display_name": f"a{NUL}",
            },
        )
    )
    assert db.scalar(select(func.count()).select_from(User)) == 0

    make_user(db, "obs@example.com")
    assert login(api, "obs@example.com").status_code == 200
    assert_rejected(api.post("/api/v1/clubs", json={"name": f"Club{NUL}"}))
    assert db.scalar(select(func.count()).select_from(Club)) == 0
    observed = (datetime.now(UTC) - timedelta(hours=1)).isoformat()
    assert_rejected(
        api.post(
            "/api/v1/observations",
            json={"object_text": "ISS", "notes": f"a{NUL}b", "observed_at": observed},
        )
    )
    assert_rejected(
        api.post("/api/v1/me/locations", json={"name": f"x{NUL}", "lat": 0, "lon": 0, "bortle": 4})
    )

    # The same request without NUL goes through.
    assert api.post("/api/v1/clubs", json={"name": "Club"}).status_code == 201


def test_nul_in_query_and_path_is_rejected(api: TestClient) -> None:
    assert_rejected(api.get("/api/v1/satellites?q=%00"))
    assert_rejected(api.get("/api/v1/satellites", params={"q": f"IS{NUL}S"}))
    assert_rejected(api.get("/api/v1/admin/model-settings/k%00l"))
    assert api.get("/api/v1/satellites?q=ISS").status_code == 200
