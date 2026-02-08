"""
Cryptocurrency router – prices, holdings CRUD, exchange sync, metrics.

Endpoints
---------
GET    /crypto/prices                 – Get crypto prices for symbols
GET    /crypto/portfolio/{id}         – List crypto holdings in a portfolio
POST   /crypto/holdings               – Add a crypto holding
PUT    /crypto/holdings/{id}          – Update a crypto holding
DELETE /crypto/holdings/{id}          – Delete a crypto holding
POST   /crypto/sync                   – Sync holdings from an exchange
GET    /crypto/{symbol}/metrics       – On-chain & market metrics
GET    /crypto/{symbol}/history       – Historical price data
"""

from __future__ import annotations

from typing import Dict, List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.database import get_db
from backend.auth import get_current_user
from backend.models.schemas import User
from backend.models.pydantic_schemas import (
    CryptoPriceResponse,
    CryptoHoldingResponse,
    CryptoHoldingCreate,
    CryptoHoldingUpdate,
    CryptoSyncRequest,
    CryptoSyncResponse,
    CryptoMetricsResponse,
    CryptoHistoryResponse,
)
from backend.services.crypto_service import (
    get_crypto_prices,
    list_crypto_holdings,
    add_crypto_holding,
    update_crypto_holding,
    delete_crypto_holding,
    sync_from_exchange,
    get_crypto_metrics,
    get_crypto_history,
)
from backend.services.portfolio_service import get_portfolio

router = APIRouter(prefix="/crypto", tags=["Crypto"])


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


# ── GET /crypto/prices ───────────────────────────────────────────────
@router.get(
    "/prices",
    response_model=Dict[str, CryptoPriceResponse],
    summary="Get crypto prices",
)
async def prices(
    symbols: str = Query(
        ...,
        description="Comma-separated crypto symbols, e.g. BTC,ETH,SOL",
    ),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[str, CryptoPriceResponse]:
    symbol_list = [s.strip().upper() for s in symbols.split(",") if s.strip()]
    if not symbol_list:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one symbol is required",
        )
    if len(symbol_list) > 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Maximum 100 symbols per request",
        )
    try:
        return await get_crypto_prices(db=db, symbols=symbol_list)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to fetch crypto prices: {exc}",
        )


# ── GET /crypto/portfolio/{portfolio_id} ─────────────────────────────
@router.get(
    "/portfolio/{portfolio_id}",
    response_model=List[CryptoHoldingResponse],
    summary="List crypto holdings",
)
async def crypto_portfolio(
    portfolio_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[CryptoHoldingResponse]:
    await _verify_portfolio_access(db, portfolio_id, current_user.id)
    try:
        return await list_crypto_holdings(
            db=db,
            portfolio_id=portfolio_id,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list crypto holdings: {exc}",
        )


# ── POST /crypto/holdings ────────────────────────────────────────────
@router.post(
    "/holdings",
    response_model=CryptoHoldingResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add crypto holding",
)
async def add_holding(
    payload: CryptoHoldingCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CryptoHoldingResponse:
    try:
        return await add_crypto_holding(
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
            detail=f"Failed to add crypto holding: {exc}",
        )


# ── PUT /crypto/holdings/{id} ────────────────────────────────────────
@router.put(
    "/holdings/{holding_id}",
    response_model=CryptoHoldingResponse,
    summary="Update crypto holding",
)
async def edit_holding(
    holding_id: int,
    payload: CryptoHoldingUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CryptoHoldingResponse:
    try:
        result = await update_crypto_holding(
            db=db,
            holding_id=holding_id,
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
            detail=f"Failed to update crypto holding: {exc}",
        )
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Crypto holding not found",
        )
    return result


# ── DELETE /crypto/holdings/{id} ──────────────────────────────────────
@router.delete(
    "/holdings/{holding_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete crypto holding",
)
async def remove_holding(
    holding_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    try:
        deleted = await delete_crypto_holding(
            db=db,
            holding_id=holding_id,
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
            detail=f"Failed to delete crypto holding: {exc}",
        )
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Crypto holding not found",
        )


# ── POST /crypto/sync ────────────────────────────────────────────────
@router.post(
    "/sync",
    response_model=CryptoSyncResponse,
    summary="Sync holdings from exchange",
)
async def sync_exchange(
    payload: CryptoSyncRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CryptoSyncResponse:
    try:
        return await sync_from_exchange(
            db=db,
            user_id=current_user.id,
            exchange=payload.exchange,
            api_key=payload.api_key,
            api_secret=payload.api_secret,
            portfolio_id=payload.portfolio_id,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except ConnectionError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Exchange sync failed: {exc}",
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Sync error: {exc}",
        )


# ── GET /crypto/{symbol}/metrics ─────────────────────────────────────
@router.get(
    "/{symbol}/metrics",
    response_model=CryptoMetricsResponse,
    summary="Crypto on-chain & market metrics",
)
async def metrics(
    symbol: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CryptoMetricsResponse:
    symbol = symbol.strip().upper()
    try:
        result = await get_crypto_metrics(db=db, symbol=symbol)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to fetch crypto metrics: {exc}",
        )
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No metrics found for {symbol}",
        )
    return result


# ── GET /crypto/{symbol}/history ─────────────────────────────────────
@router.get(
    "/{symbol}/history",
    response_model=List[CryptoHistoryResponse],
    summary="Crypto price history",
)
async def history(
    symbol: str,
    period: str = Query(
        "1y",
        description="Time period: 1d, 7d, 1mo, 3mo, 6mo, 1y, max",
    ),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[CryptoHistoryResponse]:
    symbol = symbol.strip().upper()
    valid_periods = {"1d", "7d", "1mo", "3mo", "6mo", "1y", "max"}
    if period not in valid_periods:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid period. Must be one of: {', '.join(sorted(valid_periods))}",
        )
    try:
        return await get_crypto_history(
            db=db,
            symbol=symbol,
            period=period,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to fetch crypto history: {exc}",
        )
