"""
AI monitoring service: scheduled monitoring, change detection,
and AI-generated explanations via Groq API.
"""

from __future__ import annotations

import os
from datetime import datetime
from typing import Any, Callable, Coroutine

import httpx
import structlog
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

logger = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# Default thresholds
# ---------------------------------------------------------------------------

DEFAULT_THRESHOLDS: dict[str, float] = {
    "price_change_pct": 5.0,       # 5% price move
    "volume_spike_pct": 200.0,     # 2x normal volume
    "pe_change_pct": 15.0,         # PE moved 15%
    "rsi_overbought": 70.0,
    "rsi_oversold": 30.0,
    "sma_cross": 0.0,             # any crossover triggers
    "dividend_change_pct": 10.0,
    "beta_change": 0.3,
    "de_ratio_change": 20.0,
}


# ---------------------------------------------------------------------------
# MonitoringScheduler
# ---------------------------------------------------------------------------


class MonitoringScheduler:
    """Wraps APScheduler for scheduling monitoring tasks."""

    def __init__(self) -> None:
        self._scheduler = AsyncIOScheduler()
        self._jobs: dict[str, str] = {}  # name -> job_id

    def start(self) -> None:
        if not self._scheduler.running:
            self._scheduler.start()
            logger.info("monitoring_scheduler_started")

    def shutdown(self, wait: bool = True) -> None:
        if self._scheduler.running:
            self._scheduler.shutdown(wait=wait)
            logger.info("monitoring_scheduler_stopped")

    def schedule_daily(
        self,
        func: Callable[..., Coroutine[Any, Any, Any]],
        hour: int = 6,
        minute: int = 0,
        name: str | None = None,
        **kwargs: Any,
    ) -> str:
        """Schedule an async function to run daily at the specified hour."""
        job_name = name or func.__name__
        trigger = CronTrigger(hour=hour, minute=minute)
        job = self._scheduler.add_job(
            func,
            trigger=trigger,
            id=job_name,
            replace_existing=True,
            kwargs=kwargs,
        )
        self._jobs[job_name] = job.id
        logger.info("job_scheduled", name=job_name, hour=hour, minute=minute)
        return job.id

    def schedule_interval(
        self,
        func: Callable[..., Coroutine[Any, Any, Any]],
        minutes: int = 60,
        name: str | None = None,
        **kwargs: Any,
    ) -> str:
        """Schedule an async function at a fixed interval."""
        job_name = name or func.__name__
        job = self._scheduler.add_job(
            func,
            "interval",
            minutes=minutes,
            id=job_name,
            replace_existing=True,
            kwargs=kwargs,
        )
        self._jobs[job_name] = job.id
        logger.info("job_scheduled_interval", name=job_name, minutes=minutes)
        return job.id

    def remove_job(self, name: str) -> bool:
        job_id = self._jobs.pop(name, None)
        if job_id:
            try:
                self._scheduler.remove_job(job_id)
                logger.info("job_removed", name=name)
                return True
            except Exception:
                return False
        return False

    def list_jobs(self) -> list[dict[str, Any]]:
        jobs = []
        for job in self._scheduler.get_jobs():
            jobs.append(
                {
                    "id": job.id,
                    "name": job.name,
                    "next_run": str(job.next_run_time) if job.next_run_time else None,
                    "trigger": str(job.trigger),
                }
            )
        return jobs


# ---------------------------------------------------------------------------
# Change detection
# ---------------------------------------------------------------------------


