"""Set the administrator's password from ADMIN_PASSWORD and the demo accounts' from DEMO_PASSWORD.

`make reset-passwords`: for a database seeded with old or example passwords (e.g. before the
public demo). Uses the same argon2 hashing as registration. Never prints a password.
"""

import sys

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.security import hash_password
from app.db import SessionLocal
from app.models import User
from app.seed import DEMO_DOMAIN


def reset_passwords(
    db: Session, admin_email: str, admin_password: str, demo_password: str | None
) -> tuple[bool, int]:
    """Return whether the admin was found and how many demo accounts were updated.

    Demo accounts are left alone when `demo_password` is empty.
    """
    admin = db.scalar(select(User).where(User.email == admin_email))
    if admin is not None:
        admin.password_hash = hash_password(admin_password)
    demo_count = 0
    if demo_password:
        demo_count = db.execute(
            update(User)
            .where(User.email.like(f"%@{DEMO_DOMAIN}"))
            .values(password_hash=hash_password(demo_password))
        ).rowcount
    db.commit()
    return admin is not None, demo_count


def main() -> int:
    settings = get_settings()
    missing = [
        name
        for name, value in (
            ("ADMIN_EMAIL", settings.admin_email),
            ("ADMIN_PASSWORD", settings.admin_password),
        )
        if not value
    ]
    if missing:
        raise SystemExit(f"Set {', '.join(missing)} in .env first")
    with SessionLocal() as db:
        found, demo_count = reset_passwords(
            db, settings.admin_email, settings.admin_password, settings.demo_password
        )
    print(f"admin {settings.admin_email}: {'updated' if found else 'not found'}")
    if settings.demo_password:
        print(f"demo accounts updated: {demo_count}")
    else:
        print("DEMO_PASSWORD is empty: demo accounts left unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
