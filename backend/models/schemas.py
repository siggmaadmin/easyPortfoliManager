"""
SQLAlchemy ORM models for every entity in the easyPortfolioManager domain.

All models inherit from the shared ``Base`` declared in database.py and use
proper foreign-key relationships so SQLAlchemy can resolve JOINs and eager
loads automatically.
"""

from __future__ import annotations

import datetime as _dt
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.sqlite import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.models.database import Base


# ─────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────
_now = func.now


# ═════════════════════════════════════════════════════════════════════
# 1. User
# ═════════════════════════════════════════════════════════════════════
class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(256), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    prefs_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True, default=None)
    created_at: Mapped[_dt.datetime] = mapped_column(DateTime(timezone=True), server_default=_now())

    # Relationships
    portfolios: Mapped[List["Portfolio"]] = relationship(
        "Portfolio", back_populates="owner", cascade="all, delete-orphan", lazy="selectin"
    )
    frameworks: Mapped[List["Framework"]] = relationship(
        "Framework", back_populates="owner", cascade="all, delete-orphan", lazy="selectin"
    )
    alerts: Mapped[List["AlertHistory"]] = relationship(
        "AlertHistory", back_populates="user", cascade="all, delete-orphan", lazy="selectin"
    )
    benchmarks: Mapped[List["Benchmark"]] = relationship(
        "Benchmark", back_populates="user", cascade="all, delete-orphan", lazy="selectin"
    )
    target_allocations: Mapped[List["TargetAllocation"]] = relationship(
        "TargetAllocation", back_populates="user", cascade="all, delete-orphan", lazy="selectin"
    )
    net_worth_assets: Mapped[List["NetWorthAsset"]] = relationship(
        "NetWorthAsset", back_populates="user", cascade="all, delete-orphan", lazy="selectin"
    )
    liabilities: Mapped[List["Liability"]] = relationship(
        "Liability", back_populates="user", cascade="all, delete-orphan", lazy="selectin"
    )
    trusted_contacts: Mapped[List["TrustedContact"]] = relationship(
        "TrustedContact", back_populates="user", cascade="all, delete-orphan", lazy="selectin"
    )
    goals: Mapped[List["Goal"]] = relationship(
        "Goal", back_populates="user", cascade="all, delete-orphan", lazy="selectin"
    )

    def __repr__(self) -> str:
        return f"<User id={self.id} username={self.username!r}>"


