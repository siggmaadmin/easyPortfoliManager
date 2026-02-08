"""
ETF analytics router – decomposition, overlap analysis, diversification.

Endpoints
---------
GET  /etf/decompose/{symbol}           – ETF holdings decomposition
POST /etf/overlap                      – Overlap analysis between ETFs
GET  /etf/diversification/{portfolio_id} – Portfolio diversification score
"""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.database import get_db
from backend.auth import get_current_user
from backend.models.schemas import User
from backend.models.pydantic_schemas import (
    ETFDecompositionResponse,
    ETFOverlapRequest,
    ETFOverlapResponse,
    DiversificationScoreResponse,
)
from backend.services.etf_service import (
    decompose_etf,
    analyze_overlap,
    get_diversification_score,
)
from backend.services.portfolio_service import get_portfolio

router = APIRouter(prefix="/etf", tags=["ETF Analytics"])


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


# ── GET /etf/decompose/{symbol} ──────────────────────────────────────
@router.get(
    "/decompose/{symbol}",
    response_model=ETFDecompositionResponse,
    summary="ETF holdings decomposition",
)
async def decompose(
    symbol: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ETFDecompositionResponse:
    symbol = symbol.strip().upper()
    try:
        result = await decompose_etf(db=db, symbol=symbol)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to decompose ETF: {exc}",
        )
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No ETF data found for {symbol}",
        )
    return result


# ── POST /etf/overlap ────────────────────────────────────────────────
@router.post(
    "/overlap",
    response_model=ETFOverlapResponse,
    summary="ETF overlap analysis",
)
async def overlap(
    payload: ETFOverlapRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ETFOverlapResponse:
    if len(payload.symbols) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least two symbols are required for overlap analysis",
        )
    if len(payload.symbols) > 20:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Maximum 20 symbols per overlap request",
        )
    try:
        return await analyze_overlap(
            db=db,
            symbols=[s.strip().upper() for s in payload.symbols],
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Overlap analysis failed: {exc}",
        )


# ── GET /etf/diversification/{portfolio_id} ──────────────────────────
@router.get(
    "/diversification/{portfolio_id}",
    response_model=DiversificationScoreResponse,
    summary="Portfolio diversification score",
)
async def diversification(
    portfolio_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DiversificationScoreResponse:
    await _verify_portfolio_access(db, portfolio_id, current_user.id)
    try:
        return await get_diversification_score(
            db=db,
            portfolio_id=portfolio_id,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to compute diversification score: {exc}",
        )
