"""Password hashing, JWT issuing/verification and user creation."""
from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta
from functools import cache

import jwt
from anyio import CapacityLimiter, to_thread
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from . import rules
from .config import get_settings
from .errors import TwiggyError
from .models import Restaurant, User
from .schemas import Profile

_hasher = PasswordHasher()
_ALGO = "HS256"
# Hashing is slow and uses 64 MB on purpose: it runs off the event loop, a few at a time.
_hashing = CapacityLimiter(2)


@cache
def _nobodys_hash() -> str:
    return _hasher.hash(secrets.token_urlsafe())


def _verify(password: str, hashed: str | None) -> bool:
    try:
        # With no account, check against a hash nobody has, so the reply takes as long as a wrong password.
        return _hasher.verify(hashed or _nobodys_hash(), password) and hashed is not None
    except VerifyMismatchError:
        return False


async def hash_password(password: str) -> str:
    return await to_thread.run_sync(_hasher.hash, password, limiter=_hashing)


async def verify_password(password: str, hashed: str | None) -> bool:
    return await to_thread.run_sync(_verify, password, hashed, limiter=_hashing)


def issue_token(user_id: str) -> str:
    s = get_settings()
    now = datetime.now(UTC)
    payload = {"sub": user_id, "iat": now, "exp": now + timedelta(hours=s.jwt_ttl_hours)}
    return jwt.encode(payload, s.jwt_secret, algorithm=_ALGO)


def decode_token(token: str) -> str:
    try:
        payload = jwt.decode(token, get_settings().jwt_secret, algorithms=[_ALGO])
    except jwt.PyJWTError as exc:
        raise TwiggyError("unauthorized", "Invalid or expired token.", status=401) from exc
    return str(payload["sub"])


async def user_from_token(session: AsyncSession, token: str) -> User:
    user = await session.get(User, decode_token(token))
    if user is None:
        raise TwiggyError("unauthorized", "User no longer exists.", status=401)
    return user


async def lock(session: AsyncSession, user: User) -> None:
    """Changes to one user's cart, group and orders happen one at a time (Postgres; SQLite has one writer).

    Always the first lock taken, so two requests can never wait for each other.
    """
    await session.refresh(user, with_for_update=True)


async def city_centroid(session: AsyncSession, city: str) -> tuple[float, float]:
    row = (
        await session.execute(
            select(func.avg(Restaurant.lat), func.avg(Restaurant.lng)).where(
                func.lower(Restaurant.city) == city.strip().lower()
            )
        )
    ).one()
    if row[0] is None:
        raise TwiggyError("unknown_city", f"Twiggy does not deliver to '{city}' yet.", status=422)
    return float(row[0]), float(row[1])


async def apply_profile(session: AsyncSession, user: User, profile: Profile) -> User:
    """Validate and copy a profile onto a user (returns the same ORM row)."""
    allergens = sorted({rules.normalise_allergen(a) for a in profile.allergens if a.strip()})
    unknown = [a for a in allergens if a not in rules.ALLERGENS]
    if unknown:
        raise TwiggyError("unknown_allergen", f"Unknown allergens: {unknown}", status=422,
                          supported=list(rules.ALLERGENS))
    lat, lng = await city_centroid(session, profile.city)
    user.name = profile.name
    user.diet = profile.diet
    user.allergens = allergens
    user.city = profile.city.strip().title()
    user.address = profile.address or f"Twiggy test address, {user.city}"
    user.lat, user.lng = lat, lng
    user.budget = profile.budget
    return user


async def create_user(session: AsyncSession, profile: Profile, email: str | None = None,
                      password: str | None = None) -> User:
    if email:
        exists = await session.scalar(select(User.id).where(func.lower(User.email) == email.lower()))
        if exists:
            raise TwiggyError("email_taken", "An account with this email already exists.", status=409)
    user = User(
        email=(email or f"eval-{secrets.token_hex(8)}@eval.twiggy.local").lower(),
        password_hash=await hash_password(password) if password else None,
    )
    await apply_profile(session, user, profile)
    session.add(user)
    await session.flush()
    return user
