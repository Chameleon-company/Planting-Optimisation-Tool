import os

from sqlalchemy import text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import AsyncEngine

from src.config import settings


async def test_database_url_is_set(db_engine: AsyncEngine):
    """Check the application URL and the target selected for the test session."""
    application_url = make_url(settings.DATABASE_URL)
    assert application_url == URL.create(
        "postgresql+asyncpg",
        username=settings.POSTGRES_USER,
        password=settings.POSTGRES_PASSWORD,
        host=settings.POSTGRES_HOST,
        port=int(settings.POSTGRES_PORT),
        database=settings.POSTGRES_DB,
    )
    assert application_url.database

    if configured_test_url := os.getenv("TEST_DATABASE_URL"):
        test_url = make_url(configured_test_url)
        assert db_engine.url == test_url
        assert (test_url.drivername, test_url.host, test_url.port or 5432, test_url.database) == (
            application_url.drivername,
            application_url.host,
            application_url.port,
            application_url.database,
        ), "Application settings and TEST_DATABASE_URL must target the same PostgreSQL database"
    else:
        # The local replication script uses a separate database for pytest by default.
        assert db_engine.url.database == "pot_test_db"


async def test_database_connection_success(db_engine: AsyncEngine):
    """Connect through the pytest engine and verify the database it actually reached."""
    async with db_engine.connect() as connection:
        result = await connection.execute(text("SELECT 1, current_database()"))
        assert result.one() == (1, db_engine.url.database)
