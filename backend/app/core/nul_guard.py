"""Reject the NUL character (U+0000) in any text of a request with 422.

PostgreSQL text columns cannot hold NUL, so such a value used to fail deep in psycopg with 500.
One ASGI middleware checks every request before routing: the path, the query string and every
string (keys included) of a JSON body. Other bodies (multipart photo uploads) are binary and are
passed through unchanged.
"""

import json
from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any
from urllib.parse import unquote_to_bytes

Message = MutableMapping[str, Any]
Receive = Callable[[], Awaitable[Message]]
Send = Callable[[Message], Awaitable[None]]
App = Callable[[MutableMapping[str, Any], Receive, Send], Awaitable[None]]

CODE = "nul_character"
DETAIL = "Текст містить недопустимий символ (NUL)"


def contains_nul(value: Any) -> bool:
    """True if any string inside a decoded JSON value (keys included) holds U+0000."""
    if isinstance(value, str):
        return "\x00" in value
    if isinstance(value, dict):
        return any(contains_nul(k) or contains_nul(v) for k, v in value.items())
    if isinstance(value, list):
        return any(contains_nul(v) for v in value)
    return False


def _json_has_nul(body: bytes) -> bool:
    try:
        return contains_nul(json.loads(body))
    except ValueError:
        return False  # not valid JSON: request validation answers 422 itself


class RejectNulMiddleware:
    def __init__(self, app: App) -> None:
        self.app = app

    async def __call__(self, scope: MutableMapping[str, Any], receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        if "\x00" in scope["path"] or b"\x00" in unquote_to_bytes(scope.get("query_string", b"")):
            await _reject(send)
            return
        content_type = dict(scope["headers"]).get(b"content-type", b"")
        if not content_type.lower().startswith(b"application/json"):
            await self.app(scope, receive, send)
            return

        # Read the whole JSON body, check it, then replay the same messages to the app.
        messages: list[Message] = []
        body = b""
        while True:
            message = await receive()
            messages.append(message)
            if message["type"] != "http.request":
                break
            body += message.get("body", b"")
            if not message.get("more_body", False):
                break
        if _json_has_nul(body):
            await _reject(send)
            return

        async def replay() -> Message:
            return messages.pop(0) if messages else await receive()

        await self.app(scope, replay, send)


async def _reject(send: Send) -> None:
    payload = json.dumps({"detail": DETAIL, "code": CODE}, ensure_ascii=False).encode()
    await send(
        {
            "type": "http.response.start",
            "status": 422,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(payload)).encode()),
            ],
        }
    )
    await send({"type": "http.response.body", "body": payload})
