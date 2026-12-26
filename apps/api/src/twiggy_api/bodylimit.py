"""Refuse requests with a very large body before it is held in memory. No real request comes close to the limit."""
from __future__ import annotations

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

MAX_BODY = 64 * 1024


class BodyLimit:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        length = Headers(scope=scope).get("content-length")
        if length is None and scope["method"] not in ("GET", "HEAD", "OPTIONS"):
            messages = await _read(receive)  # sent in chunks: the size is only known by counting
            receive = _replay(messages, receive)
            too_big = sum(len(m.get("body", b"")) for m in messages) > MAX_BODY
        else:
            too_big = length is not None and (not length.isdigit() or int(length) > MAX_BODY)
        if too_big:
            error = {"error": "too_large", "message": f"Requests can be at most {MAX_BODY // 1024} KB."}
            await JSONResponse(error, 413)(scope, receive, send)
            return
        await self.app(scope, receive, send)


async def _read(receive: Receive) -> list[Message]:
    """The body's messages, stopping soon after the limit."""
    messages: list[Message] = []
    size = 0
    while size <= MAX_BODY:
        message = await receive()
        messages.append(message)
        size += len(message.get("body", b""))
        if not message.get("more_body", False):
            break
    return messages


def _replay(messages: list[Message], receive: Receive) -> Receive:
    waiting = iter(messages)

    async def replay() -> Message:
        message = next(waiting, None)
        return await receive() if message is None else message

    return replay
