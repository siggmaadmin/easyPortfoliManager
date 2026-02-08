"""
CSV handler service: template generation, import/parse, export.
Handles both US and Indian market formats with robust validation.
"""

from __future__ import annotations

import io
from datetime import datetime
from typing import Any

import pandas as pd
import structlog

logger = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# Column schemas per market
# ---------------------------------------------------------------------------

_COMMON_COLUMNS = [
    "symbol",
    "qty",
    "buy_price",
    "buy_date",
]

_US_EXTRA_COLUMNS = [
    "asset_type",
    "exchange",
    "sector",
    "notes",
]

_IN_EXTRA_COLUMNS = [
    "exchange",
    "isin",
    "asset_type",
    "sector",
    "notes",
]

_MARKET_COLUMNS: dict[str, list[str]] = {
    "US": _COMMON_COLUMNS + _US_EXTRA_COLUMNS,
    "IN": _COMMON_COLUMNS + _IN_EXTRA_COLUMNS,
}

_REQUIRED_FIELDS = {"symbol", "qty", "buy_price", "buy_date"}

_SAMPLE_DATA: dict[str, list[dict[str, str]]] = {
    "US": [
        {
            "symbol": "AAPL",
            "qty": "10",
            "buy_price": "150.00",
            "buy_date": "2024-01-15",
            "asset_type": "stock",
            "exchange": "NASDAQ",
            "sector": "Technology",
            "notes": "",
        },
        {
            "symbol": "VOO",
            "qty": "5",
            "buy_price": "420.00",
            "buy_date": "2024-03-01",
            "asset_type": "etf",
            "exchange": "NYSE",
            "sector": "",
            "notes": "",
        },
    ],
    "IN": [
        {
            "symbol": "RELIANCE",
            "qty": "20",
            "buy_price": "2450.00",
            "buy_date": "2024-01-15",
            "exchange": "NSE",
            "isin": "INE002A01018",
            "asset_type": "stock",
            "sector": "Energy",
            "notes": "",
        },
        {
            "symbol": "INFY",
            "qty": "50",
            "buy_price": "1520.00",
            "buy_date": "2024-02-20",
            "exchange": "NSE",
            "isin": "INE009A01021",
            "asset_type": "stock",
            "sector": "IT",
            "notes": "",
        },
    ],
}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def generate_template(market: str) -> io.BytesIO:
    """
    Generate a CSV template (BytesIO) with proper headers and sample rows
    for the given market ('US' or 'IN').
    """
    market = market.upper()
    columns = _MARKET_COLUMNS.get(market, _MARKET_COLUMNS["US"])
    sample_rows = _SAMPLE_DATA.get(market, _SAMPLE_DATA["US"])

    df = pd.DataFrame(sample_rows, columns=columns)

    buf = io.BytesIO()
    df.to_csv(buf, index=False, encoding="utf-8")
    buf.seek(0)

    logger.info("csv_template_generated", market=market, columns=len(columns))
    return buf


