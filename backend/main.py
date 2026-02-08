"""
easyPortfolioManager – FastAPI application entry point.

Responsibilities
----------------
* Mount all API routers
* Configure CORS, structured logging, Sentry
* Startup: create tables, launch APScheduler background jobs
* Shutdown: gracefully stop scheduler
* WebSocket endpoint for real-time price streaming
* Health-check endpoint
"""

from __future__ import annotations

import asyncio
import datetime as _dt
import json
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Set

import structlog
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.config import settings

# ─────────────────────────────────────────────────────────────────────
# Structlog configuration  (call before any logger usage)
# ─────────────────────────────────────────────────────────────────────
structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.StackInfoRenderer(),
        structlog.dev.set_exc_info,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.dev.ConsoleRenderer() if settings.DEBUG else structlog.processors.JSONRenderer(),
    ],
    wrapper_class=structlog.make_filtering_bound_logger(
        structlog.get_level_from_name(settings.LOG_LEVEL)
    ),
    context_class=dict,
    logger_factory=structlog.PrintLoggerFactory(),
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger("easyPortfolioManager")

# ─────────────────────────────────────────────────────────────────────
# Optional Sentry SDK initialisation
# ─────────────────────────────────────────────────────────────────────
if settings.SENTRY_DSN:
    try:
        import sentry_sdk
        from sentry_sdk.integrations.fastapi import FastApiIntegration
        from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration

        sentry_sdk.init(
            dsn=settings.SENTRY_DSN,
            integrations=[FastApiIntegration(), SqlalchemyIntegration()],
            traces_sample_rate=0.2,
            send_default_pii=False,
        )
        logger.info("sentry_initialised")
    except ImportError:
        logger.warning("sentry_sdk_not_installed")

# ─────────────────────────────────────────────────────────────────────
# APScheduler setup
# ─────────────────────────────────────────────────────────────────────
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger

scheduler = AsyncIOScheduler(timezone="UTC")


async def _refresh_market_prices() -> None:
    """Background job: refresh current prices for all holdings."""
    logger.info("scheduler_job_started", job="refresh_market_prices")
    try:
        from backend.models.database import async_session_factory
        from backend.models.schemas import Holding
        from sqlalchemy import select

        async with async_session_factory() as session:
            result = await session.execute(select(Holding))
            holdings = result.scalars().all()

            if not holdings:
                logger.info("no_holdings_to_refresh")
                return

            # Group symbols for batch lookup
            symbols: Set[str] = {h.symbol for h in holdings}
            prices: Dict[str, float] = {}

            try:
                import yfinance as yf

                for symbol in symbols:
                    try:
                        ticker = yf.Ticker(symbol)
                        info = ticker.fast_info
                        last_price = getattr(info, "last_price", None)
                        if last_price is not None:
                            prices[symbol] = float(last_price)
                    except Exception as sym_err:
                        logger.warning("price_fetch_failed", symbol=symbol, error=str(sym_err))
            except ImportError:
                logger.warning("yfinance_not_installed")
                return

            # Update holdings
            updated_count = 0
            for holding in holdings:
                if holding.symbol in prices:
                    holding.current_price = prices[holding.symbol]
                    updated_count += 1

            await session.commit()
            logger.info("prices_refreshed", updated=updated_count, total=len(holdings))

    except Exception as exc:
        logger.error("refresh_market_prices_error", error=str(exc))


async def _check_price_alerts() -> None:
    """Background job: scan holdings for price swings exceeding the alert threshold."""
    logger.info("scheduler_job_started", job="check_price_alerts")
    try:
        from backend.models.database import async_session_factory
        from backend.models.schemas import Holding, AlertHistory
        from sqlalchemy import select

        async with async_session_factory() as session:
            result = await session.execute(select(Holding).where(Holding.current_price.isnot(None)))
            holdings = result.scalars().all()

            for holding in holdings:
                if holding.buy_price and holding.buy_price > 0 and holding.current_price is not None:
                    pct_change = abs(holding.current_price - holding.buy_price) / holding.buy_price
                    if pct_change >= settings.ALERT_PRICE_CHANGE:
                        direction = "up" if holding.current_price > holding.buy_price else "down"
                        alert = AlertHistory(
                            user_id=holding.portfolio.owner.id if holding.portfolio else 0,
                            alert_type="price_swing",
                            severity="warning" if pct_change < 0.25 else "critical",
                            entity_id=holding.id,
                            message=(
                                f"{holding.symbol} moved {direction} {pct_change:.1%} "
                                f"(buy: {holding.buy_price:.2f}, now: {holding.current_price:.2f})"
                            ),
                            channels_json={"email": True, "push": True},
                        )
                        session.add(alert)
                        logger.info(
                            "price_alert_created",
                            symbol=holding.symbol,
                            pct_change=round(pct_change, 4),
                        )

            await session.commit()

    except Exception as exc:
        logger.error("check_price_alerts_error", error=str(exc))