# ═════════════════════════════════════════════════════════════════════
# 2. Portfolio
# ═════════════════════════════════════════════════════════════════════
class Portfolio(Base):
    __tablename__ = "portfolios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    market: Mapped[str] = mapped_column(String(16), nullable=False, default="US")
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="USD")
    broker_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    token_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_sync: Mapped[Optional[_dt.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[_dt.datetime] = mapped_column(DateTime(timezone=True), server_default=_now())

    # Relationships
    owner: Mapped["User"] = relationship("User", back_populates="portfolios")
    holdings: Mapped[List["Holding"]] = relationship(
        "Holding", back_populates="portfolio", cascade="all, delete-orphan", lazy="selectin"
    )
    crypto_holdings: Mapped[List["CryptoHolding"]] = relationship(
        "CryptoHolding", back_populates="portfolio", cascade="all, delete-orphan", lazy="selectin"
    )

    def __repr__(self) -> str:
        return f"<Portfolio id={self.id} name={self.name!r}>"


# ═════════════════════════════════════════════════════════════════════
# 3. Holding
# ═════════════════════════════════════════════════════════════════════
class Holding(Base):
    __tablename__ = "holdings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    portfolio_id: Mapped[int] = mapped_column(Integer, ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=False, index=True)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    qty: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    buy_price: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    buy_date: Mapped[Optional[_dt.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    current_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    framework: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    matched_frameworks_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True, default=None)
    updated_at: Mapped[Optional[_dt.datetime]] = mapped_column(
        DateTime(timezone=True), server_default=_now(), onupdate=_now()
    )

    # Relationships
    portfolio: Mapped["Portfolio"] = relationship("Portfolio", back_populates="holdings")
    match_histories: Mapped[List["MatchHistory"]] = relationship(
        "MatchHistory", back_populates="holding", cascade="all, delete-orphan", lazy="selectin"
    )
    dividend_histories: Mapped[List["DividendHistory"]] = relationship(
        "DividendHistory", back_populates="holding", cascade="all, delete-orphan", lazy="selectin"
    )
    tax_lots: Mapped[List["TaxLot"]] = relationship(
        "TaxLot", back_populates="holding", cascade="all, delete-orphan", lazy="selectin"
    )
    fee_records: Mapped[List["FeeRecord"]] = relationship(
        "FeeRecord", back_populates="holding", cascade="all, delete-orphan", lazy="selectin"
    )

    @property
    def gain_loss(self) -> Optional[float]:
        if self.current_price is not None:
            return (self.current_price - self.buy_price) * self.qty
        return None

    @property
    def roi(self) -> Optional[float]:
        if self.current_price is not None and self.buy_price:
            return (self.current_price - self.buy_price) / self.buy_price
        return None

    def __repr__(self) -> str:
        return f"<Holding id={self.id} symbol={self.symbol!r} qty={self.qty}>"


# ═════════════════════════════════════════════════════════════════════
# 4. Framework
# ═════════════════════════════════════════════════════════════════════
class Framework(Base):
    __tablename__ = "frameworks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    category: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    rules_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True, default=None)
    created_at: Mapped[_dt.datetime] = mapped_column(DateTime(timezone=True), server_default=_now())
    updated_at: Mapped[Optional[_dt.datetime]] = mapped_column(
        DateTime(timezone=True), server_default=_now(), onupdate=_now()
    )

    # Relationships
    owner: Mapped["User"] = relationship("User", back_populates="frameworks")
    match_histories: Mapped[List["MatchHistory"]] = relationship(
        "MatchHistory", back_populates="framework", cascade="all, delete-orphan", lazy="selectin"
    )

    def __repr__(self) -> str:
        return f"<Framework id={self.id} name={self.name!r}>"


# ═════════════════════════════════════════════════════════════════════
# 5. MatchHistory
# ═════════════════════════════════════════════════════════════════════
class MatchHistory(Base):
    __tablename__ = "match_histories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    holding_id: Mapped[int] = mapped_column(Integer, ForeignKey("holdings.id", ondelete="CASCADE"), nullable=False, index=True)
    framework_id: Mapped[int] = mapped_column(Integer, ForeignKey("frameworks.id", ondelete="CASCADE"), nullable=False, index=True)
    matched: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    timestamp: Mapped[_dt.datetime] = mapped_column(DateTime(timezone=True), server_default=_now())
    details_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True, default=None)

    # Relationships
    holding: Mapped["Holding"] = relationship("Holding", back_populates="match_histories")
    framework: Mapped["Framework"] = relationship("Framework", back_populates="match_histories")

    def __repr__(self) -> str:
        return f"<MatchHistory id={self.id} matched={self.matched}>"


# ═════════════════════════════════════════════════════════════════════
# 6. AlertHistory
# ═════════════════════════════════════════════════════════════════════
class AlertHistory(Base):
    __tablename__ = "alert_histories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    alert_type: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="info")
    entity_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    sent_at: Mapped[_dt.datetime] = mapped_column(DateTime(timezone=True), server_default=_now())
    channels_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True, default=None)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="alerts")

    def __repr__(self) -> str:
        return f"<AlertHistory id={self.id} type={self.alert_type!r}>"