async def detect_changes(
    old_data: dict[str, Any],
    new_data: dict[str, Any],
    thresholds: dict[str, float] | None = None,
) -> list[dict[str, Any]]:
    """
    Detect significant changes between two snapshots of stock/portfolio data.

    old_data / new_data: dicts keyed by symbol, each containing metric values.
    thresholds: override default thresholds.

    Returns list of change dicts with:
        symbol, metric, old_value, new_value, change_pct, severity, direction
    """
    th = {**DEFAULT_THRESHOLDS, **(thresholds or {})}
    changes: list[dict[str, Any]] = []

    all_symbols = set(list(old_data.keys()) + list(new_data.keys()))

    for symbol in all_symbols:
        old_metrics = old_data.get(symbol, {})
        new_metrics = new_data.get(symbol, {})

        if not old_metrics or not new_metrics:
            if not old_metrics and new_metrics:
                changes.append(
                    {
                        "symbol": symbol,
                        "metric": "new_holding",
                        "old_value": None,
                        "new_value": "added",
                        "change_pct": 0,
                        "severity": "info",
                        "direction": "new",
                        "timestamp": datetime.utcnow().isoformat(),
                    }
                )
            continue

        # Price change
        old_price = _safe_float(old_metrics.get("price", old_metrics.get("current_price")))
        new_price = _safe_float(new_metrics.get("price", new_metrics.get("current_price")))
        if old_price and new_price and old_price > 0:
            pct_change = ((new_price - old_price) / old_price) * 100
            if abs(pct_change) >= th["price_change_pct"]:
                severity = "high" if abs(pct_change) >= th["price_change_pct"] * 2 else "medium"
                changes.append(
                    {
                        "symbol": symbol,
                        "metric": "price",
                        "old_value": old_price,
                        "new_value": new_price,
                        "change_pct": round(pct_change, 2),
                        "severity": severity,
                        "direction": "up" if pct_change > 0 else "down",
                        "timestamp": datetime.utcnow().isoformat(),
                    }
                )

        # Volume spike
        old_vol = _safe_float(old_metrics.get("volume"))
        new_vol = _safe_float(new_metrics.get("volume"))
        if old_vol and new_vol and old_vol > 0:
            vol_change = ((new_vol - old_vol) / old_vol) * 100
            if vol_change >= th["volume_spike_pct"]:
                changes.append(
                    {
                        "symbol": symbol,
                        "metric": "volume",
                        "old_value": old_vol,
                        "new_value": new_vol,
                        "change_pct": round(vol_change, 2),
                        "severity": "medium",
                        "direction": "spike",
                        "timestamp": datetime.utcnow().isoformat(),
                    }
                )

        # RSI extremes
        new_rsi = _safe_float(new_metrics.get("rsi14"))
        if new_rsi is not None:
            if new_rsi >= th["rsi_overbought"]:
                changes.append(
                    {
                        "symbol": symbol,
                        "metric": "rsi14",
                        "old_value": _safe_float(old_metrics.get("rsi14")),
                        "new_value": new_rsi,
                        "change_pct": 0,
                        "severity": "medium",
                        "direction": "overbought",
                        "timestamp": datetime.utcnow().isoformat(),
                    }
                )
            elif new_rsi <= th["rsi_oversold"]:
                changes.append(
                    {
                        "symbol": symbol,
                        "metric": "rsi14",
                        "old_value": _safe_float(old_metrics.get("rsi14")),
                        "new_value": new_rsi,
                        "change_pct": 0,
                        "severity": "medium",
                        "direction": "oversold",
                        "timestamp": datetime.utcnow().isoformat(),
                    }
                )

        # PE ratio change
        old_pe = _safe_float(old_metrics.get("pe_ratio"))
        new_pe = _safe_float(new_metrics.get("pe_ratio"))
        if old_pe and new_pe and old_pe > 0:
            pe_change = ((new_pe - old_pe) / old_pe) * 100
            if abs(pe_change) >= th["pe_change_pct"]:
                changes.append(
                    {
                        "symbol": symbol,
                        "metric": "pe_ratio",
                        "old_value": old_pe,
                        "new_value": new_pe,
                        "change_pct": round(pe_change, 2),
                        "severity": "low",
                        "direction": "up" if pe_change > 0 else "down",
                        "timestamp": datetime.utcnow().isoformat(),
                    }
                )

        # SMA crossover detection
        old_sma50 = _safe_float(old_metrics.get("sma50"))
        old_sma200 = _safe_float(old_metrics.get("sma200"))
        new_sma50 = _safe_float(new_metrics.get("sma50"))
        new_sma200 = _safe_float(new_metrics.get("sma200"))
        if all(v is not None for v in [old_sma50, old_sma200, new_sma50, new_sma200]):
            old_above = old_sma50 > old_sma200  # type: ignore[operator]
            new_above = new_sma50 > new_sma200  # type: ignore[operator]
            if old_above != new_above:
                cross_type = "golden_cross" if new_above else "death_cross"
                changes.append(
                    {
                        "symbol": symbol,
                        "metric": "sma_crossover",
                        "old_value": f"sma50 {'>' if old_above else '<'} sma200",
                        "new_value": cross_type,
                        "change_pct": 0,
                        "severity": "high",
                        "direction": "bullish" if new_above else "bearish",
                        "timestamp": datetime.utcnow().isoformat(),
                    }
                )

        # Dividend change
        old_div = _safe_float(old_metrics.get("dividend_yield"))
        new_div = _safe_float(new_metrics.get("dividend_yield"))
        if old_div and new_div and old_div > 0:
            div_change = ((new_div - old_div) / old_div) * 100
            if abs(div_change) >= th["dividend_change_pct"]:
                changes.append(
                    {
                        "symbol": symbol,
                        "metric": "dividend_yield",
                        "old_value": old_div,
                        "new_value": new_div,
                        "change_pct": round(div_change, 2),
                        "severity": "low",
                        "direction": "up" if div_change > 0 else "down",
                        "timestamp": datetime.utcnow().isoformat(),
                    }
                )

    logger.info("changes_detected", count=len(changes))
    return changes


