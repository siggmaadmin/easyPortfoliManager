"""
Crypto tracker service: price feeds via CoinGecko, exchange sync,
crypto metrics, and historical data.
"""

from __future__ import annotations

import os
from datetime import datetime
from typing import Any

import httpx
import structlog

logger = structlog.get_logger(__name__)

COINGECKO_BASE = "https://api.coingecko.com/api/v3"

# Symbol to CoinGecko ID mapping for common cryptos
_SYMBOL_TO_ID: dict[str, str] = {
    "BTC": "bitcoin",
    "ETH": "ethereum",
    "BNB": "binancecoin",
    "XRP": "ripple",
    "ADA": "cardano",
    "SOL": "solana",
    "DOT": "polkadot",
    "DOGE": "dogecoin",
    "MATIC": "matic-network",
    "AVAX": "avalanche-2",
    "LINK": "chainlink",
    "UNI": "uniswap",
    "ATOM": "cosmos",
    "LTC": "litecoin",
    "FIL": "filecoin",
    "NEAR": "near",
    "APT": "aptos",
    "ARB": "arbitrum",
    "OP": "optimism",
    "SHIB": "shiba-inu",
    "USDT": "tether",
    "USDC": "usd-coin",
    "DAI": "dai",
}

# Exchange API endpoints for holdings sync
_EXCHANGE_ENDPOINTS: dict[str, dict[str, str]] = {
    "binance": {
        "base": "https://api.binance.com",
        "balances": "/api/v3/account",
    },
    "coinbase": {
        "base": "https://api.coinbase.com",
        "balances": "/v2/accounts",
    },
    "kraken": {
        "base": "https://api.kraken.com",
        "balances": "/0/private/Balance",
    },
    "wazirx": {
        "base": "https://api.wazirx.com",
        "balances": "/sapi/v1/funds",
    },
}


def _resolve_ids(symbols: list[str]) -> list[str]:
    """Resolve ticker symbols to CoinGecko IDs."""
    ids: list[str] = []
    for sym in symbols:
        sym_upper = sym.upper()
        cg_id = _SYMBOL_TO_ID.get(sym_upper, sym.lower())
        ids.append(cg_id)
    return ids


def _coingecko_headers() -> dict[str, str]:
    """Build headers, including API key if available."""
    headers = {"Accept": "application/json"}
    api_key = os.getenv("COINGECKO_API_KEY", "")
    if api_key:
        headers["x-cg-demo-api-key"] = api_key
    return headers


# ---------------------------------------------------------------------------
# Fetch crypto prices
# ---------------------------------------------------------------------------


async def fetch_crypto_prices(
    symbols: list[str],
    vs_currency: str = "usd",
) -> dict[str, dict[str, Any]]:
    """
    Fetch current prices for crypto symbols via CoinGecko.

    Returns dict keyed by original symbol:
        {symbol: {price, market_cap, volume_24h, change_24h, change_7d, ...}}
    """
    ids = _resolve_ids(symbols)
    id_to_symbol = dict(zip(ids, [s.upper() for s in symbols]))

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                f"{COINGECKO_BASE}/coins/markets",
                params={
                    "vs_currency": vs_currency,
                    "ids": ",".join(ids),
                    "order": "market_cap_desc",
                    "per_page": 250,
                    "page": 1,
                    "sparkline": "false",
                    "price_change_percentage": "24h,7d,30d",
                },
                headers=_coingecko_headers(),
            )
            resp.raise_for_status()
            data = resp.json()

    except httpx.HTTPError as exc:
        logger.error("coingecko_price_error", error=str(exc))
        return {}

    results: dict[str, dict[str, Any]] = {}
    for coin in data:
        cg_id = coin.get("id", "")
        original_symbol = id_to_symbol.get(cg_id, coin.get("symbol", "").upper())

        results[original_symbol] = {
            "symbol": original_symbol,
            "name": coin.get("name", ""),
            "price": float(coin.get("current_price", 0) or 0),
            "market_cap": float(coin.get("market_cap", 0) or 0),
            "market_cap_rank": coin.get("market_cap_rank"),
            "volume_24h": float(coin.get("total_volume", 0) or 0),
            "change_24h_pct": float(
                coin.get("price_change_percentage_24h", 0) or 0
            ),
            "change_7d_pct": float(
                coin.get("price_change_percentage_7d_in_currency", 0) or 0
            ),
            "change_30d_pct": float(
                coin.get("price_change_percentage_30d_in_currency", 0) or 0
            ),
            "high_24h": float(coin.get("high_24h", 0) or 0),
            "low_24h": float(coin.get("low_24h", 0) or 0),
            "ath": float(coin.get("ath", 0) or 0),
            "ath_change_pct": float(coin.get("ath_change_percentage", 0) or 0),
            "circulating_supply": float(coin.get("circulating_supply", 0) or 0),
            "total_supply": coin.get("total_supply"),
            "last_updated": coin.get("last_updated", ""),
            "image": coin.get("image", ""),
            "vs_currency": vs_currency,
        }

    logger.info("crypto_prices_fetched", count=len(results))
    return results


