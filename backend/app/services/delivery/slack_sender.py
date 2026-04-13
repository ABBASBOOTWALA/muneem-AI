"""Slack webhook delivery channel using Block Kit."""

import logging

import httpx

from app.config import settings
from app.core.retry import retry
from app.services.delivery.base import DeliveryChannel, DeliveryResult

logger = logging.getLogger(__name__)


class SlackSender(DeliveryChannel):
    channel_name = "slack"

    @retry(max_attempts=3, backoff_base=2.0, retryable_exceptions=(httpx.HTTPError,))
    async def send(
        self,
        recipient: str,
        subject: str,
        body: str,
        config: dict,
        html_body: str | None = None,
        attachments: list[dict] | None = None,
    ) -> DeliveryResult:
        webhook_url = config.get("webhook_url", recipient) or settings.slack_webhook_url
        if not webhook_url:
            return DeliveryResult(
                success=False,
                channel="slack",
                recipient=recipient,
                error_message="Slack webhook URL not configured",
            )

        try:
            blocks = self._build_blocks(subject, body)

            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    webhook_url,
                    json={"text": f"{subject}\n{body[:500]}", "blocks": blocks},
                )

            success = response.status_code == 200
            return DeliveryResult(
                success=success,
                channel="slack",
                recipient=config.get("channel", webhook_url[:50]),
                error_message=None if success else f"Status {response.status_code}: {response.text}",
            )

        except Exception as e:
            logger.error("Slack delivery failed: %s", str(e))
            return DeliveryResult(
                success=False,
                channel="slack",
                recipient=config.get("channel", "slack"),
                error_message=str(e),
            )

    def _build_blocks(self, subject: str, body: str) -> list[dict]:
        """Build Slack Block Kit blocks for rich display."""
        blocks = [
            {
                "type": "header",
                "text": {"type": "plain_text", "text": subject[:150], "emoji": True},
            },
            {"type": "divider"},
        ]

        # Split body into sections (Slack has 3000 char limit per block)
        chunks = self._chunk_text(body, 2900)
        for chunk in chunks[:10]:  # Max 10 sections
            blocks.append({
                "type": "section",
                "text": {"type": "mrkdwn", "text": chunk},
            })

        return blocks

    def _chunk_text(self, text: str, max_size: int) -> list[str]:
        """Split text into chunks respecting line boundaries."""
        if len(text) <= max_size:
            return [text]

        chunks = []
        current = ""
        for line in text.split("\n"):
            if len(current) + len(line) + 1 > max_size:
                if current:
                    chunks.append(current)
                current = line
            else:
                current = current + "\n" + line if current else line

        if current:
            chunks.append(current)

        return chunks

    async def validate_config(self, config: dict) -> bool:
        return bool(config.get("webhook_url") or settings.slack_webhook_url)
