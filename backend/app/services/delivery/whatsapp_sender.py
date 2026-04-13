"""Twilio WhatsApp delivery channel."""

import logging

from app.config import settings
from app.core.retry import retry
from app.services.delivery.base import DeliveryChannel, DeliveryResult

logger = logging.getLogger(__name__)

# WhatsApp message limit (Twilio enforces 1600 for sandbox)
WHATSAPP_MAX_LENGTH = 1500


class WhatsAppSender(DeliveryChannel):
    channel_name = "whatsapp"

    @retry(max_attempts=3, backoff_base=2.0, retryable_exceptions=(Exception,))
    async def send(
        self,
        recipient: str,
        subject: str,
        body: str,
        config: dict,
        html_body: str | None = None,
        attachments: list[dict] | None = None,
    ) -> DeliveryResult:
        account_sid = settings.twilio_account_sid
        auth_token = settings.twilio_auth_token.get_secret_value()

        if not account_sid or not auth_token:
            return DeliveryResult(
                success=False,
                channel="whatsapp",
                recipient=recipient,
                error_message="Twilio credentials not configured",
            )

        try:
            from twilio.rest import Client

            client = Client(account_sid, auth_token)

            # Format the recipient
            to_number = recipient if recipient.startswith("whatsapp:") else f"whatsapp:{recipient}"
            from_number = config.get("from_number", settings.twilio_whatsapp_from)

            # Truncate body if needed, add link to full report
            message_body = self._format_message(subject, body, config)

            message = client.messages.create(
                body=message_body,
                from_=from_number,
                to=to_number,
            )

            return DeliveryResult(
                success=True,
                channel="whatsapp",
                recipient=recipient,
                external_id=message.sid,
            )

        except Exception as e:
            logger.error("WhatsApp delivery failed to %s: %s", recipient, str(e))
            return DeliveryResult(
                success=False,
                channel="whatsapp",
                recipient=recipient,
                error_message=str(e),
            )

    def _format_message(self, subject: str, body: str, config: dict) -> str:
        """Format the message for WhatsApp, respecting length limits."""
        header = f"*{subject}*\n\n"
        dashboard_url = config.get("dashboard_url", "")
        footer = ""
        if dashboard_url:
            footer = f"\n\n📊 Full report: {dashboard_url}"

        available_length = WHATSAPP_MAX_LENGTH - len(header) - len(footer)

        if len(body) > available_length:
            truncated = body[: available_length - 20] + "\n\n_(truncated)_"
            return header + truncated + footer

        return header + body + footer

    async def validate_config(self, config: dict) -> bool:
        return bool(
            settings.twilio_account_sid
            and settings.twilio_auth_token.get_secret_value()
        )
