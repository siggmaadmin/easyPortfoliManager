"""
Real-time price feed service: WebSocket connection management,
price broadcasting, polling, and market status detection.
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone, timedelta
from typing import Any

import structlog
import yfinance as yf
from fastapi import WebSocket, WebSocketDisconnect

logger = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# Market hours configuration
# ---------------------------------------------------------------------------

_MARKET_HOURS: dict[str, dict[str, Any]] = {
    "US": {
        "exchange": "NYSE/NASDAQ",
        "timezone_offset": -5,  # EST
        "pre_market": (4, 0),    # 4:00 AM
        "market_open": (9, 30),  # 9:30 AM
        "market_close": (16, 0), # 4:00 PM
        "post_market": (20, 0),  # 8:00 PM
        "trading_days": [0, 1, 2, 3, 4],  # Mon-Fri
    },
    "IN": {
        "exchange": "NSE/BSE",
        "timezone_offset": 5.5,  # IST (UTC+5:30)
        "pre_market": (9, 0),    # 9:00 AM
        "market_open": (9, 15),  # 9:15 AM
        "market_close": (15, 30), # 3:30 PM
        "post_market": (16, 0),  # 4:00 PM
        "trading_days": [0, 1, 2, 3, 4],  # Mon-Fri
    },
    "UK": {
        "exchange": "LSE",
        "timezone_offset": 0,
        "pre_market": (7, 0),
        "market_open": (8, 0),
        "market_close": (16, 30),
        "post_market": (17, 0),
        "trading_days": [0, 1, 2, 3, 4],
    },
}


# ---------------------------------------------------------------------------
# Market status
# ---------------------------------------------------------------------------


def get_market_status(market: str) -> dict[str, Any]:
    """
    Determine current market status for a given market.

    Returns: {status, market, exchange, local_time, next_event}
    status is one of: "pre_market", "open", "post_market", "closed"
    """
    market = market.upper()
    config = _MARKET_HOURS.get(market)

    if config is None:
        return {
            "status": "unknown",
            "market": market,
            "error": f"Unknown market '{market}'",
        }

    offset_hours = config["timezone_offset"]
    offset = timedelta(hours=offset_hours)
    tz = timezone(offset)
    now = datetime.now(tz)

    current_minutes = now.hour * 60 + now.minute
    weekday = now.weekday()

    pre_market_minutes = config["pre_market"][0] * 60 + config["pre_market"][1]
    open_minutes = config["market_open"][0] * 60 + config["market_open"][1]
    close_minutes = config["market_close"][0] * 60 + config["market_close"][1]
    post_market_minutes = config["post_market"][0] * 60 + config["post_market"][1]

    is_trading_day = weekday in config["trading_days"]

    if not is_trading_day:
        status = "closed"
        # Next trading day
        days_ahead = 1
        while (weekday + days_ahead) % 7 not in config["trading_days"]:
            days_ahead += 1
        next_open = now.replace(
            hour=config["market_open"][0],
            minute=config["market_open"][1],
            second=0,
        ) + timedelta(days=days_ahead)
        next_event = {"event": "market_open", "time": next_open.isoformat()}
    elif current_minutes < pre_market_minutes:
        status = "closed"
        next_event = {
            "event": "pre_market",
            "time": now.replace(
                hour=config["pre_market"][0],
                minute=config["pre_market"][1],
                second=0,
            ).isoformat(),
        }
    elif current_minutes < open_minutes:
        status = "pre_market"
        next_event = {
            "event": "market_open",
            "time": now.replace(
                hour=config["market_open"][0],
                minute=config["market_open"][1],
                second=0,
            ).isoformat(),
        }
    elif current_minutes < close_minutes:
        status = "open"
        next_event = {
            "event": "market_close",
            "time": now.replace(
                hour=config["market_close"][0],
                minute=config["market_close"][1],
                second=0,
            ).isoformat(),
        }
    elif current_minutes < post_market_minutes:
        status = "post_market"
        next_event = {
            "event": "post_market_close",
            "time": now.replace(
                hour=config["post_market"][0],
                minute=config["post_market"][1],
                second=0,
            ).isoformat(),
        }
    else:
        status = "closed"
        # Next trading day
        days_ahead = 1
        while (weekday + days_ahead) % 7 not in config["trading_days"]:
            days_ahead += 1
        next_open = now.replace(
            hour=config["pre_market"][0],
            minute=config["pre_market"][1],
            second=0,
        ) + timedelta(days=days_ahead)
        next_event = {"event": "pre_market", "time": next_open.isoformat()}

    return {
        "status": status,
        "market": market,
        "exchange": config["exchange"],
        "local_time": now.isoformat(),
        "next_event": next_event,
        "is_trading_day": is_trading_day,
    }


# ---------------------------------------------------------------------------
# RealtimeFeedManager
# ---------------------------------------------------------------------------


class RealtimeFeedManager:
    """
    Manages WebSocket connections for real-time price feeds.
    Supports subscribing/unsubscribing to symbols, broadcasting
    updates, and periodic polling.
    """

    def __init__(self) -> None:
        # ws -> set of subscribed symbols
        self.connections: dict[WebSocket, set[str]] = {}
        # symbol -> set of subscribed websockets
        self._symbol_subscribers: dict[str, set[WebSocket]] = {}
        self._polling_task: asyncio.Task[None] | None = None
        self._running = False
        self._last_prices: dict[str, dict[str, Any]] = {}

    @property
    def active_connections(self) -> int:
        return len(self.connections)

    @property
    def active_symbols(self) -> set[str]:
        return set(self._symbol_subscribers.keys())

    async def connect(
        self,
        websocket: WebSocket,
        symbols: list[str] | None = None,
    ) -> None:
        """Accept a WebSocket connection and subscribe to symbols."""
        await websocket.accept()
        symbol_set = set(s.upper() for s in (symbols or []))
        self.connections[websocket] = symbol_set

        for sym in symbol_set:
            if sym not in self._symbol_subscribers:
                self._symbol_subscribers[sym] = set()
            self._symbol_subscribers[sym].add(websocket)

        logger.info(
            "ws_connected",
            symbols=list(symbol_set),
            total_connections=self.active_connections,
        )

        # Send initial prices if available
        initial_data = {
            sym: self._last_prices[sym]
            for sym in symbol_set
            if sym in self._last_prices
        }
        if initial_data:
            try:
                await websocket.send_json(
                    {
                        "type": "initial",
                        "data": initial_data,
                        "timestamp": datetime.utcnow().isoformat(),
                    }
                )
            except Exception:
                pass

    async def disconnect(self, websocket: WebSocket) -> None:
        """Remove a WebSocket connection and clean up subscriptions."""
        symbols = self.connections.pop(websocket, set())
        for sym in symbols:
            subs = self._symbol_subscribers.get(sym)
            if subs:
                subs.discard(websocket)
                if not subs:
                    del self._symbol_subscribers[sym]

        try:
            await websocket.close()
        except Exception:
            pass

        logger.info(
            "ws_disconnected",
            total_connections=self.active_connections,
        )

    async def subscribe(self, websocket: WebSocket, symbols: list[str]) -> None:
        """Add symbols to an existing connection's subscription."""
        if websocket not in self.connections:
            return

        for sym in symbols:
            sym = sym.upper()
            self.connections[websocket].add(sym)
            if sym not in self._symbol_subscribers:
                self._symbol_subscribers[sym] = set()
            self._symbol_subscribers[sym].add(websocket)

    async def unsubscribe(self, websocket: WebSocket, symbols: list[str]) -> None:
        """Remove symbols from a connection's subscription."""
        if websocket not in self.connections:
            return

        for sym in symbols:
            sym = sym.upper()
            self.connections[websocket].discard(sym)
            subs = self._symbol_subscribers.get(sym)
            if subs:
                subs.discard(websocket)
                if not subs:
                    del self._symbol_subscribers[sym]

    async def broadcast_prices(self, symbols: list[str] | None = None) -> int:
        """
        Fetch current prices and broadcast to all subscribers.
        Returns the number of messages sent.
        """
        target_symbols = symbols or list(self._symbol_subscribers.keys())
        if not target_symbols:
            return 0

        # Fetch quotes
        try:
            tickers = yf.Tickers(" ".join(target_symbols))
            quotes: dict[str, dict[str, Any]] = {}

            for sym in target_symbols:
                try:
                    ticker = tickers.tickers.get(sym)
                    if ticker is None:
                        continue
                    fi = ticker.fast_info
                    quote_data = {
                        "symbol": sym,
                        "price": float(getattr(fi, "last_price", 0) or 0),
                        "open": float(getattr(fi, "open", 0) or 0),
                        "high": float(getattr(fi, "day_high", 0) or 0),
                        "low": float(getattr(fi, "day_low", 0) or 0),
                        "volume": int(getattr(fi, "last_volume", 0) or 0),
                        "prev_close": float(
                            getattr(fi, "previous_close", 0) or 0
                        ),
                        "timestamp": datetime.utcnow().isoformat(),
                    }

                    # Compute change
                    if quote_data["prev_close"] > 0:
                        quote_data["change"] = round(
                            quote_data["price"] - quote_data["prev_close"], 4
                        )
                        quote_data["change_pct"] = round(
                            (quote_data["change"] / quote_data["prev_close"]) * 100, 2
                        )
                    else:
                        quote_data["change"] = 0.0
                        quote_data["change_pct"] = 0.0

                    quotes[sym] = quote_data
                    self._last_prices[sym] = quote_data
                except Exception as exc:
                    logger.debug("quote_fetch_skip", symbol=sym, error=str(exc))

        except Exception as exc:
            logger.error("broadcast_fetch_error", error=str(exc))
            return 0

        # Broadcast to subscribers
        messages_sent = 0
        disconnected: list[WebSocket] = []

        for sym, quote_data in quotes.items():
            subscribers = self._symbol_subscribers.get(sym, set())
            message = {
                "type": "price_update",
                "data": quote_data,
            }

            for ws in subscribers:
                try:
                    await ws.send_json(message)
                    messages_sent += 1
                except (WebSocketDisconnect, RuntimeError, Exception):
                    disconnected.append(ws)

        # Clean up disconnected
        for ws in set(disconnected):
            await self.disconnect(ws)

        logger.info(
            "prices_broadcast",
            symbols=len(quotes),
            messages=messages_sent,
        )
        return messages_sent

    async def start_polling(self, interval: int = 60) -> None:
        """Start periodic price polling in the background."""
        if self._running:
            return

        self._running = True

        async def _poll_loop() -> None:
            while self._running:
                try:
                    if self._symbol_subscribers:
                        await self.broadcast_prices()
                except Exception as exc:
                    logger.error("poll_loop_error", error=str(exc))
                await asyncio.sleep(interval)

        self._polling_task = asyncio.create_task(_poll_loop())
        logger.info("polling_started", interval=interval)

    async def stop_polling(self) -> None:
        """Stop the periodic polling task."""
        self._running = False
        if self._polling_task:
            self._polling_task.cancel()
            try:
                await self._polling_task
            except asyncio.CancelledError:
                pass
            self._polling_task = None
        logger.info("polling_stopped")

    async def handle_client_message(
        self,
        websocket: WebSocket,
        data: dict[str, Any],
    ) -> None:
        """
        Process incoming client messages.
        Supports: subscribe, unsubscribe, ping
        """
        msg_type = data.get("type", "")

        if msg_type == "subscribe":
            symbols = data.get("symbols", [])
            await self.subscribe(websocket, symbols)
            await websocket.send_json(
                {"type": "subscribed", "symbols": symbols}
            )

        elif msg_type == "unsubscribe":
            symbols = data.get("symbols", [])
            await self.unsubscribe(websocket, symbols)
            await websocket.send_json(
                {"type": "unsubscribed", "symbols": symbols}
            )

        elif msg_type == "ping":
            await websocket.send_json(
                {"type": "pong", "timestamp": datetime.utcnow().isoformat()}
            )

        elif msg_type == "get_status":
            market = data.get("market", "US")
            status = get_market_status(market)
            await websocket.send_json(
                {"type": "market_status", "data": status}
            )

        else:
            await websocket.send_json(
                {"type": "error", "message": f"Unknown message type: {msg_type}"}
            )

    def get_stats(self) -> dict[str, Any]:
        """Return current feed manager statistics."""
        return {
            "active_connections": self.active_connections,
            "active_symbols": len(self._symbol_subscribers),
            "symbols": list(self._symbol_subscribers.keys()),
            "is_polling": self._running,
            "cached_prices": len(self._last_prices),
        }
