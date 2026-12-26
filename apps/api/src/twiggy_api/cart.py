"""Per-user cart with guardrails enforced on every write.

A group order has two sections. Shared dishes must be safe for the user and everyone in the group.
Individual dishes are for one person and must be safe for that person.
"""
from __future__ import annotations

import hashlib
import json
import math

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from . import auth, budget, rules
from . import group as group_svc
from .catalog import get_restaurant
from .config import get_settings
from .errors import TwiggyError
from .models import CartItem, Dish, GroupMember, IndividualItem, User
from .schemas import BudgetWarning, CartLine, CartOut, GroupPerson, Share

MAX_QUANTITY_PER_LINE = 50
ME = "me"  # for_person of the user's own individual dishes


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


def safe_for_all(user: User, dish: Dish, group: list[GroupMember]) -> bool:
    try:
        check_dish_allowed(user, dish, group)
    except TwiggyError:
        return False
    return True


def check_individual(user: User, dish: Dish, member: GroupMember | None) -> None:
    """The dish must be safe for the one person eating it: a friend, or the user (None)."""
    if member is None:
        return check_dish_allowed(user, dish, [])
    if problem := group_svc.conflict(member, dish):
        raise TwiggyError(*problem, status=422, dish_id=dish.id)


async def _items(session: AsyncSession, user: User) -> list[CartItem]:
    stmt = (select(CartItem).options(selectinload(CartItem.dish).selectinload(Dish.restaurant))
            .where(CartItem.user_id == user.id).order_by(CartItem.id))
    return list((await session.scalars(stmt)).all())


async def individual_items(session: AsyncSession, user: User) -> list[IndividualItem]:
    stmt = (select(IndividualItem).options(selectinload(IndividualItem.dish).selectinload(Dish.restaurant))
            .where(IndividualItem.user_id == user.id).order_by(IndividualItem.id))
    return list((await session.scalars(stmt)).all())


async def _dish(session: AsyncSession, dish_id: str) -> Dish:
    dish = await session.get(Dish, dish_id.strip().upper())
    if dish is None:
        raise TwiggyError("dish_not_found", f"No dish with id {dish_id}.", status=404)
    return dish


def _line(dish: Dish, quantity: int, **extra: object) -> CartLine:
    return CartLine(dish_id=dish.id, name=dish.name, quantity=quantity, unit_price=dish.price,
                    line_total=dish.price * quantity, spice_level=dish.spice_level, veg_type=dish.veg_type, **extra)


async def view(session: AsyncSession, user: User) -> CartOut:
    group = await group_svc.members(session, user)
    names = {m.id: m.name for m in group}
    added = await group_svc.picks(session, group)
    shared = [(_line(i.dish, i.quantity, added_by=[name for name, _ in added.get(i.dish_id, [])]), i.dish)
              for i in await _items(session, user)]
    individual = [(_line(i.dish, i.quantity, for_person=names.get(i.member_id, ME)), i.dish, i.member_id)
                  for i in await individual_items(session, user)]
    pairs = shared + [(line, dish) for line, dish, _ in individual]
    total = sum(line.line_total for line, _ in pairs)
    restaurant = pairs[0][1].restaurant if pairs else None
    eta = None
    if restaurant is not None:
        distance = rules.haversine_km(user.lat or restaurant.lat, user.lng or restaurant.lng,
                                      restaurant.lat, restaurant.lng)
        eta = rules.eta_minutes(max(dish.prep_minutes for _, dish in pairs), distance)
    people = len(group) + 1
    per_person = math.ceil(sum(line.line_total for line, _ in shared) / people)
    owed = {member: per_person for member in (None, *names)}
    for line, _, member in individual:
        owed[member] += line.line_total
    return CartOut(restaurant_id=restaurant.id if restaurant else None,
                   restaurant_name=restaurant.name if restaurant else None,
                   items=[line for line, _ in pairs], total=total, eta_minutes=eta, budget=user.budget,
                   over_budget=total > user.budget,
                   group=[GroupPerson(name=m.name, diet=m.diet, allergens=m.allergens) for m in group],
                   people=people, per_person=per_person,
                   shares=[Share(name=names.get(m, ME), amount=n) for m, n in owed.items()] if group else [],
                   conflicts=[msg for _, dish in shared for _, msg in group_svc.conflicts(group, dish)],
                   keep_separate=_keep_separate(user, group, individual),
                   budget_warning=await _budget_warning(session, user, group, shared, individual, total))


