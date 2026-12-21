from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app import seed
from app.core.security import hash_password
from app.models import User
from app.models.enums import UserRole
from app.reset_passwords import reset_passwords
from tests.api.test_auth import login

OLD = "old-pass-123"
NEW_ADMIN = "new-admin-pass-456"
NEW_DEMO = "new-demo-pass-789"
ADMIN = "root@example.com"
DEMO = f"organizer@{seed.DEMO_DOMAIN}"


def test_reset_passwords_replaces_admin_and_demo_hashes(db: Session, api: TestClient) -> None:
    seed.seed_demo(db, datetime(2026, 12, 12, 10, 0, tzinfo=UTC), OLD)
    db.add(
        User(email=ADMIN, password_hash=hash_password(OLD), display_name="A", role=UserRole.admin)
    )
    db.add(User(email="other@example.com", password_hash=hash_password(OLD), display_name="B"))
    db.commit()

    found, demo_count = reset_passwords(db, ADMIN, NEW_ADMIN, NEW_DEMO)

    assert found
    assert demo_count >= 2
    assert login(api, ADMIN, OLD).status_code == 401
    assert login(api, ADMIN, NEW_ADMIN).status_code == 200
    assert login(api, DEMO, OLD).status_code == 401
    assert login(api, DEMO, NEW_DEMO).status_code == 200
    # Accounts outside the demo domain keep their password.
    assert login(api, "other@example.com", OLD).status_code == 200


def test_reset_passwords_reports_missing_admin(db: Session) -> None:
    found, demo_count = reset_passwords(db, "nobody@example.com", NEW_ADMIN, NEW_DEMO)
    assert not found
    assert demo_count == 0


def test_reset_passwords_skips_demo_without_password(db: Session, api: TestClient) -> None:
    seed.seed_demo(db, datetime(2026, 12, 12, 10, 0, tzinfo=UTC), OLD)

    _, demo_count = reset_passwords(db, ADMIN, NEW_ADMIN, None)

    assert demo_count == 0
    assert login(api, DEMO, OLD).status_code == 200