def _safe_float(val: Any) -> float | None:
    if val is None:
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# AI reasoning via Groq
# ---------------------------------------------------------------------------


async def ai_reason(
    changes: list[dict[str, Any]],
    groq_key: str | None = None,
) -> str:
    """
    Generate a natural-language explanation of detected changes.
    Uses Groq API if available, otherwise falls back to template-based reasoning.
    """
    if not changes:
        return "No significant changes detected in your portfolio."

    api_key = groq_key or os.getenv("GROQ_API_KEY", "")

    if api_key:
        try:
            return await _groq_reason(changes, api_key)
        except Exception as exc:
            logger.warning("groq_api_fallback", error=str(exc))

    # Fallback to template-based reasoning
    return _template_reason(changes)


async def _groq_reason(changes: list[dict[str, Any]], api_key: str) -> str:
    """Call Groq API for AI-generated reasoning."""
    changes_text = _format_changes_for_prompt(changes)

    prompt = (
        "You are a financial analyst assistant. Analyze the following portfolio changes "
        "and provide a concise, actionable summary. Focus on what matters most to the investor.\n\n"
        f"Changes detected:\n{changes_text}\n\n"
        "Provide:\n"
        "1. A brief summary of the most important changes\n"
        "2. Potential reasons for these changes\n"
        "3. Suggested actions (if any)\n\n"
        "Keep the response under 300 words."
    )

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": "llama-3.1-70b-versatile",
                "messages": [
                    {"role": "system", "content": "You are a concise financial analyst."},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.3,
                "max_tokens": 500,
            },
        )
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]


def _format_changes_for_prompt(changes: list[dict[str, Any]]) -> str:
    """Format changes list into readable text for the AI prompt."""
    lines: list[str] = []
    for c in changes:
        sym = c.get("symbol", "?")
        metric = c.get("metric", "?")
        direction = c.get("direction", "?")
        old_val = c.get("old_value", "N/A")
        new_val = c.get("new_value", "N/A")
        pct = c.get("change_pct", 0)
        severity = c.get("severity", "low")

        if metric == "price":
            lines.append(
                f"- {sym}: Price moved {direction} {abs(pct):.1f}% "
                f"(from {old_val} to {new_val}) [severity: {severity}]"
            )
        elif metric == "volume":
            lines.append(
                f"- {sym}: Volume spiked {pct:.0f}% above normal [severity: {severity}]"
            )
        elif metric == "sma_crossover":
            lines.append(
                f"- {sym}: {new_val} detected ({direction} signal) [severity: {severity}]"
            )
        elif metric == "rsi14":
            lines.append(
                f"- {sym}: RSI at {new_val:.1f} ({direction}) [severity: {severity}]"
            )
        else:
            lines.append(
                f"- {sym}: {metric} changed from {old_val} to {new_val} "
                f"({pct:+.1f}%) [severity: {severity}]"
            )

    return "\n".join(lines)


