"""
Framework repository service: CRUD operations for screening frameworks.
Each framework contains rules that define criteria for stock evaluation.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import select, delete as sa_delete, update as sa_update, and_
from sqlalchemy.ext.asyncio import AsyncSession

import structlog

logger = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# Lightweight ORM-style model (works with any SQLAlchemy model that has
# the expected columns — id, user_id, name, description, rules, logic,
# is_active, created_at, updated_at).
# The actual model class is expected to be passed to or resolved by the caller.
# For flexibility we define a Protocol-like approach.
# ---------------------------------------------------------------------------

VALID_OPERATORS = {"<", ">", "<=", ">=", "==", "!=", "between", "in"}

VALID_METRICS = {
    "pe_ratio",
    "forward_pe",
    "peg_ratio",
    "pb_ratio",
    "ps_ratio",
    "eps",
    "roe",
    "roa",
    "de_ratio",
    "current_ratio",
    "dividend_yield",
    "payout_ratio",
    "market_cap",
    "beta",
    "revenue_growth",
    "earnings_growth",
    "profit_margin",
    "operating_margin",
    "ev_to_ebitda",
    "rsi14",
    "sma50_above_sma200",
    "price_above_sma50",
    "macd_signal",
    "free_cash_flow",
}


def validate_rules(rules_json: list[dict[str, Any]]) -> bool:
    """
    Validate the structure of framework rules.

    Each rule must have:
        metric: str (from VALID_METRICS)
        op: str (from VALID_OPERATORS)
        val: numeric or list (depending on op)

    Raises ValueError with details on invalid rules.
    Returns True if all rules are valid.
    """
    if not isinstance(rules_json, list):
        raise ValueError("Rules must be a JSON array (list)")

    if len(rules_json) == 0:
        raise ValueError("At least one rule is required")

    errors: list[str] = []

    for idx, rule in enumerate(rules_json):
        if not isinstance(rule, dict):
            errors.append(f"Rule {idx}: must be a JSON object")
            continue

        metric = rule.get("metric")
        op = rule.get("op")
        val = rule.get("val")

        if not metric or not isinstance(metric, str):
            errors.append(f"Rule {idx}: 'metric' is required and must be a string")
        elif metric not in VALID_METRICS:
            errors.append(
                f"Rule {idx}: unknown metric '{metric}'. "
                f"Valid: {', '.join(sorted(VALID_METRICS))}"
            )

        if not op or op not in VALID_OPERATORS:
            errors.append(
                f"Rule {idx}: 'op' must be one of {', '.join(sorted(VALID_OPERATORS))}"
            )

        if val is None:
            errors.append(f"Rule {idx}: 'val' is required")
        elif op == "between":
            if not isinstance(val, (list, tuple)) or len(val) != 2:
                errors.append(
                    f"Rule {idx}: 'between' op requires val as [low, high]"
                )
            else:
                try:
                    float(val[0])
                    float(val[1])
                except (TypeError, ValueError):
                    errors.append(
                        f"Rule {idx}: 'between' bounds must be numeric"
                    )
        elif op == "in":
            if not isinstance(val, (list, tuple)):
                errors.append(
                    f"Rule {idx}: 'in' op requires val as a list"
                )
        else:
            try:
                float(val)
            except (TypeError, ValueError):
                errors.append(
                    f"Rule {idx}: 'val' must be numeric for op '{op}'"
                )

    if errors:
        raise ValueError(
            f"Rule validation failed ({len(errors)} error(s)):\n"
            + "\n".join(errors)
        )

    return True


async def create_framework(
    db: AsyncSession,
    user_id: int,
    data: dict[str, Any],
    model_cls: Any = None,
) -> Any:
    """
    Create a new screening framework for a user.

    data keys: name, description (optional), rules (list[dict]), logic ("AND"|"OR"),
               is_active (bool, default True).
    """
    if model_cls is None:
        from backend.models import Framework as model_cls  # type: ignore[attr-defined]

    rules = data.get("rules", [])
    validate_rules(rules)

    logic = data.get("logic", "AND").upper()
    if logic not in ("AND", "OR"):
        raise ValueError("Logic must be 'AND' or 'OR'")

    framework = model_cls(
        user_id=user_id,
        name=data["name"],
        description=data.get("description", ""),
        rules=rules,
        logic=logic,
        is_active=data.get("is_active", True),
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )

    db.add(framework)
    await db.commit()
    await db.refresh(framework)

    logger.info(
        "framework_created",
        framework_id=framework.id,
        user_id=user_id,
        name=data["name"],
        rule_count=len(rules),
    )
    return framework


async def get_frameworks(
    db: AsyncSession,
    user_id: int,
    active_only: bool = False,
    model_cls: Any = None,
) -> list[Any]:
    """
    Retrieve all frameworks belonging to a user.
    If active_only is True, only return active frameworks.
    """
    if model_cls is None:
        from backend.models import Framework as model_cls  # type: ignore[attr-defined]

    conditions = [model_cls.user_id == user_id]
    if active_only:
        conditions.append(model_cls.is_active == True)  # noqa: E712

    stmt = select(model_cls).where(and_(*conditions)).order_by(model_cls.created_at.desc())
    result = await db.execute(stmt)
    frameworks = list(result.scalars().all())

    logger.info(
        "frameworks_fetched",
        user_id=user_id,
        count=len(frameworks),
    )
    return frameworks


async def update_framework(
    db: AsyncSession,
    framework_id: int,
    data: dict[str, Any],
    model_cls: Any = None,
) -> Any:
    """
    Update an existing framework. Only provided fields are updated.
    """
    if model_cls is None:
        from backend.models import Framework as model_cls  # type: ignore[attr-defined]

    stmt = select(model_cls).where(model_cls.id == framework_id)
    result = await db.execute(stmt)
    framework = result.scalar_one_or_none()

    if framework is None:
        raise ValueError(f"Framework with id {framework_id} not found")

    if "rules" in data:
        validate_rules(data["rules"])
        framework.rules = data["rules"]

    if "name" in data:
        framework.name = data["name"]
    if "description" in data:
        framework.description = data["description"]
    if "logic" in data:
        logic = data["logic"].upper()
        if logic not in ("AND", "OR"):
            raise ValueError("Logic must be 'AND' or 'OR'")
        framework.logic = logic
    if "is_active" in data:
        framework.is_active = bool(data["is_active"])

    framework.updated_at = datetime.utcnow()

    await db.commit()
    await db.refresh(framework)

    logger.info(
        "framework_updated",
        framework_id=framework_id,
        fields=list(data.keys()),
    )
    return framework


async def delete_framework(
    db: AsyncSession,
    framework_id: int,
    model_cls: Any = None,
) -> bool:
    """
    Delete a framework by ID. Returns True if deleted, False if not found.
    """
    if model_cls is None:
        from backend.models import Framework as model_cls  # type: ignore[attr-defined]

    stmt = sa_delete(model_cls).where(model_cls.id == framework_id)
    result = await db.execute(stmt)
    await db.commit()

    deleted = result.rowcount > 0
    logger.info(
        "framework_deleted",
        framework_id=framework_id,
        deleted=deleted,
    )
    return deleted
