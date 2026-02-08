"""
Fee analyzer service: track fees, compute expense impact,
total cost of ownership, and suggest cheaper alternatives.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

import structlog
import yfinance as yf
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# Common fee types
# ---------------------------------------------------------------------------

FEE_TYPES = {
    "brokerage": "Brokerage commission",
    "stt": "Securities Transaction Tax",
    "stamp_duty": "Stamp duty",
    "gst": "Goods & Services Tax",
    "sebi_fee": "SEBI turnover fee",
    "exchange_fee": "Exchange transaction charge",
    "dp_charge": "Depository participant charge",
    "advisory": "Advisory / management fee",
    "exit_load": "Mutual fund exit load",
    "expense_ratio": "Fund expense ratio (annual)",
    "platform": "Platform / account fee",
    "fx_fee": "Foreign exchange fee",
    "wire_fee": "Wire transfer fee",
    "other": "Other fee",
}


# ---------------------------------------------------------------------------
# Track fees
# ---------------------------------------------------------------------------


async def track_fee(
    db: AsyncSession,
    holding_id: int,
    fee_type: str,
    amount: float,
    fee_date: date | str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """
    Record a fee/charge associated with a holding.
    Returns the created fee record.
    """
    if fee_type not in FEE_TYPES:
        logger.warning("unknown_fee_type", fee_type=fee_type)

    if isinstance(fee_date, str):
        try:
            fee_date = datetime.strptime(fee_date, "%Y-%m-%d").date()
        except ValueError:
            fee_date = date.today()
    elif fee_date is None:
        fee_date = date.today()

    try:
        await db.execute(
            text(
                "INSERT INTO fee_records "
                "(holding_id, fee_type, amount, fee_date, notes, created_at) "
                "VALUES (:hid, :ft, :amt, :fd, :notes, :ts)"
            ),
            {
                "hid": holding_id,
                "ft": fee_type,
                "amt": round(amount, 4),
                "fd": fee_date.isoformat(),
                "notes": notes,
                "ts": datetime.utcnow().isoformat(),
            },
        )
        await db.commit()

        logger.info(
            "fee_tracked",
            holding_id=holding_id,
            fee_type=fee_type,
            amount=amount,
        )

        return {
            "holding_id": holding_id,
            "fee_type": fee_type,
            "fee_type_name": FEE_TYPES.get(fee_type, fee_type),
            "amount": round(amount, 4),
            "fee_date": fee_date.isoformat(),
            "notes": notes,
        }

    except Exception as exc:
        logger.error("fee_track_error", error=str(exc))
        raise


# ---------------------------------------------------------------------------
# Expense impact
# ---------------------------------------------------------------------------


def expense_impact(
    holdings_with_ratios: list[dict[str, Any]],
    years: int = 10,
    annual_return: float = 0.10,
) -> dict[str, Any]:
    """
    Calculate the impact of expense ratios on portfolio returns over time.

    Each holding: {symbol, value, expense_ratio (as decimal, e.g. 0.002 for 0.2%)}

    Returns:
        {
            "total_value": ...,
            "weighted_expense_ratio": ...,
            "annual_fee_drag": ...,
            "cumulative_drag_10yr": ...,
            "per_holding": [...],
            "projection": [{year, with_fees, without_fees, drag}, ...],
        }
    """
    total_value = 0.0
    weighted_er = 0.0
    per_holding: list[dict[str, Any]] = []

    for h in holdings_with_ratios:
        value = float(h.get("value", 0))
        er = float(h.get("expense_ratio", 0))
        symbol = h.get("symbol", "")

        total_value += value
        annual_fee = value * er

        per_holding.append(
            {
                "symbol": symbol,
                "value": round(value, 2),
                "expense_ratio_pct": round(er * 100, 4),
                "annual_fee": round(annual_fee, 2),
                "monthly_fee": round(annual_fee / 12, 2),
            }
        )

    if total_value > 0:
        for h_detail in per_holding:
            h_detail["weight"] = round(
                h_detail["value"] / total_value * 100, 2
            )

        weighted_er = sum(
            float(h.get("value", 0)) / total_value * float(h.get("expense_ratio", 0))
            for h in holdings_with_ratios
        )
    else:
        weighted_er = 0.0

    annual_fee_drag = total_value * weighted_er

    # Projection
    projection: list[dict[str, Any]] = []
    val_with = total_value
    val_without = total_value
    net_return = annual_return - weighted_er

    for year in range(years + 1):
        drag = val_without - val_with
        projection.append(
            {
                "year": year,
                "with_fees": round(val_with, 2),
                "without_fees": round(val_without, 2),
                "cumulative_drag": round(drag, 2),
                "drag_pct": round(
                    (drag / val_without * 100) if val_without > 0 else 0, 2
                ),
            }
        )
        if year < years:
            val_with *= (1 + net_return)
            val_without *= (1 + annual_return)

    return {
        "total_value": round(total_value, 2),
        "weighted_expense_ratio_pct": round(weighted_er * 100, 4),
        "annual_fee_drag": round(annual_fee_drag, 2),
        "cumulative_drag_10yr": round(projection[-1]["cumulative_drag"], 2) if projection else 0,
        "per_holding": per_holding,
        "projection": projection,
    }


# ---------------------------------------------------------------------------
# Total cost of ownership
# ---------------------------------------------------------------------------


def total_cost_of_ownership(
    portfolio: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Compute the all-in cost of owning the portfolio including:
    - Expense ratios (ongoing)
    - Transaction fees (historical)
    - Tax drag estimate

    Each holding dict: {
        symbol, value, expense_ratio,
        total_fees_paid (sum of all tracked fees),
        estimated_tax_drag (decimal, e.g. 0.005)
    }
    """
    total_value = 0.0
    total_expense_ratio_cost = 0.0
    total_fees_paid = 0.0
    total_tax_drag = 0.0
    details: list[dict[str, Any]] = []

    for h in portfolio:
        value = float(h.get("value", 0))
        er = float(h.get("expense_ratio", 0))
        fees = float(h.get("total_fees_paid", 0))
        tax_drag = float(h.get("estimated_tax_drag", 0))
        symbol = h.get("symbol", "")

        total_value += value
        er_cost = value * er
        td_cost = value * tax_drag

        total_expense_ratio_cost += er_cost
        total_fees_paid += fees
        total_tax_drag += td_cost

        total_cost = er_cost + fees + td_cost

        details.append(
            {
                "symbol": symbol,
                "value": round(value, 2),
                "expense_ratio_cost": round(er_cost, 2),
                "transaction_fees": round(fees, 2),
                "tax_drag_cost": round(td_cost, 2),
                "total_cost": round(total_cost, 2),
                "total_cost_pct": round(
                    (total_cost / value * 100) if value > 0 else 0, 4
                ),
            }
        )

    grand_total = total_expense_ratio_cost + total_fees_paid + total_tax_drag

    return {
        "portfolio_value": round(total_value, 2),
        "breakdown": {
            "expense_ratios": round(total_expense_ratio_cost, 2),
            "transaction_fees": round(total_fees_paid, 2),
            "tax_drag": round(total_tax_drag, 2),
        },
        "total_annual_cost": round(grand_total, 2),
        "total_cost_pct": round(
            (grand_total / total_value * 100) if total_value > 0 else 0, 4
        ),
        "per_holding": details,
    }


