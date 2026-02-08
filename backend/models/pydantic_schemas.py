"""
Pydantic v2 schemas for request / response serialisation.

Naming convention
-----------------
- *Create   – incoming payload for POST
- *Update   – incoming payload for PATCH / PUT  (all fields optional)
- *Response – outgoing payload returned to the client
"""

from __future__ import annotations

import datetime as _dt
from typing import Any, Dict, List, Optional

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    computed_field,
    field_validator,
    model_validator,
)


# ─────────────────────────────────────────────────────────────────────
# Base helpers
# ─────────────────────────────────────────────────────────────────────
class _OrmBase(BaseModel):
    """Shared config so every response schema can read SQLAlchemy models."""
    model_config = ConfigDict(from_attributes=True)


# ═════════════════════════════════════════════════════════════════════
# Auth / Token
# ═════════════════════════════════════════════════════════════════════
class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    user_id: Optional[int] = None
    username: Optional[str] = None


# ═════════════════════════════════════════════════════════════════════
# 1. User
# ═════════════════════════════════════════════════════════════════════
class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    prefs_json: Optional[Dict[str, Any]] = None

    @field_validator("username")
    @classmethod
    def username_alphanumeric(cls, v: str) -> str:
        if not v.replace("_", "").replace("-", "").isalnum():
            raise ValueError("Username must contain only letters, digits, hyphens, and underscores")
        return v


class UserUpdate(BaseModel):
    username: Optional[str] = Field(None, min_length=3, max_length=64)
    email: Optional[EmailStr] = None
    password: Optional[str] = Field(None, min_length=8, max_length=128)
    prefs_json: Optional[Dict[str, Any]] = None


class UserResponse(_OrmBase):
    id: int
    username: str
    email: str
    prefs_json: Optional[Dict[str, Any]] = None
    created_at: Optional[_dt.datetime] = None


# ═════════════════════════════════════════════════════════════════════
# 2. Portfolio
# ═════════════════════════════════════════════════════════════════════
class PortfolioCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    market: str = Field(default="US", max_length=16)
    currency: str = Field(default="USD", max_length=8)
    broker_type: Optional[str] = None
    token_encrypted: Optional[str] = None

    @field_validator("market")
    @classmethod
    def validate_market(cls, v: str) -> str:
        allowed = {"US", "India"}
        if v not in allowed:
            raise ValueError(f"market must be one of {allowed}")
        return v


class PortfolioUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=128)
    market: Optional[str] = None
    currency: Optional[str] = None
    broker_type: Optional[str] = None
    token_encrypted: Optional[str] = None


class PortfolioResponse(_OrmBase):
    id: int
    user_id: int
    name: str
    market: str
    currency: str
    broker_type: Optional[str] = None
    last_sync: Optional[_dt.datetime] = None
    created_at: Optional[_dt.datetime] = None


# ═════════════════════════════════════════════════════════════════════
# 3. Holding
# ═════════════════════════════════════════════════════════════════════
class HoldingCreate(BaseModel):
    portfolio_id: int
    symbol: str = Field(..., min_length=1, max_length=32)
    qty: float = Field(..., gt=0)
    buy_price: float = Field(..., ge=0)
    buy_date: Optional[_dt.datetime] = None
    current_price: Optional[float] = None
    framework: Optional[str] = None
    notes: Optional[str] = None
    matched_frameworks_json: Optional[Dict[str, Any]] = None


class HoldingUpdate(BaseModel):
    symbol: Optional[str] = None
    qty: Optional[float] = Field(None, gt=0)
    buy_price: Optional[float] = Field(None, ge=0)
    buy_date: Optional[_dt.datetime] = None
    current_price: Optional[float] = None
    framework: Optional[str] = None
    notes: Optional[str] = None
    matched_frameworks_json: Optional[Dict[str, Any]] = None


