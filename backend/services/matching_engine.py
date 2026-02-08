"""
Matching engine: evaluates stocks and portfolios against screening frameworks.
Supports operators: <, >, <=, >=, ==, !=, between, in.
"""

from __future__ import annotations

import operator
from typing import Any

import structlog

logger = structlog.get_logger(__name__)

# ---------------------------------------------------------------------------
# Operator dispatch
# ---------------------------------------------------------------------------

_COMPARE_OPS: dict[str, Any] = {
    "<": operator.lt,
    ">": operator.gt,
    "<=": operator.le,
    ">=": operator.ge,
    "==": operator.eq,
    "!=": operator.ne,
}


def _evaluate_condition(
    actual_value: Any,
    op: str,
    target_value: Any,
) -> bool:
    """
    Evaluate a single condition. Returns True if condition passes.
    Handles None / missing values gracefully.
    """
    if actual_value is None:
        return False

    try:
        if op in _COMPARE_OPS:
            return _COMPARE_OPS[op](float(actual_value), float(target_value))

        if op == "between":
            if not isinstance(target_value, (list, tuple)) or len(target_value) != 2:
                return False
            low, high = float(target_value[0]), float(target_value[1])
            return low <= float(actual_value) <= high

        if op == "in":
            if not isinstance(target_value, (list, tuple)):
                return False
            # Support both numeric and string comparisons
            str_val = str(actual_value).lower()
            return any(
                str(tv).lower() == str_val or _safe_float_eq(actual_value, tv)
                for tv in target_value
            )

    except (TypeError, ValueError) as exc:
        logger.warning(
            "condition_eval_error",
            actual=actual_value,
            op=op,
            target=target_value,
            error=str(exc),
        )
        return False

    return False


def _safe_float_eq(a: Any, b: Any) -> bool:
    """Try to compare two values as floats."""
    try:
        return float(a) == float(b)
    except (TypeError, ValueError):
        return False


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def evaluate_stock(
    stock_metrics: dict[str, Any],
    framework_rules: list[dict[str, Any]],
    logic: str = "AND",
) -> dict[str, Any]:
    """
    Evaluate a single stock against a set of framework rules.

    Args:
        stock_metrics: dict with metric values (e.g. pe_ratio, roe, etc.)
        framework_rules: list of rule dicts [{"metric": ..., "op": ..., "val": ...}]
        logic: "AND" (all must pass) or "OR" (any can pass)

    Returns:
        {
            "symbol": str,
            "matched": bool,
            "passed": [rule_detail, ...],
            "failed": [rule_detail, ...],
            "score": float (0.0 - 1.0),
            "total_rules": int,
        }
    """
    symbol = stock_metrics.get("symbol", "UNKNOWN")
    passed: list[dict[str, Any]] = []
    failed: list[dict[str, Any]] = []

    for rule in framework_rules:
        metric = rule.get("metric", "")
        op = rule.get("op", "")
        val = rule.get("val")

        actual = stock_metrics.get(metric)

        result = _evaluate_condition(actual, op, val)

        detail = {
            "metric": metric,
            "op": op,
            "target": val,
            "actual": actual,
            "passed": result,
        }

        if result:
            passed.append(detail)
        else:
            failed.append(detail)

    total = len(framework_rules)
    score = len(passed) / total if total > 0 else 0.0

    logic_upper = logic.upper()
    if logic_upper == "AND":
        matched = len(failed) == 0 and total > 0
    elif logic_upper == "OR":
        matched = len(passed) > 0
    else:
        matched = len(failed) == 0 and total > 0

    return {
        "symbol": symbol,
        "matched": matched,
        "passed": passed,
        "failed": failed,
        "score": round(score, 4),
        "total_rules": total,
        "passed_count": len(passed),
        "failed_count": len(failed),
        "logic": logic_upper,
    }


def evaluate_portfolio(
    holdings_metrics: list[dict[str, Any]],
    frameworks: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Evaluate an entire portfolio against one or more frameworks.

    Args:
        holdings_metrics: list of stock_metrics dicts (one per holding)
        frameworks: list of framework dicts, each having:
            {
                "id": int,
                "name": str,
                "rules": [...],
                "logic": "AND"|"OR",
            }

    Returns:
        list of result dicts, one per holding, each containing:
            {
                "symbol": str,
                "frameworks": [
                    {
                        "framework_id": int,
                        "framework_name": str,
                        "matched": bool,
                        "score": float,
                        "passed": [...],
                        "failed": [...],
                    },
                    ...
                ],
                "best_score": float,
                "any_matched": bool,
                "all_matched": bool,
            }
    """
    results: list[dict[str, Any]] = []

    for metrics in holdings_metrics:
        symbol = metrics.get("symbol", "UNKNOWN")
        fw_results: list[dict[str, Any]] = []

        for fw in frameworks:
            rules = fw.get("rules", [])
            logic = fw.get("logic", "AND")
            evaluation = evaluate_stock(metrics, rules, logic)

            fw_results.append(
                {
                    "framework_id": fw.get("id"),
                    "framework_name": fw.get("name", ""),
                    "matched": evaluation["matched"],
                    "score": evaluation["score"],
                    "passed": evaluation["passed"],
                    "failed": evaluation["failed"],
                    "passed_count": evaluation["passed_count"],
                    "failed_count": evaluation["failed_count"],
                }
            )

        scores = [f["score"] for f in fw_results]
        matched_flags = [f["matched"] for f in fw_results]

        results.append(
            {
                "symbol": symbol,
                "frameworks": fw_results,
                "best_score": max(scores) if scores else 0.0,
                "avg_score": round(sum(scores) / len(scores), 4) if scores else 0.0,
                "any_matched": any(matched_flags),
                "all_matched": all(matched_flags) if matched_flags else False,
            }
        )

    # Sort by best score descending
    results.sort(key=lambda x: x["best_score"], reverse=True)

    logger.info(
        "portfolio_evaluated",
        holdings=len(holdings_metrics),
        frameworks=len(frameworks),
        matched=sum(1 for r in results if r["any_matched"]),
    )

    return results


def rank_stocks(
    stocks_metrics: list[dict[str, Any]],
    framework_rules: list[dict[str, Any]],
    logic: str = "AND",
    top_n: int | None = None,
) -> list[dict[str, Any]]:
    """
    Rank a list of stocks by their framework score.
    Optionally limit to top_n results.
    """
    evaluations = []
    for metrics in stocks_metrics:
        result = evaluate_stock(metrics, framework_rules, logic)
        evaluations.append(result)

    evaluations.sort(key=lambda x: x["score"], reverse=True)

    if top_n is not None:
        evaluations = evaluations[:top_n]

    return evaluations
