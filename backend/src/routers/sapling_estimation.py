import json

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from src import cache
from src.database import get_db_session
from src.dependencies import get_user_id, limiter, require_farm_access, require_role
from src.schemas.sapling_estimation import (
    PlantingGridResponse,
    PortfolioEstimationRequest,
    SaplingEstimationRequest,
    SaplingEstimationResponse,
)
from src.schemas.species_mix import SpeciesMixResponse
from src.schemas.user import Role, UserRead
from src.services import farm as farm_service
from src.services import sapling_estimation as sapling_estimation_service
from src.services import species_mix as species_mix_service

router = APIRouter(prefix="/sapling_estimation", tags=["Sapling Calculator"])
MAX_PORTFOLIO_FARMS = 20


@router.post(
    "/calculate",
    response_model=SaplingEstimationResponse,
    response_model_exclude_none=True,
)
@limiter.limit("10/minute", key_func=get_user_id)
async def get_sapling_estimation(
    request: Request,
    response: Response,
    data: SaplingEstimationRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserRead = Depends(require_role(Role.OFFICER)),
):
    """- Estimates sapling planting capacity for one or many farms.

    Inputs:
    - farm_ids: IDs of the farms to estimate
    - spacing_x: horizontal spacing between saplings
    - spacing_y: vertical spacing between saplings
    - max_slope: maximum allowed slope

    Returns a batch-shaped payload:
    - status
    - farm_count: number of farms processed
    - results: per-farm items, each with farm_id, status, an optional message
      on failure and on success, pre_slope_count,
      - aligned_count: total suitable planting capacity before baseline trees
      - baseline_tree_count: established trees already on the farm, or null if not recorded
      - additional_sapling_count: remaining capacity after baseline trees (null count is treated as 0)
        optimal_angle, rotation_average, rotation_std_dev

    Requires OFFICER role or higher.
    """
    if current_user.role == Role.OFFICER:
        user_id_filter = current_user.id
    else:
        user_id_filter = None

    farms = await farm_service.get_farm_by_id(db, data.farm_ids, user_id=user_id_filter)
    found_ids = {farm.id for farm in farms}
    missing = [farm_id for farm_id in data.farm_ids if farm_id not in found_ids]
    if not found_ids:
        raise HTTPException(
            status_code=404,
            detail=f"Farm(s) not found or not owned: {', '.join(map(str, missing))}",
        )
    if missing:
        response.status_code = status.HTTP_207_MULTI_STATUS

    authorised_farm_ids = [farm.id for farm in farms]

    service = sapling_estimation_service.SaplingEstimationService()
    estimation_data = await service.run_estimation(
        db,
        farm_ids=authorised_farm_ids,
        spacing_x=data.spacing_x,
        spacing_y=data.spacing_y,
        max_slope=data.max_slope,
    )
    for farm_id in missing:
        estimation_data["results"].append(
            {
                "status": "failed",
                "farm_id": farm_id,
                "message": "Farm not found or not owned",
            }
        )

    for farm_id in authorised_farm_ids:
        await cache.invalidate(f"grid:{farm_id}")

    return estimation_data


@router.post(
    "/portfolio",
    response_model=SaplingEstimationResponse,
    response_model_exclude_none=True,
)
@limiter.limit("10/minute", key_func=get_user_id)
async def calculate_portfolio(
    request: Request,
    response: Response,
    data: PortfolioEstimationRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserRead = Depends(require_role(Role.OFFICER)),
):
    """Estimate planting capacity for all farms owned by the authenticated user."""

    # Fetch one extra ID to detect portfolios exceeding the limit.
    farm_ids = await farm_service.list_owned_farm_ids(
        db,
        user_id=current_user.id,
        limit=MAX_PORTFOLIO_FARMS + 1,
    )

    if len(farm_ids) > MAX_PORTFOLIO_FARMS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Portfolio calculation supports a maximum of {MAX_PORTFOLIO_FARMS} farms per request.",
        )

    if not farm_ids:
        return {
            "status": "success",
            "farm_count": 0,
            "results": [],
        }

    service = sapling_estimation_service.SaplingEstimationService()
    estimation_data = await service.run_estimation(
        db,
        farm_ids=farm_ids,
        spacing_x=data.spacing_x,
        spacing_y=data.spacing_y,
        max_slope=data.max_slope,
    )

    for farm_id in farm_ids:
        await cache.invalidate(f"grid:{farm_id}")

    return estimation_data


@router.get("/{farm_id}/grid", response_model=PlantingGridResponse)
@limiter.limit("10/minute", key_func=get_user_id)
async def get_planting_grid(
    request: Request,
    farm_id: int,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserRead = Depends(require_role(Role.OFFICER)),
    _: None = Depends(require_farm_access),
):
    """
    Returns saved planting estimate points for a farm as a GeoJSON FeatureCollection.

    Requires OFFICER role or higher.
    Admins and Supervisors can access any farm.
    Officers can access only farms they own.
    """
    grid_cache_key = f"grid:{farm_id}"
    cached = await cache.get(grid_cache_key)

    if cached:
        return PlantingGridResponse(**json.loads(cached))

    grid = await sapling_estimation_service.get_planting_grid(db, farm_id)

    if not grid["features"]:
        raise HTTPException(
            status_code=404,
            detail=f"No planting estimates found for farm {farm_id}.",
        )

    await cache.set(grid_cache_key, json.dumps(grid))
    return grid


@router.get("/{farm_id}/species-mix", response_model=SpeciesMixResponse)
@limiter.limit("10/minute", key_func=get_user_id)
async def get_species_mix(
    request: Request,
    farm_id: int,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserRead = Depends(require_role(Role.OFFICER)),
    _: None = Depends(require_farm_access),
):
    """
    Returns the farm's planting plan: its additional capacity split across its
    Top fit species in three mixes, plus the seedlings to collect.

    When no mix can be shown, status is "no_mix" with a reason and a message.
    Read only: the farm's saved planting grid is never changed.

    Requires OFFICER role or higher.
    Admins and Supervisors can access any farm.
    Officers can access only farms they own.
    """
    return await species_mix_service.get_species_mix(db, farm_id)