class HoldingResponse(_OrmBase):
    id: int
    portfolio_id: int
    symbol: str
    qty: float
    buy_price: float
    buy_date: Optional[_dt.datetime] = None
    current_price: Optional[float] = None
    framework: Optional[str] = None
    notes: Optional[str] = None
    matched_frameworks_json: Optional[Dict[str, Any]] = None
    updated_at: Optional[_dt.datetime] = None

    @computed_field  # type: ignore[misc]
    @property
    def gain_loss(self) -> Optional[float]:
        if self.current_price is not None:
            return round((self.current_price - self.buy_price) * self.qty, 4)
        return None

    @computed_field  # type: ignore[misc]
    @property
    def roi(self) -> Optional[float]:
        if self.current_price is not None and self.buy_price:
            return round((self.current_price - self.buy_price) / self.buy_price, 6)
        return None


# ═════════════════════════════════════════════════════════════════════
# 4. Framework
# ═════════════════════════════════════════════════════════════════════
class FrameworkCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    description: Optional[str] = None
    category: Optional[str] = None
    rules_json: Optional[Dict[str, Any]] = None


class FrameworkUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=128)
    description: Optional[str] = None
    category: Optional[str] = None
    rules_json: Optional[Dict[str, Any]] = None


class FrameworkResponse(_OrmBase):
    id: int
    user_id: int
    name: str
    description: Optional[str] = None
    category: Optional[str] = None
    rules_json: Optional[Dict[str, Any]] = None
    created_at: Optional[_dt.datetime] = None
    updated_at: Optional[_dt.datetime] = None


# ═════════════════════════════════════════════════════════════════════
# 5. MatchHistory
# ═════════════════════════════════════════════════════════════════════
class MatchHistoryCreate(BaseModel):
    holding_id: int
    framework_id: int
    matched: bool = False
    details_json: Optional[Dict[str, Any]] = None


class MatchHistoryUpdate(BaseModel):
    matched: Optional[bool] = None
    details_json: Optional[Dict[str, Any]] = None


class MatchHistoryResponse(_OrmBase):
    id: int
    holding_id: int
    framework_id: int
    matched: bool
    timestamp: Optional[_dt.datetime] = None
    details_json: Optional[Dict[str, Any]] = None


# ═════════════════════════════════════════════════════════════════════
# 6. AlertHistory
# ═════════════════════════════════════════════════════════════════════
class AlertHistoryCreate(BaseModel):
    alert_type: str = Field(..., max_length=64)
    severity: str = Field(default="info", max_length=16)
    entity_id: Optional[int] = None
    message: str
    channels_json: Optional[Dict[str, Any]] = None

    @field_validator("severity")
    @classmethod
    def validate_severity(cls, v: str) -> str:
        allowed = {"info", "warning", "critical"}
        if v not in allowed:
            raise ValueError(f"severity must be one of {allowed}")
        return v


class AlertHistoryUpdate(BaseModel):
    alert_type: Optional[str] = None
    severity: Optional[str] = None
    entity_id: Optional[int] = None
    message: Optional[str] = None
    channels_json: Optional[Dict[str, Any]] = None


class AlertHistoryResponse(_OrmBase):
    id: int
    user_id: int
    alert_type: str
    severity: str
    entity_id: Optional[int] = None
    message: str
    sent_at: Optional[_dt.datetime] = None
    channels_json: Optional[Dict[str, Any]] = None


# ═════════════════════════════════════════════════════════════════════
# 7. DividendHistory
# ═════════════════════════════════════════════════════════════════════
class DividendHistoryCreate(BaseModel):
    holding_id: int
    ex_date: Optional[_dt.datetime] = None
    record_date: Optional[_dt.datetime] = None
    payment_date: Optional[_dt.datetime] = None
    amount_per_share: float = Field(..., ge=0)
    total_amount: float = Field(..., ge=0)
    currency: str = Field(default="USD", max_length=8)
    source: Optional[str] = None


class DividendHistoryUpdate(BaseModel):
    ex_date: Optional[_dt.datetime] = None
    record_date: Optional[_dt.datetime] = None
    payment_date: Optional[_dt.datetime] = None
    amount_per_share: Optional[float] = Field(None, ge=0)
    total_amount: Optional[float] = Field(None, ge=0)
    currency: Optional[str] = None
    source: Optional[str] = None


