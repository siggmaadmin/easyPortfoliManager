"""
Notification service: email (SendGrid), push (Firebase), SMS (Twilio),
and in-app notifications with multi-channel dispatch.
"""

from __future__ import annotations

import os
from datetime import datetime
from typing import Any

import httpx
import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# Channel senders
# ---------------------------------------------------------------------------


async def send_email(
    to: str,
    subject: str,
    body: str,
    sendgrid_key: str | None = None,
    from_email: str = "portfolio@easyportfoli.com",
    html: bool = False,
) -> bool:
    """
    Send an email via SendGrid API.
    Returns True on success.
    """
    api_key = sendgrid_key or os.getenv("SENDGRID_API_KEY", "")
    if not api_key:
        logger.warning("sendgrid_key_missing")
        return False

    content_type = "text/html" if html else "text/plain"
    payload = {
        "personalizations": [{"to": [{"email": to}], "subject": subject}],
        "from": {"email": from_email, "name": "EasyPortfoli"},
        "content": [{"type": content_type, "value": body}],
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                "https://api.sendgrid.com/v3/mail/send",
                json=payload,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
            )
            success = resp.status_code in (200, 201, 202)
            if success:
                logger.info("email_sent", to=to, subject=subject)
            else:
                logger.warning(
                    "email_send_failed",
                    to=to,
                    status=resp.status_code,
                    body=resp.text[:200],
                )
            return success
    except httpx.HTTPError as exc:
        logger.error("email_send_error", to=to, error=str(exc))
        return False


async def send_push(
    token: str,
    title: str,
    body: str,
    firebase_key: str | None = None,
    data: dict[str, str] | None = None,
) -> bool:
    """
    Send a push notification via Firebase Cloud Messaging (FCM) HTTP v1 API.
    Returns True on success.
    """
    api_key = firebase_key or os.getenv("FIREBASE_SERVER_KEY", "")
    if not api_key:
        logger.warning("firebase_key_missing")
        return False

    payload = {
        "to": token,
        "notification": {
            "title": title,
            "body": body,
        },
    }
    if data:
        payload["data"] = data

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                "https://fcm.googleapis.com/fcm/send",
                json=payload,
                headers={
                    "Authorization": f"key={api_key}",
                    "Content-Type": "application/json",
                },
            )
            if resp.status_code == 200:
                result = resp.json()
                success = result.get("success", 0) > 0
                if success:
                    logger.info("push_sent", token=token[:20] + "...")
                else:
                    logger.warning(
                        "push_send_failed",
                        token=token[:20],
                        result=result,
                    )
                return success
            logger.warning("push_http_error", status=resp.status_code)
            return False
    except httpx.HTTPError as exc:
        logger.error("push_send_error", error=str(exc))
        return False


async def send_sms(
    to: str,
    body: str,
    twilio_sid: str | None = None,
    twilio_token: str | None = None,
    from_number: str | None = None,
) -> bool:
    """
    Send an SMS via Twilio API.
    Returns True on success.
    """
    sid = twilio_sid or os.getenv("TWILIO_ACCOUNT_SID", "")
    token = twilio_token or os.getenv("TWILIO_AUTH_TOKEN", "")
    from_num = from_number or os.getenv("TWILIO_FROM_NUMBER", "")

    if not sid or not token or not from_num:
        logger.warning("twilio_credentials_missing")
        return False

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
                data={
                    "To": to,
                    "From": from_num,
                    "Body": body[:1600],  # SMS limit
                },
                auth=(sid, token),
            )
            success = resp.status_code in (200, 201)
            if success:
                logger.info("sms_sent", to=to)
            else:
                logger.warning(
                    "sms_send_failed",
                    to=to,
                    status=resp.status_code,
                    body=resp.text[:200],
                )
            return success
    except httpx.HTTPError as exc:
        logger.error("sms_send_error", to=to, error=str(exc))
        return False


async def send_in_app(
    db: AsyncSession,
    user_id: int,
    message: str,
    severity: str = "info",
    category: str = "alert",
) -> bool:
    """
    Store an in-app notification in the database.
    Returns True on success.
    """
    try:
        await db.execute(
            text(
                "INSERT INTO notifications (user_id, message, severity, category, "
                "is_read, created_at) VALUES (:uid, :msg, :sev, :cat, 0, :ts)"
            ),
            {
                "uid": user_id,
                "msg": message[:2000],
                "sev": severity,
                "cat": category,
                "ts": datetime.utcnow().isoformat(),
            },
        )
        await db.commit()
        logger.info("in_app_notification_saved", user_id=user_id, severity=severity)
        return True
    except Exception as exc:
        logger.error("in_app_save_error", user_id=user_id, error=str(exc))
        return False


# ---------------------------------------------------------------------------
# Multi-channel dispatch
# ---------------------------------------------------------------------------


