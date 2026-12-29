from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.user import User
from src.schemas.constants import Role
from src.schemas.user import UserCreate, UserUpdate
from src.services.authentication import invalidate_access_tokens
from src.utils.security import get_password_hash


async def get_user_by_id(db: AsyncSession, user_id: int):
    """Retrieves a User ORM object by ID."""
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def create_user(db: AsyncSession, user: UserCreate) -> User:
    """Creates a new user. Raises ValueError if the email is already registered."""
    normalized_email = user.email.strip().lower()
    result = await db.execute(select(User).filter(User.email == normalized_email))
    if result.scalar_one_or_none():
        raise ValueError("Email already registered")

    db_user = User(
        email=normalized_email,
        name=user.name,
        hashed_password=get_password_hash(user.password),
        role=Role.OFFICER,
        requested_role=user.role,
    )
    db.add(db_user)
    await db.commit()
    await db.refresh(db_user)
    return db_user


async def count_active_admins(db: AsyncSession) -> int:
    """Returns how many accounts are active admins (approved, verified and active)."""
    result = await db.execute(
        select(func.count())
        .select_from(User)
        .where(
            User.role == Role.ADMIN,
            User.is_approved.is_(True),
            User.is_verified.is_(True),
            User.is_active.is_(True),
        )
    )
    return result.scalar_one()


async def lock_active_admin_ids(db: AsyncSession) -> list[int]:
    """Locks the active admin rows until the transaction ends and returns their IDs.

    Use this instead of count_active_admins() when the admins decide whether a change is allowed.
    A second request that needs the same rows waits for the first to commit and then sees the
    updated admins, so two requests can no longer both pass the last-admin check. The IDs also let
    the caller confirm that the person making the request is still an active admin.
    """
    result = await db.execute(
        select(User.id)
        .where(
            User.role == Role.ADMIN,
            User.is_approved.is_(True),
            User.is_verified.is_(True),
            User.is_active.is_(True),
        )
        .order_by(User.id)
        .with_for_update()
    )
    return list(result.scalars().all())


async def lock_active_admins(db: AsyncSession) -> int:
    """Locks the active admin rows (see lock_active_admin_ids) and returns how many there are."""
    return len(await lock_active_admin_ids(db))


async def list_users(db: AsyncSession, skip: int = 0, limit: int = 100) -> list[User]:
    """Returns a paginated list of all users."""
    result = await db.execute(select(User).offset(skip).limit(limit))
    return list(result.scalars().all())


async def list_pending_users(db: AsyncSession) -> list[User]:
    """Returns all users awaiting admin approval, oldest first."""
    result = await db.execute(select(User).where(User.is_approved.is_(False)).order_by(User.id))
    return list(result.scalars().all())


async def approve_user(db: AsyncSession, user_id: int, role: Role) -> User | None:
    """Approves a pending user and assigns their effective role.

    Returns None if the user does not exist.
    """
    result = await db.execute(select(User).where(User.id == user_id))
    db_user = result.scalar_one_or_none()
    if db_user is None:
        return None

    db_user.role = Role(role).value
    db_user.is_approved = True

    await db.commit()
    await db.refresh(db_user)
    return db_user


async def update_user(db: AsyncSession, user_id: int, user: UserUpdate) -> User | None:
    """Updates an existing user. Returns None if the user does not exist."""
    result = await db.execute(select(User).filter(User.id == user_id))
    db_user = result.scalar_one_or_none()
    if db_user is None:
        return None

    if user.email is not None:
        if user.email != db_user.email:
            dup = await db.execute(select(User).filter(User.email == user.email, User.id != user_id))
            if dup.scalar_one_or_none():
                raise ValueError("Email already registered")
        db_user.email = user.email
    if user.name is not None:
        db_user.name = user.name
    if user.password is not None:
        db_user.hashed_password = get_password_hash(user.password)
        await invalidate_access_tokens(db, db_user.id)
    if user.role is not None:
        db_user.role = user.role

    await db.commit()
    await db.refresh(db_user)
    return db_user


async def delete_user(db: AsyncSession, user_id: int) -> bool:
    """Deletes a user by ID. Returns False if the user does not exist."""
    result = await db.execute(select(User).filter(User.id == user_id))
    db_user = result.scalar_one_or_none()
    if db_user is None:
        return False

    await db.delete(db_user)
    await db.commit()
    return True