class DividendHistoryResponse(_OrmBase):
    id: int
    holding_id: int
    ex_date: Optional[_dt.datetime] = None
    record_date: Optional[_dt.datetime] = None
    payment_date: Optional[_dt.datetime] = None
    amount_per_share: float
    total_amount: float
    currency: str
    source: Optional[str] = None


# ═════════════════════════════════════════════════════════════════════
# 8. TaxLot
# ═════════════════════════════════════════════════════════════════════
class TaxLotCreate(BaseModel):
    holding_id: int
    buy_date: Optional[_dt.datetime] = None
    qty: float = Field(..., gt=0)
    cost_basis: float = Field(..., ge=0)
    cost_basis_method: str = Field(default="FIFO", max_length=16)
    is_closed: bool = False
    sell_date: Optional[_dt.datetime] = None
    sell_price: Optional[float] = None
    gain_loss: Optional[float] = None
    gain_type: Optional[str] = None

    @field_validator("cost_basis_method")
    @classmethod
    def validate_method(cls, v: str) -> str:
        allowed = {"FIFO", "LIFO", "HIFO", "AVGCOST", "SPECIFIC"}
        if v not in allowed:
            raise ValueError(f"cost_basis_method must be one of {allowed}")
        return v

    @field_validator("gain_type")
    @classmethod
    def validate_gain_type(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            allowed = {"short", "long"}
            if v not in allowed:
                raise ValueError(f"gain_type must be one of {allowed}")
        return v


class TaxLotUpdate(BaseModel):
    buy_date: Optional[_dt.datetime] = None
    qty: Optional[float] = Field(None, gt=0)
    cost_basis: Optional[float] = Field(None, ge=0)
    cost_basis_method: Optional[str] = None
    is_closed: Optional[bool] = None
    sell_date: Optional[_dt.datetime] = None
    sell_price: Optional[float] = None
    gain_loss: Optional[float] = None
    gain_type: Optional[str] = None


class TaxLotResponse(_OrmBase):
    id: int
    holding_id: int
    buy_date: Optional[_dt.datetime] = None
    qty: float
    cost_basis: float
    cost_basis_method: str
    is_closed: bool
    sell_date: Optional[_dt.datetime] = None
    sell_price: Optional[float] = None
    gain_loss: Optional[float] = None
    gain_type: Optional[str] = None


# ═════════════════════════════════════════════════════════════════════
# 9. Benchmark
# ═════════════════════════════════════════════════════════════════════
class BenchmarkCreate(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=32)
    name: str = Field(..., min_length=1, max_length=128)
    market: str = Field(default="US", max_length=16)
    is_default: bool = False


class BenchmarkUpdate(BaseModel):
    symbol: Optional[str] = None
    name: Optional[str] = None
    market: Optional[str] = None
    is_default: Optional[bool] = None


class BenchmarkResponse(_OrmBase):
    id: int
    user_id: int
    symbol: str
    name: str
    market: str
    is_default: bool


# ═════════════════════════════════════════════════════════════════════
# 10. TargetAllocation
# ═════════════════════════════════════════════════════════════════════
class TargetAllocationCreate(BaseModel):
    model_name: str = Field(..., min_length=1, max_length=128)
    asset_class: str = Field(..., min_length=1, max_length=64)
    geography: Optional[str] = None
    sector: Optional[str] = None
    target_weight: float = Field(..., ge=0, le=1)
    drift_threshold: float = Field(default=0.05, ge=0, le=1)


class TargetAllocationUpdate(BaseModel):
    model_name: Optional[str] = None
    asset_class: Optional[str] = None
    geography: Optional[str] = None
    sector: Optional[str] = None
    target_weight: Optional[float] = Field(None, ge=0, le=1)
    drift_threshold: Optional[float] = Field(None, ge=0, le=1)


class TargetAllocationResponse(_OrmBase):
    id: int
    user_id: int
    model_name: str
    asset_class: str
    geography: Optional[str] = None
    sector: Optional[str] = None
    target_weight: float
    drift_threshold: float


# ═════════════════════════════════════════════════════════════════════
# 11. NetWorthAsset
# ═════════════════════════════════════════════════════════════════════
class NetWorthAssetCreate(BaseModel):
    asset_type: str = Field(..., max_length=64)
    name: str = Field(..., min_length=1, max_length=128)
    value: float = Field(..., ge=0)
    currency: str = Field(default="USD", max_length=8)
    metadata_json: Optional[Dict[str, Any]] = None


class NetWorthAssetUpdate(BaseModel):
    asset_type: Optional[str] = None
    name: Optional[str] = None
    value: Optional[float] = Field(None, ge=0)
    currency: Optional[str] = None
    metadata_json: Optional[Dict[str, Any]] = None


class NetWorthAssetResponse(_OrmBase):
    id: int
    user_id: int
    asset_type: str
    name: str
    value: float
    currency: str
    last_updated: Optional[_dt.datetime] = None
    metadata_json: Optional[Dict[str, Any]] = None


# ═════════════════════════════════════════════════════════════════════
# 12. Liability
# ═════════════════════════════════════════════════════════════════════
class LiabilityCreate(BaseModel):
    liability_type: str = Field(..., max_length=64)
    name: str = Field(..., min_length=1, max_length=128)
    outstanding_balance: float = Field(..., ge=0)
    interest_rate: float = Field(..., ge=0, le=1)
    emi_amount: float = Field(default=0.0, ge=0)
    currency: str = Field(default="USD", max_length=8)


class LiabilityUpdate(BaseModel):
    liability_type: Optional[str] = None
    name: Optional[str] = None
    outstanding_balance: Optional[float] = Field(None, ge=0)
    interest_rate: Optional[float] = Field(None, ge=0, le=1)
    emi_amount: Optional[float] = Field(None, ge=0)
    currency: Optional[str] = None


class LiabilityResponse(_OrmBase):
    id: int
    user_id: int
    liability_type: str
    name: str
    outstanding_balance: float
    interest_rate: float
    emi_amount: float
    currency: str
    last_updated: Optional[_dt.datetime] = None


# ═════════════════════════════════════════════════════════════════════
# 13. CryptoHolding
# ═════════════════════════════════════════════════════════════════════
class CryptoHoldingCreate(BaseModel):
    portfolio_id: int
    symbol: str = Field(..., min_length=1, max_length=32)
    name: str = Field(..., min_length=1, max_length=128)
    qty: float = Field(..., gt=0)
    buy_price: float = Field(..., ge=0)
    buy_date: Optional[_dt.datetime] = None
    exchange: Optional[str] = None
    wallet_address: Optional[str] = None
    notes: Optional[str] = None


class CryptoHoldingUpdate(BaseModel):
    symbol: Optional[str] = None
    name: Optional[str] = None
    qty: Optional[float] = Field(None, gt=0)
    buy_price: Optional[float] = Field(None, ge=0)
    buy_date: Optional[_dt.datetime] = None
    exchange: Optional[str] = None
    wallet_address: Optional[str] = None
    notes: Optional[str] = None


class CryptoHoldingResponse(_OrmBase):
    id: int
    portfolio_id: int
    symbol: str
    name: str
    qty: float
    buy_price: float
    buy_date: Optional[_dt.datetime] = None
    exchange: Optional[str] = None
    wallet_address: Optional[str] = None
    notes: Optional[str] = None


# ═════════════════════════════════════════════════════════════════════
# 14. TrustedContact
# ═════════════════════════════════════════════════════════════════════
class TrustedContactCreate(BaseModel):
    contact_name: str = Field(..., min_length=1, max_length=128)
    contact_email: Optional[EmailStr] = None
    contact_phone: Optional[str] = Field(None, max_length=32)
    access_level: str = Field(default="read", max_length=32)
    inactivity_days: int = Field(default=90, ge=1)

    @field_validator("access_level")
    @classmethod
    def validate_access_level(cls, v: str) -> str:
        allowed = {"read", "manage", "full"}
        if v not in allowed:
            raise ValueError(f"access_level must be one of {allowed}")
        return v

    @model_validator(mode="after")
    def require_at_least_one_contact(self) -> "TrustedContactCreate":
        if not self.contact_email and not self.contact_phone:
            raise ValueError("At least one of contact_email or contact_phone is required")
        return self


class TrustedContactUpdate(BaseModel):
    contact_name: Optional[str] = None
    contact_email: Optional[EmailStr] = None
    contact_phone: Optional[str] = None
    access_level: Optional[str] = None
    inactivity_days: Optional[int] = Field(None, ge=1)
    last_checkin: Optional[_dt.datetime] = None
    is_activated: Optional[bool] = None


class TrustedContactResponse(_OrmBase):
    id: int
    user_id: int
    contact_name: str
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    access_level: str
    inactivity_days: int
    last_checkin: Optional[_dt.datetime] = None
    is_activated: bool


# ═════════════════════════════════════════════════════════════════════
# 15. Goal
# ═════════════════════════════════════════════════════════════════════
class GoalCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    target_amount: float = Field(..., gt=0)
    target_date: Optional[_dt.datetime] = None
    current_amount: float = Field(default=0.0, ge=0)
    monthly_contribution: float = Field(default=0.0, ge=0)
    notes: Optional[str] = None


class GoalUpdate(BaseModel):
    name: Optional[str] = None
    target_amount: Optional[float] = Field(None, gt=0)
    target_date: Optional[_dt.datetime] = None
    current_amount: Optional[float] = Field(None, ge=0)
    monthly_contribution: Optional[float] = Field(None, ge=0)
    notes: Optional[str] = None


class GoalResponse(_OrmBase):
    id: int
    user_id: int
    name: str
    target_amount: float
    target_date: Optional[_dt.datetime] = None
    current_amount: float
    monthly_contribution: float
    notes: Optional[str] = None

    @computed_field  # type: ignore[misc]
    @property
    def progress_pct(self) -> float:
        """How close the user is to reaching the goal (0.0 .. 1.0+)."""
        if self.target_amount > 0:
            return round(self.current_amount / self.target_amount, 4)
        return 0.0

    @computed_field  # type: ignore[misc]
    @property
    def months_remaining(self) -> Optional[float]:
        """Estimated months to reach the goal at the current contribution rate."""
        remaining = self.target_amount - self.current_amount
        if remaining <= 0:
            return 0.0
        if self.monthly_contribution > 0:
            return round(remaining / self.monthly_contribution, 1)
        return None


# ═════════════════════════════════════════════════════════════════════
# 16. FeeRecord
# ═════════════════════════════════════════════════════════════════════
class FeeRecordCreate(BaseModel):
    holding_id: int
    fee_type: str = Field(..., max_length=64)
    amount: float = Field(..., ge=0)
    currency: str = Field(default="USD", max_length=8)
    date: Optional[_dt.datetime] = None
    notes: Optional[str] = None


class FeeRecordUpdate(BaseModel):
    fee_type: Optional[str] = None
    amount: Optional[float] = Field(None, ge=0)
    currency: Optional[str] = None
    date: Optional[_dt.datetime] = None
    notes: Optional[str] = None


class FeeRecordResponse(_OrmBase):
    id: int
    holding_id: int
    fee_type: str
    amount: float
    currency: str
    date: Optional[_dt.datetime] = None
    notes: Optional[str] = None


# ═════════════════════════════════════════════════════════════════════
# Paginated wrapper (generic)
# ═════════════════════════════════════════════════════════════════════
class PaginatedResponse(BaseModel):
    """Generic wrapper for paginated list endpoints."""
    items: List[Any]
    total: int
    page: int
    page_size: int
    pages: int
