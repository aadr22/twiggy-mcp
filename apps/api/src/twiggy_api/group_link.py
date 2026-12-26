"""Group orders by link: friends join with their own diet and allergies and add dishes themselves.

A friend acts on the user's cart through the same guarded functions as the user. A dish they share has to be
safe for the user and everyone in the group; an individual dish has to be safe for that friend. A friend
can never preview, place or see an order.
Joining and adding both change the cart hash, so nothing can slip in after the user has said yes.
"""
from __future__ import annotations

import secrets
import unicodedata
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from . import auth, rules
from . import cart as cart_svc
from . import group as group_svc
from .config import get_settings
from .errors import TwiggyError
from .models import (
    CartItem,
    Dish,
    GroupGuest,
    GroupLink,
    GroupMember,
    GroupPick,
    IndividualItem,
    Restaurant,
    User,
)
from .schemas import GroupLinkOut, GroupPerson, GuestDish, GuestLine, GuestView

LINK_TTL = timedelta(hours=3)
MAX_ITEMS_PER_GUEST = 5
MAX_DISHES = 30
MAX_NAME = 24
MAX_NAME_WORDS = 3
RESERVED = {cart_svc.ME, "you"}  # how the cart refers to the user


def _is_name(name: str) -> bool:
    """Friends' names reach the AI through the cart, so they are kept to what a name in any script needs."""
    letters = all(unicodedata.category(c)[0] in "LM" or c in " .'-\u2019" for c in name)
    return (letters and name.casefold() not in RESERVED and 0 < len(name) <= MAX_NAME
            and len(name.split()) <= MAX_NAME_WORDS
            and not rules.wrap_untrusted(name)["suspicious"])


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def _status(link: GroupLink) -> str:
    if link.ended:
        return link.ended
    return "open" if _aware(link.expires_at) > datetime.now(UTC) else "expired"


async def active(session: AsyncSession, user: User) -> GroupLinkOut | None:
    link = await session.scalar(select(GroupLink).where(
        GroupLink.user_id == user.id, GroupLink.ended.is_(None), GroupLink.expires_at > datetime.now(UTC))
        .order_by(GroupLink.expires_at.desc()).limit(1))
    if link is None:
        return None
    return GroupLinkOut(token=link.token, expires_at=_aware(link.expires_at),
                        friends=[m.name for m in await group_svc.joined_members(session, user)])


async def create(session: AsyncSession, user: User) -> GroupLinkOut:
    """The user's open link, or a new one."""
    await auth.lock(session, user)
    if existing := await active(session, user):
        return existing
    link = GroupLink(token=secrets.token_urlsafe(16), user_id=user.id, expires_at=datetime.now(UTC) + LINK_TTL)
    session.add(link)
    await session.flush()
    return GroupLinkOut(token=link.token, expires_at=link.expires_at)


async def end(session: AsyncSession, user: User) -> None:
    """Stop the group order: friends leave and the dishes they added go with them."""
    await auth.lock(session, user)
    await _send_off(session, user, await group_svc.joined_members(session, user))
    await group_svc.clear(session, user, ended="closed")
    await cart_svc.fold_individual(session, user)


async def remove_friend(session: AsyncSession, user: User, name: str) -> GroupLinkOut | None:
    """The user takes one friend out: their key stops working and their dishes go."""
    await auth.lock(session, user)
    wanted = name.strip().casefold()
    leaving = [m for m in await group_svc.joined_members(session, user) if m.name.casefold() == wanted]
    if not leaving:
        raise TwiggyError("not_in_group", f"No friend called {name} joined by link.", status=404)
    await _send_off(session, user, leaving)
    if not await group_svc.members(session, user):
        await cart_svc.fold_individual(session, user)
    return await active(session, user)


async def _send_off(session: AsyncSession, user: User, leaving: list[GroupMember]) -> None:
    """Friends leave, and the dishes they added go with them."""
    ids = [m.id for m in leaving]
    picked = [(p.dish_id, p.quantity) for p in
              await session.scalars(select(GroupPick).where(GroupPick.member_id.in_(ids)))]
    await group_svc.drop(session, ids)
    for dish_id, quantity in picked:
        await _take_out(session, user, dish_id, quantity)


