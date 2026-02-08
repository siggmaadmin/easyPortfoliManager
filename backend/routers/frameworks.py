"""
Investment framework CRUD + matching router.

Endpoints
---------
POST /frameworks/              – Create a custom investment framework
GET  /frameworks/              – List all frameworks for the user
GET  /frameworks/{id}          – Retrieve framework detail
PUT  /frameworks/{id}          – Update an existing framework
DELETE /frameworks/{id}        – Delete a framework
POST /frameworks/{id}/match    – Run framework matching against a portfolio
GET  /frameworks/{id}/history  – Retrieve match history
"""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.database import get_db
from backend.auth import get_current_user
from backend.models.schemas import User
from backend.models.pydantic_schemas import (
    FrameworkCreate,
    FrameworkUpdate,
    FrameworkResponse,
    FrameworkDetailResponse,
    FrameworkMatchRequest,
    FrameworkMatchResponse,
    FrameworkMatchHistoryResponse,
)
from backend.services.framework_service import (
    create_framework,
    list_frameworks,
    get_framework,
    update_framework,
    delete_framework,
    run_framework_match,
    get_match_history,
)

router = APIRouter(prefix="/frameworks", tags=["Frameworks"])


# ── helpers ───────────────────────────────────────────────────────────
async def _ensure_owner(
    db: AsyncSession,
    framework_id: int,
    user_id: int,
):
    """Fetch a framework and verify ownership."""
    framework = await get_framework(db=db, framework_id=framework_id)
    if framework is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Framework not found",
        )
    if framework.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this framework",
        )
    return framework


# ── POST /frameworks/ ────────────────────────────────────────────────
@router.post(
    "/",
    response_model=FrameworkResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create investment framework",
)
async def create(
    payload: FrameworkCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FrameworkResponse:
    try:
        framework = await create_framework(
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
            detail=f"Failed to create framework: {exc}",
        )
    return framework


# ── GET /frameworks/ ──────────────────────────────────────────────────
@router.get(
    "/",
    response_model=List[FrameworkResponse],
    summary="List user frameworks",
)
async def list_all(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[FrameworkResponse]:
    try:
        return await list_frameworks(db=db, user_id=current_user.id)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list frameworks: {exc}",
        )


# ── GET /frameworks/{id} ─────────────────────────────────────────────
@router.get(
    "/{framework_id}",
    response_model=FrameworkDetailResponse,
    summary="Get framework detail",
)
async def get_by_id(
    framework_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FrameworkDetailResponse:
    try:
        framework = await _ensure_owner(db, framework_id, current_user.id)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve framework: {exc}",
        )
    return framework


# ── PUT /frameworks/{id} ─────────────────────────────────────────────
@router.put(
    "/{framework_id}",
    response_model=FrameworkResponse,
    summary="Update framework",
)
async def update(
    framework_id: int,
    payload: FrameworkUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FrameworkResponse:
    await _ensure_owner(db, framework_id, current_user.id)
    try:
        updated = await update_framework(
            db=db,
            framework_id=framework_id,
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
            detail=f"Failed to update framework: {exc}",
        )
    return updated


# ── DELETE /frameworks/{id} ───────────────────────────────────────────
@router.delete(
    "/{framework_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete framework",
)
async def delete(
    framework_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    await _ensure_owner(db, framework_id, current_user.id)
    try:
        await delete_framework(db=db, framework_id=framework_id)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete framework: {exc}",
        )


# ── POST /frameworks/{id}/match ──────────────────────────────────────
@router.post(
    "/{framework_id}/match",
    response_model=FrameworkMatchResponse,
    summary="Run framework matching against a portfolio",
)
async def match(
    framework_id: int,
    payload: FrameworkMatchRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FrameworkMatchResponse:
    await _ensure_owner(db, framework_id, current_user.id)
    try:
        result = await run_framework_match(
            db=db,
            framework_id=framework_id,
            portfolio_id=payload.portfolio_id,
            user_id=current_user.id,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Framework matching failed: {exc}",
        )
    return result


# ── GET /frameworks/{id}/history ─────────────────────────────────────
@router.get(
    "/{framework_id}/history",
    response_model=List[FrameworkMatchHistoryResponse],
    summary="Get framework match history",
)
async def match_history(
    framework_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[FrameworkMatchHistoryResponse]:
    await _ensure_owner(db, framework_id, current_user.id)
    try:
        return await get_match_history(db=db, framework_id=framework_id)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve match history: {exc}",
        )
