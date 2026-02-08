"""
Rebalancing service: allocation analysis, drift computation,
trade generation, and tax-aware rebalancing.
"""

from __future__ import annotations

from typing import Any

import structlog

logger = structlog.get_logger(__name__)

# ---------------------------------------------------------------------------
# Drift colour thresholds
# ---------------------------------------------------------------------------

_DRIFT_THRESHOLDS = {
    "green": 2.0,    # < 2% drift
    "yellow": 5.0,   # 2-5% drift
    "red": float("inf"),  # > 5% drift
}


# ---------------------------------------------------------------------------
# Current allocation
# ---------------------------------------------------------------------------


def get_current_allocation(
    holdings: list[dict[str, Any]],
) -> dict[str, dict[str, float]]:
    """
    Compute current portfolio allocation broken down by asset_class,
    sector, and geography.

    Each holding: {symbol, qty, current_price, asset_class, sector, geography}

    Returns:
        {
            "by_asset_class": {"equity": 60.0, "bond": 30.0, ...},
            "by_sector": {"Technology": 25.0, ...},
            "by_geography": {"US": 70.0, "IN": 30.0, ...},
            "by_holding": {"AAPL": 15.0, ...},
            "total_value": 100000.0,
        }
    """
    total_value = 0.0
    asset_class_map: dict[str, float] = {}
    sector_map: dict[str, float] = {}
    geography_map: dict[str, float] = {}
    holding_map: dict[str, float] = {}

    for h in holdings:
        qty = float(h.get("qty", 0))
        price = float(h.get("current_price", 0))
        value = qty * price
        total_value += value

        symbol = h.get("symbol", "UNKNOWN")
        asset_class = h.get("asset_class", "equity").lower()
        sector = h.get("sector", "Other")
        geography = h.get("geography", h.get("market", "Other"))

        asset_class_map[asset_class] = asset_class_map.get(asset_class, 0) + value
        sector_map[sector] = sector_map.get(sector, 0) + value
        geography_map[geography] = geography_map.get(geography, 0) + value
        holding_map[symbol] = holding_map.get(symbol, 0) + value

    def _to_pct(m: dict[str, float]) -> dict[str, float]:
        if total_value == 0:
            return {k: 0.0 for k in m}
        return {k: round(v / total_value * 100, 2) for k, v in m.items()}

    return {
        "by_asset_class": _to_pct(asset_class_map),
        "by_sector": _to_pct(sector_map),
        "by_geography": _to_pct(geography_map),
        "by_holding": _to_pct(holding_map),
        "total_value": round(total_value, 2),
    }


# ---------------------------------------------------------------------------
# Drift computation
# ---------------------------------------------------------------------------


def compute_drift(
    current: dict[str, float],
    target: dict[str, float],
) -> dict[str, dict[str, Any]]:
    """
    Compute the drift between current and target allocation percentages.

    current: {"equity": 65.0, "bond": 25.0, "cash": 10.0}
    target:  {"equity": 60.0, "bond": 30.0, "cash": 10.0}

    Returns dict mapping each asset to:
        {current_pct, target_pct, drift_pct, abs_drift, color, action}
    """
    all_keys = set(list(current.keys()) + list(target.keys()))
    result: dict[str, dict[str, Any]] = {}

    for key in sorted(all_keys):
        cur = current.get(key, 0.0)
        tgt = target.get(key, 0.0)
        drift = cur - tgt
        abs_drift = abs(drift)

        if abs_drift <= _DRIFT_THRESHOLDS["green"]:
            color = "green"
        elif abs_drift <= _DRIFT_THRESHOLDS["yellow"]:
            color = "yellow"
        else:
            color = "red"

        if drift > 0.5:
            action = "reduce"
        elif drift < -0.5:
            action = "increase"
        else:
            action = "hold"

        result[key] = {
            "current_pct": round(cur, 2),
            "target_pct": round(tgt, 2),
            "drift_pct": round(drift, 2),
            "abs_drift": round(abs_drift, 2),
            "color": color,
            "action": action,
        }

    return result


# ---------------------------------------------------------------------------
# Trade generation
# ---------------------------------------------------------------------------


