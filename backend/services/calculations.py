"""
Financial calculations: performance, XIRR, risk-adjusted ratios,
drawdown analysis, and time-weighted returns.
"""

from __future__ import annotations

from datetime import datetime, date
from typing import Any

import numpy as np
import numpy_financial as npf
from scipy import optimize

import structlog

logger = structlog.get_logger(__name__)


def calculate_performance(holdings: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Compute aggregate performance across all holdings.

    Each holding dict must have: qty, buy_price, current_price.
    Returns invested, current_value, gain_loss, gain_pct, and per-holding breakdown.
    """
    total_invested = 0.0
    total_current = 0.0
    breakdown: list[dict[str, Any]] = []

    for h in holdings:
        qty = float(h.get("qty", 0))
        buy_price = float(h.get("buy_price", 0))
        current_price = float(h.get("current_price", 0))

        invested = qty * buy_price
        current_val = qty * current_price
        gain = current_val - invested
        pct = (gain / invested * 100) if invested != 0 else 0.0

        total_invested += invested
        total_current += current_val

        breakdown.append(
            {
                "symbol": h.get("symbol", ""),
                "qty": qty,
                "invested": round(invested, 2),
                "current_value": round(current_val, 2),
                "gain_loss": round(gain, 2),
                "gain_pct": round(pct, 2),
                "weight": 0.0,  # filled below
            }
        )

    total_gain = total_current - total_invested
    total_pct = (total_gain / total_invested * 100) if total_invested != 0 else 0.0

    # Compute weights
    for item in breakdown:
        item["weight"] = round(
            (item["current_value"] / total_current * 100) if total_current != 0 else 0.0,
            2,
        )

    return {
        "invested": round(total_invested, 2),
        "current_value": round(total_current, 2),
        "gain_loss": round(total_gain, 2),
        "gain_pct": round(total_pct, 2),
        "holdings_count": len(holdings),
        "breakdown": breakdown,
    }


def calculate_xirr(cash_flows: list[tuple[date | datetime, float]]) -> float:
    """
    Calculate Extended Internal Rate of Return (XIRR).

    cash_flows: list of (date, amount) tuples. Investments are negative, returns positive.
    Returns annualized rate as a decimal (e.g. 0.12 for 12%).
    Uses Newton's method via scipy.optimize.brentq.
    """
    if len(cash_flows) < 2:
        raise ValueError("XIRR requires at least two cash flows")

    sorted_cf = sorted(cash_flows, key=lambda x: x[0])
    dates = [cf[0] if isinstance(cf[0], date) else cf[0].date() for cf in sorted_cf]
    amounts = [float(cf[1]) for cf in sorted_cf]
    d0 = dates[0]
    day_fractions = [(d - d0).days / 365.25 for d in dates]

    def _npv(rate: float) -> float:
        if rate <= -1.0:
            return float("inf")
        return sum(a / ((1 + rate) ** t) for a, t in zip(amounts, day_fractions))

    try:
        result = optimize.brentq(_npv, -0.999, 100.0, maxiter=1000)
        return round(float(result), 6)
    except ValueError:
        # Brentq failed — try newton
        try:
            def _npv_deriv(rate: float) -> float:
                if rate <= -1.0:
                    return float("inf")
                return sum(
                    -t * a / ((1 + rate) ** (t + 1))
                    for a, t in zip(amounts, day_fractions)
                )

            result = optimize.newton(_npv, x0=0.1, fprime=_npv_deriv, maxiter=1000)
            return round(float(result), 6)
        except (RuntimeError, ValueError) as exc:
            logger.error("xirr_calc_failed", error=str(exc))
            raise ValueError("Could not converge XIRR calculation") from exc


def calculate_momentum(current_price: float, week_ago_price: float) -> float:
    """
    Simple price momentum as percentage change over one week.
    """
    if week_ago_price == 0:
        return 0.0
    return round((current_price - week_ago_price) / week_ago_price * 100, 4)


def calculate_roi(current: float, invested: float) -> float:
    """
    Return on Investment as a percentage.
    """
    if invested == 0:
        return 0.0
    return round((current - invested) / invested * 100, 4)


def calculate_sharpe_ratio(
    returns: list[float] | np.ndarray,
    risk_free_rate: float = 0.04,
    periods_per_year: int = 252,
) -> float:
    """
    Sharpe Ratio = (annualized_return - risk_free_rate) / annualized_volatility

    `returns` should be periodic (daily) returns as decimals.
    """
    ret = np.asarray(returns, dtype=np.float64)
    if len(ret) < 2:
        return 0.0

    mean_ret = float(np.mean(ret))
    std_ret = float(np.std(ret, ddof=1))

    if std_ret == 0:
        return 0.0

    annualized_return = mean_ret * periods_per_year
    annualized_vol = std_ret * np.sqrt(periods_per_year)

    sharpe = (annualized_return - risk_free_rate) / annualized_vol
    return round(float(sharpe), 4)


def calculate_sortino_ratio(
    returns: list[float] | np.ndarray,
    risk_free_rate: float = 0.04,
    periods_per_year: int = 252,
) -> float:
    """
    Sortino Ratio = (annualized_return - risk_free_rate) / downside_deviation

    Only considers negative returns for the denominator.
    """
    ret = np.asarray(returns, dtype=np.float64)
    if len(ret) < 2:
        return 0.0

    mean_ret = float(np.mean(ret))
    annualized_return = mean_ret * periods_per_year

    # Downside deviation: std of negative returns only
    daily_rf = risk_free_rate / periods_per_year
    downside = ret[ret < daily_rf] - daily_rf
    if len(downside) == 0:
        return float("inf") if annualized_return > risk_free_rate else 0.0

    downside_std = float(np.sqrt(np.mean(downside**2)))
    annualized_downside = downside_std * np.sqrt(periods_per_year)

    if annualized_downside == 0:
        return 0.0

    sortino = (annualized_return - risk_free_rate) / annualized_downside
    return round(float(sortino), 4)


def calculate_alpha_beta(
    portfolio_returns: list[float] | np.ndarray,
    benchmark_returns: list[float] | np.ndarray,
) -> tuple[float, float]:
    """
    Compute Jensen's Alpha and Beta via OLS regression.
    portfolio_returns and benchmark_returns should be aligned periodic returns.
    Returns (alpha_annualized, beta).
    """
    pr = np.asarray(portfolio_returns, dtype=np.float64)
    br = np.asarray(benchmark_returns, dtype=np.float64)

    min_len = min(len(pr), len(br))
    if min_len < 2:
        return (0.0, 1.0)

    pr = pr[:min_len]
    br = br[:min_len]

    # OLS: portfolio_return = alpha + beta * benchmark_return + epsilon
    br_with_const = np.column_stack([np.ones(min_len), br])
    try:
        coeffs, residuals, rank, sv = np.linalg.lstsq(br_with_const, pr, rcond=None)
        alpha_daily = float(coeffs[0])
        beta = float(coeffs[1])
        alpha_annualized = alpha_daily * 252
        return (round(alpha_annualized, 6), round(beta, 4))
    except np.linalg.LinAlgError:
        return (0.0, 1.0)


def calculate_max_drawdown(
    prices: list[float] | np.ndarray,
) -> dict[str, Any]:
    """
    Calculate maximum drawdown, its duration, and recovery period.

    Returns:
        max_dd: maximum drawdown as a negative percentage
        peak_idx: index of the peak before the drawdown
        trough_idx: index of the trough
        recovery_idx: index of recovery (None if not recovered)
        duration: number of periods from peak to trough
        recovery_time: number of periods from trough to recovery (None if not recovered)
    """
    prices_arr = np.asarray(prices, dtype=np.float64)
    if len(prices_arr) < 2:
        return {
            "max_dd": 0.0,
            "peak_idx": 0,
            "trough_idx": 0,
            "recovery_idx": None,
            "duration": 0,
            "recovery_time": None,
        }

    cummax = np.maximum.accumulate(prices_arr)
    drawdowns = (prices_arr - cummax) / cummax

    trough_idx = int(np.argmin(drawdowns))
    peak_idx = int(np.argmax(prices_arr[:trough_idx + 1])) if trough_idx > 0 else 0
    max_dd = float(drawdowns[trough_idx])

    # Find recovery: first time price >= peak price after trough
    peak_price = prices_arr[peak_idx]
    recovery_idx = None
    recovery_time = None
    for i in range(trough_idx + 1, len(prices_arr)):
        if prices_arr[i] >= peak_price:
            recovery_idx = i
            recovery_time = i - trough_idx
            break

    return {
        "max_dd": round(max_dd * 100, 4),
        "peak_idx": peak_idx,
        "trough_idx": trough_idx,
        "recovery_idx": recovery_idx,
        "duration": trough_idx - peak_idx,
        "recovery_time": recovery_time,
    }


def calculate_treynor_ratio(
    portfolio_return: float,
    risk_free_rate: float,
    beta: float,
) -> float:
    """
    Treynor Ratio = (portfolio_return - risk_free_rate) / beta
    All inputs are annualized.
    """
    if beta == 0:
        return 0.0
    return round((portfolio_return - risk_free_rate) / beta, 4)


def calculate_information_ratio(
    portfolio_returns: list[float] | np.ndarray,
    benchmark_returns: list[float] | np.ndarray,
    periods_per_year: int = 252,
) -> float:
    """
    Information Ratio = annualized active return / tracking error
    """
    pr = np.asarray(portfolio_returns, dtype=np.float64)
    br = np.asarray(benchmark_returns, dtype=np.float64)

    min_len = min(len(pr), len(br))
    if min_len < 2:
        return 0.0

    pr = pr[:min_len]
    br = br[:min_len]

    active_returns = pr - br
    mean_active = float(np.mean(active_returns))
    std_active = float(np.std(active_returns, ddof=1))

    if std_active == 0:
        return 0.0

    annualized_active = mean_active * periods_per_year
    tracking_error = std_active * np.sqrt(periods_per_year)

    ir = annualized_active / tracking_error
    return round(float(ir), 4)


def time_weighted_return(
    values: list[float],
    dates: list[date | datetime],
) -> float:
    """
    Time-Weighted Return (TWR) via the geometric linking method.

    values: portfolio values at each date (including external cash flow adjustments).
            Each value represents the portfolio value BEFORE any cash flow on that date.
    dates: corresponding dates.

    Returns annualized TWR as a decimal.
    """
    if len(values) < 2 or len(values) != len(dates):
        return 0.0

    # Compute sub-period returns
    sub_period_returns: list[float] = []
    for i in range(1, len(values)):
        if values[i - 1] != 0:
            hpr = values[i] / values[i - 1]
            sub_period_returns.append(hpr)
        else:
            sub_period_returns.append(1.0)

    if not sub_period_returns:
        return 0.0

    # Geometric link
    cumulative = 1.0
    for r in sub_period_returns:
        cumulative *= r

    total_return = cumulative - 1.0

    # Annualize
    d0 = dates[0] if isinstance(dates[0], date) else dates[0].date()
    dn = dates[-1] if isinstance(dates[-1], date) else dates[-1].date()
    days = (dn - d0).days
    if days <= 0:
        return round(total_return, 6)

    years = days / 365.25
    if years == 0:
        return round(total_return, 6)

    annualized = (cumulative ** (1.0 / years)) - 1.0
    return round(annualized, 6)
