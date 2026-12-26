"""Group orders: everyone's diet and allergens apply to every shared dish.

The signed-in user's own rules always apply too, so naming a group can only make the rules stricter.
No agent, and no text it was tricked by, can use a group to get around the user's profile: only a friend
who joined by link can add an individual dish that the user could not eat (`group_link.py`).
"""
from __future__ import annotations

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from . import rules
from .errors import TwiggyError
from .models import Dish, GroupGuest, GroupLink, GroupMember, GroupPick, IndividualItem, User
from .schemas import GroupPerson

MAX_GROUP = 20


async def members(session: AsyncSession, user: User) -> list[GroupMember]:
    stmt = select(GroupMember).where(GroupMember.user_id == user.id).order_by(GroupMember.id)
    return list((await session.scalars(stmt)).all())


def known_allergens(person: GroupPerson) -> list[str]:
    """Normalised allergens; one we don't recognise is an error, never dropped."""
    allergens = sorted({rules.normalise_allergen(a) for a in person.allergens if a.strip()})
    unknown = [a for a in allergens if a not in rules.ALLERGENS]
    if unknown:
        raise TwiggyError("unknown_allergen", f"Unknown allergens: {unknown}", status=422,
                          supported=list(rules.ALLERGENS))
    return allergens


async def replace(session: AsyncSession, user: User, people: list[GroupPerson]) -> None:
    """Set the people the user named; an empty list goes back to ordering for the user alone.

    Friends who joined by link stay: they gave their own diet and allergies, so an agent rewriting the
    group must not be able to drop those rules. Only ending the link (`group_link.end`) removes them.
    """
    cleaned = [(p, known_allergens(p)) for p in people]
    joined = await joined_members(session, user)
    if len(people) + len(joined) > MAX_GROUP:
        raise TwiggyError("group_too_large", f"A group can have at most {MAX_GROUP} other people.", status=422)
    await session.execute(delete(GroupMember).where(GroupMember.user_id == user.id,
                                                    GroupMember.id.not_in([m.id for m in joined])))
    # An agent often repeats the people it sees in the cart: don't count a joined friend twice.
    known = {(m.name.casefold(), m.diet, tuple(m.allergens)) for m in joined}
    session.add_all(GroupMember(user_id=user.id, name=p.name.strip() or "Guest", diet=p.diet, allergens=allergens)
                    for p, allergens in cleaned
                    if (p.name.strip().casefold(), p.diet, tuple(allergens)) not in known)
    await session.flush()


async def joined_members(session: AsyncSession, user: User) -> list[GroupMember]:
    stmt = (select(GroupMember).join(GroupGuest, GroupGuest.member_id == GroupMember.id)
            .where(GroupMember.user_id == user.id).order_by(GroupMember.id))
    return list((await session.scalars(stmt)).all())


async def drop(session: AsyncSession, ids: list[int]) -> None:
    """Take people out of the group, with their individual dishes and their keys."""
    if not ids:
        return
    await session.execute(delete(IndividualItem).where(IndividualItem.member_id.in_(ids)))
    await session.execute(delete(GroupPick).where(GroupPick.member_id.in_(ids)))
    await session.execute(delete(GroupGuest).where(GroupGuest.member_id.in_(ids)))
    await session.execute(delete(GroupMember).where(GroupMember.id.in_(ids)))


async def clear(session: AsyncSession, user: User, *, ended: str) -> None:
    """End the group: everyone leaves and a shared link stops working, with the reason friends will see."""
    await drop(session, [m.id for m in await members(session, user)])
    await session.execute(update(GroupLink).where(GroupLink.user_id == user.id, GroupLink.ended.is_(None))
                          .values(ended=ended))


async def picks(session: AsyncSession, group: list[GroupMember]) -> dict[str, list[tuple[str, int]]]:
    """dish id -> [(friend's name, quantity)] for the dishes friends added themselves."""
    if not group:
        return {}
    names = {m.id: m.name for m in group}
    rows = await session.scalars(select(GroupPick).where(GroupPick.member_id.in_(names))
                                 .order_by(GroupPick.member_id))
    out: dict[str, list[tuple[str, int]]] = {}
    for pick in rows:
        out.setdefault(pick.dish_id, []).append((names[pick.member_id], pick.quantity))
    return out


async def forget_picks(session: AsyncSession, user: User, dish_id: str | None = None) -> None:
    """Dishes left the cart (one, or all of them), so nobody has added them any more."""
    mine = select(GroupMember.id).where(GroupMember.user_id == user.id)
    stmt = delete(GroupPick).where(GroupPick.member_id.in_(mine))
    await session.execute(stmt if dish_id is None else stmt.where(GroupPick.dish_id == dish_id))


async def trim_picks(session: AsyncSession, user: User, dish_id: str, left: int) -> None:
    """After a shared dish is lowered, friends can't have added more of it than there are. Latest friends first."""
    rows = await session.scalars(select(GroupPick).join(GroupMember, GroupMember.id == GroupPick.member_id)
                                 .where(GroupMember.user_id == user.id, GroupPick.dish_id == dish_id)
                                 .order_by(GroupPick.member_id))
    for pick in rows.all():
        keep = min(pick.quantity, left)
        left -= keep
        if keep:
            pick.quantity = keep
        else:
            await session.delete(pick)


def conflict(member: GroupMember, dish: Dish) -> tuple[str, str] | None:
    """(error code, message) if this person can't eat the dish."""
    if not rules.diet_allows(member.diet, dish.veg_type, dish.jain_friendly):
        return "diet_violation", f"{dish.name} is not suitable for {member.name} ({member.diet} diet)."
    hits = rules.allergen_conflicts(member.allergens, dish.allergens, dish.name)
    if hits:
        return "allergen_violation", f"{dish.name} contains {member.name}'s allergen(s): {', '.join(hits)}."
    return None


def conflicts(group: list[GroupMember], dish: Dish) -> list[tuple[str, str]]:
    return [c for m in group if (c := conflict(m, dish))]
