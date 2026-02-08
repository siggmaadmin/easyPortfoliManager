"""
Fee analysis router – summaries, expense impact, total cost, alternatives.

Endpoints
---------
GET  /fees/summary/{portfolio_id}          – Fee summary for a portfolio
GET  /fees/expense-impact/{portfolio_id}   – Expense ratio impact analysis
GET  /fees/total-cost/{portfolio_id}       – Total cost of ownership
POST /fees/record                          – Record a fee / transaction cost
GET  /fees/alternatives/{symbol}           – Suggest cheaper alternatives
"""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.database import get_db
from backend.auth import get_current_user
from backend.models.schemas import User
from backend.models.pydantic_schemas import (
    FeeSummaryResponse,
    ExpenseImpactResponse,
    TotalCostResponse,
    FeeRecordCreate,
    FeeRecordResponse,
    AlternativeSuggestionResponse,
)
from backend.services.fee_service import (
    get_fee_summary,
    get_expense_impact,
    get_total_cost,
    record_fee,
    get_alternatives,
)
from backend.services.portfolio_service import get_portfolio

router = APIRouter(prefix="/fees", tags=["Fees & Costs"])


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


# ── GET /fees/summary/{portfolio_id} ─────────────────────────────────
@router.get(
    "/summary/{portfolio_id}",
    response_model=FeeSummaryResponse,
    summary="Fee summary for a portfolio",
)
async def fee_summary(
    portfolio_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FeeSummaryResponse:
    await _verify_portfolio_access(db, portfolio_id, current_user.id)
    try:
        return await get_fee_summary(db=db, portfolio_id=portfolio_id)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to compute fee summary: {exc}",
        )


# ── GET /fees/expense-impact/{portfolio_id} ──────────────────────────
@router.get(
    "/expense-impact/{portfolio_id}",
    response_model=ExpenseImpactResponse,
    summary="Expense ratio impact analysis",
)
async def expense_impact(
    portfolio_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ExpenseImpactResponse:
    await _verify_portfolio_access(db, portfolio_id, current_user.id)
    try:
        return await get_expense_impact(db=db, portfolio_id=portfolio_id)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to compute expense impact: {exc}",
        )


# ── GET /fees/total-cost/{portfolio_id} ──────────────────────────────
@router.get(
    "/total-cost/{portfolio_id}",
    response_model=TotalCostResponse,
    summary="Total cost of ownership",
)
async def total_cost(
    portfolio_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TotalCostResponse:
    await _verify_portfolio_access(db, portfolio_id, current_user.id)
    try:
        return await get_total_cost(db=db, portfolio_id=portfolio_id)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to compute total cost: {exc}",
        )


# ── POST /fees/record ────────────────────────────────────────────────
@router.post(
    "/record",
    response_model=FeeRecordResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record a fee / transaction cost",
)
async def create_fee_record(
    payload: FeeRecordCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FeeRecordResponse:
    try:
        return await record_fee(
            db=db,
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
            detail=f"Failed to record fee: {exc}",
        )


# ── GET /fees/alternatives/{symbol} ──────────────────────────────────
@router.get(
    "/alternatives/{symbol}",
    response_model=List[AlternativeSuggestionResponse],
    summary="Suggest cheaper alternatives",
)
async def alternatives(
    symbol: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[AlternativeSuggestionResponse]:
    symbol = symbol.strip().upper()
    try:
        return await get_alternatives(db=db, symbol=symbol)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to find alternatives: {exc}",
        )
