"""Over budget: the user is warned and can continue, swap a dish for a similar cheaper one, or leave one out."""
from unittest.mock import patch

import pytest


@pytest.fixture(autouse=True)
def _always_open():
    with patch("twiggy_api.rules.within_hours", return_value=True):
        yield


async def _dish_with_cheaper_size(client, h):
    """The dearer of two sizes of the same dish on one menu."""
    found = (await client.get("/api/restaurants?limit=20", headers=h)).json()["results"]
    for r in found:
        menu = (await client.get(f"/api/restaurants/{r['id']}/menu", headers=h)).json()["dishes"]
        by_name = {}
        for d in filter(lambda d: d["safe_for_you"], menu):
            by_name.setdefault(d["name"].split(" (")[0], []).append(d)
        for sizes in by_name.values():
            if len({d["price"] for d in sizes}) > 1:
                sizes.sort(key=lambda d: d["price"])
                return sizes[0], sizes[-1]
    raise AssertionError("no dish with two prices")


async def _set_budget(client, h, budget):
    me = (await client.get("/api/me", headers=h)).json()
    await client.put("/api/me", json={**me, "budget": budget}, headers=h)


async def _over_budget(client, h):
    """A cart with one dish, just over a budget that its cheaper size would fit."""
    cheap, dear = await _dish_with_cheaper_size(client, h)
    await _set_budget(client, h, cheap["price"])
    cart = (await client.post("/api/cart/items", json={"dish_id": dear["id"]}, headers=h)).json()
    return cheap, dear, cart


async def test_no_warning_within_budget(client, token_for):
    h = await token_for(diet="nonveg", budget=5000)
    assert (await client.post("/api/cart/items", json={"dish_id": "D0001"}, headers=h)).json()["budget_warning"] is None


async def test_warning_offers_a_similar_dish_within_budget_and_leaving_it_out(client, token_for):
    h = await token_for(diet="veg")
    cheap, dear, cart = await _over_budget(client, h)
    warning = cart["budget_warning"]
    assert warning["over_by"] == dear["price"] - cheap["price"]
    swap = warning["swaps"][0]
    assert swap["dish_id"] == dear["id"] and swap["new_total"] <= cheap["price"]
    assert warning["leave_out"][0] == {"dish_id": dear["id"], "name": dear["name"], "for_person": None, "new_total": 0}


async def test_the_offered_swap_works_and_ends_the_warning(client, token_for):
    h = await token_for(diet="veg")
    _, _, cart = await _over_budget(client, h)
    swap = cart["budget_warning"]["swaps"][0]
    after = (await client.post("/api/cart/swap", json={"dish_id": swap["dish_id"], "new_dish_id": swap["new_dish_id"]},
                               headers=h)).json()
    assert after["total"] == swap["new_total"] and after["budget_warning"] is None
    assert [i["dish_id"] for i in after["items"]] == [swap["new_dish_id"]]


async def test_a_swap_is_checked_like_any_dish_and_changes_nothing_when_refused(client, token_for):
    h = await token_for(diet="veg")
    _, dear, before = await _over_budget(client, h)
    r = await client.post("/api/cart/swap", json={"dish_id": dear["id"], "new_dish_id": "D0002"}, headers=h)
    assert r.status_code == 422
    assert (await client.get("/api/cart", headers=h)).json()["items"] == before["items"]


@pytest.mark.parametrize("profile", [{"diet": "jain"}, {"diet": "veg", "allergens": ["dairy"]},
                                     {"diet": "nonveg", "allergens": ["gluten", "egg"]}])
async def test_offered_dishes_are_always_safe(client, token_for, profile):
    h = await token_for(**profile)
    found = (await client.get("/api/restaurants?limit=20", headers=h)).json()["results"]
    await _set_budget(client, h, 150)
    for r in found[:8]:
        safe = {d["id"] for d in (await client.get(f"/api/restaurants/{r['id']}/menu", headers=h)).json()["dishes"]
                if d["safe_for_you"]}
        for dish in r["matching_dishes"]:
            cart = (await client.post("/api/cart/items", json={"dish_id": dish["id"], "replace_cart": True},
                                      headers=h)).json()
            offered = {s["new_dish_id"] for s in (cart["budget_warning"] or {"swaps": []})["swaps"]}
            assert offered <= safe


async def test_the_user_can_still_continue_over_budget(client, token_for):
    h = await token_for(diet="veg")
    await _over_budget(client, h)
    preview = (await client.post("/api/orders/preview", headers=h)).json()
    assert preview["cart"]["budget_warning"]["over_by"] > 0
    conf = preview["confirmation_id"]
    first = await client.post("/api/orders", json={"confirmation_id": conf}, headers=h)
    assert first.status_code == 409 and first.json()["instead_of_continuing"]["leave_out"]
    second = await client.post("/api/orders", json={"confirmation_id": conf, "confirm_over_budget": True}, headers=h)
    assert second.status_code == 200
