"""Problems found by the security audit of 2026-12-26, one test for each so they stay fixed."""
import asyncio
import time
from unittest.mock import patch

import pytest
from test_group_link import RIYA, SAM, Friend

from twiggy_api import api, auth, ratelimit
from twiggy_api.config import DEV_SECRET, EXAMPLE_SECRET, Settings, check_secret, get_settings
from twiggy_api.db import SessionLocal
from twiggy_api.models import Dish

PG = "postgresql://u:p@db/x"


@pytest.fixture(autouse=True)
def _always_open():
    with patch("twiggy_api.rules.within_hours", return_value=True):
        yield


@pytest.fixture
async def shared(client, token_for):
    host = await token_for(diet="nonveg", budget=5000)
    link = (await client.post("/api/group-link", headers=host)).json()
    return host, lambda: Friend(client, f"/api/join/{link['token']}")


# --- Orders -------------------------------------------------------------------------------------------

async def _previewed(client, h, dish="D0001"):
    assert (await client.post("/api/cart/items", json={"dish_id": dish}, headers=h)).status_code == 200
    return (await client.post("/api/orders/preview", headers=h)).json()["confirmation_id"]


@pytest.mark.parametrize("change", [{"address": "Somewhere else"}, {"diet": "jain"}, {"allergens": ["shellfish"]}])
async def test_a_profile_change_after_the_preview_voids_it(client, token_for, change):
    h = await token_for(diet="nonveg", budget=5000)
    old = await _previewed(client, h)
    me = (await client.get("/api/me", headers=h)).json()
    assert (await client.put("/api/me", json={**me, **change}, headers=h)).status_code == 200
    r = await client.post("/api/orders", json={"confirmation_id": old}, headers=h)
    assert r.json()["error"] == "cart_changed"


async def test_a_dish_that_became_unsafe_after_the_preview_is_not_ordered(client, token_for):
    h = await token_for(diet="veg", allergens=["shellfish"], budget=5000)
    confirmation = await _previewed(client, h)
    async with SessionLocal() as s, s.begin():
        dish = await s.get(Dish, "D0001")
        before, dish.allergens = dish.allergens, ["shellfish"]
    try:
        r = await client.post("/api/orders", json={"confirmation_id": confirmation}, headers=h)
        assert r.json()["error"] == "allergen_violation"
    finally:
        async with SessionLocal() as s, s.begin():
            (await s.get(Dish, "D0001")).allergens = before


async def test_adds_at_the_same_moment_all_count(client, token_for):
    if get_settings().database_url.startswith("sqlite"):
        pytest.skip("SQLite has no row locks; this runs against Postgres")
    h = await token_for(diet="nonveg", budget=5000)
    codes = await asyncio.gather(*(client.post("/api/cart/items", json={"dish_id": "D0001"}, headers=h)
                                   for _ in range(8)))
    assert [r.status_code for r in codes] == [200] * 8
    items = (await client.get("/api/cart", headers=h)).json()["items"]
    assert [i["quantity"] for i in items] == [8]


# --- Group orders -------------------------------------------------------------------------------------

async def test_the_user_can_remove_one_friend_and_their_dishes(client, shared):
    host, friend = shared
    riya, sam = friend(), friend()
    await riya.join(RIYA)
    await sam.join(SAM)
    dish = next(d for d in await riya.dishes() if d["safe_for_all"])["dish_id"]
    await riya.add(dish, shared=True)
    await sam.add(dish, shared=True)
    await sam.add(dish)
    assert (await client.get("/api/group-link", headers=host)).json()["friends"] == ["Riya", "Sam"]
    left = await client.post("/api/group-link/remove", json={"name": "Sam"}, headers=host)
    assert left.json()["friends"] == ["Riya"]
    cart = (await client.get("/api/cart", headers=host)).json()
    assert [(i["quantity"], i["added_by"], i["for_person"]) for i in cart["items"]] == [(1, ["Riya"], None)]
    assert (await sam.add(dish)).json()["error"] == "not_joined"
    assert (await riya.add(dish)).status_code == 200
    gone = await client.post("/api/group-link/remove", json={"name": "Sam"}, headers=host)
    assert gone.status_code == 404


async def test_two_friends_cannot_use_the_same_name(shared):
    _, friend = shared
    assert (await friend().join(SAM)).status_code == 200
    assert (await friend().join({**RIYA, "name": "sam"})).json()["error"] == "name_taken"


async def test_lowering_a_shared_dish_forgets_who_added_the_rest(client, shared):
    host, friend = shared
    sam = friend()
    await sam.join(SAM)
    dish = (await sam.dishes())[0]["dish_id"]
    for _ in range(3):
        await sam.add(dish, shared=True)
    await client.put(f"/api/cart/items/{dish}", json={"quantity": 1}, headers=host)
    await client.put(f"/api/cart/items/{dish}", json={"quantity": 3}, headers=host)  # two are the user's own now
    assert (await sam.view())["items"][0]["mine"] == 1
    await client.post("/api/group-link/end", headers=host)
    cart = (await client.get("/api/cart", headers=host)).json()
    assert cart["items"][0]["quantity"] == 2


# --- Logins -------------------------------------------------------------------------------------------