# ═════════════════════════════════════════════════════════════════════
# 7. DividendHistory
# ═════════════════════════════════════════════════════════════════════
class DividendHistory(Base):
    __tablename__ = "dividend_histories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    holding_id: Mapped[int] = mapped_column(Integer, ForeignKey("holdings.id", ondelete="CASCADE"), nullable=False, index=True)
    ex_date: Mapped[Optional[_dt.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    record_date: Mapped[Optional[_dt.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    payment_date: Mapped[Optional[_dt.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    amount_per_share: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    total_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="USD")
    source: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    # Relationships
    holding: Mapped["Holding"] = relationship("Holding", back_populates="dividend_histories")

    def __repr__(self) -> str:
        return f"<DividendHistory id={self.id} amount={self.total_amount}>"


# ═════════════════════════════════════════════════════════════════════
# 8. TaxLot
# ═════════════════════════════════════════════════════════════════════
class TaxLot(Base):
    __tablename__ = "tax_lots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    holding_id: Mapped[int] = mapped_column(Integer, ForeignKey("holdings.id", ondelete="CASCADE"), nullable=False, index=True)
    buy_date: Mapped[Optional[_dt.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    qty: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    cost_basis: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    cost_basis_method: Mapped[str] = mapped_column(String(16), nullable=False, default="FIFO")
    is_closed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sell_date: Mapped[Optional[_dt.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    sell_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    gain_loss: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    gain_type: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)  # short / long

    # Relationships
    holding: Mapped["Holding"] = relationship("Holding", back_populates="tax_lots")

    def __repr__(self) -> str:
        return f"<TaxLot id={self.id} closed={self.is_closed}>"


# ═════════════════════════════════════════════════════════════════════
# 9. Benchmark
# ═════════════════════════════════════════════════════════════════════
class Benchmark(Base):
    __tablename__ = "benchmarks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    market: Mapped[str] = mapped_column(String(16), nullable=False, default="US")
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="benchmarks")

    def __repr__(self) -> str:
        return f"<Benchmark id={self.id} symbol={self.symbol!r}>"


# ═════════════════════════════════════════════════════════════════════
# 10. TargetAllocation
# ═════════════════════════════════════════════════════════════════════
class TargetAllocation(Base):
    __tablename__ = "target_allocations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    model_name: Mapped[str] = mapped_column(String(128), nullable=False)
    asset_class: Mapped[str] = mapped_column(String(64), nullable=False)
    geography: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    sector: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    target_weight: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    drift_threshold: Mapped[float] = mapped_column(Float, nullable=False, default=0.05)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="target_allocations")

    def __repr__(self) -> str:
        return f"<TargetAllocation id={self.id} asset_class={self.asset_class!r}>"


# ═════════════════════════════════════════════════════════════════════
# 11. NetWorthAsset
# ═════════════════════════════════════════════════════════════════════
class NetWorthAsset(Base):
    __tablename__ = "net_worth_assets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    asset_type: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="USD")
    last_updated: Mapped[Optional[_dt.datetime]] = mapped_column(
        DateTime(timezone=True), server_default=_now(), onupdate=_now()
    )
    metadata_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True, default=None)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="net_worth_assets")

    def __repr__(self) -> str:
        return f"<NetWorthAsset id={self.id} name={self.name!r}>"


# ═════════════════════════════════════════════════════════════════════
# 12. Liability
# ═════════════════════════════════════════════════════════════════════
class Liability(Base):
    __tablename__ = "liabilities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    liability_type: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    outstanding_balance: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    interest_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    emi_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="USD")
    last_updated: Mapped[Optional[_dt.datetime]] = mapped_column(
        DateTime(timezone=True), server_default=_now(), onupdate=_now()
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="liabilities")

    def __repr__(self) -> str:
        return f"<Liability id={self.id} name={self.name!r}>"


# ═════════════════════════════════════════════════════════════════════
# 13. CryptoHolding
# ═════════════════════════════════════════════════════════════════════
class CryptoHolding(Base):
    __tablename__ = "crypto_holdings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    portfolio_id: Mapped[int] = mapped_column(Integer, ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=False, index=True)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    qty: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    buy_price: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    buy_date: Mapped[Optional[_dt.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    exchange: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    wallet_address: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    portfolio: Mapped["Portfolio"] = relationship("Portfolio", back_populates="crypto_holdings")

    def __repr__(self) -> str:
        return f"<CryptoHolding id={self.id} symbol={self.symbol!r}>"


# ═════════════════════════════════════════════════════════════════════
# 14. TrustedContact
# ═════════════════════════════════════════════════════════════════════
class TrustedContact(Base):
    __tablename__ = "trusted_contacts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    contact_name: Mapped[str] = mapped_column(String(128), nullable=False)
    contact_email: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    contact_phone: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    access_level: Mapped[str] = mapped_column(String(32), nullable=False, default="read")
    inactivity_days: Mapped[int] = mapped_column(Integer, nullable=False, default=90)
    last_checkin: Mapped[Optional[_dt.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_activated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="trusted_contacts")

    def __repr__(self) -> str:
        return f"<TrustedContact id={self.id} name={self.contact_name!r}>"


# ═════════════════════════════════════════════════════════════════════
# 15. Goal
# ═════════════════════════════════════════════════════════════════════
class Goal(Base):
    __tablename__ = "goals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    target_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    target_date: Mapped[Optional[_dt.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    current_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    monthly_contribution: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="goals")

    def __repr__(self) -> str:
        return f"<Goal id={self.id} name={self.name!r}>"


# ═════════════════════════════════════════════════════════════════════
# 16. FeeRecord
# ═════════════════════════════════════════════════════════════════════
class FeeRecord(Base):
    __tablename__ = "fee_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    holding_id: Mapped[int] = mapped_column(Integer, ForeignKey("holdings.id", ondelete="CASCADE"), nullable=False, index=True)
    fee_type: Mapped[str] = mapped_column(String(64), nullable=False)
    amount: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="USD")
    date: Mapped[Optional[_dt.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    holding: Mapped["Holding"] = relationship("Holding", back_populates="fee_records")

    def __repr__(self) -> str:
        return f"<FeeRecord id={self.id} type={self.fee_type!r} amount={self.amount}>"
