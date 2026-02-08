"""
Portfolio rebalancing router – allocation, drift, targets, trade generation.

Endpoints
---------
GET  /rebalancing/allocation/{portfolio_id}       – Current allocation breakdown
GET  /rebalancing/drift/{portfolio_id}             – Drift from target model
POST /rebalancing/target                           – Set target allocation model
GET  /rebalancing/target                           – Get target allocation model
POST /rebalancing/generate-trades/{portfolio_id}   – Generate rebalancing trades
POST /rebalancing/tax-aware/{portfolio_id}         – Tax-aware rebalancing trades
"""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.database import get_db
from backend.auth import get_current_user
from backend.models.schemas import User
from backend.models.pydantic_schemas import (
    AllocationResponse,
    DriftAnalysisResponse,
    TargetAllocationCreate,
    TargetAllocationResponse,
    RebalanceTradeResponse,
    TaxAwareRebalanceRequest,
    TaxAwareRebalanceResponse,
)
from backend.services.rebalancing_service import (
    get_current_allocation,
    get_drift_analysis,
    set_target_allocation,
    get_target_allocation,
    generate_rebalance_trades,
    generate_tax_aware_trades,
)
from backend.services.portfolio_service import get_portfolio

router = APIRouter(prefix="/rebalancing", tags=["Rebalancing"])


# ── helpers ───────────────────────────────────────────────────────────
async def _verify_portfolio_access(
    db: AsyncSession,
    portfolio_id: int,
    user_id: int,
) -> None:
    portfolio = await get_portfolio(db=db, portfolio_id=portfolio_id)
    if portfolio is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found",
        )
    if portfolio.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this portfolio",
        )


# ── GET /rebalancing/allocation/{portfolio_id} ───────────────────────
@router.get(
    "/allocation/{portfolio_id}",
    response_model=AllocationResponse,
    summary="Current allocation breakdown",
)
async def allocation(
    portfolio_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AllocationResponse:
    await _verify_portfolio_access(db, portfolio_id, current_user.id)
    try:
        return await get_current_allocation(
            db=db,
            portfolio_id=portfolio_id,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to compute allocation: {exc}",
        )


# ── GET /rebalancing/drift/{portfolio_id} ────────────────────────────
@router.get(
    "/drift/{portfolio_id}",
    response_model=DriftAnalysisResponse,
    summary="Drift from target allocation",
)
async def drift(
    portfolio_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DriftAnalysisResponse:
    await _verify_portfolio_access(db, portfolio_id, current_user.id)
    try:
        return await get_drift_analysis(
            db=db,
            portfolio_id=portfolio_id,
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
            detail=f"Failed to compute drift: {exc}",
        )


# ── POST /rebalancing/target ─────────────────────────────────────────
@router.post(
    "/target",
    response_model=TargetAllocationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Set target allocation model",
)
async def set_target(
    payload: TargetAllocationCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TargetAllocationResponse:
    try:
        return await set_target_allocation(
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
            detail=f"Failed to set target allocation: {exc}",
        )


# ── GET /rebalancing/target ──────────────────────────────────────────
@router.get(
    "/target",
    response_model=TargetAllocationResponse,
    summary="Get target allocation model",
)
async def get_target(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TargetAllocationResponse:
    try:
        result = await get_target_allocation(
            db=db,
            user_id=current_user.id,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve target allocation: {exc}",
        )
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No target allocation model set",
        )
    return result


# ── POST /rebalancing/generate-trades/{portfolio_id} ─────────────────
@router.post(
    "/generate-trades/{portfolio_id}",
    response_model=List[RebalanceTradeResponse],
    summary="Generate rebalancing trades",
)
async def generate_trades(
    portfolio_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[RebalanceTradeResponse]:
    await _verify_portfolio_access(db, portfolio_id, current_user.id)
    try:
        return await generate_rebalance_trades(
            db=db,
            portfolio_id=portfolio_id,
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
            detail=f"Trade generation failed: {exc}",
        )


# ── POST /rebalancing/tax-aware/{portfolio_id} ───────────────────────
@router.post(
    "/tax-aware/{portfolio_id}",
    response_model=TaxAwareRebalanceResponse,
    summary="Tax-aware rebalancing",
)
async def tax_aware(
    portfolio_id: int,
    payload: TaxAwareRebalanceRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TaxAwareRebalanceResponse:
    await _verify_portfolio_access(db, portfolio_id, current_user.id)
    try:
        return await generate_tax_aware_trades(
            db=db,
            portfolio_id=portfolio_id,
            user_id=current_user.id,
            max_tax_impact=payload.max_tax_impact,
            wash_sale_check=payload.wash_sale_check,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Tax-aware rebalancing failed: {exc}",
        )
