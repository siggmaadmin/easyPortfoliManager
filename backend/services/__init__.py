"""
EasyPortfoli Manager - Service Layer

All business logic service modules for the portfolio management application.
"""

from backend.services import (
    ai_monitoring,
    benchmark,
    broker_integration,
    calculations,
    crypto_tracker,
    csv_handler,
    dividend_tracker,
    estate,
    etf_analytics,
    fee_analyzer,
    framework_repository,
    matching_engine,
    net_worth,
    notifications,
    realtime_feed,
    rebalancing,
    simulation,
    stock_data,
    tax_engine,
)

__all__ = [
    "ai_monitoring",
    "benchmark",
    "broker_integration",
    "calculations",
    "crypto_tracker",
    "csv_handler",
    "dividend_tracker",
    "estate",
    "etf_analytics",
    "fee_analyzer",
    "framework_repository",
    "matching_engine",
    "net_worth",
    "notifications",
    "realtime_feed",
    "rebalancing",
    "simulation",
    "stock_data",
    "tax_engine",
]