def _keep_separate(user: User, group: list[GroupMember],
                   individual: list[tuple[CartLine, Dish, int | None]]) -> list[str]:
    """Individual dishes that contain an allergen of someone else at the table."""
    notes = []
    for line, dish, eater in individual:
        others = [(m.name, m.allergens) for m in group if m.id != eater]
        if eater is not None:
            others.append(("You", user.allergens))
        for name, allergens in others:
            if hits := rules.allergen_conflicts(allergens, dish.allergens, dish.name):
                verb = "are" if name == "You" else "is"
                notes.append(f"{dish.name} (for {line.for_person}) contains {', '.join(hits)}, which {name} "
                             f"{verb} allergic to. Keep it separate.")
    return notes


async def _budget_warning(session: AsyncSession, user: User, group: list[GroupMember],
                          shared: list[tuple[CartLine, Dish]], individual: list[tuple[CartLine, Dish, int | None]],
                          total: int) -> BudgetWarning | None:
    if total <= user.budget:
        return None
    pairs = shared + [(line, dish) for line, dish, _ in individual]
    menu = list(await session.scalars(select(Dish).where(Dish.restaurant_id == pairs[0][1].restaurant_id)))
    members = {m.id: m for m in group}
    eaters = {id(line): members.get(eater) for line, _, eater in individual}  # by line: names can repeat

    def allowed(line: CartLine, dish: Dish) -> bool:
        if id(line) not in eaters:
            return safe_for_all(user, dish, group)
        eater = eaters[id(line)]
        return safe_for_all(user, dish, []) if eater is None else group_svc.conflict(eater, dish) is None

    return budget.warning(pairs, menu, total, user.budget, allowed)


async def check_all(session: AsyncSession, user: User) -> None:
    """Every dish against whoever eats it now: a profile or the group may have changed since it was added."""
    group = await group_svc.members(session, user)
    members = {m.id: m for m in group}
    for item in await _items(session, user):
        check_dish_allowed(user, item.dish, group)
    for item in await individual_items(session, user):
        check_individual(user, item.dish, members[item.member_id] if item.member_id else None)


async def add(session: AsyncSession, user: User, dish_id: str, quantity: int = 1, replace_cart: bool = False,
              *, just_for_me: bool = False, friend: GroupMember | None = None) -> CartOut:
    """Add a shared dish, or an individual one for the user or for a friend.

    `friend` is only ever passed for someone who joined by link and is adding it themselves. An agent has no
    way to name one, or it could invent a guest to get past the user's own diet and allergies.
    """
    if not 1 <= quantity <= MAX_QUANTITY_PER_LINE:
        raise TwiggyError("invalid_quantity", f"Quantity must be 1 to {MAX_QUANTITY_PER_LINE}.", status=422)
    await auth.lock(session, user)
    dish = await _dish(session, dish_id)
    group = await group_svc.members(session, user)
    individual = friend is not None or (just_for_me and bool(group))
    if individual:
        check_individual(user, dish, friend)
    else:
        check_dish_allowed(user, dish, group)
    restaurant = await get_restaurant(session, dish.restaurant_id)
    if not rules.accepting_orders(restaurant.is_open, restaurant.open_hours,
                                  enforce_hours=get_settings().enforce_opening_hours):
        raise TwiggyError("restaurant_closed", f"{restaurant.name} is not taking orders right now.",
                          status=409, restaurant_id=restaurant.id)
    shared, own = await _items(session, user), await individual_items(session, user)
    other = [i for i in (*shared, *own) if i.dish.restaurant_id != dish.restaurant_id]
    if other and not replace_cart:
        raise TwiggyError("different_restaurant",
                          "Your cart has items from another restaurant. Pass replace_cart=true to start a new cart.",
                          status=409, current_restaurant_id=other[0].dish.restaurant_id)
    if other:
        await clear(session, user)
        shared, own = [], []
    eater = friend.id if friend else None
    existing = next((i for i in own if i.dish_id == dish.id and i.member_id == eater), None) if individual \
        else next((i for i in shared if i.dish_id == dish.id), None)
    if existing:
        if existing.quantity + quantity > MAX_QUANTITY_PER_LINE:
            raise TwiggyError("invalid_quantity", f"At most {MAX_QUANTITY_PER_LINE} of one dish.", status=422)
        existing.quantity += quantity
    elif individual:
        session.add(IndividualItem(user_id=user.id, member_id=eater, dish_id=dish.id, quantity=quantity))
    else:
        session.add(CartItem(user_id=user.id, dish_id=dish.id, quantity=quantity))
    await session.flush()
    return await view(session, user)