async def _daily_portfolio_snapshot() -> None:
    """Background job: record a daily snapshot for trend analysis."""
    logger.info("scheduler_job_started", job="daily_portfolio_snapshot")
    # This would persist a snapshot row; for now it logs completion.
    try:
        from backend.models.database import async_session_factory
        from backend.models.schemas import Portfolio, Holding
        from sqlalchemy import select
        from sqlalchemy.orm import selectinload

        async with async_session_factory() as session:
            result = await session.execute(
                select(Portfolio).options(selectinload(Portfolio.holdings))
            )
            portfolios = result.scalars().all()

            for portfolio in portfolios:
                total_value = sum(
                    (h.current_price or h.buy_price) * h.qty
                    for h in portfolio.holdings
                )
                total_cost = sum(h.buy_price * h.qty for h in portfolio.holdings)
                logger.info(
                    "portfolio_snapshot",
                    portfolio_id=portfolio.id,
                    total_value=round(total_value, 2),
                    total_cost=round(total_cost, 2),
                    gain_loss=round(total_value - total_cost, 2),
                )

    except Exception as exc:
        logger.error("daily_snapshot_error", error=str(exc))


# ─────────────────────────────────────────────────────────────────────
# WebSocket connection manager
# ─────────────────────────────────────────────────────────────────────
class ConnectionManager:
    """Manage active WebSocket connections for real-time price streaming."""

    def __init__(self) -> None:
        self.active_connections: List[WebSocket] = []
        self._subscriptions: Dict[WebSocket, Set[str]] = {}

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.append(websocket)
        self._subscriptions[websocket] = set()
        logger.info("ws_connected", total=len(self.active_connections))

    def disconnect(self, websocket: WebSocket) -> None:
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        self._subscriptions.pop(websocket, None)
        logger.info("ws_disconnected", total=len(self.active_connections))

    def subscribe(self, websocket: WebSocket, symbols: Set[str]) -> None:
        if websocket in self._subscriptions:
            self._subscriptions[websocket].update(symbols)

    def unsubscribe(self, websocket: WebSocket, symbols: Set[str]) -> None:
        if websocket in self._subscriptions:
            self._subscriptions[websocket] -= symbols

    async def broadcast(self, message: Dict[str, Any]) -> None:
        symbol = message.get("symbol", "")
        stale: List[WebSocket] = []
        for ws in self.active_connections:
            subs = self._subscriptions.get(ws, set())
            if not subs or symbol in subs:
                try:
                    await ws.send_json(message)
                except Exception:
                    stale.append(ws)
        for ws in stale:
            self.disconnect(ws)

    async def send_personal(self, websocket: WebSocket, message: Dict[str, Any]) -> None:
        try:
            await websocket.send_json(message)
        except Exception:
            self.disconnect(websocket)


ws_manager = ConnectionManager()


# ─────────────────────────────────────────────────────────────────────
# Lifespan (startup + shutdown)
# ─────────────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Async context manager that replaces on_event startup/shutdown."""
    # ── Startup ───────────────────────────────────────────────────
    logger.info("application_starting")

    # Import models so Base.metadata knows about every table
    import backend.models.schemas  # noqa: F401
    from backend.models.database import create_all_tables

    await create_all_tables()
    logger.info("database_tables_created")

    # Schedule background jobs
    scheduler.add_job(
        _refresh_market_prices,
        trigger=IntervalTrigger(minutes=15),
        id="refresh_market_prices",
        replace_existing=True,
        max_instances=1,
    )
    scheduler.add_job(
        _check_price_alerts,
        trigger=IntervalTrigger(minutes=30),
        id="check_price_alerts",
        replace_existing=True,
        max_instances=1,
    )
    scheduler.add_job(
        _daily_portfolio_snapshot,
        trigger=CronTrigger(hour=0, minute=5),
        id="daily_portfolio_snapshot",
        replace_existing=True,
        max_instances=1,
    )
    scheduler.start()
    logger.info("scheduler_started", jobs=len(scheduler.get_jobs()))

    yield  # Application is running

    # ── Shutdown ──────────────────────────────────────────────────
    scheduler.shutdown(wait=False)
    logger.info("scheduler_stopped")

    # Close WebSocket connections
    for ws in list(ws_manager.active_connections):
        try:
            await ws.close(code=status.WS_1001_GOING_AWAY)
        except Exception:
            pass
    logger.info("application_stopped")


# ─────────────────────────────────────────────────────────────────────
# FastAPI app
# ─────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="easyPortfolioManager",
    description="Full-stack portfolio management API",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS – allow all origins during development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─────────────────────────────────────────────────────────────────────
# Router imports  (each router file will be created separately)
#
# We use a helper so that missing router modules do NOT prevent the
# application from starting – they simply log a warning.
# ─────────────────────────────────────────────────────────────────────
def _try_include_router(module_path: str, *, prefix: str, tags: List[str]) -> None:
    """Import *module_path* and include its ``router`` attribute."""
    try:
        import importlib

        mod = importlib.import_module(module_path)
        router = getattr(mod, "router", None)
        if router is not None:
            app.include_router(router, prefix=prefix, tags=tags)
            logger.info("router_included", module=module_path, prefix=prefix)
        else:
            logger.warning("router_attribute_missing", module=module_path)
    except ModuleNotFoundError:
        logger.warning("router_module_not_found", module=module_path)
    except Exception as exc:
        logger.error("router_import_error", module=module_path, error=str(exc))


