"""
Benchmark comparison router – CRUD, performance comparison, risk, attribution.

Endpoints
---------
GET    /benchmarks/                          – List user benchmarks
POST   /benchmarks/                          – Add a benchmark
DELETE /benchmarks/{id}                      – Remove a benchmark
GET    /benchmarks/compare/{portfolio_id}    – Compare portfolio vs benchmarks
GET    /benchmarks/risk-metrics/{portfolio_id} – Risk-adjusted metrics
GET    /benchmarks/attribution/{portfolio_id}  – Return attribution
GET    /benchmarks/drawdown/{portfolio_id}     – Drawdown analysis
"""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.database import get_db
from backend.auth import get_current_user
from backend.models.schemas import User
from backend.models.pydantic_schemas import (
    BenchmarkCreate,
    BenchmarkResponse,
    BenchmarkComparisonResponse,
    RiskMetricsResponse,
    ReturnAttributionResponse,
    DrawdownAnalysisResponse,
)
from backend.services.benchmark_service import (
    list_benchmarks,
    add_benchmark,
    remove_benchmark,
    compare_portfolio,
    get_risk_metrics,
    get_return_attribution,
    get_drawdown_analysis,
)
from backend.services.portfolio_service import get_portfolio

router = APIRouter(prefix="/benchmarks", tags=["Benchmarks"])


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


# ── GET /benchmarks/ ─────────────────────────────────────────────────
@router.get(
    "/",
    response_model=List[BenchmarkResponse],
    summary="List user benchmarks",
)
async def list_all(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[BenchmarkResponse]:
    try:
        return await list_benchmarks(db=db, user_id=current_user.id)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list benchmarks: {exc}",
        )


# ── POST /benchmarks/ ────────────────────────────────────────────────
@router.post(
    "/",
    response_model=BenchmarkResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add benchmark",
)
async def add(
    payload: BenchmarkCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> BenchmarkResponse:
    try:
        return await add_benchmark(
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
            detail=f"Failed to add benchmark: {exc}",
        )


# ── DELETE /benchmarks/{id} ──────────────────────────────────────────
@router.delete(
    "/{benchmark_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove benchmark",
)
async def delete(
    benchmark_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    try:
        deleted = await remove_benchmark(
            db=db,
            benchmark_id=benchmark_id,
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
            detail=f"Failed to remove benchmark: {exc}",
        )
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Benchmark not found",
        )


# ── GET /benchmarks/compare/{portfolio_id} ───────────────────────────
@router.get(
    "/compare/{portfolio_id}",
    response_model=BenchmarkComparisonResponse,
    summary="Compare portfolio vs benchmarks",
)
async def compare(
    portfolio_id: int,
    period: str = Query(
        "1y",
        description="Comparison period: 1mo, 3mo, 6mo, 1y, 3y, 5y, max",
    ),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> BenchmarkComparisonResponse:
    await _verify_portfolio_access(db, portfolio_id, current_user.id)
    valid_periods = {"1mo", "3mo", "6mo", "1y", "3y", "5y", "max"}
    if period not in valid_periods:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid period. Must be one of: {', '.join(sorted(valid_periods))}",
        )
    try:
        return await compare_portfolio(
            db=db,
            portfolio_id=portfolio_id,
            user_id=current_user.id,
            period=period,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Benchmark comparison failed: {exc}",
        )


# ── GET /benchmarks/risk-metrics/{portfolio_id} ──────────────────────
@router.get(
    "/risk-metrics/{portfolio_id}",
    response_model=RiskMetricsResponse,
    summary="Risk-adjusted metrics",
)
async def risk_metrics(
    portfolio_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RiskMetricsResponse:
    await _verify_portfolio_access(db, portfolio_id, current_user.id)
    try:
        return await get_risk_metrics(
            db=db,
            portfolio_id=portfolio_id,
            user_id=current_user.id,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Risk metrics calculation failed: {exc}",
        )


# ── GET /benchmarks/attribution/{portfolio_id} ───────────────────────
@router.get(
    "/attribution/{portfolio_id}",
    response_model=ReturnAttributionResponse,
    summary="Return attribution",
)
async def attribution(
    portfolio_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReturnAttributionResponse:
    await _verify_portfolio_access(db, portfolio_id, current_user.id)
    try:
        return await get_return_attribution(
            db=db,
            portfolio_id=portfolio_id,
            user_id=current_user.id,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Return attribution failed: {exc}",
        )


# ── GET /benchmarks/drawdown/{portfolio_id} ──────────────────────────
@router.get(
    "/drawdown/{portfolio_id}",
    response_model=DrawdownAnalysisResponse,
    summary="Drawdown analysis",
)
async def drawdown(
    portfolio_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DrawdownAnalysisResponse:
    await _verify_portfolio_access(db, portfolio_id, current_user.id)
    try:
        return await get_drawdown_analysis(
            db=db,
            portfolio_id=portfolio_id,
            user_id=current_user.id,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Drawdown analysis failed: {exc}",
        )
