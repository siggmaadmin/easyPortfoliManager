"""
Dividend tracker service: fetch dividends, project income,
calculate yield-on-cost, dividend growth, DRIP simulation, and calendar.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

import numpy as np
import pandas as pd
import structlog
import yfinance as yf

logger = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# Fetch dividends
# ---------------------------------------------------------------------------


async def fetch_dividends(symbol: str, period: str = "5y") -> list[dict[str, Any]]:
    """
    Fetch historical dividend data from yfinance.
    Returns list of dicts: {date, amount, symbol}
    """
    try:
        ticker = yf.Ticker(symbol)
        divs = ticker.dividends

        if divs.empty:
            return []

        # Filter by period
        period_map = {"1y": 365, "2y": 730, "3y": 1095, "5y": 1825, "10y": 3650, "max": 36500}
        days = period_map.get(period, 1825)
        cutoff = pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=days)

        if divs.index.tz is None:
            divs.index = divs.index.tz_localize("UTC")
        divs = divs[divs.index >= cutoff]

        result: list[dict[str, Any]] = []
        for dt, amount in divs.items():
            result.append(
                {
                    "date": dt.strftime("%Y-%m-%d"),
                    "amount": round(float(amount), 4),
                    "symbol": symbol,
                }
            )

        logger.info("dividends_fetched", symbol=symbol, count=len(result))
        return result

    except Exception as exc:
        logger.error("dividend_fetch_error", symbol=symbol, error=str(exc))
        return []


# ---------------------------------------------------------------------------
# Project forward income
# ---------------------------------------------------------------------------


async def project_income(
    holdings: list[dict[str, Any]],
    months: int = 12,
) -> dict[str, Any]:
    """
    Estimate forward dividend income for the next N months.

    Each holding: {symbol, qty, buy_price, current_price}
    Uses trailing 12-month dividends as the projection base.
    """
    total_projected = 0.0
    monthly_breakdown: dict[str, float] = {}
    per_stock: list[dict[str, Any]] = []

    for h in holdings:
        symbol = h.get("symbol", "")
        qty = float(h.get("qty", 0))

        if not symbol or qty <= 0:
            continue

        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info
            annual_div = float(info.get("dividendRate", 0) or 0)
            div_yield = float(info.get("dividendYield", 0) or 0)
            ex_date = info.get("exDividendDate")
            frequency = _infer_frequency(ticker)

            if annual_div <= 0:
                continue

            per_share_per_period = annual_div / max(frequency, 1)
            projected_annual = annual_div * qty
            projected_period = projected_annual * (months / 12)

            # Distribute across months
            for m in range(months):
                month_key = (date.today() + timedelta(days=30 * m)).strftime("%Y-%m")
                # Estimate which months have payments based on frequency
                if m % (12 // max(frequency, 1)) == 0:
                    payment = per_share_per_period * qty
                    monthly_breakdown[month_key] = (
                        monthly_breakdown.get(month_key, 0) + payment
                    )

            total_projected += projected_period

            per_stock.append(
                {
                    "symbol": symbol,
                    "qty": qty,
                    "annual_dividend_per_share": round(annual_div, 4),
                    "dividend_yield": round(div_yield * 100, 2),
                    "frequency": frequency,
                    "projected_income": round(projected_period, 2),
                    "next_ex_date": (
                        datetime.fromtimestamp(ex_date).strftime("%Y-%m-%d")
                        if ex_date
                        else None
                    ),
                }
            )

        except Exception as exc:
            logger.warning("project_income_error", symbol=symbol, error=str(exc))
            continue

    return {
        "projection_months": months,
        "total_projected_income": round(total_projected, 2),
        "monthly_breakdown": {
            k: round(v, 2) for k, v in sorted(monthly_breakdown.items())
        },
        "per_stock": per_stock,
        "holdings_with_dividends": len(per_stock),
    }


def _infer_frequency(ticker: Any) -> int:
    """Infer dividend payment frequency (per year) from history."""
    try:
        divs = ticker.dividends
        if divs.empty or len(divs) < 2:
            return 4  # default quarterly

        # Look at last 2 years
        cutoff = pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=730)
        if divs.index.tz is None:
            divs.index = divs.index.tz_localize("UTC")
        recent = divs[divs.index >= cutoff]
        count = len(recent)

        if count == 0:
            return 4
        payments_per_year = count / 2.0
        if payments_per_year >= 10:
            return 12  # monthly
        elif payments_per_year >= 3:
            return 4   # quarterly
        elif payments_per_year >= 1.5:
            return 2   # semi-annual
        else:
            return 1   # annual
    except Exception:
        return 4


# ---------------------------------------------------------------------------
# Yield on cost
# ---------------------------------------------------------------------------


def calculate_yield_on_cost(
    dividends_annual: float,
    buy_price: float,
) -> float:
    """
    Yield on Cost = annual dividend per share / original buy price per share.
    Returns as a percentage.
    """
    if buy_price <= 0:
        return 0.0
    return round((dividends_annual / buy_price) * 100, 4)


# ---------------------------------------------------------------------------
# Dividend growth
# ---------------------------------------------------------------------------


def calculate_dividend_growth(
    dividend_history: list[dict[str, Any]],
) -> dict[str, float | None]:
    """
    Calculate dividend growth rates (CAGR) over 1, 3, and 5 years.

    dividend_history: list of {date, amount} sorted chronologically.
    Returns {1yr_growth, 3yr_growth, 5yr_growth} as percentages.
    """
    if len(dividend_history) < 2:
        return {"1yr_growth": None, "3yr_growth": None, "5yr_growth": None}

    # Group by year and sum
    yearly: dict[int, float] = {}
    for d in dividend_history:
        dt = _parse_date(d.get("date", ""))
        if dt is None:
            continue
        year = dt.year
        yearly[year] = yearly.get(year, 0) + float(d.get("amount", 0))

    sorted_years = sorted(yearly.keys())
    if len(sorted_years) < 2:
        return {"1yr_growth": None, "3yr_growth": None, "5yr_growth": None}

    latest_year = sorted_years[-1]
    result: dict[str, float | None] = {}

    for label, lookback in [("1yr_growth", 1), ("3yr_growth", 3), ("5yr_growth", 5)]:
        target_year = latest_year - lookback
        if target_year in yearly and yearly[target_year] > 0:
            cagr = (
                (yearly[latest_year] / yearly[target_year]) ** (1 / lookback) - 1
            )
            result[label] = round(cagr * 100, 2)
        else:
            result[label] = None

    return result


# ---------------------------------------------------------------------------
# DRIP simulation
# ---------------------------------------------------------------------------


def drip_simulate(
    holding: dict[str, Any],
    years: int = 10,
    reinvest: bool = True,
    annual_div_growth: float = 0.05,
    annual_price_growth: float = 0.08,
) -> list[dict[str, Any]]:
    """
    Simulate Dividend Reinvestment Plan (DRIP) year by year.

    holding: {symbol, qty, buy_price, current_price, annual_dividend_per_share}
    annual_div_growth: expected annual dividend growth rate (decimal)
    annual_price_growth: expected annual price appreciation (decimal)

    Returns list of yearly projections.
    """
    qty = float(holding.get("qty", 0))
    price = float(holding.get("current_price", holding.get("buy_price", 0)))
    div_per_share = float(holding.get("annual_dividend_per_share", 0))
    symbol = holding.get("symbol", "")

    if qty <= 0 or price <= 0:
        return []

    projections: list[dict[str, Any]] = []
    shares = qty
    current_div = div_per_share
    current_price = price

    for year in range(years + 1):
        annual_dividend = current_div * shares
        portfolio_value = current_price * shares
        total_invested = holding.get("buy_price", price) * qty  # original cost basis
        yoc = calculate_yield_on_cost(current_div, float(holding.get("buy_price", price)))

        projections.append(
            {
                "year": year,
                "symbol": symbol,
                "shares": round(shares, 4),
                "share_price": round(current_price, 2),
                "dividend_per_share": round(current_div, 4),
                "annual_dividend": round(annual_dividend, 2),
                "portfolio_value": round(portfolio_value, 2),
                "yield_on_cost": yoc,
                "total_return_pct": round(
                    ((portfolio_value - total_invested) / total_invested) * 100
                    if total_invested > 0
                    else 0,
                    2,
                ),
            }
        )

        if year < years:
            # Reinvest dividends
            if reinvest and current_price > 0:
                new_shares = annual_dividend / current_price
                shares += new_shares

            # Grow dividend and price
            current_div *= 1 + annual_div_growth
            current_price *= 1 + annual_price_growth

    return projections


# ---------------------------------------------------------------------------
# Dividend calendar
# ---------------------------------------------------------------------------


async def dividend_calendar(
    holdings: list[dict[str, Any]],
    months_ahead: int = 6,
) -> list[dict[str, Any]]:
    """
    Build a calendar of upcoming dividend payments for portfolio holdings.

    Returns list of {symbol, ex_date, payment_date, amount_per_share, total_amount, record_date}
    sorted by date.
    """
    calendar_entries: list[dict[str, Any]] = []

    for h in holdings:
        symbol = h.get("symbol", "")
        qty = float(h.get("qty", 0))

        if not symbol or qty <= 0:
            continue

        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info

            ex_date_ts = info.get("exDividendDate")
            div_rate = float(info.get("dividendRate", 0) or 0)
            frequency = _infer_frequency(ticker)

            if div_rate <= 0:
                continue

            per_payment = div_rate / max(frequency, 1)

            if ex_date_ts:
                ex_date = datetime.fromtimestamp(ex_date_ts)
            else:
                # Estimate from dividend history
                divs = ticker.dividends
                if not divs.empty:
                    last_div_date = divs.index[-1].to_pydatetime()
                    if last_div_date.tzinfo:
                        last_div_date = last_div_date.replace(tzinfo=None)
                    ex_date = last_div_date
                else:
                    continue

            # Project future dates
            interval_days = 365 // max(frequency, 1)
            cutoff = datetime.now() + timedelta(days=months_ahead * 30)

            projected_date = ex_date
            while projected_date < cutoff:
                if projected_date >= datetime.now() - timedelta(days=7):
                    calendar_entries.append(
                        {
                            "symbol": symbol,
                            "ex_date": projected_date.strftime("%Y-%m-%d"),
                            "payment_date": (
                                projected_date + timedelta(days=30)
                            ).strftime("%Y-%m-%d"),
                            "amount_per_share": round(per_payment, 4),
                            "total_amount": round(per_payment * qty, 2),
                            "frequency": frequency,
                        }
                    )
                projected_date += timedelta(days=interval_days)

        except Exception as exc:
            logger.warning("calendar_entry_error", symbol=symbol, error=str(exc))
            continue

    # Sort by ex_date
    calendar_entries.sort(key=lambda x: x["ex_date"])

    logger.info("dividend_calendar_built", entries=len(calendar_entries))
    return calendar_entries


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _parse_date(raw: Any) -> date | None:
    if isinstance(raw, date):
        return raw
    if isinstance(raw, datetime):
        return raw.date()
    if isinstance(raw, str):
        for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%m/%d/%Y"):
            try:
                return datetime.strptime(raw, fmt).date()
            except ValueError:
                continue
    return None