def generate_trades(
    holdings: list[dict[str, Any]],
    target_model: dict[str, float],
    total_value: float | None = None,
    min_trade_value: float = 100.0,
) -> list[dict[str, Any]]:
    """
    Generate a list of buy/sell trades to rebalance the portfolio
    toward the target model.

    holdings: [{symbol, qty, current_price, asset_class, sector}]
    target_model: {symbol_or_class: target_pct, ...}
        Can be keyed by symbol or asset_class.
    total_value: override total portfolio value (default: computed from holdings).
    min_trade_value: minimum trade value to include.

    Returns list of trade dicts:
        {symbol, action, qty, current_price, trade_value, from_pct, to_pct}
    """
    # Build current value map
    current_values: dict[str, float] = {}
    current_prices: dict[str, float] = {}
    total = 0.0

    for h in holdings:
        sym = h.get("symbol", "")
        qty = float(h.get("qty", 0))
        price = float(h.get("current_price", 0))
        val = qty * price
        current_values[sym] = current_values.get(sym, 0) + val
        current_prices[sym] = price
        total += val

    portfolio_total = total_value if total_value else total
    if portfolio_total <= 0:
        return []

    # Determine if targets are by symbol or by class
    # If target keys match holding symbols, use symbol-level rebalancing
    target_is_symbol = any(k in current_values for k in target_model)

    if target_is_symbol:
        return _generate_symbol_trades(
            current_values, current_prices, target_model, portfolio_total, min_trade_value
        )
    else:
        return _generate_class_trades(
            holdings, target_model, portfolio_total, min_trade_value
        )


def _generate_symbol_trades(
    current_values: dict[str, float],
    current_prices: dict[str, float],
    target_model: dict[str, float],
    portfolio_total: float,
    min_trade_value: float,
) -> list[dict[str, Any]]:
    """Generate trades for symbol-level rebalancing."""
    trades: list[dict[str, Any]] = []
    all_symbols = set(list(current_values.keys()) + list(target_model.keys()))

    for sym in sorted(all_symbols):
        current_val = current_values.get(sym, 0)
        price = current_prices.get(sym, 0)
        target_pct = target_model.get(sym, 0)
        current_pct = (current_val / portfolio_total * 100) if portfolio_total > 0 else 0

        target_val = portfolio_total * target_pct / 100
        diff_val = target_val - current_val

        if abs(diff_val) < min_trade_value:
            continue

        if price <= 0:
            continue

        trade_qty = abs(diff_val) / price
        action = "buy" if diff_val > 0 else "sell"

        trades.append(
            {
                "symbol": sym,
                "action": action,
                "qty": round(trade_qty, 4),
                "current_price": round(price, 2),
                "trade_value": round(abs(diff_val), 2),
                "from_pct": round(current_pct, 2),
                "to_pct": round(target_pct, 2),
                "drift": round(current_pct - target_pct, 2),
            }
        )

    trades.sort(key=lambda t: t["trade_value"], reverse=True)
    return trades


def _generate_class_trades(
    holdings: list[dict[str, Any]],
    target_model: dict[str, float],
    portfolio_total: float,
    min_trade_value: float,
) -> list[dict[str, Any]]:
    """Generate trades for asset-class-level rebalancing."""
    # Group holdings by asset_class
    class_holdings: dict[str, list[dict[str, Any]]] = {}
    class_values: dict[str, float] = {}

    for h in holdings:
        ac = h.get("asset_class", "equity").lower()
        qty = float(h.get("qty", 0))
        price = float(h.get("current_price", 0))
        val = qty * price

        if ac not in class_holdings:
            class_holdings[ac] = []
            class_values[ac] = 0.0
        class_holdings[ac].append(h)
        class_values[ac] += val

    trades: list[dict[str, Any]] = []

    for ac, target_pct in target_model.items():
        ac_lower = ac.lower()
        current_val = class_values.get(ac_lower, 0)
        current_pct = (current_val / portfolio_total * 100) if portfolio_total > 0 else 0
        target_val = portfolio_total * target_pct / 100
        diff_val = target_val - current_val

        if abs(diff_val) < min_trade_value:
            continue

        # For sells, pick from holdings proportionally
        ac_holds = class_holdings.get(ac_lower, [])
        if diff_val < 0 and ac_holds:
            # Sell proportionally
            for h in ac_holds:
                sym = h.get("symbol", "")
                qty = float(h.get("qty", 0))
                price = float(h.get("current_price", 0))
                holding_val = qty * price
                if holding_val <= 0 or current_val <= 0:
                    continue
                proportion = holding_val / current_val
                sell_val = abs(diff_val) * proportion
                sell_qty = sell_val / price if price > 0 else 0

                if sell_val >= min_trade_value:
                    trades.append(
                        {
                            "symbol": sym,
                            "action": "sell",
                            "qty": round(sell_qty, 4),
                            "current_price": round(price, 2),
                            "trade_value": round(sell_val, 2),
                            "asset_class": ac_lower,
                            "from_pct": round(current_pct, 2),
                            "to_pct": round(target_pct, 2),
                        }
                    )
        elif diff_val > 0:
            # Buy — suggest adding to the asset class
            trades.append(
                {
                    "symbol": f"[{ac}]",
                    "action": "buy",
                    "qty": 0,
                    "current_price": 0,
                    "trade_value": round(diff_val, 2),
                    "asset_class": ac_lower,
                    "from_pct": round(current_pct, 2),
                    "to_pct": round(target_pct, 2),
                    "note": f"Allocate {round(diff_val, 2)} to {ac} assets",
                }
            )

    trades.sort(key=lambda t: t["trade_value"], reverse=True)
    return trades


