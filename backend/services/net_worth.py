"""
Net worth service: aggregate assets, track liabilities,
calculate net worth, trend analysis, and goal progress tracking.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

import numpy as np
import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# Asset types and categories
# ---------------------------------------------------------------------------

ASSET_CATEGORIES = {
    "investment": [
        "stocks", "bonds", "mutual_funds", "etfs", "crypto",
        "gold", "commodities", "options",
    ],
    "retirement": [
        "401k", "ira", "roth_ira", "ppf", "epf", "nps", "pension",
    ],
    "real_estate": [
        "primary_residence", "rental_property", "commercial_property", "land",
    ],
    "cash": [
        "savings", "checking", "fixed_deposit", "money_market", "cd",
    ],
    "other": [
        "vehicle", "jewelry", "art", "collectibles", "business_equity", "other",
    ],
}

LIABILITY_CATEGORIES = {
    "mortgage": ["primary_mortgage", "investment_mortgage"],
    "loans": ["auto_loan", "personal_loan", "education_loan", "business_loan"],
    "credit": ["credit_card"],
    "other": ["other_liability"],
}


# ---------------------------------------------------------------------------
# Aggregate assets
# ---------------------------------------------------------------------------


async def aggregate_assets(
    db: AsyncSession,
    user_id: int,
) -> dict[str, Any]:
    """
    Aggregate all asset types for a user.
    Returns total value and breakdown by category and type.
    """
    try:
        result = await db.execute(
            text(
                "SELECT asset_type, category, name, value, currency, updated_at "
                "FROM assets WHERE user_id = :uid AND is_active = 1 "
                "ORDER BY category, asset_type"
            ),
            {"uid": user_id},
        )
        rows = result.fetchall()
    except Exception as exc:
        logger.error("aggregate_assets_error", user_id=user_id, error=str(exc))
        rows = []

    total_value = 0.0
    by_category: dict[str, float] = {}
    by_type: dict[str, float] = {}
    details: list[dict[str, Any]] = []

    for row in rows:
        mapping = row._mapping
        value = float(mapping.get("value", 0))
        category = mapping.get("category", "other")
        asset_type = mapping.get("asset_type", "other")

        total_value += value
        by_category[category] = by_category.get(category, 0) + value
        by_type[asset_type] = by_type.get(asset_type, 0) + value

        details.append(
            {
                "name": mapping.get("name", ""),
                "asset_type": asset_type,
                "category": category,
                "value": round(value, 2),
                "currency": mapping.get("currency", "USD"),
                "updated_at": str(mapping.get("updated_at", "")),
            }
        )

    # Also pull investment holdings if not already included
    try:
        holdings_result = await db.execute(
            text(
                "SELECT symbol, qty, current_price "
                "FROM holdings WHERE user_id = :uid AND is_active = 1"
            ),
            {"uid": user_id},
        )
        for hrow in holdings_result.fetchall():
            hm = hrow._mapping
            h_value = float(hm.get("qty", 0)) * float(hm.get("current_price", 0))
            total_value += h_value
            by_category["investment"] = by_category.get("investment", 0) + h_value
            by_type["stocks"] = by_type.get("stocks", 0) + h_value
    except Exception:
        pass  # Holdings table may not exist yet

    return {
        "total_assets": round(total_value, 2),
        "by_category": {k: round(v, 2) for k, v in by_category.items()},
        "by_type": {k: round(v, 2) for k, v in by_type.items()},
        "details": details,
        "category_pct": {
            k: round(v / total_value * 100, 2) if total_value > 0 else 0.0
            for k, v in by_category.items()
        },
    }


# ---------------------------------------------------------------------------
# Track liabilities
# ---------------------------------------------------------------------------


async def track_liabilities(
    db: AsyncSession,
    user_id: int,
) -> dict[str, Any]:
    """
    Aggregate all liabilities for a user.
    Returns total liability and breakdown by category.
    """
    try:
        result = await db.execute(
            text(
                "SELECT liability_type, category, name, amount, interest_rate, "
                "monthly_payment, remaining_term_months, currency, updated_at "
                "FROM liabilities WHERE user_id = :uid AND is_active = 1 "
                "ORDER BY category, liability_type"
            ),
            {"uid": user_id},
        )
        rows = result.fetchall()
    except Exception as exc:
        logger.error("track_liabilities_error", user_id=user_id, error=str(exc))
        rows = []

    total_liability = 0.0
    by_category: dict[str, float] = {}
    by_type: dict[str, float] = {}
    details: list[dict[str, Any]] = []
    total_monthly_payment = 0.0

    for row in rows:
        mapping = row._mapping
        amount = float(mapping.get("amount", 0))
        category = mapping.get("category", "other")
        liability_type = mapping.get("liability_type", "other")
        monthly = float(mapping.get("monthly_payment", 0))

        total_liability += amount
        total_monthly_payment += monthly
        by_category[category] = by_category.get(category, 0) + amount
        by_type[liability_type] = by_type.get(liability_type, 0) + amount

        details.append(
            {
                "name": mapping.get("name", ""),
                "liability_type": liability_type,
                "category": category,
                "amount": round(amount, 2),
                "interest_rate": float(mapping.get("interest_rate", 0)),
                "monthly_payment": round(monthly, 2),
                "remaining_term_months": int(mapping.get("remaining_term_months", 0)),
                "currency": mapping.get("currency", "USD"),
                "updated_at": str(mapping.get("updated_at", "")),
            }
        )

    return {
        "total_liabilities": round(total_liability, 2),
        "total_monthly_payment": round(total_monthly_payment, 2),
        "by_category": {k: round(v, 2) for k, v in by_category.items()},
        "by_type": {k: round(v, 2) for k, v in by_type.items()},
        "details": details,
    }


# ---------------------------------------------------------------------------
# Calculate net worth
# ---------------------------------------------------------------------------


async def calculate_net_worth(
    db: AsyncSession,
    user_id: int,
) -> dict[str, Any]:
    """
    Calculate total net worth: assets - liabilities.
    Returns comprehensive breakdown.
    """
    assets = await aggregate_assets(db, user_id)
    liabilities = await track_liabilities(db, user_id)

    total_assets = assets["total_assets"]
    total_liabilities = liabilities["total_liabilities"]
    net_worth = total_assets - total_liabilities

    # Debt-to-asset ratio
    dta_ratio = (
        total_liabilities / total_assets * 100
        if total_assets > 0
        else 0.0
    )

    # Save snapshot
    try:
        await db.execute(
            text(
                "INSERT INTO net_worth_snapshots "
                "(user_id, total_assets, total_liabilities, net_worth, snapshot_date) "
                "VALUES (:uid, :assets, :liabs, :nw, :dt)"
            ),
            {
                "uid": user_id,
                "assets": round(total_assets, 2),
                "liabs": round(total_liabilities, 2),
                "nw": round(net_worth, 2),
                "dt": date.today().isoformat(),
            },
        )
        await db.commit()
    except Exception as exc:
        logger.warning("snapshot_save_error", error=str(exc))

    return {
        "net_worth": round(net_worth, 2),
        "total_assets": round(total_assets, 2),
        "total_liabilities": round(total_liabilities, 2),
        "debt_to_asset_ratio": round(dta_ratio, 2),
        "assets": assets,
        "liabilities": liabilities,
        "snapshot_date": date.today().isoformat(),
    }


# ---------------------------------------------------------------------------
# Net worth trend
# ---------------------------------------------------------------------------


async def net_worth_trend(
    db: AsyncSession,
    user_id: int,
    months: int = 12,
) -> list[dict[str, Any]]:
    """
    Retrieve historical net worth snapshots for trend analysis.
    Returns list of snapshots sorted by date.
    """
    cutoff = (date.today() - timedelta(days=months * 30)).isoformat()

    try:
        result = await db.execute(
            text(
                "SELECT total_assets, total_liabilities, net_worth, snapshot_date "
                "FROM net_worth_snapshots "
                "WHERE user_id = :uid AND snapshot_date >= :cutoff "
                "ORDER BY snapshot_date ASC"
            ),
            {"uid": user_id, "cutoff": cutoff},
        )
        rows = result.fetchall()
    except Exception as exc:
        logger.error("net_worth_trend_error", user_id=user_id, error=str(exc))
        return []

    snapshots: list[dict[str, Any]] = []
    for row in rows:
        m = row._mapping
        snapshots.append(
            {
                "total_assets": float(m.get("total_assets", 0)),
                "total_liabilities": float(m.get("total_liabilities", 0)),
                "net_worth": float(m.get("net_worth", 0)),
                "snapshot_date": str(m.get("snapshot_date", "")),
            }
        )

    if len(snapshots) >= 2:
        first_nw = snapshots[0]["net_worth"]
        last_nw = snapshots[-1]["net_worth"]
        change = last_nw - first_nw
        change_pct = (change / abs(first_nw) * 100) if first_nw != 0 else 0.0

        # Add computed trend info to each entry
        nw_values = [s["net_worth"] for s in snapshots]
        moving_avg_3 = _moving_average(nw_values, 3)

        for i, snap in enumerate(snapshots):
            snap["month_over_month_change"] = (
                round(snap["net_worth"] - snapshots[i - 1]["net_worth"], 2)
                if i > 0
                else 0.0
            )
            snap["moving_avg_3m"] = (
                round(moving_avg_3[i], 2) if i < len(moving_avg_3) else None
            )

        return snapshots

    return snapshots


def _moving_average(values: list[float], window: int) -> list[float | None]:
    """Compute simple moving average."""
    result: list[float | None] = []
    for i in range(len(values)):
        if i < window - 1:
            result.append(None)
        else:
            avg = sum(values[i - window + 1 : i + 1]) / window
            result.append(avg)
    return result


# ---------------------------------------------------------------------------
# Goal progress
# ---------------------------------------------------------------------------


async def goal_progress(
    db: AsyncSession,
    user_id: int,
    goal_id: int,
) -> dict[str, Any]:
    """
    Calculate progress toward a financial goal.

    Reads goal from DB: {target_amount, target_date, name, category}
    Uses net worth trend to project whether the goal will be met.
    """
    try:
        result = await db.execute(
            text(
                "SELECT name, target_amount, target_date, category, "
                "monthly_contribution, current_amount "
                "FROM financial_goals WHERE id = :gid AND user_id = :uid"
            ),
            {"gid": goal_id, "uid": user_id},
        )
        row = result.fetchone()
    except Exception as exc:
        logger.error("goal_fetch_error", goal_id=goal_id, error=str(exc))
        return {"error": f"Failed to fetch goal: {exc}"}

    if row is None:
        return {"error": "Goal not found"}

    m = row._mapping
    target_amount = float(m.get("target_amount", 0))
    current_amount = float(m.get("current_amount", 0))
    monthly_contribution = float(m.get("monthly_contribution", 0))
    target_date_str = str(m.get("target_date", ""))
    goal_name = m.get("name", "")

    # Parse target date
    try:
        target_date = datetime.strptime(target_date_str, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        target_date = date.today() + timedelta(days=365 * 5)

    today = date.today()
    months_remaining = max(
        ((target_date.year - today.year) * 12 + target_date.month - today.month), 1
    )

    progress_pct = (
        (current_amount / target_amount * 100)
        if target_amount > 0
        else 0.0
    )
    remaining = max(0, target_amount - current_amount)

    # Linear projection
    if monthly_contribution > 0:
        months_to_goal = (
            remaining / monthly_contribution
            if monthly_contribution > 0
            else float("inf")
        )
        projected_date = today + timedelta(days=months_to_goal * 30)
        on_track = projected_date <= target_date
    else:
        months_to_goal = float("inf")
        projected_date = None
        on_track = current_amount >= target_amount

    # Investment projection (assuming 8% annual return)
    annual_return = 0.08
    monthly_return = (1 + annual_return) ** (1 / 12) - 1
    projected_value = current_amount
    for _ in range(months_remaining):
        projected_value = projected_value * (1 + monthly_return) + monthly_contribution

    # Required monthly contribution to meet goal
    if months_remaining > 0 and monthly_return > 0:
        # FV = PV(1+r)^n + PMT * ((1+r)^n - 1)/r
        fv_factor = (1 + monthly_return) ** months_remaining
        fv_current = current_amount * fv_factor
        shortfall = target_amount - fv_current
        if shortfall > 0:
            annuity_factor = ((1 + monthly_return) ** months_remaining - 1) / monthly_return
            required_monthly = shortfall / annuity_factor
        else:
            required_monthly = 0.0
    else:
        required_monthly = remaining

    return {
        "goal_id": goal_id,
        "name": goal_name,
        "target_amount": round(target_amount, 2),
        "current_amount": round(current_amount, 2),
        "remaining": round(remaining, 2),
        "progress_pct": round(progress_pct, 2),
        "target_date": target_date.isoformat(),
        "months_remaining": months_remaining,
        "monthly_contribution": round(monthly_contribution, 2),
        "on_track": on_track,
        "projected_value_at_target": round(projected_value, 2),
        "projected_date": projected_date.isoformat() if projected_date else None,
        "required_monthly_contribution": round(required_monthly, 2),
        "surplus_or_deficit": round(projected_value - target_amount, 2),
    }