# ---------------------------------------------------------------------------
# Sync exchange holdings
# ---------------------------------------------------------------------------


async def sync_exchange(
    exchange: str,
    api_key: str,
    api_secret: str = "",
) -> list[dict[str, Any]]:
    """
    Fetch crypto holdings from a supported exchange.

    Supported exchanges: binance, coinbase, kraken, wazirx

    Returns list of holding dicts:
        {symbol, qty, value_usd, exchange}
    """
    exchange = exchange.lower()
    config = _EXCHANGE_ENDPOINTS.get(exchange)

    if config is None:
        raise ValueError(
            f"Unsupported exchange '{exchange}'. "
            f"Supported: {', '.join(_EXCHANGE_ENDPOINTS.keys())}"
        )

    holdings: list[dict[str, Any]] = []

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            if exchange == "binance":
                holdings = await _sync_binance(client, api_key, api_secret, config)
            elif exchange == "coinbase":
                holdings = await _sync_coinbase(client, api_key, config)
            elif exchange == "kraken":
                holdings = await _sync_kraken(client, api_key, api_secret, config)
            elif exchange == "wazirx":
                holdings = await _sync_wazirx(client, api_key, config)

    except httpx.HTTPError as exc:
        logger.error("exchange_sync_error", exchange=exchange, error=str(exc))
        raise

    logger.info("exchange_synced", exchange=exchange, holdings=len(holdings))
    return holdings


async def _sync_binance(
    client: httpx.AsyncClient,
    api_key: str,
    api_secret: str,
    config: dict[str, str],
) -> list[dict[str, Any]]:
    """Fetch Binance spot balances."""
    import hashlib
    import hmac
    import time

    timestamp = int(time.time() * 1000)
    query_string = f"timestamp={timestamp}"
    signature = hmac.new(
        api_secret.encode(), query_string.encode(), hashlib.sha256
    ).hexdigest()

    resp = await client.get(
        f"{config['base']}{config['balances']}",
        params={"timestamp": timestamp, "signature": signature},
        headers={"X-MBX-APIKEY": api_key},
    )
    resp.raise_for_status()
    data = resp.json()

    holdings: list[dict[str, Any]] = []
    for balance in data.get("balances", []):
        free = float(balance.get("free", 0))
        locked = float(balance.get("locked", 0))
        total = free + locked
        if total > 0:
            holdings.append(
                {
                    "symbol": balance.get("asset", ""),
                    "qty": total,
                    "free": free,
                    "locked": locked,
                    "exchange": "binance",
                }
            )

    return holdings


async def _sync_coinbase(
    client: httpx.AsyncClient,
    api_key: str,
    config: dict[str, str],
) -> list[dict[str, Any]]:
    """Fetch Coinbase account balances."""
    resp = await client.get(
        f"{config['base']}{config['balances']}",
        headers={"Authorization": f"Bearer {api_key}"},
    )
    resp.raise_for_status()
    data = resp.json()

    holdings: list[dict[str, Any]] = []
    for account in data.get("data", []):
        balance = account.get("balance", {})
        amount = float(balance.get("amount", 0))
        if amount > 0:
            holdings.append(
                {
                    "symbol": balance.get("currency", ""),
                    "qty": amount,
                    "name": account.get("name", ""),
                    "exchange": "coinbase",
                }
            )

    return holdings


async def _sync_kraken(
    client: httpx.AsyncClient,
    api_key: str,
    api_secret: str,
    config: dict[str, str],
) -> list[dict[str, Any]]:
    """Fetch Kraken balances."""
    import base64
    import hashlib
    import hmac
    import time
    import urllib.parse

    nonce = str(int(time.time() * 1000))
    post_data = {"nonce": nonce}
    encoded = urllib.parse.urlencode(post_data)

    message = config["balances"].encode() + hashlib.sha256(
        (nonce + encoded).encode()
    ).digest()
    signature = hmac.new(
        base64.b64decode(api_secret), message, hashlib.sha512
    )
    sig_b64 = base64.b64encode(signature.digest()).decode()

    resp = await client.post(
        f"{config['base']}{config['balances']}",
        data=post_data,
        headers={
            "API-Key": api_key,
            "API-Sign": sig_b64,
        },
    )
    resp.raise_for_status()
    data = resp.json()

    holdings: list[dict[str, Any]] = []
    for asset, amount_str in data.get("result", {}).items():
        amount = float(amount_str)
        if amount > 0:
            # Kraken prefixes some symbols with X or Z
            clean_sym = asset.lstrip("XZ") if len(asset) > 3 else asset
            holdings.append(
                {
                    "symbol": clean_sym,
                    "qty": amount,
                    "exchange": "kraken",
                    "raw_symbol": asset,
                }
            )

    return holdings


async def _sync_wazirx(
    client: httpx.AsyncClient,
    api_key: str,
    config: dict[str, str],
) -> list[dict[str, Any]]:
    """Fetch WazirX balances."""
    resp = await client.get(
        f"{config['base']}{config['balances']}",
        headers={"X-Api-Key": api_key},
    )
    resp.raise_for_status()
    data = resp.json()

    holdings: list[dict[str, Any]] = []
    for fund in data if isinstance(data, list) else data.get("data", []):
        free = float(fund.get("free", 0))
        locked = float(fund.get("locked", 0))
        total = free + locked
        if total > 0:
            holdings.append(
                {
                    "symbol": fund.get("asset", "").upper(),
                    "qty": total,
                    "free": free,
                    "locked": locked,
                    "exchange": "wazirx",
                }
            )

    return holdings


