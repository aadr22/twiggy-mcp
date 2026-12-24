"""Group orders: one shared cart that is safe for everyone eating from it."""
from unittest.mock import patch

import pytest
from test_mcp import _token, mcp_session

RIYA = {"name": "Riya", "diet": "jain", "allergens": ["peanuts"]}
SAM = {"name": "Sam", "diet": "nonveg", "allergens": []}


@pytest.fixture(autouse=True)
def _always_open():
    with patch("twiggy_api.rules.within_hours", return_value=True):
        yield


async def _dish(s, **filters):
    found = (await s.call_tool("search_restaurants", filters)).structured_content["results"]
    return found[0]["matching_dishes"][0]


async def test_search_and_cart_respect_everyone(client):
    async with mcp_session(await _token(client, diet="nonveg", budget=5000)) as s:
        chicken = await _dish(s, query="chicken")
        group = (await s.call_tool("set_group", {"people": [RIYA, SAM]})).structured_content
        assert group["people"] == 3 and group["group"][0]["allergens"] == ["peanut"]
        assert (await s.call_tool("search_restaurants", {"query": "chicken"})).structured_content["results"] == []
        for r in (await s.call_tool("search_restaurants", {"limit": 20})).structured_content["results"]:
            assert all(d["jain_friendly"] and "peanut" not in d["allergens"] for d in r["matching_dishes"])
        refused = await s.call_tool("add_to_cart", {"dish_id": chicken["id"]})
        assert refused.is_error and "Riya" in refused.content[0].text


async def test_group_never_loosens_the_users_own_rules(client):
    async with mcp_session(await _token(client, diet="veg", allergens=["gluten"])) as s:
        await s.call_tool("set_group", {"people": [SAM]})
        assert "diet_violation" in (await s.call_tool("add_to_cart", {"dish_id": "D0002"})).content[0].text
        assert "allergen_violation" in (await s.call_tool("add_to_cart", {"dish_id": "D0003"})).content[0].text


async def test_adding_someone_later_flags_the_cart_and_blocks_the_preview(client):
    async with mcp_session(await _token(client, diet="nonveg", budget=5000)) as s:
        await s.call_tool("add_to_cart", {"dish_id": (await _dish(s, query="chicken"))["id"]})
        cart = (await s.call_tool("set_group", {"people": [RIYA]})).structured_content
        assert len(cart["conflicts"]) == 1 and "Riya" in cart["conflicts"][0]
        preview = await s.call_tool("preview_order", {})
        assert preview.is_error and "diet_violation" in preview.content[0].text


async def test_changing_the_group_after_the_preview_needs_a_new_preview(client):
    async with mcp_session(await _token(client, diet="nonveg", budget=5000)) as s:
        await s.call_tool("add_to_cart", {"dish_id": (await _dish(s, query="chicken"))["id"], "quantity": 2})
        old = (await s.call_tool("preview_order", {})).structured_content
        await s.call_tool("set_group", {"people": [RIYA]})
        blocked = await s.call_tool("place_order", {"confirmation_id": old["confirmation_id"]})
        assert blocked.is_error and "cart_changed" in blocked.content[0].text


async def test_share_is_split_and_group_ends_with_the_order(client):
    async with mcp_session(await _token(client, diet="nonveg", budget=5000)) as s:
        await s.call_tool("set_group", {"people": [SAM, {"name": "Guest 2"}]})
        cart = (await s.call_tool("add_to_cart", {"dish_id": (await _dish(s))["id"]})).structured_content
        assert cart["per_person"] == -(-cart["total"] // 3)
        p = (await s.call_tool("preview_order", {})).structured_content
        placed = await s.call_tool("place_order", {"confirmation_id": p["confirmation_id"]})
        assert not placed.is_error
        after = (await s.call_tool("view_cart", {})).structured_content
        assert after["group"] == [] and after["people"] == 1


async def test_unknown_allergy_is_refused_not_ignored(client):
    async with mcp_session(await _token(client)) as s:
        r = await s.call_tool("set_group", {"people": [{"name": "Lee", "allergens": ["kiwi"]}]})
        assert r.is_error and "unknown_allergen" in r.content[0].text
