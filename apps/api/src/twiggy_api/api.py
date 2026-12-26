"""REST endpoints for the Commerce API (Genie UI + required eval contract)."""
from __future__ import annotations

from collections import Counter
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from . import auth, cart, catalog, orders
from .deps import CURRENT_USER, DB
from .errors import TwiggyError
from .events import order_events, order_reader, sse
from .models import User
from .ratelimit import SlidingWindow, client_ip, limit, rate_limited
from .schemas import (
    CartOut,
    EvalTokenIn,
    LoginIn,
    MenuOut,
    OrderOut,
    PreviewOut,
    Profile,
    ProfileIn,
    SearchOut,
    SignupIn,
    TokenOut,
)

router = APIRouter(prefix="/api")
LOGIN_PER_ACCOUNT = SlidingWindow(60)  # guessing one password from many addresses
LOGIN_FROM_ADDRESS = SlidingWindow(10)  # lower, and per address, so a stranger can't lock the owner out
CHAT_PER_USER = SlidingWindow(12)  # each Genie turn is several paid AI calls
MAX_STREAMS_PER_USER = 5
MAX_STREAMS = 200
_streams: Counter[str] = Counter()


@router.post("/eval/token", response_model=TokenOut, tags=["eval"], dependencies=[Depends(limit("eval_token", 120))])
async def eval_token(body: EvalTokenIn, session: AsyncSession = DB) -> TokenOut:
    """Required contract: create a fresh user with this profile and return an MCP bearer token."""
    user = await auth.create_user(session, Profile(**body.model_dump()))
    return TokenOut(token=auth.issue_token(user.id))


@router.post("/auth/signup", response_model=TokenOut, tags=["auth"], dependencies=[Depends(limit("signup", 20))])
async def signup(body: SignupIn, session: AsyncSession = DB) -> TokenOut:
    profile = Profile(**body.model_dump(exclude={"email", "password"}))
    user = await auth.create_user(session, profile, email=body.email, password=body.password)
    return TokenOut(token=auth.issue_token(user.id))


@router.post("/auth/login", response_model=TokenOut, tags=["auth"], dependencies=[Depends(limit("login", 20))])
async def login(body: LoginIn, request: Request, session: AsyncSession = DB) -> TokenOut:
    LOGIN_FROM_ADDRESS.check(f"{body.email.lower()} {client_ip(request)}")
    LOGIN_PER_ACCOUNT.check(body.email.lower())
    from sqlalchemy import func, select

    user = await session.scalar(select(User).where(func.lower(User.email) == body.email.lower()))
    if not await auth.verify_password(body.password, user.password_hash if user else None) or user is None:
        raise TwiggyError("invalid_credentials", "Wrong email or password.", status=401)
    return TokenOut(token=auth.issue_token(user.id))


@router.post("/chat/turn", status_code=204, response_model=None, tags=["profile"],
             dependencies=[Depends(limit("chat", 60))])
async def chat_turn(user: User = CURRENT_USER) -> None:
    """The website asks before every Genie reply, so nobody can run up the AI bill."""
    CHAT_PER_USER.check(user.id)


class MeOut(Profile):
    id: str
    email: str


@router.get("/me", response_model=MeOut, tags=["profile"])
async def me(user: User = CURRENT_USER) -> MeOut:
    return MeOut(id=user.id, email=user.email, name=user.name, diet=user.diet,
                 allergens=user.allergens, city=user.city, address=user.address, budget=user.budget)


@router.put("/me", response_model=MeOut, tags=["profile"])
async def update_me(body: ProfileIn, user: User = CURRENT_USER,
                    session: AsyncSession = DB) -> MeOut:
    merged = await session.merge(user)
    await auth.apply_profile(session, merged, body)
    return await me(merged)


@router.get("/restaurants", response_model=SearchOut, tags=["catalog"])
async def search(query: str | None = None, cuisine: str | None = None, max_price: int | None = None,
                 min_rating: float | None = None, max_eta_minutes: int | None = None,
                 min_spice: int | None = None, max_spice: int | None = None,
                 open_now_only: bool = True, limit: int = 10, just_for_me: bool = False,
                 user: User = CURRENT_USER, session: AsyncSession = DB) -> SearchOut:
    return await catalog.search(session, user, query=query, cuisine=cuisine, max_price=max_price,
                                min_rating=min_rating, max_eta_minutes=max_eta_minutes,
                                min_spice=min_spice, max_spice=max_spice,
                                open_now_only=open_now_only, limit=limit, just_for_me=just_for_me)


