from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse


class ApiError(HTTPException):
    """An HTTP error returned as `{"detail": ..., "code": ...}` (SPEC §7)."""

    def __init__(
        self, status_code: int, code: str, detail: str, extra: dict[str, Any] | None = None
    ) -> None:
        super().__init__(status_code=status_code, detail=detail)
        self.code = code
        self.extra = extra or {}  # additional JSON fields, e.g. the conflicting booking


async def _api_error_handler(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, ApiError)
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail, "code": exc.code, **jsonable_encoder(exc.extra)},
        headers=exc.headers,
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, _api_error_handler)
