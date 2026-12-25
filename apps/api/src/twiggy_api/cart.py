"""Per-user cart with guardrails enforced on every write."""
from __future__ import annotations

import hashlib
import json
import math

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from . import group as group_svc
from . import rules
from .catalog import get_restaurant
from .config import get_settings
from .errors import TwiggyError
from .models import CartItem, Dish, GroupMember, User
from .schemas import CartLine, CartOut, GroupPerson

MAX_QUANTITY_PER_LINE = 50


def check_dish_allowed(user: User, dish: Dish, group: list[GroupMember]) -> None:
    """Hard guardrail: raise if the dish is unsafe for the user or for anyone sharing the order."""
    if not rules.diet_allows(user.diet, dish.veg_type, dish.jain_friendly):
        raise TwiggyError("diet_violation",
                          f"{dish.name} ({dish.veg_type}) is not allowed for a {user.diet} diet.",
                          status=422, dish_id=dish.id)
    conflicts = rules.allergen_conflicts(user.allergens, dish.allergens, dish.name)
    if conflicts:
        raise TwiggyError("allergen_violation",
                          f"{dish.name} contains your allergen(s): {', '.join(conflicts)}.",
                          status=422, dish_id=dish.id, allergens=conflicts)
    for code, message in group_svc.conflicts(group, dish):
        raise TwiggyError(code, message, status=422, dish_id=dish.id)


async def _items(session: AsyncSession, user: User) -> list[CartItem]:
    stmt = (select(CartItem).options(selectinload(CartItem.dish).selectinload(Dish.restaurant))
            .where(CartItem.user_id == user.id).order_by(CartItem.id))
    return list((await session.scalars(stmt)).all())


async def _dish(session: AsyncSession, dish_id: str) -> Dish:
    dish = await session.get(Dish, dish_id.strip().upper())
    if dish is None:
        raise TwiggyError("dish_not_found", f"No dish with id {dish_id}.", status=404)
    return dish


async def view(session: AsyncSession, user: User) -> CartOut:
    items = await _items(session, user)
    lines = [CartLine(dish_id=i.dish.id, name=i.dish.name, quantity=i.quantity,
                      unit_price=i.dish.price, line_total=i.dish.price * i.quantity,
                      spice_level=i.dish.spice_level, veg_type=i.dish.veg_type) for i in items]
    total = sum(line.line_total for line in lines)
    restaurant = items[0].dish.restaurant if items else None
    group = await group_svc.members(session, user)
    added = await group_svc.picks(session, group)
    for line in lines:
        line.added_by = [name for name, _ in added.get(line.dish_id, [])]
    eta = None
    if restaurant is not None:
        distance = rules.haversine_km(user.lat or restaurant.lat, user.lng or restaurant.lng,
                                      restaurant.lat, restaurant.lng)
        eta = rules.eta_minutes(max(i.dish.prep_minutes for i in items), distance)
    people = len(group) + 1
    return CartOut(restaurant_id=restaurant.id if restaurant else None,
                   restaurant_name=restaurant.name if restaurant else None,
                   items=lines, total=total, eta_minutes=eta, budget=user.budget,
                   over_budget=total > user.budget,
                   group=[GroupPerson(name=m.name, diet=m.diet, allergens=m.allergens) for m in group],
                   people=people, per_person=math.ceil(total / people),
                   conflicts=[msg for i in items for _, msg in group_svc.conflicts(group, i.dish)])


async def add(session: AsyncSession, user: User, dish_id: str, quantity: int = 1,
              replace_cart: bool = False) -> CartOut:
    if not 1 <= quantity <= MAX_QUANTITY_PER_LINE:
        raise TwiggyError("invalid_quantity", f"Quantity must be 1 to {MAX_QUANTITY_PER_LINE}.", status=422)
    dish = await _dish(session, dish_id)
    check_dish_allowed(user, dish, await group_svc.members(session, user))
    restaurant = await get_restaurant(session, dish.restaurant_id)
    if not rules.accepting_orders(restaurant.is_open, restaurant.open_hours,
                                  enforce_hours=get_settings().enforce_opening_hours):
        raise TwiggyError("restaurant_closed", f"{restaurant.name} is not taking orders right now.",
                          status=409, restaurant_id=restaurant.id)
    items = await _items(session, user)
    other = [i for i in items if i.dish.restaurant_id != dish.restaurant_id]
    if other and not replace_cart:
        raise TwiggyError("different_restaurant",
                          "Your cart has items from another restaurant. Pass replace_cart=true to start a new cart.",
                          status=409, current_restaurant_id=other[0].dish.restaurant_id)
    if other:
        await clear(session, user)
        items = []
    existing = next((i for i in items if i.dish_id == dish.id), None)
    new_qty = quantity + (existing.quantity if existing else 0)
    if new_qty > MAX_QUANTITY_PER_LINE:
        raise TwiggyError("invalid_quantity", f"At most {MAX_QUANTITY_PER_LINE} of one dish.", status=422)
    if existing:
        existing.quantity = new_qty
    else:
        session.add(CartItem(user_id=user.id, dish_id=dish.id, quantity=quantity))
    await session.flush()
    return await view(session, user)


async def set_quantity(session: AsyncSession, user: User, dish_id: str, quantity: int) -> CartOut:
    if not 0 <= quantity <= MAX_QUANTITY_PER_LINE:
        raise TwiggyError("invalid_quantity", f"Quantity must be 0 to {MAX_QUANTITY_PER_LINE}.", status=422)
    item = await session.scalar(select(CartItem).where(CartItem.user_id == user.id,
                                                       CartItem.dish_id == dish_id.strip().upper()))
    if item is None:
        raise TwiggyError("not_in_cart", f"{dish_id} is not in your cart.", status=404)
    if quantity == 0:
        await session.delete(item)
        await group_svc.forget_picks(session, user, item.dish_id)
    else:
        item.quantity = quantity
    await session.flush()
    return await view(session, user)


async def set_group(session: AsyncSession, user: User, people: list[GroupPerson]) -> CartOut:
    await group_svc.replace(session, user, people)
    return await view(session, user)


async def clear(session: AsyncSession, user: User) -> None:
    await session.execute(delete(CartItem).where(CartItem.user_id == user.id))
    await group_svc.forget_picks(session, user)
    await session.flush()


def cart_hash(cart: CartOut) -> str:
    lines: list[object] = [(line.dish_id, line.quantity, line.unit_price) for line in cart.items]
    if cart.group:  # changing who is eating after the preview needs a new preview
        lines.append([p.model_dump() for p in cart.group])
    payload = json.dumps(lines)
    return hashlib.sha256(payload.encode()).hexdigest()
