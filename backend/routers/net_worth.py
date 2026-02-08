"""
Net worth tracker router – summary, trends, assets, liabilities, goals.

Endpoints
---------
GET    /net-worth/                  – Get net worth summary
GET    /net-worth/trend             – Net worth trend over time
POST   /net-worth/assets            – Add an asset
PUT    /net-worth/assets/{id}       – Update an asset
DELETE /net-worth/assets/{id}       – Delete an asset
POST   /net-worth/liabilities       – Add a liability
PUT    /net-worth/liabilities/{id}  – Update a liability
DELETE /net-worth/liabilities/{id}  – Delete a liability
POST   /net-worth/goals             – Create a financial goal
GET    /net-worth/goals             – List all goals
GET    /net-worth/goals/{id}        – Get goal progress
"""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.database import get_db
from backend.auth import get_current_user
from backend.models.schemas import User
from backend.models.pydantic_schemas import (
    NetWorthSummaryResponse,
    NetWorthTrendResponse,
    AssetCreate,
    AssetUpdate,
    AssetResponse,
    LiabilityCreate,
    LiabilityUpdate,
    LiabilityResponse,
    GoalCreate,
    GoalResponse,
    GoalProgressResponse,
)
from backend.services.net_worth_service import (
    get_net_worth_summary,
    get_net_worth_trend,
    add_asset,
    update_asset,
    delete_asset,
    add_liability,
    update_liability,
    delete_liability,
    create_goal,
    list_goals,
    get_goal_progress,
)

router = APIRouter(prefix="/net-worth", tags=["Net Worth"])


# ── GET /net-worth/ ──────────────────────────────────────────────────
@router.get(
    "/",
    response_model=NetWorthSummaryResponse,
    summary="Get net worth summary",
)
async def summary(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> NetWorthSummaryResponse:
    try:
        return await get_net_worth_summary(
            db=db,
            user_id=current_user.id,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to compute net worth: {exc}",
        )


# ── GET /net-worth/trend ─────────────────────────────────────────────
@router.get(
    "/trend",
    response_model=NetWorthTrendResponse,
    summary="Net worth trend",
)
async def trend(
    months: int = Query(
        12,
        ge=1,
        le=120,
        description="Number of months to look back (1-120)",
    ),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> NetWorthTrendResponse:
    try:
        return await get_net_worth_trend(
            db=db,
            user_id=current_user.id,
            months=months,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to compute trend: {exc}",
        )


# ── POST /net-worth/assets ───────────────────────────────────────────
@router.post(
    "/assets",
    response_model=AssetResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add an asset",
)
async def create_asset(
    payload: AssetCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AssetResponse:
    try:
        return await add_asset(
            db=db,
            user_id=current_user.id,
            data=payload,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to add asset: {exc}",
        )


# ── PUT /net-worth/assets/{id} ───────────────────────────────────────
@router.put(
    "/assets/{asset_id}",
    response_model=AssetResponse,
    summary="Update an asset",
)
async def edit_asset(
    asset_id: int,
    payload: AssetUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AssetResponse:
    try:
        result = await update_asset(
            db=db,
            asset_id=asset_id,
            user_id=current_user.id,
            data=payload,
        )
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update asset: {exc}",
        )
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Asset not found",
        )
    return result


# ── DELETE /net-worth/assets/{id} ────────────────────────────────────
@router.delete(
    "/assets/{asset_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an asset",
)
async def remove_asset(
    asset_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    try:
        deleted = await delete_asset(
            db=db,
            asset_id=asset_id,
            user_id=current_user.id,
        )
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete asset: {exc}",
        )
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Asset not found",
        )


# ── POST /net-worth/liabilities ──────────────────────────────────────
@router.post(
    "/liabilities",
    response_model=LiabilityResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a liability",
)
async def create_liability(
    payload: LiabilityCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LiabilityResponse:
    try:
        return await add_liability(
            db=db,
            user_id=current_user.id,
            data=payload,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to add liability: {exc}",
        )


# ── PUT /net-worth/liabilities/{id} ──────────────────────────────────
@router.put(
    "/liabilities/{liability_id}",
    response_model=LiabilityResponse,
    summary="Update a liability",
)
async def edit_liability(
    liability_id: int,
    payload: LiabilityUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LiabilityResponse:
    try:
        result = await update_liability(
            db=db,
            liability_id=liability_id,
            user_id=current_user.id,
            data=payload,
        )
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update liability: {exc}",
        )
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Liability not found",
        )
    return result


# ── DELETE /net-worth/liabilities/{id} ───────────────────────────────
@router.delete(
    "/liabilities/{liability_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a liability",
)
async def remove_liability(
    liability_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    try:
        deleted = await delete_liability(
            db=db,
            liability_id=liability_id,
            user_id=current_user.id,
        )
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete liability: {exc}",
        )
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Liability not found",
        )


# ── POST /net-worth/goals ────────────────────────────────────────────
@router.post(
    "/goals",
    response_model=GoalResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a financial goal",
)
async def create_financial_goal(
    payload: GoalCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> GoalResponse:
    try:
        return await create_goal(
            db=db,
            user_id=current_user.id,
            data=payload,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create goal: {exc}",
        )


# ── GET /net-worth/goals ─────────────────────────────────────────────
@router.get(
    "/goals",
    response_model=List[GoalResponse],
    summary="List financial goals",
)
async def goals_list(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[GoalResponse]:
    try:
        return await list_goals(db=db, user_id=current_user.id)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list goals: {exc}",
        )


# ── GET /net-worth/goals/{id} ────────────────────────────────────────
@router.get(
    "/goals/{goal_id}",
    response_model=GoalProgressResponse,
    summary="Goal progress",
)
async def goal_progress(
    goal_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> GoalProgressResponse:
    try:
        result = await get_goal_progress(
            db=db,
            goal_id=goal_id,
            user_id=current_user.id,
        )
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to compute goal progress: {exc}",
        )
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Goal not found",
        )
    return result
