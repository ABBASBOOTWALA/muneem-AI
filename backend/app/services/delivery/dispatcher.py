"""Delivery dispatcher - routes reports to configured delivery channels."""

import logging
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.delivery_log import DeliveryLog
from app.services.delivery.base import DeliveryChannel, DeliveryResult
from app.services.delivery.email_sender import EmailSender
from app.services.delivery.slack_sender import SlackSender
from app.services.delivery.sms_sender import SMSSender
from app.services.delivery.whatsapp_sender import WhatsAppSender

logger = logging.getLogger(__name__)

CHANNEL_MAP: dict[str, type[DeliveryChannel]] = {
    "email": EmailSender,
    "whatsapp": WhatsAppSender,
    "sms": SMSSender,
    "slack": SlackSender,
}


async def dispatch_report(
    db: AsyncSession,
    tenant_id: str,
    generated_report_id: str,
    delivery_configs: list[dict],
    subject: str,
    plain_text_body: str,
    html_body: str | None = None,
    executive_summary: str | None = None,
) -> list[DeliveryResult]:
    """Dispatch a report to all configured delivery channels.

    Args:
        db: Database session for logging.
        tenant_id: Tenant ID.
        generated_report_id: ID of the generated report being delivered.
        delivery_configs: List of delivery config dicts from DB, each with:
            - id: delivery config ID
            - channel: "email" | "whatsapp" | "sms" | "slack"
            - config: channel-specific config dict
            - is_enabled: bool
        subject: Report subject/title.
        plain_text_body: Plain text body for all channels.
        html_body: HTML body for email channel.
        executive_summary: Short summary for SMS/WhatsApp.

    Returns:
        List of DeliveryResults.
    """
    results = []

    for dc in delivery_configs:
        if not dc.get("is_enabled", True):
            continue

        channel_name = dc.get("channel", "")
        channel_cls = CHANNEL_MAP.get(channel_name)
        if not channel_cls:
            logger.warning("Unknown delivery channel: %s", channel_name)
            continue

        channel = channel_cls()
        config = dc.get("config", {})
        dc_id = dc.get("id", "")

        # Determine recipients
        recipients = _get_recipients(channel_name, config)
        if not recipients:
            logger.warning("No recipients for %s delivery config %s", channel_name, dc_id)
            continue

        # Pick appropriate body for channel
        body = plain_text_body
        if channel_name in ("sms",) and executive_summary:
            body = executive_summary[:400]
        elif channel_name in ("whatsapp",) and executive_summary:
            # WhatsApp has 1600 char limit - use summary + truncated narrative
            body = executive_summary[:600]
            remaining = 1400 - len(body)
            if remaining > 100:
                body = body + "\n\n" + plain_text_body[:remaining]

        for recipient in recipients:
            result = await channel.send(
                recipient=recipient,
                subject=subject,
                body=body,
                config=config,
                html_body=html_body if channel_name == "email" else None,
            )
            results.append(result)

            # Log delivery attempt
            log = DeliveryLog(
                tenant_id=tenant_id,
                generated_report_id=generated_report_id,
                delivery_config_id=dc_id,
                channel=channel_name,
                recipient=recipient,
                status="sent" if result.success else "failed",
                external_id=result.external_id,
                error_message=result.error_message,
                delivered_at=datetime.now(timezone.utc) if result.success else None,
            )
            db.add(log)

            if result.success:
                logger.info("Delivered %s to %s via %s", generated_report_id, recipient, channel_name)
            else:
                logger.error(
                    "Failed %s to %s via %s: %s",
                    generated_report_id, recipient, channel_name, result.error_message,
                )

    await db.flush()
    return results


def _get_recipients(channel: str, config: dict) -> list[str]:
    """Extract recipient list from channel config."""
    if channel == "email":
        recipients = config.get("recipients", [])
        if isinstance(recipients, str):
            recipients = [recipients]
        return recipients
    elif channel in ("whatsapp", "sms"):
        numbers = config.get("phone_numbers", [])
        if isinstance(numbers, str):
            numbers = [numbers]
        return numbers
    elif channel == "slack":
        # Slack uses webhook URL, return a placeholder
        return [config.get("webhook_url", config.get("channel", "slack"))]
    return []
