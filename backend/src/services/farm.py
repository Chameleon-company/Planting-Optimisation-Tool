from decimal import Decimal, InvalidOperation
from typing import Union

from geoalchemy2.shape import to_shape
from shapely.geometry import mapping
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.models import AgroforestryType, Farm, User
from src.models.boundaries import FarmBoundary
from src.schemas.farm import FarmCreate, FarmUpdate
from src.schemas.user import Role

IMPUTATION_FLAG_FIELDS = {
    "rainfall_mm": "rainfall_mm_imputed",
    "temperature_celsius": "temperature_celsius_imputed",
    "elevation_m": "elevation_m_imputed",
    "slope": "slope_imputed",
    "ph": "ph_imputed",
}


def _value_changed(existing_value, incoming_value) -> bool:
    """Return True if incoming_value differs from existing_value."""
    if existing_value is None or incoming_value is None:
        return existing_value is not incoming_value

    try:
        return Decimal(str(existing_value)) != Decimal(str(incoming_value))
    except InvalidOperation, ValueError, TypeError:
        return existing_value != incoming_value


async def create_farm_record(db: AsyncSession, farm_data: FarmCreate, user_id: int):
    # Convert Pydantic to Dict
    farm_data_dict = farm_data.model_dump()

    # Extract the Agroforestry IDs
    # We remove them from the dict so SQLAlchemy doesn't crash
    agroforestry_ids = farm_data_dict.pop("agroforestry_type_ids", [])

    # Look up the creating user so we can attach them as the initial owner.
    # (owners is now a M:M relationship, so this needs the actual User
    # object, not just the raw id.)
    owner = await db.get(User, user_id)

    # Create the Base Farm Object
    db_farm = Farm(**farm_data_dict)
    if owner is not None:
        db_farm.owners = [owner]

    # FETCH AND ATTACH (The logic for the end-user)
    if agroforestry_ids:
        # Find the actual 'AgroforestryType' objects in the DB
        # that match the IDs the user sent
        result = await db.execute(select(AgroforestryType).where(AgroforestryType.id.in_(agroforestry_ids)))
        selected_types = list(result.scalars().all())

        # Link them
        db_farm.agroforestry_type = selected_types

    # Commit to db
    db.add(db_farm)
    await db.commit()

    result = await db.execute(
        select(Farm)
        .options(
            selectinload(Farm.owners),
            selectinload(Farm.soil_texture),
            selectinload(Farm.agroforestry_type),
        )
        .where(Farm.id == db_farm.id)
    )
    return result.scalar_one()


async def get_farm_by_id(db: AsyncSession, farm_ids: list[int], user_id: int | None = None) -> list[Farm]:
    """Retrieves one or many Farm records by ID.
    If user_id is provided, results are filtered to farms owned by that user.
    """
    stmt = (
        select(Farm)
        .options(
            selectinload(Farm.soil_texture),
            selectinload(Farm.agroforestry_type),
            selectinload(Farm.owners),
        )
        .where(Farm.id.in_(farm_ids))
    )
    if user_id is not None:
        stmt = stmt.where(Farm.owners.any(User.id == user_id))

    result = await db.execute(stmt)
    return list(result.scalars().all())


async def search_farms_by_name(
    db: AsyncSession,
    term: str,
    current_user,
    limit: int = 10,
) -> list[Farm]:
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

    stmt = (
        select(Farm)
        .options(
            selectinload(Farm.soil_texture),
            selectinload(Farm.agroforestry_type),
            selectinload(Farm.owners),
        )
        .where(Farm.name.isnot(None))
        .where(Farm.name.ilike(f"%{escaped}%", escape="\\"))
        .order_by(func.similarity(Farm.name, term).desc())
        .limit(limit)
    )

    if current_user.role == Role.OFFICER:
        stmt = stmt.where(Farm.owners.any(User.id == current_user.id))

    result = await db.execute(stmt)
    return list(result.scalars().all())


