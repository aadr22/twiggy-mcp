"""Group orders by link: friends join with their own diet and allergies and add dishes themselves.

A friend acts on the user's cart through the same guarded functions as the user, so every dish still has
to be safe for the user and everyone in the group. A friend can never preview, place or see an order.
Joining and adding both change the cart hash, so nothing can slip in after the user has said yes.
"""
from __future__ import annotations

import secrets
import unicodedata
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from . import cart as cart_svc
from . import catalog, rules
from . import group as group_svc
from .errors import TwiggyError
from .models import CartItem, GroupGuest, GroupLink, GroupMember, GroupPick, User
from .schemas import GroupLinkOut, GroupPerson, GuestDish, GuestLine, GuestView

LINK_TTL = timedelta(hours=3)
MAX_ITEMS_PER_GUEST = 5
MAX_NAME = 24
MAX_NAME_WORDS = 3


def _is_name(name: str) -> bool:
    """Friends' names reach the AI through the cart, so they are kept to what a name in any script needs."""
    letters = all(unicodedata.category(c)[0] in "LM" or c in " .'-\u2019" for c in name)
    return (letters and 0 < len(name) <= MAX_NAME and len(name.split()) <= MAX_NAME_WORDS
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
    return GroupLinkOut(token=link.token, expires_at=_aware(link.expires_at)) if link else None


async def create(session: AsyncSession, user: User) -> GroupLinkOut:
    """The user's open link, or a new one."""
    if existing := await active(session, user):
        return existing
    link = GroupLink(token=secrets.token_urlsafe(16), user_id=user.id, expires_at=datetime.now(UTC) + LINK_TTL)
    session.add(link)
    await session.flush()
    return GroupLinkOut(token=link.token, expires_at=link.expires_at)


async def end(session: AsyncSession, user: User) -> None:
    """Stop the group order: friends leave and the dishes they added go with them."""
    joined = [m.id for m in await group_svc.joined_members(session, user)]
    if joined:
        for pick in list(await session.scalars(select(GroupPick).where(GroupPick.member_id.in_(joined)))):
            await _take_out(session, user, pick.dish_id, pick.quantity)
    await group_svc.clear(session, user, ended="closed")
    await session.flush()


async def _link(session: AsyncSession, token: str, *, change: bool = False) -> tuple[GroupLink, User]:
    """The link and its owner. `change` requires it to be open and locks it, so friends act one at a time."""
    link = await session.get(GroupLink, token, with_for_update=change or None)
    host = await session.get(User, link.user_id) if link else None
    if link is None or host is None:
        raise TwiggyError("link_not_found", "This group link doesn't exist.", status=404)
    if change and _status(link) != "open":
        raise TwiggyError("link_ended", "This group order has ended.", status=409)
    return link, host


async def _guest(session: AsyncSession, link: GroupLink, key: str | None) -> GroupMember | None:
    if not key:
        return None
    return await session.scalar(select(GroupMember).join(GroupGuest, GroupGuest.member_id == GroupMember.id)
                                .where(GroupGuest.key == key, GroupGuest.link_token == link.token))


async def _joined(session: AsyncSession, token: str, key: str | None) -> tuple[User, GroupMember]:
    link, host = await _link(session, token, change=True)
    member = await _guest(session, link, key)
    if member is None:
        raise TwiggyError("not_joined", "Join the group order first.", status=401)
    return host, member


async def join(session: AsyncSession, token: str, person: GroupPerson) -> str:
    """Add a friend to the group and return the key they act with."""
    link, host = await _link(session, token, change=True)
    name = " ".join(person.name.split())
    if not _is_name(name):
        raise TwiggyError("invalid_name", f"Use just your name: letters only, up to {MAX_NAME_WORDS} words and "
                          f"{MAX_NAME} characters.", status=422)
    allergens = group_svc.known_allergens(person)
    if len(await group_svc.members(session, host)) >= group_svc.MAX_GROUP:
        raise TwiggyError("group_too_large", "This group is full.", status=409)
    member = GroupMember(user_id=host.id, name=name, diet=person.diet, allergens=allergens)
    session.add(member)
    await session.flush()
    key = secrets.token_urlsafe(32)
    session.add(GroupGuest(key=key, link_token=link.token, member_id=member.id))
    await session.flush()
    return key


async def view(session: AsyncSession, token: str, key: str | None) -> GuestView:
    link, host = await _link(session, token)
    base = GuestView(host=host.name.split(" ")[0] or "Your friend", status=_status(link), joined=False)
    member = await _guest(session, link, key)
    if member is None or base.status != "open":  # the cart is only for people in the group
        return base
    cart = await cart_svc.view(session, host)
    mine = {p.dish_id: p.quantity for p in await _picks(session, member)}
    return base.model_copy(update={
        "joined": True, "you": GroupPerson(name=member.name, diet=member.diet, allergens=member.allergens),
        "restaurant_name": cart.restaurant_name, "people": cart.people, "total": cart.total,
        "per_person": cart.per_person, "needs_change": bool(cart.conflicts),
        "items": [GuestLine(dish_id=i.dish_id, name=i.name, quantity=i.quantity, price=i.unit_price,
                            mine=min(mine.get(i.dish_id, 0), i.quantity), veg_type=i.veg_type) for i in cart.items]})


async def dishes(session: AsyncSession, token: str, key: str | None, query: str | None) -> list[GuestDish]:
    """Dishes safe for the whole group: from the cart's restaurant, or from any while the cart is empty."""
    host, _ = await _joined(session, token, key)
    q = (query or "").strip().lower()
    cart = await cart_svc.view(session, host)
    if cart.restaurant_id:
        menu = await catalog.menu(session, host, cart.restaurant_id)
        found = [(menu.restaurant.name, d) for d in menu.dishes if d.safe_for_you and q in d.name.lower()]
    else:
        results = (await catalog.search(session, host, query=q or None, limit=catalog.MAX_RESULTS)).results
        found = [(r.name, d) for r in results for d in r.matching_dishes]
    found.sort(key=lambda f: (-f[1].rating, f[1].price))
    return [GuestDish(dish_id=d.id, name=d.name, restaurant_name=restaurant, price=d.price, veg_type=d.veg_type,
                      spice_level=d.spice_level) for restaurant, d in found[:30]]


async def add(session: AsyncSession, token: str, key: str | None, dish_id: str) -> GuestView:
    host, member = await _joined(session, token, key)
    picks = await _picks(session, member)
    if sum(p.quantity for p in picks) >= MAX_ITEMS_PER_GUEST:
        raise TwiggyError("too_many_items", f"Each friend can add up to {MAX_ITEMS_PER_GUEST} items.", status=409)
    dish_id = dish_id.strip().upper()
    try:
        await cart_svc.add(session, host, dish_id, 1)  # every guardrail runs here
    except TwiggyError as exc:
        raise _for_guest(exc) from exc
    mine = next((p for p in picks if p.dish_id == dish_id), None)
    if mine:
        mine.quantity += 1
    else:
        session.add(GroupPick(member_id=member.id, dish_id=dish_id, quantity=1))
    await session.flush()
    return await view(session, token, key)


async def remove(session: AsyncSession, token: str, key: str | None, dish_id: str) -> GuestView:
    """Take back one of the friend's own items; other people's are out of reach."""
    host, member = await _joined(session, token, key)
    pick = await session.get(GroupPick, (member.id, dish_id.strip().upper()))
    if pick is None:
        raise TwiggyError("not_yours", "You can only remove dishes you added.", status=403)
    if pick.quantity > 1:
        pick.quantity -= 1
    else:
        await session.delete(pick)
    await session.flush()
    await _take_out(session, host, pick.dish_id, 1)
    return await view(session, token, key)


def _for_guest(exc: TwiggyError) -> TwiggyError:
    """The cart's own messages say whose diet or allergy is the problem; that is private to the user."""
    if exc.code in ("diet_violation", "allergen_violation"):
        return TwiggyError("not_safe_for_group", "Someone in this group can't eat that dish.", status=422)
    if exc.code == "different_restaurant":
        return TwiggyError(exc.code, "The group is already ordering from another restaurant.", status=409)
    return exc


async def _picks(session: AsyncSession, member: GroupMember) -> list[GroupPick]:
    return list((await session.scalars(select(GroupPick).where(GroupPick.member_id == member.id))).all())


async def _take_out(session: AsyncSession, host: User, dish_id: str, quantity: int) -> None:
    current = await session.scalar(select(func.sum(CartItem.quantity)).where(
        CartItem.user_id == host.id, CartItem.dish_id == dish_id))
    if current:
        await cart_svc.set_quantity(session, host, dish_id, max(0, current - quantity))
