"""
Estate planning router – trusted contacts, check-in, beneficiary summary.

Endpoints
---------
GET    /estate/contacts              – List trusted contacts
POST   /estate/contacts              – Add a trusted contact
PUT    /estate/contacts/{id}         – Update a trusted contact
DELETE /estate/contacts/{id}         – Delete a trusted contact
POST   /estate/checkin               – Manual check-in (reset inactivity timer)
GET    /estate/beneficiary-summary   – Generate beneficiary summary report
"""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.database import get_db
from backend.auth import get_current_user
from backend.models.schemas import User
from backend.models.pydantic_schemas import (
    TrustedContactCreate,
    TrustedContactUpdate,
    TrustedContactResponse,
    CheckInResponse,
    BeneficiarySummaryResponse,
)
from backend.services.estate_service import (
    list_trusted_contacts,
    add_trusted_contact,
    update_trusted_contact,
    delete_trusted_contact,
    record_checkin,
    generate_beneficiary_summary,
)

router = APIRouter(prefix="/estate", tags=["Estate Planning"])


# ── GET /estate/contacts ─────────────────────────────────────────────
@router.get(
    "/contacts",
    response_model=List[TrustedContactResponse],
    summary="List trusted contacts",
)
async def contacts_list(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[TrustedContactResponse]:
    try:
        return await list_trusted_contacts(
            db=db,
            user_id=current_user.id,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list contacts: {exc}",
        )


# ── POST /estate/contacts ────────────────────────────────────────────
@router.post(
    "/contacts",
    response_model=TrustedContactResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add trusted contact",
)
async def add_contact(
    payload: TrustedContactCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TrustedContactResponse:
    try:
        return await add_trusted_contact(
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
            detail=f"Failed to add contact: {exc}",
        )


# ── PUT /estate/contacts/{id} ────────────────────────────────────────
@router.put(
    "/contacts/{contact_id}",
    response_model=TrustedContactResponse,
    summary="Update trusted contact",
)
async def edit_contact(
    contact_id: int,
    payload: TrustedContactUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TrustedContactResponse:
    try:
        result = await update_trusted_contact(
            db=db,
            contact_id=contact_id,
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
            detail=f"Failed to update contact: {exc}",
        )
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Contact not found",
        )
    return result


# ── DELETE /estate/contacts/{id} ──────────────────────────────────────
@router.delete(
    "/contacts/{contact_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete trusted contact",
)
async def remove_contact(
    contact_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    try:
        deleted = await delete_trusted_contact(
            db=db,
            contact_id=contact_id,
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
            detail=f"Failed to delete contact: {exc}",
        )
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Contact not found",
        )


# ── POST /estate/checkin ─────────────────────────────────────────────
@router.post(
    "/checkin",
    response_model=CheckInResponse,
    summary="Manual check-in",
)
async def checkin(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CheckInResponse:
    """Record a manual check-in to reset the inactivity timer.

    If the user does not check in within the configured inactivity
    window, trusted contacts will be notified per the estate plan.
    """
    try:
        return await record_checkin(
            db=db,
            user_id=current_user.id,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Check-in failed: {exc}",
        )


# ── GET /estate/beneficiary-summary ──────────────────────────────────
@router.get(
    "/beneficiary-summary",
    response_model=BeneficiarySummaryResponse,
    summary="Generate beneficiary summary",
)
async def beneficiary_summary(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> BeneficiarySummaryResponse:
    """Generate a comprehensive summary of the user's portfolios, holdings,
    and account information intended for beneficiaries or estate executors.
    """
    try:
        return await generate_beneficiary_summary(
            db=db,
            user_id=current_user.id,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate beneficiary summary: {exc}",
        )
