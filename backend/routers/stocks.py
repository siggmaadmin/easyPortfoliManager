"""
Stock market data router – quotes, fundamentals, technicals, history, dividends.

Endpoints
---------
GET /stocks/quotes                 – Batch quotes for comma-separated symbols
GET /stocks/{symbol}/fundamentals  – Fundamental data for a symbol
GET /stocks/{symbol}/technicals    – Technical indicators for a symbol
GET /stocks/{symbol}/historical    – Historical OHLCV prices
GET /stocks/{symbol}/dividends     – Dividend payment history
"""

from __future__ import annotations

from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.database import get_db
from backend.auth import get_current_user
from backend.models.schemas import User
from backend.models.pydantic_schemas import (
    QuoteResponse,
    FundamentalDataResponse,
    TechnicalIndicatorsResponse,
    HistoricalPriceResponse,
    DividendHistoryResponse,
)
from backend.services.stock_service import (
    get_batch_quotes,
    get_fundamentals,
    get_technicals,
    get_historical_prices,
    get_dividend_history,
)

router = APIRouter(prefix="/stocks", tags=["Stocks"])


# ── GET /stocks/quotes ───────────────────────────────────────────────
@router.get(
    "/quotes",
    response_model=Dict[str, QuoteResponse],
    summary="Get quotes for multiple symbols",
)
async def quotes(
    symbols: str = Query(
        ...,
        description="Comma-separated ticker symbols, e.g. AAPL,MSFT,GOOG",
    ),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[str, QuoteResponse]:
    symbol_list = [s.strip().upper() for s in symbols.split(",") if s.strip()]
    if not symbol_list:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one symbol is required",
        )
    if len(symbol_list) > 50:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Maximum 50 symbols per request",
        )
    try:
        return await get_batch_quotes(db=db, symbols=symbol_list)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to fetch quotes: {exc}",
        )


# ── GET /stocks/{symbol}/fundamentals ────────────────────────────────
@router.get(
    "/{symbol}/fundamentals",
    response_model=FundamentalDataResponse,
    summary="Get fundamental data",
)
async def fundamentals(
    symbol: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FundamentalDataResponse:
    symbol = symbol.strip().upper()
    try:
        data = await get_fundamentals(db=db, symbol=symbol)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to fetch fundamentals: {exc}",
        )
    if data is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No fundamental data found for {symbol}",
        )
    return data


# ── GET /stocks/{symbol}/technicals ──────────────────────────────────
@router.get(
    "/{symbol}/technicals",
    response_model=TechnicalIndicatorsResponse,
    summary="Get technical indicators",
)
async def technicals(
    symbol: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TechnicalIndicatorsResponse:
    symbol = symbol.strip().upper()
    try:
        data = await get_technicals(db=db, symbol=symbol)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to fetch technical indicators: {exc}",
        )
    if data is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No technical data found for {symbol}",
        )
    return data


# ── GET /stocks/{symbol}/historical ──────────────────────────────────
@router.get(
    "/{symbol}/historical",
    response_model=List[HistoricalPriceResponse],
    summary="Get historical OHLCV prices",
)
async def historical(
    symbol: str,
    period: str = Query(
        "1y",
        description="Time period: 1d, 5d, 1mo, 3mo, 6mo, 1y, 2y, 5y, max",
    ),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[HistoricalPriceResponse]:
    symbol = symbol.strip().upper()
    valid_periods = {"1d", "5d", "1mo", "3mo", "6mo", "1y", "2y", "5y", "max"}
    if period not in valid_periods:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid period. Must be one of: {', '.join(sorted(valid_periods))}",
        )
    try:
        return await get_historical_prices(db=db, symbol=symbol, period=period)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to fetch historical data: {exc}",
        )


# ── GET /stocks/{symbol}/dividends ───────────────────────────────────
@router.get(
    "/{symbol}/dividends",
    response_model=List[DividendHistoryResponse],
    summary="Get dividend history",
)
async def dividends(
    symbol: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[DividendHistoryResponse]:
    symbol = symbol.strip().upper()
    try:
        return await get_dividend_history(db=db, symbol=symbol)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to fetch dividend history: {exc}",
        )
