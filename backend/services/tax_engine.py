"""
Tax engine service: gain classification, Indian & US tax calculations,
grandfathering (Section 112A), tax-loss harvesting, and report generation.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

import structlog

logger = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# Gain classification
# ---------------------------------------------------------------------------

# Holding periods for LTCG classification (in months)
_LTCG_HOLDING_PERIODS: dict[str, dict[str, int]] = {
    "IN": {
        "equity": 12,       # Listed equity: 12 months
        "equity_mf": 12,    # Equity mutual funds: 12 months
        "debt_mf": 24,      # Debt mutual funds: 24 months (post April 2023 treated as STCG)
        "real_estate": 24,   # Real estate: 24 months
        "gold": 24,          # Gold: 24 months (36 before Budget 2024)
        "bonds": 12,         # Listed bonds: 12 months
        "unlisted": 24,      # Unlisted shares: 24 months
    },
    "US": {
        "equity": 12,        # All assets: > 12 months for LTCG
        "etf": 12,
        "mutual_fund": 12,
        "real_estate": 12,
        "bonds": 12,
        "crypto": 12,
    },
}


def classify_gain(
    buy_date: date | datetime | str,
    sell_date: date | datetime | str,
    market: str = "IN",
    asset_type: str = "equity",
) -> str:
    """
    Classify a gain as Short-Term Capital Gain (STCG) or Long-Term Capital Gain (LTCG).

    Returns "STCG" or "LTCG".
    """
    bd = _to_date(buy_date)
    sd = _to_date(sell_date)

    market = market.upper()
    asset_type = asset_type.lower()

    periods = _LTCG_HOLDING_PERIODS.get(market, _LTCG_HOLDING_PERIODS["US"])
    threshold_months = periods.get(asset_type, 12)

    holding_days = (sd - bd).days
    threshold_days = threshold_months * 30  # approximate

    return "LTCG" if holding_days > threshold_days else "STCG"


# ---------------------------------------------------------------------------
# India tax calculation
# ---------------------------------------------------------------------------

# FY 2024-25 onwards (Union Budget 2024)
_INDIA_STCG_RATE = 0.20         # 20% for equity
_INDIA_LTCG_RATE = 0.125        # 12.5% for equity
_INDIA_LTCG_EXEMPTION = 125000  # Rs 1.25 lakh exemption per FY
_INDIA_SURCHARGE_THRESHOLD = 5000000  # Surcharge above 50L
_INDIA_CESS_RATE = 0.04          # 4% health & education cess


def calculate_tax_india(
    gains: list[dict[str, Any]],
    fiscal_year: str = "2024-25",
) -> dict[str, Any]:
    """
    Calculate Indian capital gains tax.

    Each gain dict: {
        symbol, buy_date, sell_date, buy_price, sell_price, qty,
        asset_type (default "equity"), grandfathered (bool)
    }

    Returns detailed tax breakdown.
    """
    stcg_total = 0.0
    ltcg_total = 0.0
    stcg_details: list[dict[str, Any]] = []
    ltcg_details: list[dict[str, Any]] = []

    for g in gains:
        qty = float(g.get("qty", 0))
        buy_price = float(g.get("buy_price", 0))
        sell_price = float(g.get("sell_price", 0))
        asset_type = g.get("asset_type", "equity")
        symbol = g.get("symbol", "")

        bd = _to_date(g.get("buy_date", date.today()))
        sd = _to_date(g.get("sell_date", date.today()))

        # Apply grandfathering if applicable
        if g.get("grandfathered") and asset_type == "equity":
            jan2018_fmv = float(g.get("jan2018_fmv", buy_price))
            effective_buy = grandfathering_cost_basis(buy_price, jan2018_fmv, sell_price)
        else:
            effective_buy = buy_price

        gain_per_unit = sell_price - effective_buy
        total_gain = gain_per_unit * qty
        gain_type = classify_gain(bd, sd, "IN", asset_type)

        detail = {
            "symbol": symbol,
            "qty": qty,
            "buy_price": buy_price,
            "effective_buy_price": round(effective_buy, 2),
            "sell_price": sell_price,
            "gain_per_unit": round(gain_per_unit, 2),
            "total_gain": round(total_gain, 2),
            "gain_type": gain_type,
            "holding_days": (sd - bd).days,
        }

        if gain_type == "STCG":
            stcg_total += total_gain
            stcg_details.append(detail)
        else:
            ltcg_total += total_gain
            ltcg_details.append(detail)

    # LTCG exemption
    ltcg_taxable = max(0, ltcg_total - _INDIA_LTCG_EXEMPTION)

    stcg_tax = max(0, stcg_total) * _INDIA_STCG_RATE
    ltcg_tax = ltcg_taxable * _INDIA_LTCG_RATE

    total_tax = stcg_tax + ltcg_tax
    cess = total_tax * _INDIA_CESS_RATE
    total_with_cess = total_tax + cess

    return {
        "fiscal_year": fiscal_year,
        "market": "IN",
        "stcg": {
            "total_gain": round(stcg_total, 2),
            "taxable": round(max(0, stcg_total), 2),
            "rate": _INDIA_STCG_RATE,
            "tax": round(stcg_tax, 2),
            "details": stcg_details,
        },
        "ltcg": {
            "total_gain": round(ltcg_total, 2),
            "exemption": _INDIA_LTCG_EXEMPTION,
            "taxable": round(ltcg_taxable, 2),
            "rate": _INDIA_LTCG_RATE,
            "tax": round(ltcg_tax, 2),
            "details": ltcg_details,
        },
        "total_tax": round(total_tax, 2),
        "cess": round(cess, 2),
        "total_payable": round(total_with_cess, 2),
        "total_gains": round(stcg_total + ltcg_total, 2),
    }


# ---------------------------------------------------------------------------
# US tax calculation
# ---------------------------------------------------------------------------

# 2024 US federal tax brackets for single filers
_US_ORDINARY_BRACKETS: list[tuple[float, float]] = [
    (11600, 0.10),
    (47150, 0.12),
    (100525, 0.22),
    (191950, 0.24),
    (243725, 0.32),
    (609350, 0.35),
    (float("inf"), 0.37),
]

_US_LTCG_BRACKETS: list[tuple[float, float]] = [
    (47025, 0.00),
    (518900, 0.15),
    (float("inf"), 0.20),
]

_US_NIIT_THRESHOLD = 200000  # Net Investment Income Tax threshold (single)
_US_NIIT_RATE = 0.038         # 3.8%


def calculate_tax_us(
    gains: list[dict[str, Any]],
    bracket: str = "single",
    ordinary_income: float = 0.0,
) -> dict[str, Any]:
    """
    Calculate US federal capital gains tax.

    Each gain dict: {symbol, buy_date, sell_date, buy_price, sell_price, qty, asset_type}
    bracket: "single", "married_joint", "married_separate", "head_of_household"

    Returns detailed tax breakdown.
    """
    stcg_total = 0.0
    ltcg_total = 0.0
    stcg_details: list[dict[str, Any]] = []
    ltcg_details: list[dict[str, Any]] = []

    for g in gains:
        qty = float(g.get("qty", 0))
        buy_price = float(g.get("buy_price", 0))
        sell_price = float(g.get("sell_price", 0))
        symbol = g.get("symbol", "")

        bd = _to_date(g.get("buy_date", date.today()))
        sd = _to_date(g.get("sell_date", date.today()))

        total_gain = (sell_price - buy_price) * qty
        gain_type = classify_gain(bd, sd, "US")

        detail = {
            "symbol": symbol,
            "qty": qty,
            "buy_price": buy_price,
            "sell_price": sell_price,
            "total_gain": round(total_gain, 2),
            "gain_type": gain_type,
            "holding_days": (sd - bd).days,
        }

        if gain_type == "STCG":
            stcg_total += total_gain
            stcg_details.append(detail)
        else:
            ltcg_total += total_gain
            ltcg_details.append(detail)

    # Short-term gains taxed at ordinary income rates
    stcg_tax = _compute_progressive_tax(
        max(0, stcg_total), _US_ORDINARY_BRACKETS, offset=ordinary_income
    )

    # Long-term gains taxed at LTCG rates
    ltcg_tax = _compute_progressive_tax(max(0, ltcg_total), _US_LTCG_BRACKETS)

    # NIIT (Net Investment Income Tax) on higher incomes
    total_investment_income = stcg_total + ltcg_total
    niit = 0.0
    if ordinary_income + total_investment_income > _US_NIIT_THRESHOLD:
        niit_base = min(
            total_investment_income,
            ordinary_income + total_investment_income - _US_NIIT_THRESHOLD,
        )
        niit = max(0, niit_base) * _US_NIIT_RATE

    total_tax = stcg_tax + ltcg_tax + niit

    # Losses can offset gains: net the losses
    net_gain = stcg_total + ltcg_total
    loss_carryover = 0.0
    if net_gain < 0:
        # Up to $3000 of net losses can offset ordinary income
        deductible_loss = min(abs(net_gain), 3000)
        loss_carryover = max(0, abs(net_gain) - 3000)
        total_tax = 0.0

    return {
        "filing_status": bracket,
        "market": "US",
        "stcg": {
            "total_gain": round(stcg_total, 2),
            "tax": round(stcg_tax, 2),
            "rate": "ordinary",
            "details": stcg_details,
        },
        "ltcg": {
            "total_gain": round(ltcg_total, 2),
            "tax": round(ltcg_tax, 2),
            "details": ltcg_details,
        },
        "niit": round(niit, 2),
        "total_tax": round(total_tax, 2),
        "net_gain": round(net_gain, 2),
        "loss_carryover": round(loss_carryover, 2) if net_gain < 0 else 0.0,
    }


def _compute_progressive_tax(
    amount: float,
    brackets: list[tuple[float, float]],
    offset: float = 0.0,
) -> float:
    """Compute progressive tax over brackets, starting after offset income."""
    tax = 0.0
    remaining = amount
    prev_limit = offset

    for limit, rate in brackets:
        if prev_limit >= limit:
            continue
        bracket_size = limit - prev_limit
        taxable_in_bracket = min(remaining, bracket_size)
        if taxable_in_bracket <= 0:
            break
        tax += taxable_in_bracket * rate
        remaining -= taxable_in_bracket
        prev_limit = limit
        if remaining <= 0:
            break

    return tax


# ---------------------------------------------------------------------------
# Grandfathering (India Section 112A)
# ---------------------------------------------------------------------------


def grandfathering_cost_basis(
    buy_price: float,
    jan2018_fmv: float,
    sell_price: float,
) -> float:
    """
    Compute the grandfathered cost of acquisition for Indian equities
    purchased before Feb 1, 2018 (Section 112A).

    Rules:
    1. If sell_price <= FMV as on Jan 31, 2018: cost = actual buy_price
       (no LTCG since no gain above FMV)
    2. If FMV > buy_price: cost = min(FMV, sell_price)
       (so gain is measured from FMV, not from buy)
    3. If FMV < buy_price: cost = buy_price
       (grandfathering doesn't apply)
    """
    if sell_price <= jan2018_fmv:
        # No LTCG — cost = buy_price, resulting in actual gain/loss
        return buy_price

    if jan2018_fmv > buy_price:
        # Grandfathering applies: effective cost is higher of buy_price or FMV
        # but capped at sell_price
        return min(jan2018_fmv, sell_price)

    # FMV <= buy_price: no benefit from grandfathering
    return buy_price


# ---------------------------------------------------------------------------
# Tax-loss harvesting
# ---------------------------------------------------------------------------


def harvest_opportunities(
    holdings_with_prices: list[dict[str, Any]],
    min_loss_pct: float = 5.0,
) -> list[dict[str, Any]]:
    """
    Identify holdings with unrealized losses suitable for tax-loss harvesting.

    Each holding dict: {symbol, qty, buy_price, current_price, buy_date, asset_type}
    min_loss_pct: minimum percentage loss to consider (default 5%)

    Returns list of opportunities sorted by absolute loss (largest first).
    """
    opportunities: list[dict[str, Any]] = []

    for h in holdings_with_prices:
        qty = float(h.get("qty", 0))
        buy_price = float(h.get("buy_price", 0))
        current_price = float(h.get("current_price", 0))
        symbol = h.get("symbol", "")

        if buy_price <= 0 or qty <= 0:
            continue

        unrealized_loss = (current_price - buy_price) * qty
        loss_pct = ((current_price - buy_price) / buy_price) * 100

        if loss_pct < -min_loss_pct:  # Loss is negative
            bd = _to_date(h.get("buy_date", date.today()))
            today = date.today()
            gain_type = classify_gain(
                bd, today, h.get("market", "IN"), h.get("asset_type", "equity")
            )

            opportunities.append(
                {
                    "symbol": symbol,
                    "qty": qty,
                    "buy_price": buy_price,
                    "current_price": current_price,
                    "unrealized_loss": round(unrealized_loss, 2),
                    "loss_pct": round(loss_pct, 2),
                    "gain_type": gain_type,
                    "holding_days": (today - bd).days,
                    "potential_tax_saving_in": round(
                        abs(unrealized_loss) * (
                            _INDIA_STCG_RATE if gain_type == "STCG" else _INDIA_LTCG_RATE
                        ),
                        2,
                    ),
                    "wash_sale_end": (today + timedelta(days=30)).isoformat(),
                }
            )

    # Sort by absolute loss descending
    opportunities.sort(key=lambda x: x["unrealized_loss"])

    logger.info("harvest_opportunities_found", count=len(opportunities))
    return opportunities


# ---------------------------------------------------------------------------
# Tax report generation
# ---------------------------------------------------------------------------


def generate_tax_report(
    portfolio: list[dict[str, Any]],
    market: str = "IN",
    fiscal_year: str = "2024-25",
    **kwargs: Any,
) -> dict[str, Any]:
    """
    Generate a comprehensive tax report for the portfolio.

    portfolio: list of transaction dicts with buy/sell info.
    market: "IN" or "US"
    fiscal_year: e.g. "2024-25"

    Returns a complete tax report dict.
    """
    market = market.upper()

    # Separate realized and unrealized
    realized = [t for t in portfolio if t.get("sell_date") and t.get("sell_price")]
    unrealized = [t for t in portfolio if not t.get("sell_date")]

    # Calculate taxes on realized gains
    if market == "IN":
        tax_result = calculate_tax_india(realized, fiscal_year)
    else:
        tax_result = calculate_tax_us(
            realized,
            bracket=kwargs.get("bracket", "single"),
            ordinary_income=kwargs.get("ordinary_income", 0),
        )

    # Unrealized gains summary
    unrealized_gains = 0.0
    unrealized_losses = 0.0
    for h in unrealized:
        qty = float(h.get("qty", 0))
        buy_price = float(h.get("buy_price", 0))
        current_price = float(h.get("current_price", 0))
        pnl = (current_price - buy_price) * qty
        if pnl >= 0:
            unrealized_gains += pnl
        else:
            unrealized_losses += pnl

    # Harvesting opportunities
    harvest = harvest_opportunities(unrealized)

    report = {
        "fiscal_year": fiscal_year,
        "market": market,
        "generated_at": datetime.utcnow().isoformat(),
        "realized": tax_result,
        "unrealized": {
            "total_gains": round(unrealized_gains, 2),
            "total_losses": round(unrealized_losses, 2),
            "net": round(unrealized_gains + unrealized_losses, 2),
            "count": len(unrealized),
        },
        "harvest_opportunities": harvest,
        "summary": {
            "total_realized_gains": tax_result.get("total_gains", tax_result.get("net_gain", 0)),
            "total_tax_payable": tax_result.get(
                "total_payable", tax_result.get("total_tax", 0)
            ),
            "potential_harvest_savings": sum(
                h.get("potential_tax_saving_in", 0) for h in harvest
            ),
        },
    }

    logger.info(
        "tax_report_generated",
        market=market,
        fiscal_year=fiscal_year,
        realized_count=len(realized),
        unrealized_count=len(unrealized),
    )

    return report


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _to_date(val: date | datetime | str | None) -> date:
    """Convert various date formats to a date object."""
    if val is None:
        return date.today()
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    if isinstance(val, str):
        for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%m/%d/%Y", "%d/%m/%Y"):
            try:
                return datetime.strptime(val, fmt).date()
            except ValueError:
                continue
    return date.today()
