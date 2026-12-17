import asyncio
import os

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncConnection,  # noqa: F401
    AsyncSession,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

# --- Application Imports ---
from src.database import get_db_session
from src.dependencies import create_access_token, limiter
from src.main import app
from src.models.soil_texture import SoilTexture
from src.models.user import User
from src.schemas.user import Role
from src.utils.security import get_password_hash


# Event Loop
@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the session."""
    policy = asyncio.get_event_loop_policy()
    loop = policy.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    """Reset the rate limiter before each test so accumulated counts from one test do not affect the next."""
    limiter.reset()


@pytest.fixture(autouse=True)
async def flush_redis():
    from src import cache

    redis = cache.get_redis()
    if redis:
        await redis.flushdb()
    yield


# Database Engine
@pytest.fixture(scope="session")
async def db_engine():
    """Provides a single, asynchronous database engine for the session."""
    test_url = os.getenv("TEST_DATABASE_URL") or "postgresql+asyncpg://postgres:devpassword@localhost:5432/pot_test_db"
    engine = create_async_engine(test_url, poolclass=NullPool, query_cache_size=0)
    yield engine
    # Dispose of the engine resources after all tests run
    await engine.dispose()


@pytest.fixture(scope="session", autouse=True)
async def setup_database(db_engine):
    yield


# Transactional Session Fixture
@pytest.fixture(scope="function")
async def async_session(db_engine):
    """Transactional session that rolls back after every test.
    Runs on replicated DB.
    """
    async with db_engine.connect() as connection:
        # Start the transaction
        transaction = await connection.begin()

        # Bind the session to the existing connection
        session = AsyncSession(bind=connection, expire_on_commit=False)

        yield session

        # Undo the transaction
        await session.close()
        await transaction.rollback()


@pytest.fixture(scope="function")
async def async_client(async_session):
    """HTTP client forced to use the test's transactional session."""

    # We define a nested function that FastAPI will call.
    # It returns the session object provided by the pytest fixture.
    async def _get_test_db():
        yield async_session

    # Link the override to your project's dependency name
    app.dependency_overrides[get_db_session] = _get_test_db

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client

    # Clean up after the test so production code isn't affected
    app.dependency_overrides.clear()


# User Fixtures
@pytest.fixture(scope="function")
async def test_admin_user(async_session: AsyncSession) -> User:
    """Fixture for creating an admin user."""
    user = User(
        name="Admin User",
        email="admin@test.com",
        hashed_password=get_password_hash("adminpassword"),
        role=Role.ADMIN.value,
        is_verified=True,
        is_approved=True,
    )
    user = await async_session.merge(user)
    await async_session.flush()
    await async_session.refresh(user)
    return user


@pytest.fixture(scope="function")
async def test_supervisor_user(async_session: AsyncSession) -> User:
    """Fixture for creating a supervisor user."""
    user = User(
        name="Supervisor User",
        email="supervisor@test.com",
        hashed_password=get_password_hash("supervisorpassword"),
        role=Role.SUPERVISOR.value,
        is_verified=True,
        is_approved=True,
    )
    user = await async_session.merge(user)
    await async_session.flush()
    await async_session.refresh(user)
    return user


@pytest.fixture(scope="function")
async def test_officer_user(async_session: AsyncSession) -> User:
    """Fixture for creating an officer user."""
    user = User(
        name="Officer User",
        email="officer@test.com",
        hashed_password=get_password_hash("officerpassword"),
        role=Role.OFFICER.value,
        is_verified=True,
        is_approved=True,
    )
    user = await async_session.merge(user)
    await async_session.flush()
    await async_session.refresh(user)
    return user


@pytest.fixture(scope="function")
async def setup_soil_texture(async_session: AsyncSession):
    """Ensures SoilTexture records exist with known IDs for tests."""
    from sqlalchemy.future import select

    textures_data = [
        {"id": 1, "name": "Test Loam"},
        {"id": 2, "name": "Test Clay"},
        {"id": 4, "name": "Test Sandy"},
    ]

    created_textures = []
    for texture_data in textures_data:
        # Check if it already exists
        result = await async_session.execute(select(SoilTexture).where(SoilTexture.id == texture_data["id"]))
        existing = result.scalar_one_or_none()

        if existing:
            created_textures.append(existing)
        else:
            new_texture = SoilTexture(**texture_data)
            async_session.add(new_texture)
            created_textures.append(new_texture)

    await async_session.flush()
    return created_textures


# Authorization Header Fixtures
@pytest.fixture(scope="function")
def admin_auth_headers(test_admin_user: User) -> dict:
    access_token = create_access_token(data={"sub": str(test_admin_user.id), "role": test_admin_user.role}, token_version=test_admin_user.token_version)
    return {"Authorization": f"Bearer {access_token}"}


@pytest.fixture(scope="function")
def supervisor_auth_headers(test_supervisor_user: User) -> dict:
    access_token = create_access_token(data={"sub": str(test_supervisor_user.id), "role": test_supervisor_user.role}, token_version=test_supervisor_user.token_version)
    return {"Authorization": f"Bearer {access_token}"}


@pytest.fixture(scope="function")
def officer_auth_headers(test_officer_user: User) -> dict:
    access_token = create_access_token(data={"sub": str(test_officer_user.id), "role": test_officer_user.role}, token_version=test_officer_user.token_version)
    return {"Authorization": f"Bearer {access_token}"}