async def _link(session: AsyncSession, token: str) -> tuple[GroupLink, User]:
    """The link and its owner."""
    link = await session.get(GroupLink, token)
    host = await session.get(User, link.user_id) if link else None
    if link is None or host is None:
        raise TwiggyError("link_not_found", "This group link doesn't exist.", status=404)
    return link, host


async def _open(session: AsyncSession, token: str, *, change: bool = True) -> tuple[GroupLink, User]:
    """The same for a link that still works. `change` makes friends and the user act one at a time."""
    link, host = await _link(session, token)
    if change:
        await auth.lock(session, host)
        await session.refresh(link)  # the order may have been placed while we waited
    if _status(link) != "open":
        raise TwiggyError("link_ended", "This group order has ended.", status=409)
    return link, host


async def _guest(session: AsyncSession, link: GroupLink, key: str | None) -> GroupMember | None:
    if not key:
        return None
    return await session.scalar(select(GroupMember).join(GroupGuest, GroupGuest.member_id == GroupMember.id)
                                .where(GroupGuest.key == key, GroupGuest.link_token == link.token))


async def _joined(session: AsyncSession, token: str, key: str | None, *,
                  change: bool = True) -> tuple[User, GroupMember]:
    link, host = await _open(session, token, change=change)
    member = await _guest(session, link, key)
    if member is None:
        raise TwiggyError("not_joined", "Join the group order first.", status=401)
    return host, member


async def join(session: AsyncSession, token: str, person: GroupPerson) -> str:
    """Add a friend to the group and return the key they act with."""
    link, host = await _open(session, token)
    name = " ".join(person.name.split())
    if not _is_name(name):
        raise TwiggyError("invalid_name", f"Use just your name: letters only, up to {MAX_NAME_WORDS} words and "
                          f"{MAX_NAME} characters.", status=422)
    allergens = group_svc.known_allergens(person)
    if len(await group_svc.members(session, host)) >= group_svc.MAX_GROUP:
        raise TwiggyError("group_too_large", "This group is full.", status=409)
    if name.casefold() in {m.name.casefold() for m in await group_svc.joined_members(session, host)}:
        raise TwiggyError("name_taken", f"Someone called {name} already joined. Add an initial.", status=409)
    member = GroupMember(user_id=host.id, name=name, diet=person.diet, allergens=allergens)
    session.add(member)
    await session.flush()
    key = secrets.token_urlsafe(32)
    session.add(GroupGuest(key=key, link_token=link.token, member_id=member.id))
    await session.flush()
    return key


async def view(session: AsyncSession, token: str, key: str | None) -> GuestView:
    link, host = await _link(session, token)
    base = GuestView(host=host.name.split(" ")[0], status=_status(link), joined=False)
    member = await _guest(session, link, key)
    if member is None or base.status != "open":  # the cart is only for people in the group
        return base
    cart = await cart_svc.view(session, host)
    mine = {p.dish_id: p.quantity for p in await _picks(session, member)}
    own = await _own(session, member)
    items = [GuestLine(dish_id=i.dish_id, name=i.name, quantity=i.quantity, price=i.unit_price, shared=True,
                       mine=min(mine.get(i.dish_id, 0), i.quantity), veg_type=i.veg_type)
             for i in cart.items if i.for_person is None]
    items += [GuestLine(dish_id=i.dish_id, name=i.dish.name, quantity=i.quantity, price=i.dish.price, shared=False,
                        mine=i.quantity, veg_type=i.dish.veg_type) for i in own]
    return base.model_copy(update={
        "joined": True, "you": GroupPerson(name=member.name, diet=member.diet, allergens=member.allergens),
        "restaurant_name": cart.restaurant_name, "people": cart.people, "total": cart.total, "items": items,
        "your_share": cart.per_person + sum(i.dish.price * i.quantity for i in own),
        "needs_change": bool(cart.conflicts)})


