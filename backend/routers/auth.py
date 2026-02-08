"""
Authentication & broker-connection router.

Endpoints
---------
POST /auth/register          – Create a new user account
POST /auth/login             – Obtain a JWT access token
GET  /auth/me                – Return the currently authenticated user
POST /auth/broker/connect    – Link a brokerage account
POST /auth/broker/disconnect – Unlink a brokerage account
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.database import get_db
from backend.auth import get_current_user
from backend.models.schemas import User
from backend.models.pydantic_schemas import (
    UserCreate,
    UserResponse,
    Token,
    BrokerConnectRequest,
    BrokerConnectResponse,
    BrokerDisconnectRequest,
    BrokerDisconnectResponse,
)
from backend.services.auth_service import (
    create_user,
    authenticate_user,
    create_access_token,
)
from backend.services.broker_service import (
    connect_broker,
    disconnect_broker,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


# ── POST /auth/register ──────────────────────────────────────────────
@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
)
async def register(
    payload: UserCreate,
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    """Create a new user account and return the user profile."""
    try:
        user = await create_user(db=db, user_data=payload)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Registration failed: {exc}",
        )
    return user


# ── POST /auth/login ─────────────────────────────────────────────────
@router.post(
    "/login",
    response_model=Token,
    summary="Obtain access token",
)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
) -> Token:
    """Authenticate with username/password and receive a JWT bearer token."""
    user = await authenticate_user(
        db=db,
        username=form_data.username,
        password=form_data.password,
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = create_access_token(user_id=user.id, email=user.email)
    return Token(access_token=access_token, token_type="bearer")


# ── GET /auth/me ──────────────────────────────────────────────────────
@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current user profile",
)
async def me(
    current_user: User = Depends(get_current_user),
) -> UserResponse:
    """Return the profile of the currently authenticated user."""
    return current_user


# ── POST /auth/broker/connect ────────────────────────────────────────
@router.post(
    "/broker/connect",
    response_model=BrokerConnectResponse,
    summary="Connect a brokerage account",
)
async def broker_connect(
    payload: BrokerConnectRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> BrokerConnectResponse:
    """Link a broker account for the authenticated user.

    Supports multiple markets (US, India) and broker types
    (e.g. Zerodha, Groww, Interactive Brokers, Plaid).
    """
    try:
        result = await connect_broker(
            db=db,
            user_id=current_user.id,
            market=payload.market,
            broker_type=payload.broker_type,
            credentials=payload.credentials,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Broker connection failed: {exc}",
        )
    return result


# ── POST /auth/broker/disconnect ─────────────────────────────────────
@router.post(
    "/broker/disconnect",
    response_model=BrokerDisconnectResponse,
    summary="Disconnect a brokerage account",
)
async def broker_disconnect(
    payload: BrokerDisconnectRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> BrokerDisconnectResponse:
    """Unlink a previously connected broker from the user's account."""
    try:
        result = await disconnect_broker(
            db=db,
            user_id=current_user.id,
            broker_type=payload.broker_type,
            market=payload.market,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Disconnect failed: {exc}",
        )
    return result