async def dispatch_alert(
    alert: dict[str, Any],
    channels: list[str],
    config: dict[str, Any],
    db: AsyncSession | None = None,
) -> dict[str, bool]:
    """
    Route an alert to the appropriate notification channels.

    alert: {user_id, title, message, severity, data}
    channels: list of channel names: "email", "push", "sms", "in_app"
    config: {
        email_to: str,
        push_token: str,
        sms_to: str,
        sendgrid_key: str,
        firebase_key: str,
        twilio_sid: str,
        twilio_token: str,
    }

    Returns dict mapping channel -> success boolean.
    """
    results: dict[str, bool] = {}
    title = alert.get("title", "Portfolio Alert")
    message = alert.get("message", "")
    severity = alert.get("severity", "info")
    user_id = alert.get("user_id")

    for channel in channels:
        try:
            if channel == "email":
                email_to = config.get("email_to", "")
                if email_to:
                    results["email"] = await send_email(
                        to=email_to,
                        subject=f"[{severity.upper()}] {title}",
                        body=message,
                        sendgrid_key=config.get("sendgrid_key"),
                    )
                else:
                    results["email"] = False

            elif channel == "push":
                push_token = config.get("push_token", "")
                if push_token:
                    results["push"] = await send_push(
                        token=push_token,
                        title=title,
                        body=message,
                        firebase_key=config.get("firebase_key"),
                    )
                else:
                    results["push"] = False

            elif channel == "sms":
                sms_to = config.get("sms_to", "")
                if sms_to:
                    results["sms"] = await send_sms(
                        to=sms_to,
                        body=f"{title}: {message}",
                        twilio_sid=config.get("twilio_sid"),
                        twilio_token=config.get("twilio_token"),
                    )
                else:
                    results["sms"] = False

            elif channel == "in_app":
                if db is not None and user_id is not None:
                    results["in_app"] = await send_in_app(
                        db=db,
                        user_id=user_id,
                        message=f"{title}: {message}",
                        severity=severity,
                    )
                else:
                    results["in_app"] = False

            else:
                logger.warning("unknown_channel", channel=channel)
                results[channel] = False

        except Exception as exc:
            logger.error("dispatch_channel_error", channel=channel, error=str(exc))
            results[channel] = False

    logger.info(
        "alert_dispatched",
        channels=channels,
        results=results,
        severity=severity,
    )
    return results


# ---------------------------------------------------------------------------
# NotificationManager class
# ---------------------------------------------------------------------------


class NotificationManager:
    """
    High-level notification manager that selects channels based on
    user preferences and alert severity.
    """

    SEVERITY_CHANNEL_MAP: dict[str, list[str]] = {
        "critical": ["email", "push", "sms", "in_app"],
        "high": ["email", "push", "in_app"],
        "medium": ["push", "in_app"],
        "low": ["in_app"],
        "info": ["in_app"],
    }

    def __init__(self, db: AsyncSession, default_config: dict[str, Any] | None = None):
        self._db = db
        self._default_config = default_config or {}

    async def get_user_preferences(self, user_id: int) -> dict[str, Any]:
        """Fetch user notification preferences from the database."""
        try:
            result = await self._db.execute(
                text(
                    "SELECT email, phone, push_token, email_enabled, "
                    "push_enabled, sms_enabled "
                    "FROM user_notification_prefs WHERE user_id = :uid"
                ),
                {"uid": user_id},
            )
            row = result.fetchone()
            if row:
                mapping = row._mapping
                return {
                    "email_to": mapping.get("email", ""),
                    "sms_to": mapping.get("phone", ""),
                    "push_token": mapping.get("push_token", ""),
                    "email_enabled": bool(mapping.get("email_enabled", True)),
                    "push_enabled": bool(mapping.get("push_enabled", True)),
                    "sms_enabled": bool(mapping.get("sms_enabled", False)),
                }
        except Exception as exc:
            logger.warning("prefs_fetch_error", user_id=user_id, error=str(exc))

        return {
            "email_enabled": True,
            "push_enabled": True,
            "sms_enabled": False,
        }

    async def notify(
        self,
        user_id: int,
        title: str,
        message: str,
        severity: str = "info",
        force_channels: list[str] | None = None,
    ) -> dict[str, bool]:
        """
        Send a notification to a user based on severity and preferences.
        """
        prefs = await self.get_user_preferences(user_id)

        if force_channels:
            channels = force_channels
        else:
            channels = list(self.SEVERITY_CHANNEL_MAP.get(severity, ["in_app"]))

            # Filter by user preferences
            if not prefs.get("email_enabled") and "email" in channels:
                channels.remove("email")
            if not prefs.get("push_enabled") and "push" in channels:
                channels.remove("push")
            if not prefs.get("sms_enabled") and "sms" in channels:
                channels.remove("sms")

        config = {**self._default_config, **prefs}

        alert = {
            "user_id": user_id,
            "title": title,
            "message": message,
            "severity": severity,
        }

        return await dispatch_alert(alert, channels, config, db=self._db)

    async def mark_read(self, user_id: int, notification_id: int) -> bool:
        """Mark an in-app notification as read."""
        try:
            await self._db.execute(
                text(
                    "UPDATE notifications SET is_read = 1 "
                    "WHERE id = :nid AND user_id = :uid"
                ),
                {"nid": notification_id, "uid": user_id},
            )
            await self._db.commit()
            return True
        except Exception as exc:
            logger.error("mark_read_error", error=str(exc))
            return False

    async def get_unread(
        self, user_id: int, limit: int = 50
    ) -> list[dict[str, Any]]:
        """Retrieve unread in-app notifications for a user."""
        try:
            result = await self._db.execute(
                text(
                    "SELECT id, message, severity, category, created_at "
                    "FROM notifications "
                    "WHERE user_id = :uid AND is_read = 0 "
                    "ORDER BY created_at DESC LIMIT :lim"
                ),
                {"uid": user_id, "lim": limit},
            )
            rows = result.fetchall()
            return [
                {
                    "id": row._mapping["id"],
                    "message": row._mapping["message"],
                    "severity": row._mapping["severity"],
                    "category": row._mapping["category"],
                    "created_at": row._mapping["created_at"],
                }
                for row in rows
            ]
        except Exception as exc:
            logger.error("get_unread_error", user_id=user_id, error=str(exc))
            return []
