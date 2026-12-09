from fastapi import APIRouter, Request, Response, status

from app.api.deps import CurrentUser, DbSession
from app.config import get_settings
from app.core.errors import ApiError
from app.core.security import COOKIE_NAME, create_access_token
from app.schemas.auth import LoginIn, RegisterIn, UserOut
from app.services.auth import authenticate, register_user

router = APIRouter(tags=["auth"])


def _set_auth_cookie(response: Response, user_id: int) -> None:
    settings = get_settings()
    response.set_cookie(
        COOKIE_NAME,
        create_access_token(user_id),
        max_age=settings.jwt_expire_days * 24 * 3600,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register(body: RegisterIn, response: Response, db: DbSession) -> UserOut:
    user = register_user(db, body)
    _set_auth_cookie(response, user.id)
    return UserOut.model_validate(user)


@router.post("/auth/login")
def login(body: LoginIn, request: Request, response: Response, db: DbSession) -> UserOut:
    client_ip = request.client.host if request.client else "unknown"
    if not request.app.state.login_limiter.allow(client_ip):
        raise ApiError(429, "rate_limited", "Забагато спроб входу. Спробуйте за хвилину")
    user = authenticate(db, body)
    _set_auth_cookie(response, user.id)
    return UserOut.model_validate(user)


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, path="/", httponly=True, samesite="lax")


@router.get("/me")
def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)