async def dishes(session: AsyncSession, token: str, key: str | None, query: str | None) -> list[GuestDish]:
    """Dishes safe for this friend: from the cart's restaurant, or from any while the cart is empty."""
    host, member = await _joined(session, token, key, change=False)
    cart = await cart_svc.view(session, host)
    stmt = (select(Dish).join(Restaurant).options(selectinload(Dish.restaurant))
            .where(func.lower(Restaurant.city) == host.city.lower()).order_by(Dish.rating.desc(), Dish.price, Dish.id))
    if cart.restaurant_id:
        stmt = stmt.where(Dish.restaurant_id == cart.restaurant_id)
    if q := (query or "").strip():
        stmt = stmt.where(Dish.name.icontains(q, autoescape=True))
    group = await group_svc.members(session, host)
    found: list[GuestDish] = []
    for dish in await session.scalars(stmt):
        r = dish.restaurant
        if group_svc.conflict(member, dish) or not rules.accepting_orders(
                r.is_open, r.open_hours, enforce_hours=get_settings().enforce_opening_hours):
            continue
        found.append(GuestDish(dish_id=dish.id, name=dish.name, restaurant_name=r.name, price=dish.price,
                               veg_type=dish.veg_type, spice_level=dish.spice_level,
                               safe_for_all=cart_svc.safe_for_all(host, dish, group)))
        if len(found) == MAX_DISHES:
            break
    return found


async def add(session: AsyncSession, token: str, key: str | None, dish_id: str, *, shared: bool) -> GuestView:
    host, member = await _joined(session, token, key)
    picks, own = await _picks(session, member), await _own(session, member)
    if sum(i.quantity for i in (*picks, *own)) >= MAX_ITEMS_PER_GUEST:
        raise TwiggyError("too_many_items", f"Each friend can add up to {MAX_ITEMS_PER_GUEST} items.", status=409)
    dish_id = dish_id.strip().upper()
    try:  # every guardrail runs in here
        await cart_svc.add(session, host, dish_id, friend=None if shared else member)
    except TwiggyError as exc:
        raise _for_guest(exc) from exc
    if shared:
        mine = next((p for p in picks if p.dish_id == dish_id), None)
        if mine:
            mine.quantity += 1
        else:
            session.add(GroupPick(member_id=member.id, dish_id=dish_id, quantity=1))
        await session.flush()
    return await view(session, token, key)


async def remove(session: AsyncSession, token: str, key: str | None, dish_id: str, *, shared: bool) -> GuestView:
    """Take back one of the friend's own items; other people's are out of reach."""
    host, member = await _joined(session, token, key)
    dish_id = dish_id.strip().upper()
    mine = await _picks(session, member) if shared else await _own(session, member)
    item = next((i for i in mine if i.dish_id == dish_id), None)
    if item is None:
        raise TwiggyError("not_yours", "You can only remove dishes you added.", status=403)
    if item.quantity > 1:
        item.quantity -= 1
    else:
        await session.delete(item)
    await session.flush()
    if shared:
        await _take_out(session, host, dish_id, 1)
    return await view(session, token, key)


def _for_guest(exc: TwiggyError) -> TwiggyError:
    """The cart's own messages say whose diet or allergy is the problem; that is private to the user."""
    if exc.code in ("diet_violation", "allergen_violation"):
        return TwiggyError("not_safe_for_group", "That dish isn't safe for everyone it would be for.", status=422)
    if exc.code == "different_restaurant":
        return TwiggyError(exc.code, "The group is already ordering from another restaurant.", status=409)
    return exc


async def _own(session: AsyncSession, member: GroupMember) -> list[IndividualItem]:
    return list(await session.scalars(select(IndividualItem).options(selectinload(IndividualItem.dish))
                                      .where(IndividualItem.member_id == member.id).order_by(IndividualItem.id)))


async def _picks(session: AsyncSession, member: GroupMember) -> list[GroupPick]:
    return list((await session.scalars(select(GroupPick).where(GroupPick.member_id == member.id))).all())


async def _take_out(session: AsyncSession, host: User, dish_id: str, quantity: int) -> None:
    current = await session.scalar(select(func.sum(CartItem.quantity)).where(
        CartItem.user_id == host.id, CartItem.dish_id == dish_id))
    if current:
        await cart_svc.set_quantity(session, host, dish_id, max(0, current - quantity))