# ---------------------------------------------------------------------------
# Crypto metrics
# ---------------------------------------------------------------------------


async def crypto_metrics(
    symbol: str,
    vs_currency: str = "usd",
) -> dict[str, Any]:
    """
    Fetch detailed crypto metrics for a single symbol.

    Returns: market_cap, rank, volume, 24h_change, 7d_change, and more.
    """
    cg_id = _SYMBOL_TO_ID.get(symbol.upper(), symbol.lower())

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                f"{COINGECKO_BASE}/coins/{cg_id}",
                params={
                    "localization": "false",
                    "tickers": "false",
                    "community_data": "false",
                    "developer_data": "false",
                },
                headers=_coingecko_headers(),
            )
            resp.raise_for_status()
            data = resp.json()

    except httpx.HTTPError as exc:
        logger.error("crypto_metrics_error", symbol=symbol, error=str(exc))
        return {"symbol": symbol, "error": str(exc)}

    market_data = data.get("market_data", {})

    return {
        "symbol": symbol.upper(),
        "name": data.get("name", ""),
        "market_cap_rank": data.get("market_cap_rank"),
        "price": float(
            market_data.get("current_price", {}).get(vs_currency, 0) or 0
        ),
        "market_cap": float(
            market_data.get("market_cap", {}).get(vs_currency, 0) or 0
        ),
        "volume_24h": float(
            market_data.get("total_volume", {}).get(vs_currency, 0) or 0
        ),
        "change_24h_pct": float(
            market_data.get("price_change_percentage_24h", 0) or 0
        ),
        "change_7d_pct": float(
            market_data.get("price_change_percentage_7d", 0) or 0
        ),
        "change_30d_pct": float(
            market_data.get("price_change_percentage_30d", 0) or 0
        ),
        "change_1y_pct": float(
            market_data.get("price_change_percentage_1y", 0) or 0
        ),
        "ath": float(market_data.get("ath", {}).get(vs_currency, 0) or 0),
        "ath_change_pct": float(
            market_data.get("ath_change_percentage", {}).get(vs_currency, 0) or 0
        ),
        "ath_date": market_data.get("ath_date", {}).get(vs_currency, ""),
        "atl": float(market_data.get("atl", {}).get(vs_currency, 0) or 0),
        "circulating_supply": float(
            market_data.get("circulating_supply", 0) or 0
        ),
        "total_supply": market_data.get("total_supply"),
        "max_supply": market_data.get("max_supply"),
        "fully_diluted_valuation": float(
            market_data.get("fully_diluted_valuation", {}).get(vs_currency, 0) or 0
        ),
        "high_24h": float(
            market_data.get("high_24h", {}).get(vs_currency, 0) or 0
        ),
        "low_24h": float(
            market_data.get("low_24h", {}).get(vs_currency, 0) or 0
        ),
        "categories": data.get("categories", []),
        "description": data.get("description", {}).get("en", "")[:500],
        "last_updated": data.get("last_updated", ""),
        "vs_currency": vs_currency,
    }


# ---------------------------------------------------------------------------
# Historical data
# ---------------------------------------------------------------------------


async def get_crypto_history(
    symbol: str,
    days: int = 365,
    vs_currency: str = "usd",
) -> list[dict[str, Any]]:
    """
    Fetch historical price data for a crypto asset.

    Returns list of {date, price, market_cap, volume} entries.
    """
    cg_id = _SYMBOL_TO_ID.get(symbol.upper(), symbol.lower())

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                f"{COINGECKO_BASE}/coins/{cg_id}/market_chart",
                params={
                    "vs_currency": vs_currency,
                    "days": str(days),
                    "interval": "daily" if days > 90 else "",
                },
                headers=_coingecko_headers(),
            )
            resp.raise_for_status()
            data = resp.json()

    except httpx.HTTPError as exc:
        logger.error("crypto_history_error", symbol=symbol, error=str(exc))
        return []

    prices = data.get("prices", [])
    market_caps = data.get("market_caps", [])
    volumes = data.get("total_volumes", [])

    history: list[dict[str, Any]] = []
    for i, price_entry in enumerate(prices):
        ts_ms = price_entry[0]
        dt = datetime.fromtimestamp(ts_ms / 1000)

        entry: dict[str, Any] = {
            "date": dt.strftime("%Y-%m-%d"),
            "timestamp": ts_ms,
            "price": round(float(price_entry[1]), 6),
        }

        if i < len(market_caps):
            entry["market_cap"] = float(market_caps[i][1] or 0)
        if i < len(volumes):
            entry["volume"] = float(volumes[i][1] or 0)

        history.append(entry)

    logger.info("crypto_history_fetched", symbol=symbol, days=days, points=len(history))
    return history