async def list_farms_by_user(db: AsyncSession, user_or_id: Union[User, int]) -> list[Farm]:
    """Retrieves all Farm records owned by a specific user."""
    stmt = select(Farm).options(
        selectinload(Farm.soil_texture),
        selectinload(Farm.agroforestry_type),
        selectinload(Farm.owners),
    )

    # Check if it's a User object with Admin privileges
    if isinstance(user_or_id, User):
        if user_or_id.role != Role.ADMIN.value:
            # Only apply the .where() filter if they AREN'T an admin
            stmt = stmt.where(Farm.owners.any(User.id == user_or_id.id))

    else:  # user_or_id is an int (user ID)
        stmt = stmt.where(Farm.owners.any(User.id == user_or_id))
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def list_owned_farm_ids(
    db: AsyncSession,
    user_id: int,
    limit: int,
) -> list[int]:
    """Return a bounded list of farm IDs owned by the specified user."""
    stmt = select(Farm.id).where(Farm.owners.any(User.id == user_id)).order_by(Farm.id).limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def update_farm_record(db: AsyncSession, farm_id: int, farm_data: FarmUpdate) -> Farm | None:
    """Partially updates a farm record by ID.
    Returns the updated farm, or None if not found.
    """
    result = await db.execute(
        select(Farm)
        .options(
            selectinload(Farm.owners),
            selectinload(Farm.soil_texture),
            selectinload(Farm.agroforestry_type),
        )
        .where(Farm.id == farm_id)
    )
    db_farm = result.scalar_one_or_none()

    if db_farm is None:
        return None

    update_data = farm_data.model_dump(exclude_unset=True)

    agroforestry_ids = update_data.pop("agroforestry_type_ids", None)

    for field, value in update_data.items():
        if field in IMPUTATION_FLAG_FIELDS:
            existing_value = getattr(db_farm, field)

            if _value_changed(existing_value, value):
                flag_field = IMPUTATION_FLAG_FIELDS[field]
                setattr(db_farm, flag_field, False)

        setattr(db_farm, field, value)

    if agroforestry_ids is not None:
        result = await db.execute(select(AgroforestryType).where(AgroforestryType.id.in_(agroforestry_ids)))
        selected_types = list(result.scalars().all())
        db_farm.agroforestry_type = selected_types

    await db.commit()
    await db.refresh(db_farm)

    result = await db.execute(
        select(Farm)
        .options(
            selectinload(Farm.owners),
            selectinload(Farm.soil_texture),
            selectinload(Farm.agroforestry_type),
        )
        .where(Farm.id == db_farm.id)
    )
    return result.scalar_one()


async def set_baseline_tree_count(db: AsyncSession, farm_id: int, baseline_tree_count: int | None) -> tuple[Farm, int | None] | None:
    """Sets a farm's baseline tree count. None marks it as not recorded.
    Returns the updated farm and the previous count, or None if the farm is not found.
    """
    farms = await get_farm_by_id(db, farm_ids=[farm_id])
    if not farms:
        return None

    db_farm = farms[0]
    old_count = db_farm.baseline_tree_count
    db_farm.baseline_tree_count = baseline_tree_count
    await db.commit()

    # Reload with relationships so the response can be serialised outside the session.
    return (await get_farm_by_id(db, farm_ids=[farm_id]))[0], old_count


async def get_farm_boundary(db: AsyncSession, farm_id: int) -> dict | None:
    result = await db.execute(select(FarmBoundary).where(FarmBoundary.id == farm_id))
    boundary = result.scalar_one_or_none()
    if boundary is None:
        return None
    shape = to_shape(boundary.boundary)
    return {"type": "Feature", "geometry": mapping(shape), "properties": {"farm_id": farm_id}}


async def delete_farm_record(db: AsyncSession, farm_id: int) -> bool:
    """Deletes a farm record by ID.
    Returns True if deleted, False if not found.
    """
    result = await db.execute(select(Farm).where(Farm.id == farm_id))
    db_farm = result.scalar_one_or_none()

    if db_farm is None:
        return False

    await db.delete(db_farm)
    await db.commit()
    return True
