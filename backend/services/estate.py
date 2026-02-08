"""
Estate planning service: trusted contacts management, inactivity detection,
beneficiary access, portfolio summaries, and check-in reminders.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# Default settings
# ---------------------------------------------------------------------------

DEFAULT_INACTIVITY_DAYS = 180       # 6 months
CHECK_IN_REMINDER_DAYS = 30         # Remind monthly
BENEFICIARY_ACCESS_DELAY_DAYS = 14  # Grace period after trigger


# ---------------------------------------------------------------------------
# Manage trusted contacts
# ---------------------------------------------------------------------------


async def manage_contacts(
    db: AsyncSession,
    user_id: int,
    action: str,
    data: dict[str, Any],
) -> dict[str, Any]:
    """
    CRUD operations for trusted contacts / beneficiaries.

    action: "create", "update", "delete", "list"
    data: {name, email, phone, relationship, access_level, share_pct, ...}

    Returns the contact record or list of contacts.
    """
    action = action.lower()

    if action == "create":
        return await _create_contact(db, user_id, data)
    elif action == "update":
        return await _update_contact(db, user_id, data)
    elif action == "delete":
        return await _delete_contact(db, user_id, data)
    elif action == "list":
        return await _list_contacts(db, user_id)
    else:
        raise ValueError(f"Unknown action: {action}. Use create, update, delete, or list.")


async def _create_contact(
    db: AsyncSession,
    user_id: int,
    data: dict[str, Any],
) -> dict[str, Any]:
    """Create a new trusted contact."""
    name = data.get("name", "")
    email = data.get("email", "")
    phone = data.get("phone", "")
    relationship = data.get("relationship", "")
    access_level = data.get("access_level", "view_only")
    share_pct = float(data.get("share_pct", 0))

    if not name or not email:
        raise ValueError("Name and email are required for a trusted contact")

    if share_pct < 0 or share_pct > 100:
        raise ValueError("Share percentage must be between 0 and 100")

    try:
        await db.execute(
            text(
                "INSERT INTO trusted_contacts "
                "(user_id, name, email, phone, relationship, access_level, "
                "share_pct, is_active, access_granted, created_at, updated_at) "
                "VALUES (:uid, :name, :email, :phone, :rel, :al, :sp, 1, 0, :ts, :ts)"
            ),
            {
                "uid": user_id,
                "name": name,
                "email": email,
                "phone": phone,
                "rel": relationship,
                "al": access_level,
                "sp": share_pct,
                "ts": datetime.utcnow().isoformat(),
            },
        )
        await db.commit()

        logger.info(
            "contact_created",
            user_id=user_id,
            name=name,
            relationship=relationship,
        )

        return {
            "action": "created",
            "name": name,
            "email": email,
            "phone": phone,
            "relationship": relationship,
            "access_level": access_level,
            "share_pct": share_pct,
        }

    except Exception as exc:
        logger.error("contact_create_error", error=str(exc))
        raise


async def _update_contact(
    db: AsyncSession,
    user_id: int,
    data: dict[str, Any],
) -> dict[str, Any]:
    """Update an existing trusted contact."""
    contact_id = data.get("contact_id")
    if not contact_id:
        raise ValueError("contact_id is required for update")

    updates: list[str] = []
    params: dict[str, Any] = {
        "cid": contact_id,
        "uid": user_id,
        "ts": datetime.utcnow().isoformat(),
    }

    for field in ["name", "email", "phone", "relationship", "access_level", "share_pct"]:
        if field in data:
            updates.append(f"{field} = :{field}")
            params[field] = data[field]

    if not updates:
        raise ValueError("No fields to update")

    updates.append("updated_at = :ts")

    try:
        result = await db.execute(
            text(
                f"UPDATE trusted_contacts SET {', '.join(updates)} "
                f"WHERE id = :cid AND user_id = :uid"
            ),
            params,
        )
        await db.commit()

        if result.rowcount == 0:
            raise ValueError("Contact not found or does not belong to user")

        logger.info("contact_updated", contact_id=contact_id, user_id=user_id)
        return {"action": "updated", "contact_id": contact_id, "fields": list(data.keys())}

    except Exception as exc:
        logger.error("contact_update_error", error=str(exc))
        raise


async def _delete_contact(
    db: AsyncSession,
    user_id: int,
    data: dict[str, Any],
) -> dict[str, Any]:
    """Soft-delete a trusted contact."""
    contact_id = data.get("contact_id")
    if not contact_id:
        raise ValueError("contact_id is required for delete")

    try:
        result = await db.execute(
            text(
                "UPDATE trusted_contacts SET is_active = 0, updated_at = :ts "
                "WHERE id = :cid AND user_id = :uid"
            ),
            {
                "cid": contact_id,
                "uid": user_id,
                "ts": datetime.utcnow().isoformat(),
            },
        )
        await db.commit()

        if result.rowcount == 0:
            raise ValueError("Contact not found or does not belong to user")

        logger.info("contact_deleted", contact_id=contact_id, user_id=user_id)
        return {"action": "deleted", "contact_id": contact_id}

    except Exception as exc:
        logger.error("contact_delete_error", error=str(exc))
        raise


async def _list_contacts(
    db: AsyncSession,
    user_id: int,
) -> dict[str, Any]:
    """List all active trusted contacts for a user."""
    try:
        result = await db.execute(
            text(
                "SELECT id, name, email, phone, relationship, access_level, "
                "share_pct, access_granted, created_at "
                "FROM trusted_contacts "
                "WHERE user_id = :uid AND is_active = 1 "
                "ORDER BY created_at DESC"
            ),
            {"uid": user_id},
        )
        rows = result.fetchall()

        contacts = []
        total_share = 0.0
        for row in rows:
            m = row._mapping
            share = float(m.get("share_pct", 0))
            total_share += share
            contacts.append(
                {
                    "id": m.get("id"),
                    "name": m.get("name", ""),
                    "email": m.get("email", ""),
                    "phone": m.get("phone", ""),
                    "relationship": m.get("relationship", ""),
                    "access_level": m.get("access_level", ""),
                    "share_pct": share,
                    "access_granted": bool(m.get("access_granted", False)),
                    "created_at": str(m.get("created_at", "")),
                }
            )

        return {
            "action": "list",
            "contacts": contacts,
            "total_contacts": len(contacts),
            "total_share_pct": round(total_share, 2),
            "share_remaining": round(100 - total_share, 2),
        }

    except Exception as exc:
        logger.error("contact_list_error", error=str(exc))
        return {"action": "list", "contacts": [], "error": str(exc)}


# ---------------------------------------------------------------------------
# Inactivity detection
# ---------------------------------------------------------------------------


async def check_inactivity(
    db: AsyncSession,
    inactivity_days: int = DEFAULT_INACTIVITY_DAYS,
) -> list[dict[str, Any]]:
    """
    Find users who have been inactive beyond the threshold.
    Checks last_login and last_activity timestamps.

    Returns list of inactive user records.
    """
    cutoff = (datetime.utcnow() - timedelta(days=inactivity_days)).isoformat()

    try:
        result = await db.execute(
            text(
                "SELECT u.id, u.email, u.last_login, u.last_activity, "
                "u.inactivity_notified, "
                "(SELECT COUNT(*) FROM trusted_contacts tc "
                " WHERE tc.user_id = u.id AND tc.is_active = 1) as contact_count "
                "FROM users u "
                "WHERE u.is_active = 1 "
                "AND (u.last_activity < :cutoff OR u.last_activity IS NULL) "
                "AND (u.last_login < :cutoff OR u.last_login IS NULL)"
            ),
            {"cutoff": cutoff},
        )
        rows = result.fetchall()

        inactive_users: list[dict[str, Any]] = []
        for row in rows:
            m = row._mapping
            last_activity = m.get("last_activity")
            if last_activity:
                try:
                    la_dt = datetime.fromisoformat(str(last_activity))
                    days_inactive = (datetime.utcnow() - la_dt).days
                except (ValueError, TypeError):
                    days_inactive = inactivity_days
            else:
                days_inactive = inactivity_days

            inactive_users.append(
                {
                    "user_id": m.get("id"),
                    "email": m.get("email", ""),
                    "last_login": str(m.get("last_login", "")),
                    "last_activity": str(last_activity or ""),
                    "days_inactive": days_inactive,
                    "has_contacts": int(m.get("contact_count", 0)) > 0,
                    "previously_notified": bool(m.get("inactivity_notified", False)),
                }
            )

        logger.info(
            "inactivity_check",
            inactive_count=len(inactive_users),
            threshold_days=inactivity_days,
        )
        return inactive_users

    except Exception as exc:
        logger.error("inactivity_check_error", error=str(exc))
        return []


# ---------------------------------------------------------------------------
# Grant beneficiary access
# ---------------------------------------------------------------------------


async def grant_access(
    db: AsyncSession,
    contact_id: int,
) -> bool:
    """
    Activate beneficiary access for a trusted contact.
    This is typically triggered after confirmed user inactivity
    and a grace period.
    """
    try:
        result = await db.execute(
            text(
                "UPDATE trusted_contacts SET "
                "access_granted = 1, "
                "access_granted_at = :ts, "
                "updated_at = :ts "
                "WHERE id = :cid AND is_active = 1"
            ),
            {"cid": contact_id, "ts": datetime.utcnow().isoformat()},
        )
        await db.commit()

        if result.rowcount > 0:
            logger.info("beneficiary_access_granted", contact_id=contact_id)
            return True

        logger.warning("beneficiary_access_grant_failed", contact_id=contact_id)
        return False

    except Exception as exc:
        logger.error("grant_access_error", contact_id=contact_id, error=str(exc))
        return False


# ---------------------------------------------------------------------------
# Beneficiary portfolio summary
# ---------------------------------------------------------------------------


async def generate_beneficiary_summary(
    db: AsyncSession,
    user_id: int,
) -> dict[str, Any]:
    """
    Generate a simplified portfolio view for beneficiaries.
    Includes holdings, values, and basic asset allocation — but
    omits sensitive data like broker credentials.
    """
    try:
        # Fetch holdings
        h_result = await db.execute(
            text(
                "SELECT symbol, qty, buy_price, current_price, asset_type, exchange "
                "FROM holdings WHERE user_id = :uid AND is_active = 1"
            ),
            {"uid": user_id},
        )
        holdings = h_result.fetchall()

        # Fetch assets
        a_result = await db.execute(
            text(
                "SELECT name, category, asset_type, value "
                "FROM assets WHERE user_id = :uid AND is_active = 1"
            ),
            {"uid": user_id},
        )
        assets = a_result.fetchall()

        # Fetch liabilities
        l_result = await db.execute(
            text(
                "SELECT name, category, amount "
                "FROM liabilities WHERE user_id = :uid AND is_active = 1"
            ),
            {"uid": user_id},
        )
        liabilities = l_result.fetchall()

    except Exception as exc:
        logger.error("beneficiary_summary_error", error=str(exc))
        return {"error": str(exc)}

    # Process holdings
    total_holdings_value = 0.0
    holdings_summary: list[dict[str, Any]] = []
    for row in holdings:
        m = row._mapping
        qty = float(m.get("qty", 0))
        price = float(m.get("current_price", 0))
        value = qty * price
        total_holdings_value += value
        holdings_summary.append(
            {
                "symbol": m.get("symbol", ""),
                "qty": qty,
                "current_price": round(price, 2),
                "value": round(value, 2),
                "asset_type": m.get("asset_type", "equity"),
                "exchange": m.get("exchange", ""),
            }
        )

    # Process other assets
    total_assets = total_holdings_value
    assets_summary: list[dict[str, Any]] = []
    for row in assets:
        m = row._mapping
        value = float(m.get("value", 0))
        total_assets += value
        assets_summary.append(
            {
                "name": m.get("name", ""),
                "category": m.get("category", ""),
                "value": round(value, 2),
            }
        )

    # Process liabilities
    total_liabilities = 0.0
    liabilities_summary: list[dict[str, Any]] = []
    for row in liabilities:
        m = row._mapping
        amount = float(m.get("amount", 0))
        total_liabilities += amount
        liabilities_summary.append(
            {
                "name": m.get("name", ""),
                "category": m.get("category", ""),
                "amount": round(amount, 2),
            }
        )

    net_worth = total_assets - total_liabilities

    summary = {
        "generated_at": datetime.utcnow().isoformat(),
        "user_id": user_id,
        "net_worth": round(net_worth, 2),
        "total_assets": round(total_assets, 2),
        "total_liabilities": round(total_liabilities, 2),
        "investment_holdings": {
            "count": len(holdings_summary),
            "total_value": round(total_holdings_value, 2),
            "holdings": holdings_summary,
        },
        "other_assets": {
            "count": len(assets_summary),
            "items": assets_summary,
        },
        "liabilities": {
            "count": len(liabilities_summary),
            "items": liabilities_summary,
        },
        "disclaimer": (
            "This is a simplified summary generated for beneficiary review. "
            "Values are approximate and based on last available market prices."
        ),
    }

    logger.info("beneficiary_summary_generated", user_id=user_id)
    return summary


# ---------------------------------------------------------------------------
# Check-in reminders
# ---------------------------------------------------------------------------


async def send_checkin_reminder(
    db: AsyncSession,
    user_id: int,
) -> bool:
    """
    Send a check-in reminder to a user to confirm they are still active.
    Records the reminder in the database.
    """
    try:
        # Get user email
        result = await db.execute(
            text("SELECT email, last_activity FROM users WHERE id = :uid"),
            {"uid": user_id},
        )
        row = result.fetchone()
        if row is None:
            logger.warning("checkin_user_not_found", user_id=user_id)
            return False

        m = row._mapping
        email = m.get("email", "")

        # Record the reminder
        await db.execute(
            text(
                "INSERT INTO checkin_reminders "
                "(user_id, sent_at, response_received, reminder_type) "
                "VALUES (:uid, :ts, 0, 'inactivity')"
            ),
            {"uid": user_id, "ts": datetime.utcnow().isoformat()},
        )

        # Update user record
        await db.execute(
            text(
                "UPDATE users SET inactivity_notified = 1, "
                "inactivity_notified_at = :ts WHERE id = :uid"
            ),
            {"uid": user_id, "ts": datetime.utcnow().isoformat()},
        )

        await db.commit()

        # Send notification (import here to avoid circular dependency)
        try:
            from backend.services.notifications import send_email

            await send_email(
                to=email,
                subject="EasyPortfoli - Please confirm your account is active",
                body=(
                    f"We noticed you haven't logged in to your EasyPortfoli account recently. "
                    f"For the safety of your portfolio data and to ensure your beneficiaries' "
                    f"information is up to date, please log in to confirm your account is active.\n\n"
                    f"If you do not log in within {BENEFICIARY_ACCESS_DELAY_DAYS} days, "
                    f"your designated beneficiaries may be granted access per your estate plan settings.\n\n"
                    f"Log in now to dismiss this notice."
                ),
            )
        except Exception as email_exc:
            logger.warning("checkin_email_failed", error=str(email_exc))

        logger.info("checkin_reminder_sent", user_id=user_id, email=email)
        return True

    except Exception as exc:
        logger.error("checkin_reminder_error", user_id=user_id, error=str(exc))
        return False