def _template_reason(changes: list[dict[str, Any]]) -> str:
    """Generate template-based reasoning when AI API is unavailable."""
    high_severity = [c for c in changes if c.get("severity") == "high"]
    medium_severity = [c for c in changes if c.get("severity") == "medium"]
    low_severity = [c for c in changes if c.get("severity") == "low"]

    parts: list[str] = []
    parts.append(f"Portfolio Monitoring Report - {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}")
    parts.append(f"Total changes detected: {len(changes)}")
    parts.append("")

    if high_severity:
        parts.append("HIGH PRIORITY:")
        for c in high_severity:
            sym = c["symbol"]
            metric = c["metric"]
            if metric == "price":
                direction_str = "surged" if c["direction"] == "up" else "dropped"
                parts.append(
                    f"  - {sym} price {direction_str} {abs(c['change_pct']):.1f}% "
                    f"to {c['new_value']}. "
                    f"{'Consider reviewing your position.' if c['direction'] == 'down' else 'Strong momentum detected.'}"
                )
            elif metric == "sma_crossover":
                cross = c["new_value"]
                if cross == "golden_cross":
                    parts.append(
                        f"  - {sym}: Golden Cross (SMA50 crossed above SMA200). "
                        f"This is typically a bullish long-term signal."
                    )
                else:
                    parts.append(
                        f"  - {sym}: Death Cross (SMA50 crossed below SMA200). "
                        f"This is typically a bearish long-term signal."
                    )
            else:
                parts.append(f"  - {sym}: {metric} changed significantly.")
        parts.append("")

    if medium_severity:
        parts.append("MEDIUM PRIORITY:")
        for c in medium_severity:
            sym = c["symbol"]
            metric = c["metric"]
            if metric == "rsi14":
                if c["direction"] == "overbought":
                    parts.append(
                        f"  - {sym}: RSI at {c['new_value']:.1f} (overbought territory). "
                        f"The stock may be due for a pullback."
                    )
                else:
                    parts.append(
                        f"  - {sym}: RSI at {c['new_value']:.1f} (oversold territory). "
                        f"Potential buying opportunity if fundamentals are sound."
                    )
            elif metric == "volume":
                parts.append(
                    f"  - {sym}: Unusual volume detected ({c['change_pct']:.0f}% above normal). "
                    f"Watch for potential breakout or breakdown."
                )
            else:
                parts.append(
                    f"  - {sym}: {metric} change of {c.get('change_pct', 0):+.1f}%."
                )
        parts.append("")

    if low_severity:
        parts.append(f"LOW PRIORITY: {len(low_severity)} minor change(s) detected.")
        for c in low_severity:
            parts.append(
                f"  - {c['symbol']}: {c['metric']} moved {c.get('change_pct', 0):+.1f}%."
            )

    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Full monitoring cycle
# ---------------------------------------------------------------------------


