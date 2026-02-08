"""
ETF analytics service: decompose ETF holdings, compute overlap matrix,
and calculate diversification score.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

import numpy as np
import structlog
import yfinance as yf

logger = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# ETF decomposition
# ---------------------------------------------------------------------------


async def decompose_etf(symbol: str) -> list[dict[str, Any]]:
    """
    Retrieve the underlying holdings of an ETF.
    Uses yfinance to get institutional holders / major holders as a proxy,
    and attempts to pull top holdings from fund data.

    Returns list of {symbol, name, weight, sector, asset_type}.
    """
    try:
        ticker = yf.Ticker(symbol)

        # Try to get fund holdings directly
        holdings: list[dict[str, Any]] = []

        # yfinance provides fund_top_holdings for some ETFs
        try:
            info = ticker.info
            fund_holdings = getattr(ticker, "major_holders", None)
            inst_holders = getattr(ticker, "institutional_holders", None)

            # Try get_holdings or similar
            top_holdings_df = getattr(ticker, "funds_data", None)
            if top_holdings_df is not None and hasattr(top_holdings_df, "top_holdings"):
                top = top_holdings_df.top_holdings
                if top is not None and not top.empty:
                    for idx, row in top.iterrows():
                        holdings.append(
                            {
                                "symbol": str(idx),
                                "name": str(row.get("Name", idx)),
                                "weight": round(float(row.get("% Assets", 0)) * 100, 2)
                                if float(row.get("% Assets", 0)) < 1
                                else round(float(row.get("% Assets", 0)), 2),
                                "sector": "",
                                "asset_type": "equity",
                            }
                        )
        except Exception:
            pass

        # Fallback: build from institutional holders
        if not holdings:
            try:
                inst = ticker.institutional_holders
                if inst is not None and not inst.empty:
                    total_shares = float(info.get("sharesOutstanding", 1) or 1)
                    for _, row in inst.iterrows():
                        pct = float(row.get("pctHeld", row.get("% Out", 0)) or 0)
                        holdings.append(
                            {
                                "symbol": "",
                                "name": str(row.get("Holder", "")),
                                "weight": round(pct * 100, 4),
                                "sector": "",
                                "asset_type": "institutional_holder",
                            }
                        )
            except Exception:
                pass

        # If we still have nothing, try to extract from fund profile
        if not holdings:
            sector_weights = info.get("sectorWeightings", [])
            if sector_weights:
                for sw in sector_weights:
                    if isinstance(sw, dict):
                        for sector, weight in sw.items():
                            holdings.append(
                                {
                                    "symbol": "",
                                    "name": sector,
                                    "weight": round(float(weight) * 100, 2),
                                    "sector": sector,
                                    "asset_type": "sector_allocation",
                                }
                            )

        # Sort by weight descending
        holdings.sort(key=lambda x: x.get("weight", 0), reverse=True)

        logger.info("etf_decomposed", symbol=symbol, holdings_count=len(holdings))
        return holdings

    except Exception as exc:
        logger.error("etf_decompose_error", symbol=symbol, error=str(exc))
        return []


# ---------------------------------------------------------------------------
# Overlap matrix
# ---------------------------------------------------------------------------


def overlap_matrix(
    etf_holdings: dict[str, list[dict[str, Any]]],
) -> dict[str, Any]:
    """
    Compute pairwise overlap between multiple ETFs.

    etf_holdings: {etf_symbol: [holding_dicts]} where each holding has 'symbol' and 'weight'.

    Returns:
        {
            "matrix": {etf_a: {etf_b: overlap_pct, ...}, ...},
            "details": {pair: {common_symbols: [...], overlap_pct: float}},
            "most_overlapping": (etf_a, etf_b, pct),
            "least_overlapping": (etf_a, etf_b, pct),
        }
    """
    etf_symbols = list(etf_holdings.keys())
    n = len(etf_symbols)

    # Build symbol sets with weights
    symbol_sets: dict[str, dict[str, float]] = {}
    for etf, holds in etf_holdings.items():
        symbol_sets[etf] = {}
        for h in holds:
            sym = h.get("symbol", h.get("name", ""))
            if sym:
                symbol_sets[etf][sym] = float(h.get("weight", 0))

    matrix: dict[str, dict[str, float]] = {}
    details: dict[str, dict[str, Any]] = {}
    max_overlap = ("", "", 0.0)
    min_overlap = ("", "", 100.0)

    for i, etf_a in enumerate(etf_symbols):
        matrix[etf_a] = {}
        for j, etf_b in enumerate(etf_symbols):
            if i == j:
                matrix[etf_a][etf_b] = 100.0
                continue

            set_a = set(symbol_sets[etf_a].keys())
            set_b = set(symbol_sets[etf_b].keys())
            common = set_a & set_b

            if not set_a and not set_b:
                overlap_pct = 0.0
            else:
                # Weight-based overlap: sum of min weights for common holdings
                weight_overlap = sum(
                    min(symbol_sets[etf_a].get(s, 0), symbol_sets[etf_b].get(s, 0))
                    for s in common
                )
                total_weight = max(
                    sum(symbol_sets[etf_a].values()),
                    sum(symbol_sets[etf_b].values()),
                    1.0,
                )
                overlap_pct = (weight_overlap / total_weight) * 100

                # Fallback to count-based if weights are all zero
                if overlap_pct == 0 and common:
                    union = set_a | set_b
                    overlap_pct = (len(common) / len(union)) * 100 if union else 0

            matrix[etf_a][etf_b] = round(overlap_pct, 2)

            pair_key = f"{etf_a}|{etf_b}"
            reverse_key = f"{etf_b}|{etf_a}"
            if reverse_key not in details:
                details[pair_key] = {
                    "common_symbols": sorted(common),
                    "common_count": len(common),
                    "overlap_pct": round(overlap_pct, 2),
                    "etf_a_total": len(set_a),
                    "etf_b_total": len(set_b),
                }

            if i < j:
                if overlap_pct > max_overlap[2]:
                    max_overlap = (etf_a, etf_b, round(overlap_pct, 2))
                if overlap_pct < min_overlap[2]:
                    min_overlap = (etf_a, etf_b, round(overlap_pct, 2))

    return {
        "matrix": matrix,
        "details": details,
        "most_overlapping": {
            "pair": [max_overlap[0], max_overlap[1]],
            "overlap_pct": max_overlap[2],
        },
        "least_overlapping": {
            "pair": [min_overlap[0], min_overlap[1]],
            "overlap_pct": min_overlap[2],
        },
    }


# ---------------------------------------------------------------------------
# Diversification score
# ---------------------------------------------------------------------------


def diversification_score(
    all_holdings: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Calculate a diversification score (0-100) based on multiple dimensions:
    - Number of unique holdings
    - Sector concentration (Herfindahl-Hirschman Index)
    - Geographic diversification
    - Asset class mix
    - Single-stock concentration

    Each holding: {symbol, weight (pct), sector, geography, asset_class}

    Returns:
        {
            "overall_score": int,
            "breakdown": {component: score, ...},
            "issues": [warning strings],
            "recommendations": [suggestion strings],
        }
    """
    if not all_holdings:
        return {
            "overall_score": 0,
            "breakdown": {},
            "issues": ["No holdings to analyze"],
            "recommendations": ["Add holdings to your portfolio"],
        }

    issues: list[str] = []
    recommendations: list[str] = []

    # --- Count score (0-20 points) ---
    unique_symbols = len({h.get("symbol", "") for h in all_holdings if h.get("symbol")})
    if unique_symbols >= 30:
        count_score = 20
    elif unique_symbols >= 20:
        count_score = 16
    elif unique_symbols >= 10:
        count_score = 12
    elif unique_symbols >= 5:
        count_score = 8
    else:
        count_score = 4
        issues.append(f"Only {unique_symbols} unique holdings - very concentrated")
        recommendations.append("Consider adding more holdings for better diversification")

    # --- Sector concentration (0-25 points) ---
    sector_weights: dict[str, float] = {}
    for h in all_holdings:
        sector = h.get("sector", "Unknown")
        weight = float(h.get("weight", 0))
        sector_weights[sector] = sector_weights.get(sector, 0) + weight

    # Normalize weights
    total_weight = sum(sector_weights.values())
    if total_weight > 0:
        sector_shares = [w / total_weight for w in sector_weights.values()]
    else:
        sector_shares = [1.0 / max(len(sector_weights), 1)] * max(len(sector_weights), 1)

    hhi = sum(s ** 2 for s in sector_shares)
    # HHI ranges from 1/n (perfectly diversified) to 1 (single sector)
    # Score: lower HHI is better
    n_sectors = len(sector_weights)
    min_hhi = 1 / max(n_sectors, 1)
    sector_score = int(25 * (1 - (hhi - min_hhi) / (1 - min_hhi))) if n_sectors > 1 else 0

    if hhi > 0.25:
        dominant_sector = max(sector_weights, key=sector_weights.get)  # type: ignore[arg-type]
        issues.append(
            f"High sector concentration: {dominant_sector} "
            f"({sector_weights[dominant_sector]:.1f}%)"
        )
        recommendations.append("Reduce exposure to concentrated sectors")

    # --- Geographic diversification (0-20 points) ---
    geo_weights: dict[str, float] = {}
    for h in all_holdings:
        geo = h.get("geography", h.get("market", "Unknown"))
        weight = float(h.get("weight", 0))
        geo_weights[geo] = geo_weights.get(geo, 0) + weight

    n_geo = len(geo_weights)
    if n_geo >= 5:
        geo_score = 20
    elif n_geo >= 3:
        geo_score = 15
    elif n_geo >= 2:
        geo_score = 10
    else:
        geo_score = 5
        issues.append("Portfolio concentrated in single geography")
        recommendations.append("Consider international diversification")

    # --- Asset class mix (0-20 points) ---
    class_weights: dict[str, float] = {}
    for h in all_holdings:
        ac = h.get("asset_class", "equity")
        weight = float(h.get("weight", 0))
        class_weights[ac] = class_weights.get(ac, 0) + weight

    n_classes = len(class_weights)
    if n_classes >= 4:
        class_score = 20
    elif n_classes >= 3:
        class_score = 15
    elif n_classes >= 2:
        class_score = 10
    else:
        class_score = 5
        issues.append("Portfolio limited to single asset class")
        recommendations.append("Add bonds, REITs, or commodities for diversification")

    # --- Single-stock concentration (0-15 points) ---
    holding_weights = [float(h.get("weight", 0)) for h in all_holdings]
    if holding_weights:
        max_weight = max(holding_weights)
        if total_weight > 0:
            max_pct = max_weight / total_weight * 100
        else:
            max_pct = 0

        if max_pct <= 5:
            concentration_score = 15
        elif max_pct <= 10:
            concentration_score = 12
        elif max_pct <= 20:
            concentration_score = 8
        elif max_pct <= 30:
            concentration_score = 4
        else:
            concentration_score = 0
            top_holding = next(
                (h.get("symbol", "?") for h in all_holdings
                 if float(h.get("weight", 0)) == max_weight),
                "?",
            )
            issues.append(
                f"Single holding {top_holding} is {max_pct:.1f}% of portfolio"
            )
            recommendations.append("Reduce position size in concentrated holdings")
    else:
        concentration_score = 0

    overall = count_score + sector_score + geo_score + class_score + concentration_score
    overall = min(100, max(0, overall))

    return {
        "overall_score": overall,
        "grade": _score_grade(overall),
        "breakdown": {
            "holdings_count": count_score,
            "sector_diversification": sector_score,
            "geographic_diversification": geo_score,
            "asset_class_mix": class_score,
            "concentration_risk": concentration_score,
        },
        "max_scores": {
            "holdings_count": 20,
            "sector_diversification": 25,
            "geographic_diversification": 20,
            "asset_class_mix": 20,
            "concentration_risk": 15,
        },
        "issues": issues,
        "recommendations": recommendations,
        "stats": {
            "unique_holdings": unique_symbols,
            "sectors": n_sectors,
            "geographies": n_geo,
            "asset_classes": n_classes,
            "hhi": round(hhi, 4),
        },
    }


def _score_grade(score: int) -> str:
    """Convert numeric score to letter grade."""
    if score >= 85:
        return "A"
    elif score >= 70:
        return "B"
    elif score >= 55:
        return "C"
    elif score >= 40:
        return "D"
    else:
        return "F"