# ---------------------------------------------------------------------------
# Suggest alternatives
# ---------------------------------------------------------------------------


async def suggest_alternatives(
    symbol: str,
    expense_ratio: float,
    max_suggestions: int = 5,
) -> list[dict[str, Any]]:
    """
    Suggest cheaper alternative ETFs/funds with similar exposure.
    Uses yfinance to look up fund info and compare expense ratios.
    """
    # Map of ETF categories to common alternatives
    _CATEGORY_ALTERNATIVES: dict[str, list[str]] = {
        "large_cap_us": ["VOO", "IVV", "SPLG", "SPY", "SCHX", "VV"],
        "total_market_us": ["VTI", "ITOT", "SWTSX", "SCHB"],
        "international": ["VXUS", "IXUS", "SPDW", "SCHF"],
        "emerging": ["VWO", "IEMG", "SCHE", "EEM"],
        "bond_us": ["BND", "AGG", "SCHZ", "FBND"],
        "sp500": ["VOO", "IVV", "SPLG", "SPY", "FXAIX"],
        "nasdaq": ["QQQ", "QQQM", "ONEQ"],
        "dividend": ["VYM", "SCHD", "HDV", "DVY", "SPHD"],
        "growth": ["VUG", "IWF", "SCHG", "MGK"],
        "value": ["VTV", "IWD", "SCHV", "VLUE"],
        "small_cap": ["VB", "IJR", "SCHA", "IWM"],
        "reit": ["VNQ", "SCHH", "IYR", "XLRE"],
    }

    alternatives: list[dict[str, Any]] = []

    try:
        # Get info about the current fund
        ticker = yf.Ticker(symbol)
        info = ticker.info
        category = info.get("category", "").lower()
        fund_family = info.get("fundFamily", "")

        # Find matching category
        candidate_symbols: list[str] = []
        for cat_key, syms in _CATEGORY_ALTERNATIVES.items():
            if cat_key in category or any(
                keyword in category
                for keyword in cat_key.split("_")
            ):
                candidate_symbols.extend(syms)

        # If no category match, use all major low-cost ETFs
        if not candidate_symbols:
            candidate_symbols = [
                "VOO", "VTI", "VXUS", "BND", "VWO", "VYM", "VUG", "VTV",
            ]

        # Remove the current symbol
        candidate_symbols = [s for s in candidate_symbols if s.upper() != symbol.upper()]

        # Look up each candidate
        for candidate in candidate_symbols[:max_suggestions * 2]:
            try:
                cand_ticker = yf.Ticker(candidate)
                cand_info = cand_ticker.info
                cand_er_raw = cand_info.get(
                    "annualReportExpenseRatio",
                    cand_info.get("totalExpenseRatio"),
                )
                if cand_er_raw is None:
                    continue

                cand_er = float(cand_er_raw)
                if cand_er >= expense_ratio:
                    continue  # Not cheaper

                savings = expense_ratio - cand_er

                alternatives.append(
                    {
                        "symbol": candidate,
                        "name": cand_info.get("longName", cand_info.get("shortName", candidate)),
                        "expense_ratio_pct": round(cand_er * 100, 4),
                        "current_expense_ratio_pct": round(expense_ratio * 100, 4),
                        "savings_pct": round(savings * 100, 4),
                        "savings_per_10k": round(savings * 10000, 2),
                        "aum": cand_info.get("totalAssets"),
                        "category": cand_info.get("category", ""),
                        "fund_family": cand_info.get("fundFamily", ""),
                    }
                )

            except Exception as exc:
                logger.debug("alternative_lookup_skip", candidate=candidate, error=str(exc))
                continue

        # Sort by expense ratio ascending
        alternatives.sort(key=lambda x: x["expense_ratio_pct"])
        alternatives = alternatives[:max_suggestions]

    except Exception as exc:
        logger.error("suggest_alternatives_error", symbol=symbol, error=str(exc))

    logger.info(
        "alternatives_suggested",
        symbol=symbol,
        count=len(alternatives),
    )
    return alternatives