# ---------------------------------------------------------------------------
# Tax-aware rebalancing
# ---------------------------------------------------------------------------


def tax_aware_rebalance(
    holdings: list[dict[str, Any]],
    target: dict[str, float],
    tax_lots: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """
    Generate rebalancing trades that minimize tax impact by
    preferring to sell lots with unrealized losses first.

    holdings: [{symbol, qty, current_price, buy_price, buy_date, asset_class}]
    target: target allocation percentages by symbol or class.
    tax_lots: optional explicit tax lots [{symbol, qty, buy_price, buy_date}].
              If None, treats each holding as a single lot.

    Returns trades with tax-lot info attached.
    """
    # Build lots per symbol
    lots_map: dict[str, list[dict[str, Any]]] = {}

    if tax_lots:
        for lot in tax_lots:
            sym = lot.get("symbol", "")
            if sym not in lots_map:
                lots_map[sym] = []
            lots_map[sym].append(lot)
    else:
        for h in holdings:
            sym = h.get("symbol", "")
            if sym not in lots_map:
                lots_map[sym] = []
            lots_map[sym].append(h)

    # Sort lots by gain (sell losses first — ascending gain)
    for sym in lots_map:
        lots_map[sym].sort(
            key=lambda lot: (
                float(lot.get("current_price", lot.get("buy_price", 0)))
                - float(lot.get("buy_price", 0))
            )
        )

    # Generate baseline trades
    base_trades = generate_trades(holdings, target)

    # Apply tax-lot ordering to sell trades
    tax_trades: list[dict[str, Any]] = []

    for trade in base_trades:
        if trade["action"] == "buy":
            tax_trades.append(trade)
            continue

        sym = trade["symbol"]
        remaining_qty = trade["qty"]
        lots = lots_map.get(sym, [])

        for lot in lots:
            if remaining_qty <= 0:
                break

            lot_qty = float(lot.get("qty", 0))
            lot_buy_price = float(lot.get("buy_price", 0))
            current_price = trade.get("current_price", 0)

            sell_qty = min(remaining_qty, lot_qty)
            gain_per_unit = current_price - lot_buy_price
            total_gain = gain_per_unit * sell_qty
            is_loss = total_gain < 0

            tax_trades.append(
                {
                    "symbol": sym,
                    "action": "sell",
                    "qty": round(sell_qty, 4),
                    "current_price": round(current_price, 2),
                    "trade_value": round(sell_qty * current_price, 2),
                    "lot_buy_price": round(lot_buy_price, 2),
                    "lot_buy_date": lot.get("buy_date"),
                    "gain_per_unit": round(gain_per_unit, 2),
                    "total_gain": round(total_gain, 2),
                    "is_loss": is_loss,
                    "tax_priority": "high" if is_loss else "low",
                    "from_pct": trade.get("from_pct", 0),
                    "to_pct": trade.get("to_pct", 0),
                }
            )

            remaining_qty -= sell_qty

    # Sort: sell losses first (most negative gain first)
    sells = [t for t in tax_trades if t["action"] == "sell"]
    buys = [t for t in tax_trades if t["action"] == "buy"]

    sells.sort(key=lambda t: t.get("total_gain", 0))

    total_realized_gains = sum(t.get("total_gain", 0) for t in sells)
    total_realized_losses = sum(
        t.get("total_gain", 0) for t in sells if t.get("is_loss")
    )

    logger.info(
        "tax_aware_rebalance",
        sell_trades=len(sells),
        buy_trades=len(buys),
        realized_gains=round(total_realized_gains, 2),
        harvested_losses=round(abs(total_realized_losses), 2),
    )

    return sells + buys
