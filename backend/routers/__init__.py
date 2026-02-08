"""
Router registry – import all sub-routers and expose a single
``include_all_routers(app)`` helper for the FastAPI application factory.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from backend.routers.auth import router as auth_router
from backend.routers.portfolios import router as portfolios_router
from backend.routers.stocks import router as stocks_router
from backend.routers.frameworks import router as frameworks_router
from backend.routers.monitoring import router as monitoring_router
from backend.routers.tax import router as tax_router
from backend.routers.dividends import router as dividends_router
from backend.routers.benchmarks import router as benchmarks_router
from backend.routers.rebalancing import router as rebalancing_router
from backend.routers.net_worth import router as net_worth_router
from backend.routers.etf_analytics import router as etf_analytics_router
from backend.routers.fees import router as fees_router
from backend.routers.crypto import router as crypto_router
from backend.routers.simulation import router as simulation_router
from backend.routers.estate import router as estate_router

if TYPE_CHECKING:
    from fastapi import FastAPI

# Ordered list of every router in the application.
all_routers = [
    auth_router,
    portfolios_router,
    stocks_router,
    frameworks_router,
    monitoring_router,
    tax_router,
    dividends_router,
    benchmarks_router,
    rebalancing_router,
    net_worth_router,
    etf_analytics_router,
    fees_router,
    crypto_router,
    simulation_router,
    estate_router,
]


def include_all_routers(app: "FastAPI") -> None:
    """Register every router on the given FastAPI application instance."""
    for router in all_routers:
        app.include_router(router)