def import_parse(
    file_content: bytes,
    market: str,
    date_format: str = "%Y-%m-%d",
) -> list[dict[str, Any]]:
    """
    Parse and validate a CSV file. Returns a list of validated holding dicts.
    Raises ValueError with collected errors if validation fails.
    """
    market = market.upper()
    errors: list[str] = []
    parsed_holdings: list[dict[str, Any]] = []

    # Parse the CSV with pandas
    try:
        buf = io.BytesIO(file_content)
        df = pd.read_csv(buf, dtype=str, keep_default_na=False)
    except Exception as exc:
        raise ValueError(f"Failed to parse CSV: {exc}") from exc

    if df.empty:
        raise ValueError("CSV file is empty")

    # Normalize column names
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]

    # Check required columns exist
    missing_columns = _REQUIRED_FIELDS - set(df.columns)
    if missing_columns:
        raise ValueError(
            f"Missing required columns: {', '.join(sorted(missing_columns))}"
        )

    for idx, row in df.iterrows():
        row_num = idx + 2  # +2 for 1-indexed + header row
        row_errors: list[str] = []
        record: dict[str, Any] = {}

        # --- symbol ---
        symbol = str(row.get("symbol", "")).strip().upper()
        if not symbol:
            row_errors.append(f"Row {row_num}: 'symbol' is required")
        else:
            record["symbol"] = symbol

        # --- qty ---
        qty_raw = str(row.get("qty", "")).strip()
        if not qty_raw:
            row_errors.append(f"Row {row_num}: 'qty' is required")
        else:
            try:
                qty = float(qty_raw)
                if qty <= 0:
                    row_errors.append(f"Row {row_num}: 'qty' must be positive, got {qty}")
                else:
                    record["qty"] = qty
            except ValueError:
                row_errors.append(
                    f"Row {row_num}: 'qty' must be numeric, got '{qty_raw}'"
                )

        # --- buy_price ---
        price_raw = str(row.get("buy_price", "")).strip()
        if not price_raw:
            row_errors.append(f"Row {row_num}: 'buy_price' is required")
        else:
            try:
                price = float(price_raw)
                if price < 0:
                    row_errors.append(
                        f"Row {row_num}: 'buy_price' cannot be negative, got {price}"
                    )
                else:
                    record["buy_price"] = price
            except ValueError:
                row_errors.append(
                    f"Row {row_num}: 'buy_price' must be numeric, got '{price_raw}'"
                )

        # --- buy_date ---
        date_raw = str(row.get("buy_date", "")).strip()
        if not date_raw:
            row_errors.append(f"Row {row_num}: 'buy_date' is required")
        else:
            parsed_date = _parse_date(date_raw, date_format)
            if parsed_date is None:
                row_errors.append(
                    f"Row {row_num}: 'buy_date' format invalid '{date_raw}', "
                    f"expected {date_format}"
                )
            elif parsed_date > datetime.now():
                row_errors.append(
                    f"Row {row_num}: 'buy_date' cannot be in the future"
                )
            else:
                record["buy_date"] = parsed_date.strftime("%Y-%m-%d")

        # --- optional fields ---
        for col in df.columns:
            if col not in _REQUIRED_FIELDS and col not in record:
                val = str(row.get(col, "")).strip()
                if val:
                    record[col] = val

        # Set market-specific defaults
        record["market"] = market
        if "exchange" not in record:
            record["exchange"] = "NASDAQ" if market == "US" else "NSE"
        if "asset_type" not in record:
            record["asset_type"] = "stock"

        if row_errors:
            errors.extend(row_errors)
        else:
            parsed_holdings.append(record)

    if errors:
        raise ValueError(
            f"Validation failed with {len(errors)} error(s):\n"
            + "\n".join(errors)
        )

    logger.info(
        "csv_import_parsed",
        market=market,
        rows=len(parsed_holdings),
    )
    return parsed_holdings


def export_holdings(
    holdings: list[dict[str, Any]],
    market: str | None = None,
) -> io.BytesIO:
    """
    Export a list of holding dicts to a CSV BytesIO.
    """
    if not holdings:
        buf = io.BytesIO()
        columns = _MARKET_COLUMNS.get(
            (market or "US").upper(), _MARKET_COLUMNS["US"]
        )
        pd.DataFrame(columns=columns).to_csv(buf, index=False, encoding="utf-8")
        buf.seek(0)
        return buf

    df = pd.DataFrame(holdings)

    # Determine column order
    detected_market = market or holdings[0].get("market", "US")
    detected_market = detected_market.upper() if isinstance(detected_market, str) else "US"
    desired_columns = _MARKET_COLUMNS.get(detected_market, _MARKET_COLUMNS["US"])

    # Include all columns — desired first, then any extra
    ordered: list[str] = []
    for c in desired_columns:
        if c in df.columns:
            ordered.append(c)
    for c in df.columns:
        if c not in ordered:
            ordered.append(c)

    df = df[ordered]

    buf = io.BytesIO()
    df.to_csv(buf, index=False, encoding="utf-8")
    buf.seek(0)

    logger.info("csv_export_done", rows=len(holdings))
    return buf


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _parse_date(raw: str, primary_format: str) -> datetime | None:
    """Try multiple date formats and return the first successful parse."""
    formats = [
        primary_format,
        "%Y-%m-%d",
        "%d-%m-%Y",
        "%m/%d/%Y",
        "%d/%m/%Y",
        "%Y/%m/%d",
        "%d-%b-%Y",
        "%d %b %Y",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(raw, fmt)
        except ValueError:
            continue
    return None
