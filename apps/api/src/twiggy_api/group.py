"""Group orders: everyone's diet and allergens apply to every dish in the shared cart.

The signed-in user's own rules always apply too, so a group can only make the rules stricter.
No agent, and no text it was tricked by, can use a group to get around the user's profile.
"""
from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from . import rules
from .errors import TwiggyError
from .models import Dish, GroupMember, User
from .schemas import GroupPerson

MAX_GROUP = 20


async def members(session: AsyncSession, user: User) -> list[GroupMember]:
    stmt = select(GroupMember).where(GroupMember.user_id == user.id).order_by(GroupMember.id)
    return list((await session.scalars(stmt)).all())


async def replace(session: AsyncSession, user: User, people: list[GroupPerson]) -> None:
    """Set the whole group at once; an empty list goes back to ordering for the user alone."""
    if len(people) > MAX_GROUP:
        raise TwiggyError("group_too_large", f"A group can have at most {MAX_GROUP} other people.", status=422)
    cleaned = [(p, sorted({rules.normalise_allergen(a) for a in p.allergens if a.strip()})) for p in people]
    unknown = sorted({a for _, allergens in cleaned for a in allergens if a not in rules.ALLERGENS})
    if unknown:  # never drop an allergy we don't recognise
        raise TwiggyError("unknown_allergen", f"Unknown allergens: {unknown}", status=422,
                          supported=list(rules.ALLERGENS))
    await clear(session, user)
    session.add_all(GroupMember(user_id=user.id, name=p.name.strip() or "Guest", diet=p.diet, allergens=allergens)
                    for p, allergens in cleaned)
    await session.flush()


async def clear(session: AsyncSession, user: User) -> None:
    await session.execute(delete(GroupMember).where(GroupMember.user_id == user.id))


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
