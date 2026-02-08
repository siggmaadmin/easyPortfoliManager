"""
Broker integration service for connecting to various brokerage platforms.
Supports US (Plaid) and Indian (Groww, Zerodha, ICICI Breeze) brokers.
"""

from __future__ import annotations

import hashlib
import hmac
import time
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any

import httpx
import structlog

logger = structlog.get_logger(__name__)


class BrokerAuthError(Exception):
    """Raised when broker authentication fails."""


class BrokerFetchError(Exception):
    """Raised when fetching data from a broker fails."""


class AbstractBroker(ABC):
    """Abstract base class for all broker integrations."""

    def __init__(self, credentials: dict[str, str]) -> None:
        self.credentials = credentials
        self._authenticated = False
        self._session_token: str | None = None
        self._client = httpx.AsyncClient(timeout=30.0)

    async def close(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> "AbstractBroker":
        await self.authenticate()
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        await self.close()

    @abstractmethod
    async def authenticate(self) -> bool:
        """Authenticate with the broker. Returns True on success."""

    @abstractmethod
    async def get_holdings(self) -> list[dict[str, Any]]:
        """
        Fetch all holdings from the broker account.
        Returns list of dicts:
            {symbol, qty, buy_price, buy_date, current_price, asset_type, exchange, isin}
        """

    @abstractmethod
    def market(self) -> str:
        """Return the market code: 'US', 'IN', etc."""


class PlaidBroker(AbstractBroker):
    """US broker integration via Plaid Investment API."""

    BASE_URL = "https://production.plaid.com"
    SANDBOX_URL = "https://sandbox.plaid.com"

    def __init__(self, credentials: dict[str, str], sandbox: bool = False) -> None:
        super().__init__(credentials)
        self._base_url = self.SANDBOX_URL if sandbox else self.BASE_URL
        self._client_id = credentials.get("client_id", "")
        self._secret = credentials.get("secret", "")
        self._access_token = credentials.get("access_token", "")

    def market(self) -> str:
        return "US"

    def _plaid_headers(self) -> dict[str, str]:
        return {"Content-Type": "application/json"}

    def _plaid_body(self, **extra: Any) -> dict[str, Any]:
        body: dict[str, Any] = {
            "client_id": self._client_id,
            "secret": self._secret,
            "access_token": self._access_token,
        }
        body.update(extra)
        return body

    async def authenticate(self) -> bool:
        try:
            resp = await self._client.post(
                f"{self._base_url}/item/get",
                json=self._plaid_body(),
                headers=self._plaid_headers(),
            )
            if resp.status_code == 200:
                self._authenticated = True
                logger.info("plaid_auth_success")
                return True
            error_data = resp.json()
            raise BrokerAuthError(
                f"Plaid auth failed: {error_data.get('error_message', resp.status_code)}"
            )
        except httpx.HTTPError as exc:
            logger.error("plaid_auth_error", error=str(exc))
            raise BrokerAuthError(f"Plaid connection error: {exc}") from exc

    async def get_holdings(self) -> list[dict[str, Any]]:
        if not self._authenticated:
            await self.authenticate()

        try:
            resp = await self._client.post(
                f"{self._base_url}/investments/holdings/get",
                json=self._plaid_body(),
                headers=self._plaid_headers(),
            )
            resp.raise_for_status()
            data = resp.json()
        except httpx.HTTPError as exc:
            logger.error("plaid_holdings_error", error=str(exc))
            raise BrokerFetchError(f"Failed to fetch Plaid holdings: {exc}") from exc

        securities_map: dict[str, dict[str, Any]] = {}
        for sec in data.get("securities", []):
            securities_map[sec["security_id"]] = sec

        holdings: list[dict[str, Any]] = []
        for h in data.get("holdings", []):
            sec = securities_map.get(h.get("security_id", ""), {})
            ticker = sec.get("ticker_symbol", "UNKNOWN")
            holdings.append(
                {
                    "symbol": ticker,
                    "qty": float(h.get("quantity", 0)),
                    "buy_price": float(h.get("cost_basis", 0))
                    / max(float(h.get("quantity", 1)), 0.0001),
                    "buy_date": h.get("acquisition_date"),
                    "current_price": float(h.get("institution_price", 0)),
                    "asset_type": sec.get("type", "equity"),
                    "exchange": sec.get("exchange", ""),
                    "isin": sec.get("isin", ""),
                    "currency": h.get("iso_currency_code", "USD"),
                    "account_id": h.get("account_id", ""),
                }
            )

        logger.info("plaid_holdings_fetched", count=len(holdings))
        return holdings


class GrowwBroker(AbstractBroker):
    """Indian broker integration via Groww API."""

    BASE_URL = "https://groww.in/v1/api"

    def __init__(self, credentials: dict[str, str]) -> None:
        super().__init__(credentials)
        self._email = credentials.get("email", "")
        self._password = credentials.get("password", "")
        self._device_id = credentials.get("device_id", "")
        self._auth_token: str | None = None

    def market(self) -> str:
        return "IN"

    async def authenticate(self) -> bool:
        try:
            resp = await self._client.post(
                f"{self.BASE_URL}/login",
                json={
                    "email": self._email,
                    "password": self._password,
                    "deviceId": self._device_id,
                },
                headers={"Content-Type": "application/json"},
            )
            if resp.status_code == 200:
                data = resp.json()
                self._auth_token = data.get("access_token", "")
                self._authenticated = True
                logger.info("groww_auth_success")
                return True
            raise BrokerAuthError(f"Groww auth failed: HTTP {resp.status_code}")
        except httpx.HTTPError as exc:
            logger.error("groww_auth_error", error=str(exc))
            raise BrokerAuthError(f"Groww connection error: {exc}") from exc

    async def get_holdings(self) -> list[dict[str, Any]]:
        if not self._authenticated:
            await self.authenticate()

        try:
            resp = await self._client.get(
                f"{self.BASE_URL}/stocks/holdings/v2",
                headers={
                    "Authorization": f"Bearer {self._auth_token}",
                    "Content-Type": "application/json",
                },
            )
            resp.raise_for_status()
            data = resp.json()
        except httpx.HTTPError as exc:
            logger.error("groww_holdings_error", error=str(exc))
            raise BrokerFetchError(f"Failed to fetch Groww holdings: {exc}") from exc

        holdings: list[dict[str, Any]] = []
        for stock in data.get("holdings", []):
            buy_date_raw = stock.get("purchaseDate", "")
            buy_date = None
            if buy_date_raw:
                try:
                    buy_date = datetime.fromtimestamp(
                        int(buy_date_raw) / 1000
                    ).strftime("%Y-%m-%d")
                except (ValueError, TypeError):
                    buy_date = buy_date_raw

            holdings.append(
                {
                    "symbol": stock.get("tradingSymbol", stock.get("symbol", "")),
                    "qty": float(stock.get("quantity", 0)),
                    "buy_price": float(stock.get("averagePrice", 0)),
                    "buy_date": buy_date,
                    "current_price": float(stock.get("lastTradedPrice", 0)),
                    "asset_type": "equity",
                    "exchange": stock.get("exchange", "NSE"),
                    "isin": stock.get("isin", ""),
                    "currency": "INR",
                    "pnl": float(stock.get("pnl", 0)),
                }
            )

        logger.info("groww_holdings_fetched", count=len(holdings))
        return holdings


class ZerodhaBroker(AbstractBroker):
    """Indian broker integration via Zerodha Kite Connect API."""

    BASE_URL = "https://api.kite.trade"

    def __init__(self, credentials: dict[str, str]) -> None:
        super().__init__(credentials)
        self._api_key = credentials.get("api_key", "")
        self._api_secret = credentials.get("api_secret", "")
        self._request_token = credentials.get("request_token", "")
        self._access_token: str | None = None

    def market(self) -> str:
        return "IN"

    async def authenticate(self) -> bool:
        checksum = hashlib.sha256(
            f"{self._api_key}{self._request_token}{self._api_secret}".encode()
        ).hexdigest()

        try:
            resp = await self._client.post(
                f"{self.BASE_URL}/session/token",
                data={
                    "api_key": self._api_key,
                    "request_token": self._request_token,
                    "checksum": checksum,
                },
                headers={"X-Kite-Version": "3"},
            )
            if resp.status_code == 200:
                data = resp.json()
                self._access_token = data.get("data", {}).get("access_token", "")
                self._authenticated = True
                logger.info("zerodha_auth_success")
                return True
            raise BrokerAuthError(f"Zerodha auth failed: HTTP {resp.status_code}")
        except httpx.HTTPError as exc:
            logger.error("zerodha_auth_error", error=str(exc))
            raise BrokerAuthError(f"Zerodha connection error: {exc}") from exc

    def _kite_headers(self) -> dict[str, str]:
        return {
            "X-Kite-Version": "3",
            "Authorization": f"token {self._api_key}:{self._access_token}",
        }

    async def get_holdings(self) -> list[dict[str, Any]]:
        if not self._authenticated:
            await self.authenticate()

        try:
            resp = await self._client.get(
                f"{self.BASE_URL}/portfolio/holdings",
                headers=self._kite_headers(),
            )
            resp.raise_for_status()
            data = resp.json()
        except httpx.HTTPError as exc:
            logger.error("zerodha_holdings_error", error=str(exc))
            raise BrokerFetchError(
                f"Failed to fetch Zerodha holdings: {exc}"
            ) from exc

        holdings: list[dict[str, Any]] = []
        for stock in data.get("data", []):
            holdings.append(
                {
                    "symbol": stock.get("tradingsymbol", ""),
                    "qty": float(stock.get("quantity", 0)),
                    "buy_price": float(stock.get("average_price", 0)),
                    "buy_date": stock.get("opening_date"),
                    "current_price": float(stock.get("last_price", 0)),
                    "asset_type": stock.get("product", "equity"),
                    "exchange": stock.get("exchange", "NSE"),
                    "isin": stock.get("isin", ""),
                    "currency": "INR",
                    "pnl": float(stock.get("pnl", 0)),
                    "day_change": float(stock.get("day_change", 0)),
                    "day_change_pct": float(stock.get("day_change_percentage", 0)),
                    "t1_quantity": int(stock.get("t1_quantity", 0)),
                }
            )

        logger.info("zerodha_holdings_fetched", count=len(holdings))
        return holdings


class BreezeBroker(AbstractBroker):
    """Indian broker integration via ICICI Direct Breeze API."""

    BASE_URL = "https://api.icicidirect.com/breezeapi/api/v1"

    def __init__(self, credentials: dict[str, str]) -> None:
        super().__init__(credentials)
        self._api_key = credentials.get("api_key", "")
        self._api_secret = credentials.get("api_secret", "")
        self._session_token_str = credentials.get("session_token", "")

    def market(self) -> str:
        return "IN"

    def _generate_signature(self, timestamp: str) -> str:
        message = f"{timestamp}\r\n{self._session_token_str}"
        return hmac.new(
            self._api_secret.encode(),
            message.encode(),
            hashlib.sha256,
        ).hexdigest()

    def _breeze_headers(self) -> dict[str, str]:
        timestamp = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S.000Z")
        return {
            "Content-Type": "application/json",
            "X-Checksum": f"token {self._generate_signature(timestamp)}",
            "X-Timestamp": timestamp,
            "X-AppKey": self._api_key,
            "X-SessionToken": self._session_token_str,
        }

    async def authenticate(self) -> bool:
        try:
            resp = await self._client.get(
                f"{self.BASE_URL}/customerdetails",
                headers=self._breeze_headers(),
            )
            if resp.status_code == 200:
                data = resp.json()
                if data.get("Status") == 200:
                    self._authenticated = True
                    logger.info("breeze_auth_success")
                    return True
            raise BrokerAuthError(f"Breeze auth failed: HTTP {resp.status_code}")
        except httpx.HTTPError as exc:
            logger.error("breeze_auth_error", error=str(exc))
            raise BrokerAuthError(f"Breeze connection error: {exc}") from exc

    async def get_holdings(self) -> list[dict[str, Any]]:
        if not self._authenticated:
            await self.authenticate()

        try:
            resp = await self._client.get(
                f"{self.BASE_URL}/portfolioholdings",
                headers=self._breeze_headers(),
                params={
                    "exchange_code": "NSE",
                    "from_date": "2000-01-01T00:00:00.000Z",
                    "to_date": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                    "stock_code": "",
                    "portfolio_type": "",
                },
            )
            resp.raise_for_status()
            data = resp.json()
        except httpx.HTTPError as exc:
            logger.error("breeze_holdings_error", error=str(exc))
            raise BrokerFetchError(
                f"Failed to fetch Breeze holdings: {exc}"
            ) from exc

        holdings: list[dict[str, Any]] = []
        for stock in data.get("Success", []):
            holdings.append(
                {
                    "symbol": stock.get("stock_code", ""),
                    "qty": float(stock.get("quantity", 0)),
                    "buy_price": float(stock.get("average_price", 0)),
                    "buy_date": stock.get("settlement_date"),
                    "current_price": float(stock.get("current_market_price", 0)),
                    "asset_type": stock.get("product_type", "equity"),
                    "exchange": stock.get("exchange_code", "NSE"),
                    "isin": stock.get("isin_code", ""),
                    "currency": "INR",
                    "pnl": float(stock.get("pnl", 0)),
                    "stock_name": stock.get("company_name", ""),
                }
            )

        logger.info("breeze_holdings_fetched", count=len(holdings))
        return holdings


_BROKER_REGISTRY: dict[tuple[str, str], type[AbstractBroker]] = {
    ("US", "plaid"): PlaidBroker,
    ("IN", "groww"): GrowwBroker,
    ("IN", "zerodha"): ZerodhaBroker,
    ("IN", "breeze"): BreezeBroker,
}


class BrokerFactory:
    """Factory for creating broker instances based on market and broker type."""

    @staticmethod
    def get_broker(
        market: str,
        broker_type: str,
        credentials: dict[str, str],
        **kwargs: Any,
    ) -> AbstractBroker:
        market = market.upper()
        broker_type = broker_type.lower()
        key = (market, broker_type)

        broker_cls = _BROKER_REGISTRY.get(key)
        if broker_cls is None:
            available = [
                f"{m}/{bt}" for m, bt in _BROKER_REGISTRY
            ]
            raise ValueError(
                f"Unsupported broker '{broker_type}' for market '{market}'. "
                f"Available: {', '.join(available)}"
            )

        return broker_cls(credentials, **kwargs)

    @staticmethod
    def supported_brokers() -> list[dict[str, str]]:
        return [
            {"market": m, "broker_type": bt}
            for m, bt in _BROKER_REGISTRY
        ]

    @staticmethod
    def register_broker(
        market: str, broker_type: str, cls: type[AbstractBroker]
    ) -> None:
        _BROKER_REGISTRY[(market.upper(), broker_type.lower())] = cls
