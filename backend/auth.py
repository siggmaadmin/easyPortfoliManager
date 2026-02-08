"""
Authentication & authorisation utilities.

* Password hashing  – passlib / bcrypt
* JWT creation/verification – python-jose
* FastAPI dependency ``get_current_user``
* OAuth helpers for Plaid and Groww broker integrations
"""

from __future__ import annotations

import datetime as _dt
from typing import Any, Dict, Optional

import httpx
import structlog
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import settings
from backend.models.database import get_db
from backend.models.schemas import User
from backend.models.pydantic_schemas import TokenData

logger = structlog.get_logger(__name__)

# ─────────────────────────────────────────────────────────────────────
# Password hashing
# ─────────────────────────────────────────────────────────────────────
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(plain: str) -> str:
    """Return a bcrypt hash of *plain*."""
    return pwd_context.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    """Return ``True`` when *plain* matches the stored *hashed* value."""
    return pwd_context.verify(plain, hashed)


# ─────────────────────────────────────────────────────────────────────
# JWT helpers
# ─────────────────────────────────────────────────────────────────────
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def create_access_token(
    data: Dict[str, Any],
    expires_delta: Optional[_dt.timedelta] = None,
) -> str:
    """Create a signed JWT containing *data*."""
    to_encode = data.copy()
    expire = _dt.datetime.now(_dt.timezone.utc) + (
        expires_delta
        if expires_delta
        else _dt.timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> TokenData:
    """Decode and validate a JWT.  Returns ``TokenData`` or raises."""
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id: Optional[int] = payload.get("sub")
        username: Optional[str] = payload.get("username")
        if user_id is None:
            raise JWTError("Missing subject claim")
        return TokenData(user_id=int(user_id), username=username)
    except JWTError as exc:
        logger.warning("jwt_decode_failed", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


# ─────────────────────────────────────────────────────────────────────
# FastAPI dependency – current user
# ─────────────────────────────────────────────────────────────────────
async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Dependency that extracts the JWT from the ``Authorization`` header,
    validates it, loads the ``User`` ORM object, and returns it.
    """
    token_data = decode_access_token(token)

    result = await db.execute(select(User).where(User.id == token_data.user_id))
    user = result.scalars().first()

    if user is None:
        logger.warning("user_not_found", user_id=token_data.user_id)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


async def authenticate_user(
    db: AsyncSession,
    username: str,
    password: str,
) -> Optional[User]:
    """Validate credentials and return the ``User`` or ``None``."""
    result = await db.execute(select(User).where(User.username == username))
    user = result.scalars().first()
    if user is None:
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user


# ─────────────────────────────────────────────────────────────────────
# OAuth helpers – Plaid
# ─────────────────────────────────────────────────────────────────────
PLAID_SANDBOX_URL = "https://sandbox.plaid.com"
PLAID_DEVELOPMENT_URL = "https://development.plaid.com"
PLAID_PRODUCTION_URL = "https://production.plaid.com"


async def plaid_create_link_token(
    user_id: int,
    *,
    environment: str = "sandbox",
) -> Dict[str, Any]:
    """Call Plaid ``/link/token/create`` and return the JSON response.

    Returns an empty dict with an ``error`` key when the request fails,
    so callers can propagate the error message without crashing.
    """
    base_url = {
        "sandbox": PLAID_SANDBOX_URL,
        "development": PLAID_DEVELOPMENT_URL,
        "production": PLAID_PRODUCTION_URL,
    }.get(environment, PLAID_SANDBOX_URL)

    if not settings.PLAID_CLIENT_ID or not settings.PLAID_SECRET:
        logger.error("plaid_credentials_missing")
        return {"error": "Plaid credentials are not configured"}

    payload = {
        "client_id": settings.PLAID_CLIENT_ID,
        "secret": settings.PLAID_SECRET,
        "user": {"client_user_id": str(user_id)},
        "client_name": "easyPortfolioManager",
        "products": ["investments"],
        "country_codes": ["US"],
        "language": "en",
    }

    async with httpx.AsyncClient(timeout=30) as client:
        try:
            resp = await client.post(f"{base_url}/link/token/create", json=payload)
            resp.raise_for_status()
            data = resp.json()
            logger.info("plaid_link_token_created", user_id=user_id)
            return data
        except httpx.HTTPStatusError as exc:
            logger.error("plaid_link_token_error", status=exc.response.status_code, body=exc.response.text)
            return {"error": f"Plaid API error: {exc.response.status_code}"}
        except httpx.RequestError as exc:
            logger.error("plaid_request_error", error=str(exc))
            return {"error": f"Plaid request failed: {exc}"}


async def plaid_exchange_public_token(
    public_token: str,
    *,
    environment: str = "sandbox",
) -> Dict[str, Any]:
    """Exchange a Plaid public token for an access token."""
    base_url = {
        "sandbox": PLAID_SANDBOX_URL,
        "development": PLAID_DEVELOPMENT_URL,
        "production": PLAID_PRODUCTION_URL,
    }.get(environment, PLAID_SANDBOX_URL)

    if not settings.PLAID_CLIENT_ID or not settings.PLAID_SECRET:
        return {"error": "Plaid credentials are not configured"}

    payload = {
        "client_id": settings.PLAID_CLIENT_ID,
        "secret": settings.PLAID_SECRET,
        "public_token": public_token,
    }

    async with httpx.AsyncClient(timeout=30) as client:
        try:
            resp = await client.post(f"{base_url}/item/public_token/exchange", json=payload)
            resp.raise_for_status()
            data = resp.json()
            logger.info("plaid_token_exchanged")
            return data
        except httpx.HTTPStatusError as exc:
            logger.error("plaid_exchange_error", status=exc.response.status_code)
            return {"error": f"Plaid exchange error: {exc.response.status_code}"}
        except httpx.RequestError as exc:
            logger.error("plaid_exchange_request_error", error=str(exc))
            return {"error": f"Plaid request failed: {exc}"}


async def plaid_get_holdings(
    access_token: str,
    *,
    environment: str = "sandbox",
) -> Dict[str, Any]:
    """Fetch investment holdings from Plaid."""
    base_url = {
        "sandbox": PLAID_SANDBOX_URL,
        "development": PLAID_DEVELOPMENT_URL,
        "production": PLAID_PRODUCTION_URL,
    }.get(environment, PLAID_SANDBOX_URL)

    if not settings.PLAID_CLIENT_ID or not settings.PLAID_SECRET:
        return {"error": "Plaid credentials are not configured"}

    payload = {
        "client_id": settings.PLAID_CLIENT_ID,
        "secret": settings.PLAID_SECRET,
        "access_token": access_token,
    }

    async with httpx.AsyncClient(timeout=30) as client:
        try:
            resp = await client.post(f"{base_url}/investments/holdings/get", json=payload)
            resp.raise_for_status()
            return resp.json()
        except httpx.HTTPStatusError as exc:
            logger.error("plaid_holdings_error", status=exc.response.status_code)
            return {"error": f"Plaid holdings error: {exc.response.status_code}"}
        except httpx.RequestError as exc:
            logger.error("plaid_holdings_request_error", error=str(exc))
            return {"error": f"Request failed: {exc}"}


# ─────────────────────────────────────────────────────────────────────
# OAuth helpers – Groww
# ─────────────────────────────────────────────────────────────────────
GROWW_API_BASE = "https://groww.in/v1/api"


async def groww_fetch_holdings(api_key: Optional[str] = None) -> Dict[str, Any]:
    """Fetch user holdings from Groww.

    Groww does not expose a public investment API at the time of writing.
    This helper is a structured placeholder that will work once an API
    key and endpoint are available.  It currently returns a descriptive
    error so the rest of the app can handle the absence gracefully.
    """
    key = api_key or settings.GROWW_API_KEY
    if not key:
        return {"error": "Groww API key is not configured"}

    headers = {"Authorization": f"Bearer {key}", "Accept": "application/json"}

    async with httpx.AsyncClient(timeout=30) as client:
        try:
            resp = await client.get(f"{GROWW_API_BASE}/stocks/holdings", headers=headers)
            resp.raise_for_status()
            data = resp.json()
            logger.info("groww_holdings_fetched", count=len(data.get("holdings", [])))
            return data
        except httpx.HTTPStatusError as exc:
            logger.error("groww_holdings_error", status=exc.response.status_code)
            return {"error": f"Groww API error: {exc.response.status_code}"}
        except httpx.RequestError as exc:
            logger.error("groww_request_error", error=str(exc))
            return {"error": f"Groww request failed: {exc}"}


# ─────────────────────────────────────────────────────────────────────
# OAuth helpers – Zerodha (Kite Connect)
# ─────────────────────────────────────────────────────────────────────
ZERODHA_API_BASE = "https://api.kite.trade"


async def zerodha_fetch_holdings(api_key: Optional[str] = None, access_token: Optional[str] = None) -> Dict[str, Any]:
    """Fetch user holdings from Zerodha Kite Connect."""
    key = api_key or settings.ZERODHA_API_KEY
    if not key:
        return {"error": "Zerodha API key is not configured"}
    if not access_token:
        return {"error": "Zerodha access token is required"}

    headers = {
        "X-Kite-Version": "3",
        "Authorization": f"token {key}:{access_token}",
    }

    async with httpx.AsyncClient(timeout=30) as client:
        try:
            resp = await client.get(f"{ZERODHA_API_BASE}/portfolio/holdings", headers=headers)
            resp.raise_for_status()
            data = resp.json()
            logger.info("zerodha_holdings_fetched", count=len(data.get("data", [])))
            return data
        except httpx.HTTPStatusError as exc:
            logger.error("zerodha_holdings_error", status=exc.response.status_code)
            return {"error": f"Zerodha API error: {exc.response.status_code}"}
        except httpx.RequestError as exc:
            logger.error("zerodha_request_error", error=str(exc))
            return {"error": f"Zerodha request failed: {exc}"}
