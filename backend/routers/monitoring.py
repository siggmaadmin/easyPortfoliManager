"""
Monitoring, alerts, and alert-preference router.

Endpoints
---------
POST /monitoring/run                – Trigger a monitoring cycle manually
GET  /monitoring/alerts             – List alerts (filterable)
GET  /monitoring/alerts/{id}        – Get single alert detail
PUT  /monitoring/alerts/{id}/read   – Mark an alert as read
POST /monitoring/preferences        – Update alert preferences
GET  /monitoring/preferences        – Get current alert preferences
"""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.database import get_db
from backend.auth import get_current_user
from backend.models.schemas import User
from backend.models.pydantic_schemas import (
    MonitoringRunResponse,
    AlertResponse,
    AlertDetailResponse,
    AlertPreferencesUpdate,
    AlertPreferencesResponse,
)
from backend.services.monitoring_service import (
    trigger_monitoring_cycle,
    list_alerts,
    get_alert,
    mark_alert_read,
    update_alert_preferences,
    get_alert_preferences,
)

router = APIRouter(prefix="/monitoring", tags=["Monitoring"])


# ── POST /monitoring/run ─────────────────────────────────────────────
@router.post(
    "/run",
    response_model=MonitoringRunResponse,
    summary="Trigger monitoring cycle",
)
async def run_monitoring(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MonitoringRunResponse:
    """Manually trigger a full monitoring cycle for the current user.

    Evaluates all portfolios, frameworks, and price alerts and creates
    new alerts for any triggered conditions.
    """
    try:
        result = await trigger_monitoring_cycle(
            db=db,
            user_id=current_user.id,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Monitoring cycle failed: {exc}",
        )
    return result


# ── GET /monitoring/alerts ───────────────────────────────────────────
@router.get(
    "/alerts",
    response_model=List[AlertResponse],
    summary="List alerts",
)
async def alerts_list(
    severity: Optional[str] = Query(
        None,
        description="Filter by severity: info, warning, critical",
    ),
    since: Optional[datetime] = Query(
        None,
        description="Only return alerts created after this ISO-8601 timestamp",
    ),
    is_read: Optional[bool] = Query(
        None,
        description="Filter by read/unread status",
    ),
    limit: int = Query(50, ge=1, le=200, description="Max results"),
    offset: int = Query(0, ge=0, description="Pagination offset"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[AlertResponse]:
    if severity and severity not in ("info", "warning", "critical"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Severity must be one of: info, warning, critical",
        )
    try:
        return await list_alerts(
            db=db,
            user_id=current_user.id,
            severity=severity,
            since=since,
            is_read=is_read,
            limit=limit,
            offset=offset,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list alerts: {exc}",
        )


# ── GET /monitoring/alerts/{id} ──────────────────────────────────────
@router.get(
    "/alerts/{alert_id}",
    response_model=AlertDetailResponse,
    summary="Get alert detail",
)
async def alert_detail(
    alert_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AlertDetailResponse:
    try:
        alert = await get_alert(db=db, alert_id=alert_id)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve alert: {exc}",
        )

    if alert is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Alert not found",
        )
    if alert.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view this alert",
        )
    return alert


# ── PUT /monitoring/alerts/{id}/read ─────────────────────────────────
@router.put(
    "/alerts/{alert_id}/read",
    response_model=AlertResponse,
    summary="Mark alert as read",
)
async def mark_read(
    alert_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AlertResponse:
    try:
        alert = await get_alert(db=db, alert_id=alert_id)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve alert: {exc}",
        )

    if alert is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Alert not found",
        )
    if alert.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to modify this alert",
        )
    try:
        updated = await mark_alert_read(db=db, alert_id=alert_id)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update alert: {exc}",
        )
    return updated


# ── POST /monitoring/preferences ─────────────────────────────────────
@router.post(
    "/preferences",
    response_model=AlertPreferencesResponse,
    summary="Update alert preferences",
)
async def update_preferences(
    payload: AlertPreferencesUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AlertPreferencesResponse:
    try:
        result = await update_alert_preferences(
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
            detail=f"Failed to update preferences: {exc}",
        )
    return result


# ── GET /monitoring/preferences ──────────────────────────────────────
@router.get(
    "/preferences",
    response_model=AlertPreferencesResponse,
    summary="Get alert preferences",
)
async def get_preferences(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AlertPreferencesResponse:
    try:
        return await get_alert_preferences(
            db=db,
            user_id=current_user.id,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve preferences: {exc}",
        )