async def _find(session: AsyncSession, user: User, dish_id: str, person: str | None) -> CartItem | IndividualItem:
    """The cart line for a dish: the shared one, or a person's. With no person, any line of that dish."""
    dish_id = dish_id.strip().upper()
    if person is None:
        shared = next((i for i in await _items(session, user) if i.dish_id == dish_id), None)
        if shared:
            return shared
    names = {m.id: m.name for m in await group_svc.members(session, user)}
    for item in await individual_items(session, user):
        eater = names.get(item.member_id, ME)
        if item.dish_id == dish_id and (person is None or eater.casefold() == person.strip().casefold()):
            return item
    raise TwiggyError("not_in_cart", f"{dish_id} is not in your cart.", status=404)


async def set_quantity(session: AsyncSession, user: User, dish_id: str, quantity: int,
                       person: str | None = None) -> CartOut:
    if not 0 <= quantity <= MAX_QUANTITY_PER_LINE:
        raise TwiggyError("invalid_quantity", f"Quantity must be 0 to {MAX_QUANTITY_PER_LINE}.", status=422)
    await auth.lock(session, user)
    item = await _find(session, user, dish_id, person)
    if quantity:
        item.quantity = quantity
        if isinstance(item, CartItem):
            await group_svc.trim_picks(session, user, item.dish_id, quantity)
    else:
        await session.delete(item)
        if isinstance(item, CartItem):
            await group_svc.forget_picks(session, user, item.dish_id)
    await session.flush()
    return await view(session, user)


async def swap(session: AsyncSession, user: User, dish_id: str, new_dish_id: str, person: str | None = None) -> CartOut:
    """Replace a dish with another in the same quantity, for the same people and under the same checks."""
    await auth.lock(session, user)
    item = await _find(session, user, dish_id, person)
    quantity = item.quantity
    individual = isinstance(item, IndividualItem)
    friend = await session.get(GroupMember, item.member_id) if individual and item.member_id else None
    await set_quantity(session, user, dish_id, 0, person)
    return await add(session, user, new_dish_id, quantity, just_for_me=individual, friend=friend)


async def fold_individual(session: AsyncSession, user: User) -> None:
    """With no group left there is only the user, so their individual dishes become ordinary ones."""
    shared = {i.dish_id: i for i in await _items(session, user)}
    for item in await individual_items(session, user):
        if item.dish_id in shared:
            line = shared[item.dish_id]
            line.quantity = min(MAX_QUANTITY_PER_LINE, line.quantity + item.quantity)
        else:
            session.add(CartItem(user_id=user.id, dish_id=item.dish_id, quantity=item.quantity))
        await session.delete(item)
    await session.flush()


async def set_group(session: AsyncSession, user: User, people: list[GroupPerson]) -> CartOut:
    await auth.lock(session, user)
    await group_svc.replace(session, user, people)
    if not await group_svc.members(session, user):
        await fold_individual(session, user)
    return await view(session, user)


async def clear(session: AsyncSession, user: User) -> None:
    await session.execute(delete(CartItem).where(CartItem.user_id == user.id))
    await session.execute(delete(IndividualItem).where(IndividualItem.user_id == user.id))
    await group_svc.forget_picks(session, user)
    await session.flush()


def cart_hash(cart: CartOut, user: User) -> str:
    """What the user said yes to: the dishes, who eats them, where they go and the rules they were checked by."""
    lines: list[object] = [(line.dish_id, line.quantity, line.unit_price, *filter(None, [line.for_person]))
                           for line in cart.items]
    lines.append([user.address, user.diet, user.allergens])
    if cart.group:  # changing who is eating after the preview needs a new preview
        lines.append([p.model_dump() for p in cart.group])
    payload = json.dumps(lines)
    return hashlib.sha256(payload.encode()).hexdigest()
