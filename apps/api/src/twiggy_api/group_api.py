"""REST endpoints for group links: the user's side, and the friends' side (no Twiggy account needed)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from . import group_link
from .deps import CURRENT_USER, DB
from .models import User
from .ratelimit import limit
from .schemas import GroupLinkOut, GroupPerson, GuestDish, GuestKeyOut, GuestView

router = APIRouter(prefix="/api", tags=["group"])
GUEST_KEY = Header(default=None, alias="x-guest-key")


@router.get("/group-link", response_model=GroupLinkOut | None)
async def get_link(user: User = CURRENT_USER, session: AsyncSession = DB) -> GroupLinkOut | None:
    return await group_link.active(session, user)


@router.post("/group-link", response_model=GroupLinkOut)
async def create_link(user: User = CURRENT_USER, session: AsyncSession = DB) -> GroupLinkOut:
    return await group_link.create(session, user)


@router.post("/group-link/end", response_model=None, status_code=204)
async def end_link(user: User = CURRENT_USER, session: AsyncSession = DB) -> None:
    await group_link.end(session, user)


class FriendIn(BaseModel):
    name: str = Field(max_length=40)


@router.post("/group-link/remove", response_model=GroupLinkOut | None)
async def remove_friend(body: FriendIn, user: User = CURRENT_USER, session: AsyncSession = DB) -> GroupLinkOut | None:
    return await group_link.remove_friend(session, user, body.name)


@router.get("/join/{token}", response_model=GuestView)
async def guest_view(token: str, key: str | None = GUEST_KEY, session: AsyncSession = DB) -> GuestView:
    return await group_link.view(session, token, key)


@router.post("/join/{token}", response_model=GuestKeyOut, dependencies=[Depends(limit("group_join", 60))])
async def guest_join(token: str, body: GroupPerson, session: AsyncSession = DB) -> GuestKeyOut:
    return GuestKeyOut(key=await group_link.join(session, token, body))


@router.get("/join/{token}/dishes", response_model=list[GuestDish])
async def guest_dishes(token: str, query: str | None = None, key: str | None = GUEST_KEY,
                       session: AsyncSession = DB) -> list[GuestDish]:
    return await group_link.dishes(session, token, key, query)


class GuestItemIn(BaseModel):
    dish_id: str
    shared: bool = False


@router.post("/join/{token}/add", response_model=GuestView)
async def guest_add(token: str, body: GuestItemIn, key: str | None = GUEST_KEY,
                    session: AsyncSession = DB) -> GuestView:
    return await group_link.add(session, token, key, body.dish_id, shared=body.shared)


@router.post("/join/{token}/remove", response_model=GuestView)
async def guest_remove(token: str, body: GuestItemIn, key: str | None = GUEST_KEY,
                       session: AsyncSession = DB) -> GuestView:
    return await group_link.remove(session, token, key, body.dish_id, shared=body.shared)
