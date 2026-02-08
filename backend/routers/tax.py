"""
Tax planning router – summaries, reports, harvesting, lots, calendar.

Endpoints
---------
GET  /tax/summary/{portfolio_id}      – Realized / unrealized gains summary
GET  /tax/report/{portfolio_id}       – Generate full tax report
GET  /tax/harvest/{portfolio_id}      – Tax-loss harvesting opportunities
GET  /tax/lots/{holding_id}           – Tax lots for a specific holding
POST /tax/lots/{holding_id}/close     – Close (sell) a tax lot
GET  /tax/calendar                    – Upcoming tax deadlines
"""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.database import get_db
from backend.auth import get_current_user
from backend.models.schemas import User
from backend.models.pydantic_schemas import (
    TaxSummaryResponse,
    TaxReportResponse,
    TaxHarvestResponse,
    TaxLotResponse,
    TaxLotCloseRequest,
    TaxLotCloseResponse,
    TaxCalendarResponse,
)
from backend.services.tax_service import (
    get_tax_summary,
    generate_tax_report,
    get_harvest_opportunities,
    get_tax_lots,
    close_tax_lot,
    get_tax_calendar,
)
from backend.services.portfolio_service import get_portfolio

router = APIRouter(prefix="/tax", tags=["Tax Planning"])


# ── helpers ───────────────────────────────────────────────────────────
async def _verify_portfolio_access(
    db: AsyncSession,
    portfolio_id: int,
    user_id: int,
) -> None:
    """Ensure the portfolio exists and belongs to the user."""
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


# ── GET /tax/summary/{portfolio_id} ──────────────────────────────────
@router.get(
    "/summary/{portfolio_id}",
    response_model=TaxSummaryResponse,
    summary="Tax summary (realized/unrealized gains)",
)
async def tax_summary(
    portfolio_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TaxSummaryResponse:
    await _verify_portfolio_access(db, portfolio_id, current_user.id)
    try:
        return await get_tax_summary(db=db, portfolio_id=portfolio_id)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate tax summary: {exc}",
        )


# ── GET /tax/report/{portfolio_id} ───────────────────────────────────
@router.get(
    "/report/{portfolio_id}",
    response_model=TaxReportResponse,
    summary="Generate tax report",
)
async def tax_report(
    portfolio_id: int,
    fiscal_year: int = Query(
        ...,
        description="Fiscal year for the report (e.g. 2025)",
    ),
    market: str = Query(
        "US",
        description="Market jurisdiction: US, India",
    ),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TaxReportResponse:
    await _verify_portfolio_access(db, portfolio_id, current_user.id)
    if market not in ("US", "India"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Market must be 'US' or 'India'",
        )
    try:
        return await generate_tax_report(
            db=db,
            portfolio_id=portfolio_id,
            fiscal_year=fiscal_year,
            market=market,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate tax report: {exc}",
        )


# ── GET /tax/harvest/{portfolio_id} ──────────────────────────────────
@router.get(
    "/harvest/{portfolio_id}",
    response_model=List[TaxHarvestResponse],
    summary="Tax-loss harvesting opportunities",
)
async def tax_harvest(
    portfolio_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[TaxHarvestResponse]:
    await _verify_portfolio_access(db, portfolio_id, current_user.id)
    try:
        return await get_harvest_opportunities(db=db, portfolio_id=portfolio_id)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to identify harvest opportunities: {exc}",
        )


# ── GET /tax/lots/{holding_id} ───────────────────────────────────────
@router.get(
    "/lots/{holding_id}",
    response_model=List[TaxLotResponse],
    summary="Get tax lots for a holding",
)
async def tax_lots(
    holding_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[TaxLotResponse]:
    try:
        lots = await get_tax_lots(
            db=db,
            holding_id=holding_id,
            user_id=current_user.id,
        )
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve tax lots: {exc}",
        )
    return lots


# ── POST /tax/lots/{holding_id}/close ────────────────────────────────
@router.post(
    "/lots/{holding_id}/close",
    response_model=TaxLotCloseResponse,
    summary="Close (sell) a tax lot",
)
async def close_lot(
    holding_id: int,
    payload: TaxLotCloseRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TaxLotCloseResponse:
    try:
        result = await close_tax_lot(
            db=db,
            holding_id=holding_id,
            user_id=current_user.id,
            lot_id=payload.lot_id,
            quantity=payload.quantity,
            sale_price=payload.sale_price,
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
            detail=f"Failed to close tax lot: {exc}",
        )
    return result


# ── GET /tax/calendar ────────────────────────────────────────────────
@router.get(
    "/calendar",
    response_model=List[TaxCalendarResponse],
    summary="Tax deadline calendar",
)
async def tax_calendar(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[TaxCalendarResponse]:
    try:
        return await get_tax_calendar(
            db=db,
            user_id=current_user.id,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve tax calendar: {exc}",
        )