async def test_strangers_cannot_lock_someone_out_with_wrong_passwords(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "render", True)
    account = {"email": "lockme@example.com", "password": "right-password-1"}
    signup = {**account, "diet": "veg", "city": "Bengaluru"}
    assert (await client.post("/api/auth/signup", json=signup)).status_code == 200
    for _ in range(12):
        await client.post("/api/auth/login", json={**account, "password": "wrong"},
                          headers={"cf-connecting-ip": "10.0.0.1"})
    mine = await client.post("/api/auth/login", json=account, headers={"cf-connecting-ip": "10.0.0.2"})
    assert mine.status_code == 200


async def test_an_unknown_email_takes_as_long_as_a_wrong_password():
    with patch.object(auth, "_verify", wraps=auth._verify) as verify:
        assert not await auth.verify_password("guess", None)
    assert verify.call_count == 1


async def test_hashing_a_password_does_not_hold_up_other_requests(client):
    def slow(*_):
        time.sleep(0.3)
        return False

    with patch.object(auth, "_verify", slow):
        login = asyncio.create_task(client.post("/api/auth/login", json={"email": "a@b.dev", "password": "x"}))
        await asyncio.sleep(0.1)
        started = time.perf_counter()
        assert (await client.get("/health")).status_code == 200
        assert time.perf_counter() - started < 0.15 and not login.done()
        assert (await login).status_code == 401


@pytest.mark.parametrize("secret", [DEV_SECRET, EXAMPLE_SECRET, "short"])
@pytest.mark.parametrize("where", [{"database_url": PG}, {"render": True}])
def test_a_public_or_short_secret_is_refused_in_production(secret, where):
    with pytest.raises(RuntimeError):
        check_secret(Settings(_env_file=None, jwt_secret=secret, **where))


def test_the_example_secret_is_the_one_in_the_example_file():
    from pathlib import Path
    example = (Path(__file__).resolve().parents[3] / ".env.example").read_text()
    assert f"JWT_SECRET={EXAMPLE_SECRET}\n" in example


# --- Load ---------------------------------------------------------------------------------------------

async def test_a_huge_request_is_refused_before_it_is_read(client):
    big = "x" * 70_000
    assert (await client.post("/api/auth/login", content=big)).status_code == 413

    async def chunks():  # no content-length to go by
        for _ in range(70):
            yield b"x" * 1000

    assert (await client.post("/api/auth/login", content=chunks())).status_code == 413


async def test_a_normal_request_in_chunks_still_works(client):
    async def chunks():
        yield b'{"diet":"veg","allergens":[],'
        yield b'"city":"Bengaluru","budget":300}'

    r = await client.post("/api/eval/token", content=chunks(), headers={"content-type": "application/json"})
    assert r.status_code == 200


@pytest.mark.parametrize("field", [{"address": "x" * 301}, {"name": "x" * 121}, {"allergens": ["milk"] * 21}])
async def test_profile_fields_have_a_maximum_length(client, token_for, field):
    h = await token_for()
    me = (await client.get("/api/me", headers=h)).json()
    assert (await client.put("/api/me", json={**me, **field}, headers=h)).status_code == 422


async def test_chat_turns_are_limited_per_user(client, token_for):
    h, other = await token_for(), await token_for()
    codes = [(await client.post("/api/chat/turn", headers=h)).status_code for _ in range(13)]
    assert codes == [204] * 12 + [429]
    assert (await client.post("/api/chat/turn", headers=other)).status_code == 204
    assert (await client.post("/api/chat/turn")).status_code == 401


async def _endless():
    while True:
        yield "event: order\n\n"


async def test_live_tracking_streams_are_limited_when_they_open_together():
    streams = [api._counted("u1", _endless()) for _ in range(api.MAX_STREAMS_PER_USER + 1)]
    first = [await anext(s) for s in streams]
    assert first[:-1] == ["event: order\n\n"] * api.MAX_STREAMS_PER_USER and "rate_limited" in first[-1]
    for s in streams:
        await s.aclose()
    assert not api._streams


async def test_live_tracking_has_a_limit_for_everyone_together():
    with patch.object(api, "MAX_STREAMS", 1):
        a, b = api._counted("u1", _endless()), api._counted("u2", _endless())
        assert await anext(a) == "event: order\n\n" and "rate_limited" in await anext(b)
        await a.aclose()
        await b.aclose()


# --- Whose address counts -----------------------------------------------------------------------------

class _Request:
    client = None

    def __init__(self, **headers):
        self.headers = {k.replace("_", "-"): v for k, v in headers.items()}


def test_cloudflares_address_header_only_counts_behind_cloudflare(monkeypatch):
    request = _Request(cf_connecting_ip="1.1.1.1", x_forwarded_for="2.2.2.2, 3.3.3.3")
    assert ratelimit.client_ip(request) == "3.3.3.3"
    monkeypatch.setattr(get_settings(), "render", True)
    assert ratelimit.client_ip(request) == "1.1.1.1"


def test_the_websites_visitors_are_told_apart_only_with_the_shared_secret(monkeypatch):
    def seen(secret):
        return ratelimit.client_ip(_Request(x_forwarded_for="9.9.9.9", x_twiggy_visitor="7.7.7.7",
                                            x_twiggy_proxy_secret=secret))

    assert seen("") == "9.9.9.9"  # nothing configured: the header never counts
    monkeypatch.setattr(get_settings(), "web_proxy_secret", "s" * 32)
    assert seen("wrong") == "9.9.9.9" and seen("s" * 32) == "7.7.7.7"
