from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.security import hash_password, needs_rehash, verify_password
from app.models import User
from app.schemas.auth import LoginIn, RegisterIn


def register_user(db: Session, data: RegisterIn) -> User:
    user = User(
        email=str(data.email),
        password_hash=hash_password(data.password),
        display_name=data.display_name,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:  # UNIQUE on citext email: case-insensitive duplicates too
        db.rollback()
        raise ApiError(409, "email_taken", "Цей email уже зареєстровано") from None
    db.refresh(user)
    return user


def authenticate(db: Session, data: LoginIn) -> User:
    user = db.scalar(select(User).where(User.email == str(data.email)))
    # An unknown email still runs argon2, so timing does not reveal registered emails.
    password_ok = verify_password(user.password_hash if user else None, data.password)
    if user is None or not password_ok:
        raise ApiError(401, "invalid_credentials", "Невірний email або пароль")
    # Checked after the password so a stranger cannot learn that an account is blocked.
    if user.is_blocked:
        raise ApiError(403, "user_blocked", "Обліковий запис заблоковано")
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(data.password)
        db.commit()
    return user
