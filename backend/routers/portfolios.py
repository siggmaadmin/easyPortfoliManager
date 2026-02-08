"""
Portfolio CRUD, broker sync, and CSV import/export router.

Endpoints
---------
POST   /portfolios/                – Create a portfolio
GET    /portfolios/                – List the user's portfolios
GET    /portfolios/{id}            – Get a single portfolio with holdings
PUT    /portfolios/{id}            – Update portfolio metadata
DELETE /portfolios/{id}            – Delete a portfolio
POST   /portfolios/{id}/sync      – Sync holdings from linked broker
POST   /portfolios/{id}/import-csv – Import holdings via CSV upload
GET    /portfolios/{id}/export-csv – Export holdings as a CSV download
"""

from __future__ import annotations

import csv
import io
from typing import List

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.database import get_db
from backend.auth import get_current_user
from backend.models.schemas import User
from backend.models.pydantic_schemas import (
    PortfolioCreate,
    PortfolioUpdate,
    PortfolioResponse,
    PortfolioDetailResponse,
    PortfolioSyncResponse,
    CSVImportResponse,
)
from backend.services.portfolio_service import (
    create_portfolio,
    list_portfolios,
    get_portfolio,
    update_portfolio,
    delete_portfolio,
    sync_portfolio_holdings,
    import_holdings_from_csv,
    export_holdings_to_csv,
)

router = APIRouter(prefix="/portfolios", tags=["Portfolios"])


# ── helpers ───────────────────────────────────────────────────────────
async def _ensure_owner(
    db: AsyncSession,
    portfolio_id: int,
    user_id: int,
) -> PortfolioDetailResponse:
    """Fetch a portfolio and verify ownership; raise 404/403 otherwise."""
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
    return portfolio


# ── POST /portfolios/ ────────────────────────────────────────────────
@router.post(
    "/",
    response_model=PortfolioResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new portfolio",
)
async def create(
    payload: PortfolioCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PortfolioResponse:
    try:
        portfolio = await create_portfolio(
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
            detail=f"Failed to create portfolio: {exc}",
        )
    return portfolio


# ── GET /portfolios/ ─────────────────────────────────────────────────
@router.get(
    "/",
    response_model=List[PortfolioResponse],
    summary="List user portfolios",
)
async def list_all(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[PortfolioResponse]:
    try:
        return await list_portfolios(db=db, user_id=current_user.id)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list portfolios: {exc}",
        )


# ── GET /portfolios/{id} ─────────────────────────────────────────────
@router.get(
    "/{portfolio_id}",
    response_model=PortfolioDetailResponse,
    summary="Get portfolio with holdings",
)
async def get_by_id(
    portfolio_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PortfolioDetailResponse:
    try:
        portfolio = await _ensure_owner(db, portfolio_id, current_user.id)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve portfolio: {exc}",
        )
    return portfolio


# ── PUT /portfolios/{id} ─────────────────────────────────────────────
@router.put(
    "/{portfolio_id}",
    response_model=PortfolioResponse,
    summary="Update portfolio",
)
async def update(
    portfolio_id: int,
    payload: PortfolioUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PortfolioResponse:
    await _ensure_owner(db, portfolio_id, current_user.id)
    try:
        updated = await update_portfolio(
            db=db,
            portfolio_id=portfolio_id,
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
            detail=f"Failed to update portfolio: {exc}",
        )
    return updated


# ── DELETE /portfolios/{id} ───────────────────────────────────────────
@router.delete(
    "/{portfolio_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete portfolio",
)
async def delete(
    portfolio_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    await _ensure_owner(db, portfolio_id, current_user.id)
    try:
        await delete_portfolio(db=db, portfolio_id=portfolio_id)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete portfolio: {exc}",
        )


# ── POST /portfolios/{id}/sync ───────────────────────────────────────
@router.post(
    "/{portfolio_id}/sync",
    response_model=PortfolioSyncResponse,
    summary="Sync holdings from broker",
)
async def sync(
    portfolio_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PortfolioSyncResponse:
    await _ensure_owner(db, portfolio_id, current_user.id)
    try:
        result = await sync_portfolio_holdings(
            db=db,
            portfolio_id=portfolio_id,
            user_id=current_user.id,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except ConnectionError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Broker sync failed: {exc}",
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Sync error: {exc}",
        )
    return result


# ── POST /portfolios/{id}/import-csv ─────────────────────────────────
@router.post(
    "/{portfolio_id}/import-csv",
    response_model=CSVImportResponse,
    summary="Import holdings from CSV",
)
async def import_csv(
    portfolio_id: int,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CSVImportResponse:
    await _ensure_owner(db, portfolio_id, current_user.id)

    if file.content_type not in ("text/csv", "application/vnd.ms-excel"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must be a CSV",
        )

    try:
        contents = await file.read()
        decoded = contents.decode("utf-8")
        result = await import_holdings_from_csv(
            db=db,
            portfolio_id=portfolio_id,
            csv_text=decoded,
        )
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV file must be UTF-8 encoded",
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"CSV import failed: {exc}",
        )
    return result


# ── GET /portfolios/{id}/export-csv ──────────────────────────────────
@router.get(
    "/{portfolio_id}/export-csv",
    summary="Export holdings as CSV",
    responses={
        200: {
            "content": {"text/csv": {}},
            "description": "CSV file download",
        }
    },
)
async def export_csv(
    portfolio_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StreamingResponse:
    await _ensure_owner(db, portfolio_id, current_user.id)

    try:
        rows = await export_holdings_to_csv(db=db, portfolio_id=portfolio_id)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"CSV export failed: {exc}",
        )

    buf = io.StringIO()
    writer = csv.writer(buf)
    for row in rows:
        writer.writerow(row)
    buf.seek(0)

    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={
            "Content-Disposition": f"attachment; filename=portfolio_{portfolio_id}_holdings.csv"
        },
    )