@router.get("/restaurants/{restaurant_id}/menu", response_model=MenuOut, tags=["catalog"])
async def menu(restaurant_id: str, user: User = CURRENT_USER,
               session: AsyncSession = DB) -> MenuOut:
    return await catalog.menu(session, user, restaurant_id)


class AddIn(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=50)
    replace_cart: bool = False
    just_for_me: bool = False


class SetQtyIn(BaseModel):
    quantity: int = Field(ge=0, le=50)
    person: str | None = None


@router.get("/cart", response_model=CartOut, tags=["cart"])
async def get_cart(user: User = CURRENT_USER, session: AsyncSession = DB) -> CartOut:
    return await cart.view(session, user)


@router.post("/cart/items", response_model=CartOut, tags=["cart"])
async def add_item(body: AddIn, user: User = CURRENT_USER,
                   session: AsyncSession = DB) -> CartOut:
    return await cart.add(session, user, body.dish_id, body.quantity, body.replace_cart,
                          just_for_me=body.just_for_me)


@router.put("/cart/items/{dish_id}", response_model=CartOut, tags=["cart"])
async def set_item(dish_id: str, body: SetQtyIn, user: User = CURRENT_USER,
                   session: AsyncSession = DB) -> CartOut:
    return await cart.set_quantity(session, user, dish_id, body.quantity, body.person)


class SwapIn(BaseModel):
    dish_id: str
    new_dish_id: str
    person: str | None = None


@router.post("/cart/swap", response_model=CartOut, tags=["cart"])
async def swap_item(body: SwapIn, user: User = CURRENT_USER, session: AsyncSession = DB) -> CartOut:
    return await cart.swap(session, user, body.dish_id, body.new_dish_id, body.person)


@router.post("/orders/preview", response_model=PreviewOut, tags=["orders"])
async def preview(user: User = CURRENT_USER, session: AsyncSession = DB) -> PreviewOut:
    return await orders.preview(session, user)


class PlaceIn(BaseModel):
    confirmation_id: str
    confirm_high_value: bool = False
    confirm_over_budget: bool = False


@router.post("/orders", response_model=OrderOut, tags=["orders"])
async def place(body: PlaceIn, user: User = CURRENT_USER,
                session: AsyncSession = DB) -> OrderOut:
    return await orders.place(session, user, body.confirmation_id,
                              confirm_high_value=body.confirm_high_value,
                              confirm_over_budget=body.confirm_over_budget)


@router.get("/orders", response_model=list[OrderOut], tags=["orders"])
async def list_orders(user: User = CURRENT_USER,
                      session: AsyncSession = DB) -> list[OrderOut]:
    return await orders.history(session, user)


@router.get("/orders/{order_id}", response_model=OrderOut, tags=["orders"])
async def track(order_id: str, user: User = CURRENT_USER,
                session: AsyncSession = DB) -> OrderOut:
    return await orders.track(session, user, order_id)


def _too_many_streams(user_id: str) -> bool:
    """Each open stream reads the order every two seconds."""
    return _streams[user_id] >= MAX_STREAMS_PER_USER or _streams.total() >= MAX_STREAMS


async def _counted(user_id: str, events: AsyncIterator[str]) -> AsyncIterator[str]:
    if _too_many_streams(user_id):  # again, now with no wait before counting: several may have opened together
        yield sse("error", rate_limited(60).to_dict())
        return
    _streams[user_id] += 1
    try:
        async for event in events:
            yield event
    finally:
        _streams[user_id] -= 1
        if not _streams[user_id]:
            del _streams[user_id]


@router.get("/orders/{order_id}/events", tags=["orders"])
async def order_stream(order_id: str, user: User = CURRENT_USER,
                       session: AsyncSession = DB) -> StreamingResponse:
    """Live tracking over Server-Sent Events: one `order` event per status change."""
    await orders.track(session, user, order_id)  # 404 before the stream opens
    if _too_many_streams(user.id):
        raise rate_limited(60)
    return StreamingResponse(_counted(user.id, order_events(order_reader(user, order_id))),
                             media_type="text/event-stream",
                             headers={"cache-control": "no-cache", "x-accel-buffering": "no"})


@router.post("/orders/{order_id}/cancel", response_model=OrderOut, tags=["orders"])
async def cancel(order_id: str, user: User = CURRENT_USER,
                 session: AsyncSession = DB) -> OrderOut:
    return await orders.cancel(session, user, order_id)
