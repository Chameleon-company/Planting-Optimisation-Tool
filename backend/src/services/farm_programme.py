from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.vpa import Vpa


async def resolve_vpa_id_by_gs_id(session: AsyncSession, gs_id: str) -> int | None:
    """Resolve a validated Gold Standard ID exactly for the seasonal species import."""
    return await session.scalar(select(Vpa.id).where(Vpa.gs_id == gs_id))
