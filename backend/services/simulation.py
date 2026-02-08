"""
Simulation service: Monte Carlo simulation, retirement planning,
and what-if scenario analysis.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import structlog

logger = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# Monte Carlo simulation
# ---------------------------------------------------------------------------


def monte_carlo(
    portfolio_value: float,
    annual_return: float,
    annual_vol: float,
    years: int = 30,
    simulations: int = 10000,
    monthly_contribution: float = 0.0,
    inflation_rate: float = 0.0,
    seed: int | None = None,
) -> dict[str, Any]:
    """
    Run a Monte Carlo simulation on portfolio value evolution.

    Uses geometric Brownian motion:
        S(t+dt) = S(t) * exp((mu - sigma^2/2)*dt + sigma*sqrt(dt)*Z)

    Args:
        portfolio_value: starting portfolio value
        annual_return: expected annual return (e.g. 0.10 for 10%)
        annual_vol: annual volatility (standard deviation, e.g. 0.18 for 18%)
        years: simulation horizon
        simulations: number of simulation paths
        monthly_contribution: additional monthly investment
        inflation_rate: annual inflation for real returns
        seed: random seed for reproducibility

    Returns:
        Percentile paths (10th, 25th, 50th, 75th, 90th) and summary statistics.
    """
    if seed is not None:
        rng = np.random.default_rng(seed)
    else:
        rng = np.random.default_rng()

    months = years * 12
    dt = 1 / 12  # monthly time step

    # Adjust for inflation if requested
    real_return = annual_return - inflation_rate
    mu = real_return
    sigma = annual_vol

    # Monthly drift and diffusion
    monthly_drift = (mu - 0.5 * sigma**2) * dt
    monthly_diffusion = sigma * np.sqrt(dt)

    # Generate random returns: shape (simulations, months)
    random_shocks = rng.standard_normal((simulations, months))

    # Build value paths
    paths = np.zeros((simulations, months + 1))
    paths[:, 0] = portfolio_value

    for t in range(months):
        growth = np.exp(monthly_drift + monthly_diffusion * random_shocks[:, t])
        paths[:, t + 1] = paths[:, t] * growth + monthly_contribution

    # Compute percentiles at each time step
    percentiles_list = [10, 25, 50, 75, 90]
    percentile_paths: dict[str, list[float]] = {}
    for p in percentiles_list:
        values = np.percentile(paths, p, axis=0)
        percentile_paths[f"p{p}"] = [round(float(v), 2) for v in values]

    # Final values
    final_values = paths[:, -1]
    mean_final = float(np.mean(final_values))
    median_final = float(np.median(final_values))

    # Probability of different outcomes
    prob_double = float(np.mean(final_values >= portfolio_value * 2)) * 100
    prob_loss = float(np.mean(final_values < portfolio_value)) * 100
    prob_above_target = None

    # Value at Risk (5th percentile)
    var_5 = float(np.percentile(final_values, 5))
    cvar_5 = float(np.mean(final_values[final_values <= var_5]))

    # Year-end snapshots for summary
    yearly_medians: list[dict[str, Any]] = []
    for y in range(years + 1):
        month_idx = y * 12
        if month_idx <= months:
            yearly_medians.append(
                {
                    "year": y,
                    "p10": round(float(np.percentile(paths[:, month_idx], 10)), 2),
                    "p25": round(float(np.percentile(paths[:, month_idx], 25)), 2),
                    "p50": round(float(np.percentile(paths[:, month_idx], 50)), 2),
                    "p75": round(float(np.percentile(paths[:, month_idx], 75)), 2),
                    "p90": round(float(np.percentile(paths[:, month_idx], 90)), 2),
                }
            )

    total_contributions = portfolio_value + monthly_contribution * months

    logger.info(
        "monte_carlo_complete",
        simulations=simulations,
        years=years,
        median_final=round(median_final, 2),
    )

    return {
        "parameters": {
            "initial_value": portfolio_value,
            "annual_return": annual_return,
            "annual_volatility": annual_vol,
            "years": years,
            "simulations": simulations,
            "monthly_contribution": monthly_contribution,
            "inflation_rate": inflation_rate,
        },
        "percentile_paths": percentile_paths,
        "yearly_summary": yearly_medians,
        "final_statistics": {
            "mean": round(mean_final, 2),
            "median": round(median_final, 2),
            "std": round(float(np.std(final_values)), 2),
            "min": round(float(np.min(final_values)), 2),
            "max": round(float(np.max(final_values)), 2),
            "p5": round(float(np.percentile(final_values, 5)), 2),
            "p10": round(float(np.percentile(final_values, 10)), 2),
            "p25": round(float(np.percentile(final_values, 25)), 2),
            "p75": round(float(np.percentile(final_values, 75)), 2),
            "p90": round(float(np.percentile(final_values, 90)), 2),
            "p95": round(float(np.percentile(final_values, 95)), 2),
        },
        "risk_metrics": {
            "prob_loss_pct": round(prob_loss, 2),
            "prob_double_pct": round(prob_double, 2),
            "value_at_risk_5pct": round(var_5, 2),
            "cvar_5pct": round(cvar_5, 2),
        },
        "total_contributions": round(total_contributions, 2),
    }


# ---------------------------------------------------------------------------
# Retirement calculator
# ---------------------------------------------------------------------------


def retirement_calc(
    current_value: float,
    monthly_contribution: float,
    retirement_years: int,
    withdrawal_rate: float = 0.04,
    return_rate: float = 0.08,
    vol: float = 0.15,
    inflation: float = 0.03,
    post_retirement_return: float = 0.05,
    post_retirement_years: int = 30,
    simulations: int = 5000,
    seed: int | None = None,
) -> dict[str, Any]:
    """
    Comprehensive retirement simulation.

    Phases:
    1. Accumulation: current_value grows with contributions and returns
    2. Distribution: withdrawal_rate applied annually, portfolio depletes

    Returns projections for both phases and probability of portfolio survival.
    """
    if seed is not None:
        rng = np.random.default_rng(seed)
    else:
        rng = np.random.default_rng()

    # Phase 1: Accumulation
    acc_months = retirement_years * 12
    dt = 1 / 12
    real_return = return_rate - inflation

    acc_monthly_drift = (real_return - 0.5 * vol**2) * dt
    acc_monthly_diffusion = vol * np.sqrt(dt)

    acc_paths = np.zeros((simulations, acc_months + 1))
    acc_paths[:, 0] = current_value

    acc_shocks = rng.standard_normal((simulations, acc_months))
    for t in range(acc_months):
        growth = np.exp(acc_monthly_drift + acc_monthly_diffusion * acc_shocks[:, t])
        acc_paths[:, t + 1] = acc_paths[:, t] * growth + monthly_contribution

    retirement_corpus = acc_paths[:, -1]

    # Phase 2: Distribution
    dist_months = post_retirement_years * 12
    dist_real_return = post_retirement_return - inflation

    dist_monthly_drift = (dist_real_return - 0.5 * (vol * 0.7)**2) * dt
    dist_monthly_diffusion = vol * 0.7 * np.sqrt(dt)

    dist_paths = np.zeros((simulations, dist_months + 1))
    dist_paths[:, 0] = retirement_corpus

    dist_shocks = rng.standard_normal((simulations, dist_months))

    # Monthly withdrawal (annual rate / 12, adjusted for inflation each year)
    monthly_withdrawal_base = retirement_corpus * withdrawal_rate / 12
    depleted_at: list[int | None] = [None] * simulations

    for t in range(dist_months):
        year = t // 12
        inflation_factor = (1 + inflation) ** year
        monthly_withdrawal = monthly_withdrawal_base * inflation_factor

        growth = np.exp(dist_monthly_drift + dist_monthly_diffusion * dist_shocks[:, t])
        dist_paths[:, t + 1] = np.maximum(
            dist_paths[:, t] * growth - monthly_withdrawal, 0
        )

        # Track depletion
        for s in range(simulations):
            if depleted_at[s] is None and dist_paths[s, t + 1] <= 0:
                depleted_at[s] = t

    # Survival analysis
    survived = sum(1 for d in depleted_at if d is None)
    survival_rate = survived / simulations * 100

    # Compute annual summary
    acc_yearly: list[dict[str, Any]] = []
    for y in range(retirement_years + 1):
        idx = y * 12
        if idx <= acc_months:
            acc_yearly.append(
                {
                    "year": y,
                    "phase": "accumulation",
                    "p10": round(float(np.percentile(acc_paths[:, idx], 10)), 2),
                    "p50": round(float(np.percentile(acc_paths[:, idx], 50)), 2),
                    "p90": round(float(np.percentile(acc_paths[:, idx], 90)), 2),
                }
            )

    dist_yearly: list[dict[str, Any]] = []
    for y in range(post_retirement_years + 1):
        idx = y * 12
        if idx <= dist_months:
            dist_yearly.append(
                {
                    "year": retirement_years + y,
                    "phase": "distribution",
                    "p10": round(float(np.percentile(dist_paths[:, idx], 10)), 2),
                    "p50": round(float(np.percentile(dist_paths[:, idx], 50)), 2),
                    "p90": round(float(np.percentile(dist_paths[:, idx], 90)), 2),
                }
            )

    total_contributions = current_value + monthly_contribution * acc_months
    median_corpus = float(np.median(retirement_corpus))
    initial_annual_withdrawal = median_corpus * withdrawal_rate

    return {
        "parameters": {
            "current_value": current_value,
            "monthly_contribution": monthly_contribution,
            "retirement_years": retirement_years,
            "withdrawal_rate": withdrawal_rate,
            "return_rate": return_rate,
            "volatility": vol,
            "inflation": inflation,
            "post_retirement_return": post_retirement_return,
            "post_retirement_years": post_retirement_years,
        },
        "accumulation": {
            "total_contributions": round(total_contributions, 2),
            "median_corpus": round(median_corpus, 2),
            "p10_corpus": round(float(np.percentile(retirement_corpus, 10)), 2),
            "p90_corpus": round(float(np.percentile(retirement_corpus, 90)), 2),
            "yearly": acc_yearly,
        },
        "distribution": {
            "initial_annual_withdrawal": round(initial_annual_withdrawal, 2),
            "initial_monthly_withdrawal": round(initial_annual_withdrawal / 12, 2),
            "survival_rate_pct": round(survival_rate, 2),
            "median_final_value": round(float(np.median(dist_paths[:, -1])), 2),
            "yearly": dist_yearly,
        },
        "recommendation": _retirement_recommendation(
            survival_rate, withdrawal_rate, median_corpus, current_value
        ),
    }


def _retirement_recommendation(
    survival_rate: float,
    withdrawal_rate: float,
    median_corpus: float,
    current_value: float,
) -> dict[str, Any]:
    """Generate retirement plan recommendations based on simulation results."""
    suggestions: list[str] = []

    if survival_rate < 80:
        suggestions.append(
            f"Portfolio survival rate is low ({survival_rate:.0f}%). "
            f"Consider reducing withdrawal rate below {withdrawal_rate*100:.1f}%."
        )
    if survival_rate < 90:
        safe_rate = withdrawal_rate * (survival_rate / 95)
        suggestions.append(
            f"For 95% survival probability, consider a withdrawal rate "
            f"of {safe_rate*100:.2f}%."
        )
    if survival_rate >= 95:
        suggestions.append(
            "Your retirement plan has a strong survival probability. "
            "You may be able to increase spending or retire earlier."
        )

    growth_multiple = median_corpus / current_value if current_value > 0 else 0
    suggestions.append(
        f"Expected corpus growth: {growth_multiple:.1f}x your current portfolio."
    )

    return {
        "survival_assessment": (
            "strong" if survival_rate >= 90
            else "moderate" if survival_rate >= 75
            else "at_risk"
        ),
        "suggestions": suggestions,
    }


# ---------------------------------------------------------------------------
# What-if scenario
# ---------------------------------------------------------------------------


def what_if_scenario(
    portfolio: list[dict[str, Any]],
    changes: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Compare portfolio metrics before and after hypothetical changes.

    portfolio: [{symbol, qty, buy_price, current_price, sector, weight, ...}]
    changes: list of change dicts:
        {action: "add"|"remove"|"modify", symbol: str, qty: float, price: float}

    Returns before/after comparison with impact analysis.
    """
    # Build "before" state
    before_holdings: dict[str, dict[str, Any]] = {}
    for h in portfolio:
        sym = h.get("symbol", "")
        before_holdings[sym] = {
            "symbol": sym,
            "qty": float(h.get("qty", 0)),
            "buy_price": float(h.get("buy_price", 0)),
            "current_price": float(h.get("current_price", 0)),
            "sector": h.get("sector", "Other"),
            "asset_class": h.get("asset_class", "equity"),
        }

    # Deep copy for "after" state
    after_holdings: dict[str, dict[str, Any]] = {
        k: dict(v) for k, v in before_holdings.items()
    }

    # Apply changes
    change_details: list[dict[str, Any]] = []
    for change in changes:
        action = change.get("action", "")
        sym = change.get("symbol", "")
        qty = float(change.get("qty", 0))
        price = float(change.get("price", 0))

        if action == "add":
            if sym in after_holdings:
                old_qty = after_holdings[sym]["qty"]
                old_bp = after_holdings[sym]["buy_price"]
                new_qty = old_qty + qty
                # Weighted average cost
                new_bp = (old_bp * old_qty + price * qty) / new_qty if new_qty > 0 else price
                after_holdings[sym]["qty"] = new_qty
                after_holdings[sym]["buy_price"] = new_bp
            else:
                after_holdings[sym] = {
                    "symbol": sym,
                    "qty": qty,
                    "buy_price": price,
                    "current_price": price,
                    "sector": change.get("sector", "Other"),
                    "asset_class": change.get("asset_class", "equity"),
                }

            change_details.append(
                {
                    "action": "add",
                    "symbol": sym,
                    "qty": qty,
                    "price": price,
                    "value": round(qty * price, 2),
                }
            )

        elif action == "remove":
            if sym in after_holdings:
                current_qty = after_holdings[sym]["qty"]
                remove_qty = min(qty, current_qty) if qty > 0 else current_qty
                after_holdings[sym]["qty"] -= remove_qty
                if after_holdings[sym]["qty"] <= 0:
                    del after_holdings[sym]

                change_details.append(
                    {
                        "action": "remove",
                        "symbol": sym,
                        "qty": remove_qty,
                        "price": after_holdings.get(sym, {}).get("current_price", price),
                        "value": round(
                            remove_qty * after_holdings.get(sym, {}).get("current_price", price),
                            2,
                        ),
                    }
                )

        elif action == "modify":
            if sym in after_holdings:
                if qty > 0:
                    after_holdings[sym]["qty"] = qty
                if price > 0:
                    after_holdings[sym]["current_price"] = price

                change_details.append(
                    {
                        "action": "modify",
                        "symbol": sym,
                        "new_qty": after_holdings[sym]["qty"],
                        "new_price": after_holdings[sym]["current_price"],
                    }
                )

    # Compute metrics for before and after
    before_metrics = _compute_portfolio_metrics(list(before_holdings.values()))
    after_metrics = _compute_portfolio_metrics(list(after_holdings.values()))

    # Impact
    impact = {
        "value_change": round(
            after_metrics["total_value"] - before_metrics["total_value"], 2
        ),
        "invested_change": round(
            after_metrics["total_invested"] - before_metrics["total_invested"], 2
        ),
        "holdings_change": after_metrics["num_holdings"] - before_metrics["num_holdings"],
        "diversification_change": round(
            after_metrics["sector_count"] - before_metrics["sector_count"], 0
        ),
        "concentration_change": round(
            after_metrics["max_weight"] - before_metrics["max_weight"], 2
        ),
    }

    return {
        "before": before_metrics,
        "after": after_metrics,
        "changes_applied": change_details,
        "impact": impact,
    }


def _compute_portfolio_metrics(
    holdings: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute summary metrics for a portfolio."""
    total_value = 0.0
    total_invested = 0.0
    sectors: set[str] = set()
    weights: list[float] = []

    for h in holdings:
        qty = float(h.get("qty", 0))
        cp = float(h.get("current_price", 0))
        bp = float(h.get("buy_price", 0))
        val = qty * cp
        inv = qty * bp
        total_value += val
        total_invested += inv
        sectors.add(h.get("sector", "Other"))

    # Compute weights
    for h in holdings:
        qty = float(h.get("qty", 0))
        cp = float(h.get("current_price", 0))
        w = (qty * cp / total_value * 100) if total_value > 0 else 0
        weights.append(w)

    gain = total_value - total_invested
    gain_pct = (gain / total_invested * 100) if total_invested > 0 else 0

    return {
        "total_value": round(total_value, 2),
        "total_invested": round(total_invested, 2),
        "gain_loss": round(gain, 2),
        "gain_pct": round(gain_pct, 2),
        "num_holdings": len(holdings),
        "sector_count": len(sectors),
        "sectors": sorted(sectors),
        "max_weight": round(max(weights), 2) if weights else 0.0,
        "min_weight": round(min(weights), 2) if weights else 0.0,
    }
