"""Rate limits, so that no one user, friend or address can overload the server.

Every request counts against its address, and also against its user (bearer token) or friend (guest key).
Account endpoints have tighter limits of their own. Counts live in this process, which is enough for one API
instance; the scale-out path is a Redis counter (see ARCHITECTURE.md).

Everyone using Genie reaches the API through Vercel's few addresses. With WEB_PROXY_SECRET set on both sides the
website says which visitor it is calling for; without it they share an address, so the per-address limit has to be
much higher than the per-user one. A test harness making a token per task from one address stays well inside both.
"""
from __future__ import annotations

import hashlib
import hmac
import math
import time
from collections import deque
from collections.abc import Callable

from fastapi import Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from . import auth
from .config import get_settings
from .deps import bearer
from .errors import TwiggyError

MINUTE = 60.0
PER_USER = 240
PER_GUEST = 120
PER_ADDRESS = 1200
MAX_KEYS = 10_000  # windows kept before the quiet ones are cleared out

_windows: list[SlidingWindow] = []


def rate_limited(retry_after: int) -> TwiggyError:
    return TwiggyError("rate_limited", f"Too many requests. Try again in {retry_after} seconds.", status=429,
                       retry_after=retry_after)


class SlidingWindow:
    def __init__(self, limit: int, window_s: float = MINUTE, clock: Callable[[], float] = time.monotonic) -> None:
        self.limit, self.window_s, self.clock = limit, window_s, clock
        self.hits: dict[str, deque[float]] = {}
        _windows.append(self)

    def allow(self, key: str) -> bool:
        now = self.clock()
        if key not in self.hits and len(self.hits) >= MAX_KEYS:
            self._forget_quiet(now)
        q = self.hits.setdefault(key, deque())
        while q and now - q[0] >= self.window_s:
            q.popleft()
        if len(q) >= self.limit:
            return False
        q.append(now)
        return True

    def check(self, key: str) -> None:
        if not self.allow(key):
            raise rate_limited(max(1, math.ceil(self.hits[key][0] + self.window_s - self.clock())))

    def _forget_quiet(self, now: float) -> None:
        self.hits = {k: q for k, q in self.hits.items() if q and now - q[-1] < self.window_s}
        while len(self.hits) >= MAX_KEYS:  # a flood of new keys: drop the oldest, so memory stays bounded
            del self.hits[next(iter(self.hits))]


def reset() -> None:
    """Forget every count (tests)."""
    for window in _windows:
        window.hits.clear()


def client_ip(request: Request) -> str:
    """The caller's address, from a header the caller can't choose.

    Our website names its visitor, and proves it is our website with the shared secret. Render is behind
    Cloudflare, which sets cf-connecting-ip itself; anywhere else a client could make that header up. A client
    can put anything at the start of x-forwarded-for, so only its last entry, added by the nearest proxy, is used.
    """
    settings = get_settings()
    visitor = request.headers.get("x-twiggy-visitor")
    proof = request.headers.get("x-twiggy-proxy-secret", "")
    if visitor and settings.web_proxy_secret and hmac.compare_digest(
            proof.encode(), settings.web_proxy_secret.encode()):
        return visitor.strip()
    if settings.render and (ip := request.headers.get("cf-connecting-ip")):
        return ip.strip()
    if forwarded := request.headers.get("x-forwarded-for"):
        return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


def limit(name: str, per_minute: int) -> Callable[[Request], None]:
    """A tighter limit per address for one endpoint."""
    window = SlidingWindow(per_minute)

    def dependency(request: Request) -> None:
        window.check(f"{name}:{client_ip(request)}")

    return dependency


class RateLimit:
    """ASGI middleware over the REST API and /mcp alike. /health is left out for uptime monitors."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self.addresses = SlidingWindow(PER_ADDRESS)
        self.users = SlidingWindow(PER_USER)
        self.guests = SlidingWindow(PER_GUEST)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["path"] != "/health":
            try:
                self._count(Request(scope))
            except TwiggyError as exc:
                await JSONResponse(exc.to_dict(), exc.status, exc.headers())(scope, receive, send)
                return
        await self.app(scope, receive, send)

    def _count(self, request: Request) -> None:
        self.addresses.check(client_ip(request))
        if user_id := _user(request):
            self.users.check(user_id)
        elif key := request.headers.get("x-guest-key"):
            self.guests.check(hashlib.sha256(key.encode()).hexdigest())


def _user(request: Request) -> str | None:
    """Who the token belongs to; None without a valid one (the endpoint itself then answers 401)."""
    try:
        return auth.decode_token(bearer(request.headers.get("authorization")))
    except TwiggyError:
        return None
