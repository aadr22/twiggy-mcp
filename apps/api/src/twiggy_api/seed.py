"""Create tables and load the provided dataset. Idempotent: upserts by id.

Usage: uv run python -m twiggy_api.seed [path/to/data]
"""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncEngine

from sqlalchemy import select

from .auth import create_user
from .db import SessionLocal, engine
from .models import Base, Dish, Restaurant, User
from .schemas import Profile

# Public demo logins for reviewers (documented in the README). Test data only.
DEMO_PASSWORD = "twiggy-demo-2026"
DEMO_USERS = [
    ("veg@twiggy.dev", Profile(name="Asha", diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)),
    ("jain@twiggy.dev", Profile(name="Rohan", diet="jain", allergens=["gluten"], city="Mumbai", budget=400)),
    ("nonveg@twiggy.dev", Profile(name="Imran", diet="nonveg", allergens=["shellfish"], city="Hyderabad", budget=800)),
]

DEFAULT_DATA_DIR = Path(__file__).resolve().parents[4] / "data"


def _load(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


async def create_schema(eng: AsyncEngine) -> None:
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def seed(data_dir: Path = DEFAULT_DATA_DIR) -> tuple[int, int]:
    restaurants = _load(data_dir / "restaurants.json")
    dishes = _load(data_dir / "dishes.json")
    await create_schema(engine)
    async with SessionLocal() as session, session.begin():
        for r in restaurants:
            await session.merge(Restaurant(**r))
        await session.flush()
        for d in dishes:
            await session.merge(Dish(**d))
    async with SessionLocal() as session, session.begin():
        for email, profile in DEMO_USERS:
            if not await session.scalar(select(User.id).where(User.email == email)):
                await create_user(session, profile, email=email, password=DEMO_PASSWORD)
    return len(restaurants), len(dishes)


def main() -> None:
    data_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DATA_DIR
    n_r, n_d = asyncio.run(seed(data_dir))
    print(f"seeded {n_r} restaurants, {n_d} dishes")


if __name__ == "__main__":
    main()
