"""
Stock data service: quotes, fundamentals, technicals, and historical data.
Uses yfinance as primary source with httpx fallback to Polygon/Alpha Vantage.
Includes TTL-based caching.
"""

from __future__ import annotations

import asyncio
import os
import time
from functools import wraps
from typing import Any

import httpx
import numpy as np
import pandas as pd
import structlog
import ta
import yfinance as yf

logger = structlog.get_logger(__name__)

# ---------------------------------------------------------------------------
# TTL cache decorator
# ---------------------------------------------------------------------------

def ttl_cache(maxsize: int = 256, ttl_seconds: int = 300):
    """
    Decorator that caches function results with a time-to-live.
    After ttl_seconds the entry expires and will be recomputed.
    Works with both sync and async functions.
    """

    def decorator(func):
        _cache: dict[str, tuple[float, Any]] = {}

        def _make_key(*args: Any, **kwargs: Any) -> str:
            parts = [str(a) for a in args]
            parts.extend(f"{k}={v}" for k, v in sorted(kwargs.items()))
            return "|".join(parts)

        def _evict() -> None:
            now = time.time()
            expired = [k for k, (ts, _) in _cache.items() if now - ts > ttl_seconds]
            for k in expired:
                _cache.pop(k, None)
            while len(_cache) > maxsize:
                oldest_key = min(_cache, key=lambda k: _cache[k][0])
                _cache.pop(oldest_key, None)

        if asyncio.iscoroutinefunction(func):

            @wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                _evict()
                key = _make_key(*args, **kwargs)
                entry = _cache.get(key)
                if entry is not None:
                    ts, val = entry
                    if time.time() - ts <= ttl_seconds:
                        return val
                result = await func(*args, **kwargs)
                _cache[key] = (time.time(), result)
                return result

            async_wrapper.cache_clear = lambda: _cache.clear()  # type: ignore[attr-defined]
            return async_wrapper
        else:

            @wraps(func)
            def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
                _evict()
                key = _make_key(*args, **kwargs)
                entry = _cache.get(key)
                if entry is not None:
                    ts, val = entry
                    if time.time() - ts <= ttl_seconds:
                        return val
                result = func(*args, **kwargs)
                _cache[key] = (time.time(), result)
                return result

            sync_wrapper.cache_clear = lambda: _cache.clear()  # type: ignore[attr-defined]
            return sync_wrapper

    return decorator


# ---------------------------------------------------------------------------
# Fallback data provider helpers
# ---------------------------------------------------------------------------

POLYGON_BASE = "https://api.polygon.io"
ALPHAVANTAGE_BASE = "https://www.alphavantage.co/query"


async def _polygon_quote(symbol: str, client: httpx.AsyncClient) -> dict[str, Any] | None:
    api_key = os.getenv("POLYGON_API_KEY", "")
    if not api_key:
        return None
    try:
        resp = await client.get(
            f"{POLYGON_BASE}/v2/aggs/ticker/{symbol}/prev",
            params={"apiKey": api_key},
        )
        if resp.status_code == 200:
            data = resp.json()
            results = data.get("results", [{}])
            if results:
                r = results[0]
                return {
                    "symbol": symbol,
                    "price": float(r.get("c", 0)),
                    "open": float(r.get("o", 0)),
                    "high": float(r.get("h", 0)),
                    "low": float(r.get("l", 0)),
                    "volume": int(r.get("v", 0)),
                    "prev_close": float(r.get("c", 0)),
                    "source": "polygon",
                }
    except httpx.HTTPError:
        pass
    return None


async def _alphavantage_quote(
    symbol: str, client: httpx.AsyncClient
) -> dict[str, Any] | None:
    api_key = os.getenv("ALPHAVANTAGE_API_KEY", "")
    if not api_key:
        return None
    try:
        resp = await client.get(
            ALPHAVANTAGE_BASE,
            params={
                "function": "GLOBAL_QUOTE",
                "symbol": symbol,
                "apikey": api_key,
            },
        )
        if resp.status_code == 200:
            gq = resp.json().get("Global Quote", {})
            if gq:
                return {
                    "symbol": symbol,
                    "price": float(gq.get("05. price", 0)),
                    "open": float(gq.get("02. open", 0)),
                    "high": float(gq.get("03. high", 0)),
                    "low": float(gq.get("04. low", 0)),
                    "volume": int(gq.get("06. volume", 0)),
                    "prev_close": float(gq.get("08. previous close", 0)),
                    "source": "alphavantage",
                }
    except httpx.HTTPError:
        pass
    return None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


