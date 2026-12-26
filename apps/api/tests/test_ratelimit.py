"""Everyone is limited: each user, each friend and each address, over REST and MCP."""
from datetime import timedelta
from unittest.mock import patch

import jwt
import pytest

from twiggy_api import ratelimit
from twiggy_api.config import get_settings
from twiggy_api.ratelimit import MAX_KEYS, SlidingWindow


@pytest.fixture
def small_limits():
    """The app's own limits are too high to reach quickly in a test."""
    from twiggy_api.main import app
    layer = app.middleware_stack or app.build_middleware_stack()
    app.middleware_stack = layer
    while not isinstance(layer, ratelimit.RateLimit):
        layer = layer.app
    with patch.object(layer.users, "limit", 5), patch.object(layer.guests, "limit", 5), \
            patch.object(layer.addresses, "limit", 20):
        yield


def test_sliding_window_blocks_then_recovers():
    now = [0.0]
    w = SlidingWindow(2, 60, clock=lambda: now[0])
    assert w.allow("a") and w.allow("a")
    assert not w.allow("a")
    assert w.allow("b")
    now[0] = 61
    assert w.allow("a")


def test_a_flood_of_new_keys_cannot_fill_the_memory():
    w = SlidingWindow(2, 60, clock=lambda: 0.0)
    for i in range(MAX_KEYS + 50):
        w.allow(str(i))
    assert len(w.hits) <= MAX_KEYS


@pytest.fixture
def on_render(monkeypatch):
    """Cloudflare's address header counts only there."""
    monkeypatch.setattr(get_settings(), "render", True)


async def test_login_is_rate_limited(client, on_render):
    codes = [(await client.post("/api/auth/login", json={"email": f"x{i}@y.dev", "password": "wrongpass1"},
                                headers={"cf-connecting-ip": "10.9.9.9"})).status_code for i in range(22)]
    assert codes[0] == 401 and codes[-1] == 429


async def test_guessing_one_password_from_many_addresses_is_limited(client, on_render):
    codes = [(await client.post("/api/auth/login", json={"email": "x@y.dev", "password": "wrongpass1"},
                                headers={"cf-connecting-ip": f"10.0.0.{i}"})).status_code for i in range(61)]
    assert codes[59] == 401 and codes[60] == 429


async def test_a_made_up_address_does_not_get_around_the_limit(client):
    codes = [(await client.post("/api/auth/login", json={"email": f"x{i}@y.dev", "password": "wrongpass1"},
                                headers={"x-forwarded-for": f"1.2.3.{i}, 10.8.8.8"})).status_code for i in range(22)]
    assert codes[-1] == 429


async def test_one_busy_user_is_slowed_without_affecting_others(client, token_for, small_limits):
    busy, other = await token_for(), await token_for()
    replies = [await client.get("/api/me", headers=busy) for _ in range(6)]
    assert [r.status_code for r in replies] == [200] * 5 + [429]
    assert replies[-1].json()["error"] == "rate_limited" and int(replies[-1].headers["retry-after"]) > 0
    assert (await client.get("/api/me", headers=other)).status_code == 200


async def test_mcp_and_rest_share_the_users_limit(client, token_for, small_limits):
    user = await token_for()
    for _ in range(5):
        await client.get("/api/me", headers=user)
    assert (await client.post("/mcp", json={}, headers=user)).status_code == 429


async def test_requests_without_a_login_are_limited_by_address(client, small_limits):
    codes = [(await client.get("/api/join/none", headers={"x-guest-key": str(i)})).status_code for i in range(21)]
    assert codes[0] == 404 and codes[-1] == 429
    assert (await client.get("/health")).status_code == 200


async def test_a_browser_can_read_the_refusal(client, token_for, small_limits):
    user = {**await token_for(), "origin": "https://example.com"}
    replies = [await client.get("/api/me", headers=user) for _ in range(6)]
    assert replies[-1].status_code == 429 and replies[-1].headers["access-control-allow-origin"] == "*"


async def test_logins_last_24_hours(client, token_for):
    token = (await token_for())["Authorization"].split(" ")[1]
    claims = jwt.decode(token, options={"verify_signature": False})
    assert claims["exp"] - claims["iat"] == timedelta(hours=24).total_seconds()
