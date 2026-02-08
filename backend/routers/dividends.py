"""
Dividend analytics router – history, projections, calendar, yield, DRIP.

Endpoints
---------
GET  /dividends/portfolio/{portfolio_id}    – Dividend history for portfolio
GET  /dividends/projection/{portfolio_id}   – Future income projection
GET  /dividends/calendar/{portfolio_id}     – Upcoming dividend calendar
GET  /dividends/yield/{portfolio_id}        – Yield metrics
POST /dividends/drip-simulate               – DRIP (reinvestment) simulation
"""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.database import get_db
from backend.auth import get_current_user
from backend.models.schemas import User
from backend.models.pydantic_schemas import (
    DividendPortfolioHistoryResponse,
    DividendProjectionResponse,
    DividendCalendarResponse,
    DividendYieldResponse,
    DRIPSimulateRequest,
    DRIPSimulateResponse,
)
from backend.services.dividend_service import (
    get_portfolio_dividend_history,
    get_income_projection,
    get_dividend_calendar,
    get_yield_metrics,
    simulate_drip,
)
from backend.services.portfolio_service import get_portfolio

router = APIRouter(prefix="/dividends", tags=["Dividends"])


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


# ── GET /dividends/portfolio/{portfolio_id} ──────────────────────────
@router.get(
    "/portfolio/{portfolio_id}",
    response_model=List[DividendPortfolioHistoryResponse],
    summary="Dividend history for a portfolio",
)
async def dividend_history(
    portfolio_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[DividendPortfolioHistoryResponse]:
    await _verify_portfolio_access(db, portfolio_id, current_user.id)
    try:
        return await get_portfolio_dividend_history(
            db=db,
            portfolio_id=portfolio_id,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve dividend history: {exc}",
        )


# ── GET /dividends/projection/{portfolio_id} ─────────────────────────
@router.get(
    "/projection/{portfolio_id}",
    response_model=DividendProjectionResponse,
    summary="Income projection",
)
async def projection(
    portfolio_id: int,
    months: int = Query(
        12,
        ge=1,
        le=120,
        description="Projection horizon in months (1-120)",
    ),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DividendProjectionResponse:
    await _verify_portfolio_access(db, portfolio_id, current_user.id)
    try:
        return await get_income_projection(
            db=db,
            portfolio_id=portfolio_id,
            months=months,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate projection: {exc}",
        )


# ── GET /dividends/calendar/{portfolio_id} ───────────────────────────
@router.get(
    "/calendar/{portfolio_id}",
    response_model=List[DividendCalendarResponse],
    summary="Upcoming dividend calendar",
)
async def calendar(
    portfolio_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[DividendCalendarResponse]:
    await _verify_portfolio_access(db, portfolio_id, current_user.id)
    try:
        return await get_dividend_calendar(
            db=db,
            portfolio_id=portfolio_id,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve dividend calendar: {exc}",
        )


# ── GET /dividends/yield/{portfolio_id} ──────────────────────────────
@router.get(
    "/yield/{portfolio_id}",
    response_model=DividendYieldResponse,
    summary="Yield metrics",
)
async def yield_metrics(
    portfolio_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DividendYieldResponse:
    await _verify_portfolio_access(db, portfolio_id, current_user.id)
    try:
        return await get_yield_metrics(
            db=db,
            portfolio_id=portfolio_id,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to compute yield metrics: {exc}",
        )


# ── POST /dividends/drip-simulate ────────────────────────────────────
@router.post(
    "/drip-simulate",
    response_model=DRIPSimulateResponse,
    summary="DRIP simulation",
)
async def drip_simulate(
    payload: DRIPSimulateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DRIPSimulateResponse:
    """Simulate dividend reinvestment over a specified number of years."""
    try:
        result = await simulate_drip(
            db=db,
            user_id=current_user.id,
            holding_id=payload.holding_id,
            years=payload.years,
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
            detail=f"DRIP simulation failed: {exc}",
        )
    return result
