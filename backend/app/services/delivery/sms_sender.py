"""Twilio SMS delivery channel."""

import logging

from app.config import settings
from app.core.retry import retry
from app.services.delivery.base import DeliveryChannel, DeliveryResult

logger = logging.getLogger(__name__)

SMS_MAX_LENGTH = 1600  # Up to 10 SMS segments


class SMSSender(DeliveryChannel):
    channel_name = "sms"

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
                channel="sms",
                recipient=recipient,
                error_message="Twilio credentials not configured",
            )

        try:
            from twilio.rest import Client

            client = Client(account_sid, auth_token)
            from_number = config.get("from_number", settings.twilio_sms_from)

            # Build SMS body - very short
            max_len = config.get("max_length", 480)
            sms_body = self._format_sms(subject, body, max_len, config)

            message = client.messages.create(
                body=sms_body,
                from_=from_number,
                to=recipient,
            )

            return DeliveryResult(
                success=True,
                channel="sms",
                recipient=recipient,
                external_id=message.sid,
            )

        except Exception as e:
            logger.error("SMS delivery failed to %s: %s", recipient, str(e))
            return DeliveryResult(
                success=False,
                channel="sms",
                recipient=recipient,
                error_message=str(e),
            )

    def _format_sms(self, subject: str, body: str, max_length: int, config: dict) -> str:
        """Format message for SMS - keep it very short."""
        header = f"{subject}\n"
        dashboard_url = config.get("dashboard_url", "")
        footer = f"\nFull report: {dashboard_url}" if dashboard_url else ""

        available = max_length - len(header) - len(footer)
        if len(body) > available:
            body = body[:available - 3] + "..."

        return header + body + footer

    async def validate_config(self, config: dict) -> bool:
        return bool(
            settings.twilio_account_sid
            and settings.twilio_auth_token.get_secret_value()
            and (config.get("from_number") or settings.twilio_sms_from)
        )
