"""
Benchmark comparison service: fetch benchmark data, compare performance,
return attribution analysis, and drawdown analysis.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import structlog
import yfinance as yf

logger = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# Common benchmarks
# ---------------------------------------------------------------------------

BENCHMARK_SYMBOLS: dict[str, str] = {
    "sp500": "^GSPC",
    "nasdaq": "^IXIC",
    "dow": "^DJI",
    "nifty50": "^NSEI",
    "sensex": "^BSESN",
    "russell2000": "^RUT",
    "nifty_midcap": "NIFTY_MIDCAP_100.NS",
    "msci_world": "URTH",
    "msci_em": "EEM",
    "total_market": "VTI",
}


# ---------------------------------------------------------------------------
# Fetch benchmark data
# ---------------------------------------------------------------------------


async def get_benchmark_data(
    symbol: str,
    period: str = "1y",
) -> pd.DataFrame:
    """
    Fetch benchmark OHLCV data. Accepts common names or raw ticker symbols.
    Returns a DataFrame with Date index and columns: Open, High, Low, Close, Volume.
    """
    resolved = BENCHMARK_SYMBOLS.get(symbol.lower(), symbol)

    try:
        ticker = yf.Ticker(resolved)
        df = ticker.history(period=period)

        if df.empty:
            logger.warning("benchmark_empty", symbol=resolved, period=period)
            return pd.DataFrame(columns=["Open", "High", "Low", "Close", "Volume"])

        df.index = pd.to_datetime(df.index)
        if df.index.tz is not None:
            df.index = df.index.tz_localize(None)

        df = df[["Open", "High", "Low", "Close", "Volume"]]
        logger.info("benchmark_fetched", symbol=resolved, rows=len(df))
        return df

    except Exception as exc:
        logger.error("benchmark_fetch_error", symbol=resolved, error=str(exc))
        return pd.DataFrame(columns=["Open", "High", "Low", "Close", "Volume"])


# ---------------------------------------------------------------------------
# Performance comparison
# ---------------------------------------------------------------------------


def compare_performance(
    portfolio_values: list[float] | np.ndarray,
    benchmark_values: list[float] | np.ndarray,
    dates: list[Any] | pd.DatetimeIndex,
) -> dict[str, Any]:
    """
    Compare portfolio performance against a benchmark over aligned time series.

    portfolio_values: portfolio NAV at each date
    benchmark_values: benchmark level at each date
    dates: corresponding dates

    Returns comprehensive comparison metrics.
    """
    pv = np.asarray(portfolio_values, dtype=np.float64)
    bv = np.asarray(benchmark_values, dtype=np.float64)
    min_len = min(len(pv), len(bv), len(dates))

    if min_len < 2:
        return {"error": "Insufficient data points for comparison"}

    pv = pv[:min_len]
    bv = bv[:min_len]
    dates_arr = list(dates)[:min_len]

    # Normalize to base 100
    pv_norm = (pv / pv[0]) * 100
    bv_norm = (bv / bv[0]) * 100

    # Total returns
    port_total_return = (pv[-1] / pv[0] - 1) * 100
    bench_total_return = (bv[-1] / bv[0] - 1) * 100
    excess_return = port_total_return - bench_total_return

    # Daily returns
    port_returns = np.diff(pv) / pv[:-1]
    bench_returns = np.diff(bv) / bv[:-1]

    # Annualized returns
    n_days = min_len
    ann_factor = 252 / max(n_days, 1)
    port_ann_return = float(np.mean(port_returns) * 252)
    bench_ann_return = float(np.mean(bench_returns) * 252)

    # Volatility
    port_vol = float(np.std(port_returns, ddof=1) * np.sqrt(252))
    bench_vol = float(np.std(bench_returns, ddof=1) * np.sqrt(252))

    # Correlation
    if len(port_returns) > 1 and len(bench_returns) > 1:
        min_ret_len = min(len(port_returns), len(bench_returns))
        correlation = float(
            np.corrcoef(port_returns[:min_ret_len], bench_returns[:min_ret_len])[0, 1]
        )
    else:
        correlation = 0.0

    # Tracking error
    active_returns = port_returns[:min(len(port_returns), len(bench_returns))] - \
                     bench_returns[:min(len(port_returns), len(bench_returns))]
    tracking_error = float(np.std(active_returns, ddof=1) * np.sqrt(252))

    # Information ratio
    info_ratio = (
        (port_ann_return - bench_ann_return) / tracking_error
        if tracking_error > 0
        else 0.0
    )

    # Alpha and beta (CAPM regression)
    min_ret_len = min(len(port_returns), len(bench_returns))
    if min_ret_len > 1:
        br_with_const = np.column_stack(
            [np.ones(min_ret_len), bench_returns[:min_ret_len]]
        )
        coeffs, _, _, _ = np.linalg.lstsq(
            br_with_const, port_returns[:min_ret_len], rcond=None
        )
        alpha = float(coeffs[0]) * 252
        beta = float(coeffs[1])
    else:
        alpha = 0.0
        beta = 1.0

    # Max drawdown for both
    port_dd = _compute_drawdown(pv)
    bench_dd = _compute_drawdown(bv)

    # Up/down capture
    up_capture, down_capture = _capture_ratios(
        port_returns[:min_ret_len], bench_returns[:min_ret_len]
    )

    # Win rate vs benchmark
    outperform_days = int(np.sum(active_returns > 0))
    total_days = len(active_returns)
    win_rate = outperform_days / total_days * 100 if total_days > 0 else 0.0

    return {
        "period_days": n_days,
        "portfolio": {
            "total_return_pct": round(port_total_return, 2),
            "annualized_return": round(port_ann_return * 100, 2),
            "volatility": round(port_vol * 100, 2),
            "max_drawdown": round(port_dd * 100, 2),
        },
        "benchmark": {
            "total_return_pct": round(bench_total_return, 2),
            "annualized_return": round(bench_ann_return * 100, 2),
            "volatility": round(bench_vol * 100, 2),
            "max_drawdown": round(bench_dd * 100, 2),
        },
        "relative": {
            "excess_return_pct": round(excess_return, 2),
            "alpha": round(alpha * 100, 4),
            "beta": round(beta, 4),
            "correlation": round(correlation, 4),
            "tracking_error": round(tracking_error * 100, 2),
            "information_ratio": round(info_ratio, 4),
            "up_capture": round(up_capture, 2),
            "down_capture": round(down_capture, 2),
            "win_rate_pct": round(win_rate, 2),
        },
        "normalized_series": {
            "portfolio": [round(v, 2) for v in pv_norm.tolist()],
            "benchmark": [round(v, 2) for v in bv_norm.tolist()],
        },
    }


def _compute_drawdown(values: np.ndarray) -> float:
    """Compute maximum drawdown as a fraction (e.g., -0.15 for -15%)."""
    peak = np.maximum.accumulate(values)
    dd = (values - peak) / peak
    return float(np.min(dd))


def _capture_ratios(
    port_returns: np.ndarray,
    bench_returns: np.ndarray,
) -> tuple[float, float]:
    """Compute up-capture and down-capture ratios."""
    up_mask = bench_returns > 0
    down_mask = bench_returns < 0

    if np.sum(up_mask) > 0:
        up_capture = (
            float(np.mean(port_returns[up_mask])) / float(np.mean(bench_returns[up_mask]))
        ) * 100
    else:
        up_capture = 100.0

    if np.sum(down_mask) > 0:
        down_capture = (
            float(np.mean(port_returns[down_mask])) / float(np.mean(bench_returns[down_mask]))
        ) * 100
    else:
        down_capture = 100.0

    return up_capture, down_capture


# ---------------------------------------------------------------------------
# Return attribution
# ---------------------------------------------------------------------------


def return_attribution(
    holdings_returns: list[dict[str, Any]],
    benchmark_return: float,
) -> dict[str, Any]:
    """
    Brinson-Fachler return attribution: allocation, selection, and interaction effects.

    holdings_returns: list of dicts with:
        {symbol, weight_portfolio, weight_benchmark, return_portfolio, return_benchmark, sector}

    benchmark_return: total benchmark return for the period (decimal).

    Returns attribution breakdown by sector and totals.
    """
    sectors: dict[str, dict[str, float]] = {}

    for h in holdings_returns:
        sector = h.get("sector", "Other")
        wp = float(h.get("weight_portfolio", 0))
        wb = float(h.get("weight_benchmark", 0))
        rp = float(h.get("return_portfolio", 0))
        rb = float(h.get("return_benchmark", 0))

        if sector not in sectors:
            sectors[sector] = {
                "weight_portfolio": 0.0,
                "weight_benchmark": 0.0,
                "return_portfolio_weighted": 0.0,
                "return_benchmark_weighted": 0.0,
            }

        sectors[sector]["weight_portfolio"] += wp
        sectors[sector]["weight_benchmark"] += wb
        sectors[sector]["return_portfolio_weighted"] += rp * wp
        sectors[sector]["return_benchmark_weighted"] += rb * wb

    attribution: list[dict[str, Any]] = []
    total_allocation = 0.0
    total_selection = 0.0
    total_interaction = 0.0

    for sector, data in sectors.items():
        wp = data["weight_portfolio"]
        wb = data["weight_benchmark"]

        rp = (
            data["return_portfolio_weighted"] / wp
            if wp > 0
            else 0.0
        )
        rb = (
            data["return_benchmark_weighted"] / wb
            if wb > 0
            else 0.0
        )

        # Brinson-Fachler decomposition
        allocation_effect = (wp - wb) * (rb - benchmark_return)
        selection_effect = wb * (rp - rb)
        interaction_effect = (wp - wb) * (rp - rb)

        total_allocation += allocation_effect
        total_selection += selection_effect
        total_interaction += interaction_effect

        attribution.append(
            {
                "sector": sector,
                "weight_portfolio": round(wp * 100, 2),
                "weight_benchmark": round(wb * 100, 2),
                "return_portfolio": round(rp * 100, 2),
                "return_benchmark": round(rb * 100, 2),
                "allocation_effect": round(allocation_effect * 100, 4),
                "selection_effect": round(selection_effect * 100, 4),
                "interaction_effect": round(interaction_effect * 100, 4),
                "total_effect": round(
                    (allocation_effect + selection_effect + interaction_effect) * 100, 4
                ),
            }
        )

    attribution.sort(key=lambda x: abs(x["total_effect"]), reverse=True)

    return {
        "by_sector": attribution,
        "totals": {
            "allocation_effect": round(total_allocation * 100, 4),
            "selection_effect": round(total_selection * 100, 4),
            "interaction_effect": round(total_interaction * 100, 4),
            "active_return": round(
                (total_allocation + total_selection + total_interaction) * 100, 4
            ),
        },
        "benchmark_return": round(benchmark_return * 100, 2),
    }


# ---------------------------------------------------------------------------
# Drawdown analysis
# ---------------------------------------------------------------------------


def drawdown_analysis(values: list[float] | np.ndarray) -> dict[str, Any]:
    """
    Comprehensive drawdown analysis: max drawdown, all drawdown periods,
    and recovery times.
    """
    vals = np.asarray(values, dtype=np.float64)
    if len(vals) < 2:
        return {
            "max_drawdown": 0.0,
            "avg_drawdown": 0.0,
            "drawdown_periods": [],
            "current_drawdown": 0.0,
        }

    peak = np.maximum.accumulate(vals)
    dd_series = (vals - peak) / peak

    max_dd = float(np.min(dd_series))

    # Find all distinct drawdown periods
    periods: list[dict[str, Any]] = []
    in_drawdown = False
    start_idx = 0
    trough_idx = 0
    trough_val = 0.0

    for i in range(len(dd_series)):
        if dd_series[i] < 0 and not in_drawdown:
            in_drawdown = True
            start_idx = i
            trough_idx = i
            trough_val = dd_series[i]
        elif dd_series[i] < trough_val and in_drawdown:
            trough_idx = i
            trough_val = dd_series[i]
        elif dd_series[i] >= 0 and in_drawdown:
            in_drawdown = False
            periods.append(
                {
                    "start_idx": start_idx,
                    "trough_idx": trough_idx,
                    "end_idx": i,
                    "max_drawdown_pct": round(trough_val * 100, 4),
                    "duration_to_trough": trough_idx - start_idx,
                    "recovery_time": i - trough_idx,
                    "total_duration": i - start_idx,
                }
            )

    # Handle ongoing drawdown
    if in_drawdown:
        periods.append(
            {
                "start_idx": start_idx,
                "trough_idx": trough_idx,
                "end_idx": None,
                "max_drawdown_pct": round(trough_val * 100, 4),
                "duration_to_trough": trough_idx - start_idx,
                "recovery_time": None,
                "total_duration": len(vals) - start_idx,
            }
        )

    periods.sort(key=lambda x: x["max_drawdown_pct"])

    current_dd = float(dd_series[-1]) if len(dd_series) > 0 else 0.0
    avg_dd = float(np.mean([p["max_drawdown_pct"] for p in periods])) if periods else 0.0

    return {
        "max_drawdown": round(max_dd * 100, 4),
        "avg_drawdown": round(avg_dd, 4),
        "num_drawdowns": len(periods),
        "current_drawdown": round(current_dd * 100, 4),
        "drawdown_periods": periods[:20],  # top 20
    }