@ttl_cache(maxsize=512, ttl_seconds=120)
async def get_quotes(symbols: list[str]) -> dict[str, dict[str, Any]]:
    """
    Fetch current price quotes for a list of symbols.
    Primary: yfinance  |  Fallback: Polygon -> Alpha Vantage
    """
    results: dict[str, dict[str, Any]] = {}

    try:
        tickers = yf.Tickers(" ".join(symbols))
        for sym in symbols:
            try:
                ticker = tickers.tickers.get(sym)
                if ticker is None:
                    continue
                info = ticker.fast_info
                results[sym] = {
                    "symbol": sym,
                    "price": float(getattr(info, "last_price", 0) or 0),
                    "open": float(getattr(info, "open", 0) or 0),
                    "high": float(getattr(info, "day_high", 0) or 0),
                    "low": float(getattr(info, "day_low", 0) or 0),
                    "volume": int(getattr(info, "last_volume", 0) or 0),
                    "prev_close": float(
                        getattr(info, "previous_close", 0) or 0
                    ),
                    "market_cap": float(getattr(info, "market_cap", 0) or 0),
                    "source": "yfinance",
                }
            except Exception as exc:
                logger.warning("yfinance_quote_fail", symbol=sym, error=str(exc))
    except Exception as exc:
        logger.warning("yfinance_batch_fail", error=str(exc))

    # Fallback for missing symbols
    missing = [s for s in symbols if s not in results]
    if missing:
        async with httpx.AsyncClient(timeout=15.0) as client:
            for sym in missing:
                quote = await _polygon_quote(sym, client)
                if quote is None:
                    quote = await _alphavantage_quote(sym, client)
                if quote is not None:
                    results[sym] = quote

    return results


@ttl_cache(maxsize=256, ttl_seconds=600)
async def get_fundamentals(symbol: str) -> dict[str, Any]:
    """
    Fetch fundamental data: PE, PEG, PB, PS, EPS, ROE, ROA, D/E,
    current_ratio, dividend_yield, payout_ratio, market_cap, beta.
    """
    try:
        ticker = yf.Ticker(symbol)
        info = ticker.info

        def _safe(key: str, default: float = 0.0) -> float:
            val = info.get(key)
            if val is None:
                return default
            try:
                return float(val)
            except (TypeError, ValueError):
                return default

        fundamentals = {
            "symbol": symbol,
            "pe_ratio": _safe("trailingPE"),
            "forward_pe": _safe("forwardPE"),
            "peg_ratio": _safe("pegRatio"),
            "pb_ratio": _safe("priceToBook"),
            "ps_ratio": _safe("priceToSalesTrailing12Months"),
            "eps": _safe("trailingEps"),
            "forward_eps": _safe("forwardEps"),
            "roe": _safe("returnOnEquity"),
            "roa": _safe("returnOnAssets"),
            "de_ratio": _safe("debtToEquity"),
            "current_ratio": _safe("currentRatio"),
            "dividend_yield": _safe("dividendYield"),
            "payout_ratio": _safe("payoutRatio"),
            "market_cap": _safe("marketCap"),
            "beta": _safe("beta", 1.0),
            "revenue_growth": _safe("revenueGrowth"),
            "earnings_growth": _safe("earningsGrowth"),
            "profit_margin": _safe("profitMargins"),
            "operating_margin": _safe("operatingMargins"),
            "free_cash_flow": _safe("freeCashflow"),
            "enterprise_value": _safe("enterpriseValue"),
            "ev_to_ebitda": _safe("enterpriseToEbitda"),
            "sector": info.get("sector", ""),
            "industry": info.get("industry", ""),
            "source": "yfinance",
        }
        return fundamentals
    except Exception as exc:
        logger.error("fundamentals_fetch_error", symbol=symbol, error=str(exc))
        return {"symbol": symbol, "error": str(exc)}