_try_include_router("backend.routers.auth", prefix="/api/auth", tags=["Auth"])
_try_include_router("backend.routers.portfolios", prefix="/api/portfolios", tags=["Portfolios"])
_try_include_router("backend.routers.stocks", prefix="/api/stocks", tags=["Stocks"])
_try_include_router("backend.routers.frameworks", prefix="/api/frameworks", tags=["Frameworks"])
_try_include_router("backend.routers.monitoring", prefix="/api/monitoring", tags=["Monitoring"])
_try_include_router("backend.routers.tax", prefix="/api/tax", tags=["Tax"])
_try_include_router("backend.routers.dividends", prefix="/api/dividends", tags=["Dividends"])
_try_include_router("backend.routers.benchmarks", prefix="/api/benchmarks", tags=["Benchmarks"])
_try_include_router("backend.routers.rebalancing", prefix="/api/rebalancing", tags=["Rebalancing"])
_try_include_router("backend.routers.net_worth", prefix="/api/net-worth", tags=["Net Worth"])
_try_include_router("backend.routers.etf_analytics", prefix="/api/etf-analytics", tags=["ETF Analytics"])
_try_include_router("backend.routers.fees", prefix="/api/fees", tags=["Fees"])
_try_include_router("backend.routers.crypto", prefix="/api/crypto", tags=["Crypto"])
_try_include_router("backend.routers.simulation", prefix="/api/simulation", tags=["Simulation"])
_try_include_router("backend.routers.estate", prefix="/api/estate", tags=["Estate Planning"])


# ─────────────────────────────────────────────────────────────────────
# Health-check
# ─────────────────────────────────────────────────────────────────────
@app.get("/health", tags=["System"])
async def health_check() -> JSONResponse:
    """Simple liveness probe."""
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "status": "healthy",
            "timestamp": _dt.datetime.now(_dt.timezone.utc).isoformat(),
            "version": app.version,
            "scheduler_running": scheduler.running,
            "active_ws_connections": len(ws_manager.active_connections),
        },
    )


@app.get("/", tags=["System"])
async def root() -> Dict[str, str]:
    return {
        "app": "easyPortfolioManager",
        "docs": "/docs",
        "health": "/health",
    }


# ─────────────────────────────────────────────────────────────────────
# WebSocket – real-time price stream
# ─────────────────────────────────────────────────────────────────────
@app.websocket("/ws/prices")
async def websocket_prices(websocket: WebSocket) -> None:
    """WebSocket endpoint for streaming real-time price updates.

    Protocol
    --------
    Client sends JSON messages:
        {"action": "subscribe",   "symbols": ["AAPL", "MSFT"]}
        {"action": "unsubscribe", "symbols": ["AAPL"]}
        {"action": "ping"}

    Server pushes:
        {"symbol": "AAPL", "price": 189.45, "ts": "2024-..."}
        {"type": "pong"}
    """
    await ws_manager.connect(websocket)
    try:
        while True:
            raw = await websocket.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                await ws_manager.send_personal(websocket, {"error": "invalid JSON"})
                continue

            action = msg.get("action")
            symbols = set(msg.get("symbols", []))

            if action == "subscribe" and symbols:
                ws_manager.subscribe(websocket, symbols)
                await ws_manager.send_personal(
                    websocket,
                    {"type": "subscribed", "symbols": sorted(symbols)},
                )

                # Send initial snapshot for each symbol
                for symbol in symbols:
                    try:
                        import yfinance as yf

                        ticker = yf.Ticker(symbol)
                        info = ticker.fast_info
                        price = getattr(info, "last_price", None)
                        if price is not None:
                            await ws_manager.send_personal(
                                websocket,
                                {
                                    "symbol": symbol,
                                    "price": round(float(price), 4),
                                    "ts": _dt.datetime.now(_dt.timezone.utc).isoformat(),
                                },
                            )
                    except Exception:
                        await ws_manager.send_personal(
                            websocket,
                            {"symbol": symbol, "error": "price unavailable"},
                        )

            elif action == "unsubscribe" and symbols:
                ws_manager.unsubscribe(websocket, symbols)
                await ws_manager.send_personal(
                    websocket,
                    {"type": "unsubscribed", "symbols": sorted(symbols)},
                )

            elif action == "ping":
                await ws_manager.send_personal(websocket, {"type": "pong"})

            else:
                await ws_manager.send_personal(
                    websocket,
                    {"error": f"unknown action: {action}"},
                )

    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception as exc:
        logger.error("ws_error", error=str(exc))
        ws_manager.disconnect(websocket)


# ─────────────────────────────────────────────────────────────────────
# CLI entry-point
# ─────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "backend.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower(),
    )