async def run_monitoring_cycle(
    db: Any,
    stock_data_service: Any = None,
    matching_service: Any = None,
    notification_service: Any = None,
) -> dict[str, Any]:
    """
    Execute a full monitoring cycle:
    1. Fetch latest data for all monitored holdings
    2. Compare with previous snapshot
    3. Detect changes
    4. Generate AI reasoning
    5. Send alerts

    Returns a summary dict of the cycle results.
    """
    from backend.services import stock_data as sd_module
    from backend.services import matching_engine as me_module
    from backend.services import notifications as notif_module

    sd = stock_data_service or sd_module
    me = matching_service or me_module
    ns = notification_service or notif_module

    cycle_start = datetime.utcnow()
    results: dict[str, Any] = {
        "cycle_start": cycle_start.isoformat(),
        "changes": [],
        "alerts_sent": 0,
        "errors": [],
    }

    try:
        # Fetch monitored portfolios from DB
        from sqlalchemy import select, text

        # Get all active user portfolios (simplified — adjust to actual model)
        query = text(
            "SELECT DISTINCT user_id FROM holdings WHERE is_active = 1"
        )
        db_result = await db.execute(query)
        user_ids = [row[0] for row in db_result.fetchall()]

        for user_id in user_ids:
            try:
                # Fetch holdings
                holdings_query = text(
                    "SELECT symbol, qty, buy_price, current_price, last_snapshot "
                    "FROM holdings WHERE user_id = :uid AND is_active = 1"
                )
                h_result = await db.execute(holdings_query, {"uid": user_id})
                holdings = [dict(row._mapping) for row in h_result.fetchall()]

                if not holdings:
                    continue

                symbols = [h["symbol"] for h in holdings]

                # Fetch new data
                quotes = await sd.get_quotes(symbols)

                # Build old and new snapshots
                old_snapshot: dict[str, dict[str, Any]] = {}
                new_snapshot: dict[str, dict[str, Any]] = {}
                for h in holdings:
                    sym = h["symbol"]
                    old_snapshot[sym] = {
                        "price": h.get("current_price", 0),
                    }
                    if sym in quotes:
                        new_snapshot[sym] = quotes[sym]

                # Detect changes
                changes = await detect_changes(old_snapshot, new_snapshot)

                if changes:
                    results["changes"].extend(changes)

                    # Generate reasoning
                    reasoning = await ai_reason(changes)

                    # Send alerts
                    for change in changes:
                        if change.get("severity") in ("high", "medium"):
                            try:
                                await ns.send_in_app(
                                    db,
                                    user_id,
                                    f"{change['symbol']}: {change['metric']} "
                                    f"{change['direction']} ({change.get('change_pct', 0):+.1f}%)",
                                    severity=change["severity"],
                                )
                                results["alerts_sent"] += 1
                            except Exception as alert_err:
                                results["errors"].append(
                                    f"Alert failed for user {user_id}: {alert_err}"
                                )

                    # Update snapshots in DB
                    for sym, quote in quotes.items():
                        try:
                            await db.execute(
                                text(
                                    "UPDATE holdings SET current_price = :price, "
                                    "last_snapshot = :snap WHERE user_id = :uid AND symbol = :sym"
                                ),
                                {
                                    "price": quote.get("price", 0),
                                    "snap": datetime.utcnow().isoformat(),
                                    "uid": user_id,
                                    "sym": sym,
                                },
                            )
                        except Exception:
                            pass  # Non-critical, snapshot update

                    await db.commit()

            except Exception as user_err:
                results["errors"].append(f"User {user_id} cycle error: {user_err}")
                logger.error("monitoring_user_error", user_id=user_id, error=str(user_err))

    except Exception as exc:
        results["errors"].append(f"Cycle error: {exc}")
        logger.error("monitoring_cycle_error", error=str(exc))

    results["cycle_end"] = datetime.utcnow().isoformat()
    results["duration_seconds"] = (
        datetime.utcnow() - cycle_start
    ).total_seconds()

    logger.info(
        "monitoring_cycle_complete",
        changes=len(results["changes"]),
        alerts=results["alerts_sent"],
        errors=len(results["errors"]),
    )

    return results


def schedule_daily(
    scheduler: MonitoringScheduler,
    func: Callable[..., Coroutine[Any, Any, Any]],
    hour: int = 6,
    **kwargs: Any,
) -> str:
    """Convenience function to schedule a daily monitoring job."""
    return scheduler.schedule_daily(func, hour=hour, **kwargs)