@ttl_cache(maxsize=256, ttl_seconds=600)
async def get_technicals(symbol: str, period: str = "6mo") -> dict[str, Any]:
    """
    Compute technical indicators: SMA50, SMA200, EMA12, EMA26,
    RSI14, MACD, Stochastic, Bollinger Bands, ATR14, ADX14, OBV.
    """
    try:
        ticker = yf.Ticker(symbol)
        df = ticker.history(period=period)

        if df.empty:
            return {"symbol": symbol, "error": "No historical data available"}

        close = df["Close"]
        high = df["High"]
        low = df["Low"]
        volume = df["Volume"]

        # Simple Moving Averages
        sma50 = ta.trend.sma_indicator(close, window=50)
        sma200 = ta.trend.sma_indicator(close, window=min(200, len(close)))

        # Exponential Moving Averages
        ema12 = ta.trend.ema_indicator(close, window=12)
        ema26 = ta.trend.ema_indicator(close, window=26)

        # RSI
        rsi_indicator = ta.momentum.RSIIndicator(close, window=14)
        rsi14 = rsi_indicator.rsi()

        # MACD
        macd_indicator = ta.trend.MACD(close, window_slow=26, window_fast=12, window_sign=9)
        macd_line = macd_indicator.macd()
        macd_signal = macd_indicator.macd_signal()
        macd_hist = macd_indicator.macd_diff()

        # Stochastic Oscillator
        stoch = ta.momentum.StochasticOscillator(high, low, close, window=14, smooth_window=3)
        stoch_k = stoch.stoch()
        stoch_d = stoch.stoch_signal()

        # Bollinger Bands
        bb = ta.volatility.BollingerBands(close, window=20, window_dev=2)
        bb_upper = bb.bollinger_hband()
        bb_middle = bb.bollinger_mavg()
        bb_lower = bb.bollinger_lband()
        bb_pband = bb.bollinger_pband()

        # ATR
        atr_indicator = ta.volatility.AverageTrueRange(high, low, close, window=14)
        atr14 = atr_indicator.average_true_range()

        # ADX
        adx_indicator = ta.trend.ADXIndicator(high, low, close, window=14)
        adx14 = adx_indicator.adx()
        adx_pos = adx_indicator.adx_pos()
        adx_neg = adx_indicator.adx_neg()

        # OBV
        obv_series = ta.volume.on_balance_volume(close, volume)

        def _last(series: pd.Series) -> float | None:
            valid = series.dropna()
            if valid.empty:
                return None
            return float(valid.iloc[-1])

        latest_close = float(close.iloc[-1])

        technicals: dict[str, Any] = {
            "symbol": symbol,
            "last_close": latest_close,
            "sma50": _last(sma50),
            "sma200": _last(sma200),
            "ema12": _last(ema12),
            "ema26": _last(ema26),
            "rsi14": _last(rsi14),
            "macd": {
                "line": _last(macd_line),
                "signal": _last(macd_signal),
                "histogram": _last(macd_hist),
            },
            "stochastic": {
                "k": _last(stoch_k),
                "d": _last(stoch_d),
            },
            "bollinger": {
                "upper": _last(bb_upper),
                "middle": _last(bb_middle),
                "lower": _last(bb_lower),
                "pband": _last(bb_pband),
            },
            "atr14": _last(atr14),
            "adx14": {
                "adx": _last(adx14),
                "plus_di": _last(adx_pos),
                "minus_di": _last(adx_neg),
            },
            "obv": _last(obv_series),
            "signals": _derive_signals(
                latest_close,
                _last(sma50),
                _last(sma200),
                _last(rsi14),
                _last(macd_hist),
            ),
            "source": "yfinance+ta",
        }
        return technicals
    except Exception as exc:
        logger.error("technicals_fetch_error", symbol=symbol, error=str(exc))
        return {"symbol": symbol, "error": str(exc)}


def _derive_signals(
    price: float,
    sma50: float | None,
    sma200: float | None,
    rsi: float | None,
    macd_hist: float | None,
) -> dict[str, str]:
    """Derive basic signal summaries from indicators."""
    signals: dict[str, str] = {}

    if sma50 is not None and sma200 is not None:
        if sma50 > sma200:
            signals["golden_cross"] = "bullish"
        elif sma50 < sma200:
            signals["death_cross"] = "bearish"

    if sma50 is not None:
        signals["sma50_trend"] = "above" if price > sma50 else "below"

    if sma200 is not None:
        signals["sma200_trend"] = "above" if price > sma200 else "below"

    if rsi is not None:
        if rsi > 70:
            signals["rsi"] = "overbought"
        elif rsi < 30:
            signals["rsi"] = "oversold"
        else:
            signals["rsi"] = "neutral"

    if macd_hist is not None:
        signals["macd"] = "bullish" if macd_hist > 0 else "bearish"

    return signals


@ttl_cache(maxsize=128, ttl_seconds=900)
async def get_historical(symbol: str, period: str = "1y") -> pd.DataFrame:
    """
    Fetch historical OHLCV data. Returns a pandas DataFrame.
    Falls back to Polygon if yfinance fails.
    """
    try:
        ticker = yf.Ticker(symbol)
        df = ticker.history(period=period)
        if not df.empty:
            df.index = pd.to_datetime(df.index)
            df = df[["Open", "High", "Low", "Close", "Volume"]]
            df.attrs["source"] = "yfinance"
            return df
    except Exception as exc:
        logger.warning("yfinance_history_fail", symbol=symbol, error=str(exc))

    # Fallback to Polygon
    polygon_key = os.getenv("POLYGON_API_KEY", "")
    if polygon_key:
        try:
            period_map = {
                "1mo": 30,
                "3mo": 90,
                "6mo": 180,
                "1y": 365,
                "2y": 730,
                "5y": 1825,
            }
            days = period_map.get(period, 365)
            end = pd.Timestamp.now()
            start = end - pd.Timedelta(days=days)

            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.get(
                    f"{POLYGON_BASE}/v2/aggs/ticker/{symbol}/range/1/day/"
                    f"{start.strftime('%Y-%m-%d')}/{end.strftime('%Y-%m-%d')}",
                    params={"apiKey": polygon_key, "adjusted": "true", "sort": "asc"},
                )
                if resp.status_code == 200:
                    data = resp.json().get("results", [])
                    if data:
                        df = pd.DataFrame(data)
                        df["Date"] = pd.to_datetime(df["t"], unit="ms")
                        df = df.set_index("Date")
                        df = df.rename(
                            columns={
                                "o": "Open",
                                "h": "High",
                                "l": "Low",
                                "c": "Close",
                                "v": "Volume",
                            }
                        )
                        df = df[["Open", "High", "Low", "Close", "Volume"]]
                        df.attrs["source"] = "polygon"
                        return df
        except Exception as exc:
            logger.warning("polygon_history_fail", symbol=symbol, error=str(exc))

    return pd.DataFrame(columns=["Open", "High", "Low", "Close", "Volume"])
