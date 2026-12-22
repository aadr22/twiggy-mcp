from twiggy_api.db import async_database_url


def test_neon_url_becomes_asyncpg():
    url = "postgresql://u:p@ep-x.neon.tech/twiggy?sslmode=require&channel_binding=require"
    assert async_database_url(url) == "postgresql+asyncpg://u:p@ep-x.neon.tech/twiggy?ssl=require"


def test_other_urls_untouched():
    assert async_database_url("sqlite+aiosqlite:///./twiggy.db") == "sqlite+aiosqlite:///./twiggy.db"
    assert async_database_url("postgres://u:p@h/db") == "postgresql+asyncpg://u:p@h/db"
