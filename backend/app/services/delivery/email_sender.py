"""SendGrid email delivery channel."""

import logging
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from app.config import settings
from app.core.retry import retry
from app.services.delivery.base import DeliveryChannel, DeliveryResult

logger = logging.getLogger(__name__)

TEMPLATES_DIR = Path(__file__).parent.parent.parent / "templates" / "email"
_jinja_env = Environment(loader=FileSystemLoader(str(TEMPLATES_DIR)), autoescape=True)


class EmailSender(DeliveryChannel):
    channel_name = "email"

    def render_html(
        self,
        narrative: str,
        executive_summary: str,
        alerts: list[dict],
        report_date: str,
        tenant_name: str = "Your Business",
    ) -> str:
        """Render the HTML email template."""
        template = _jinja_env.get_template("report.html")
        return template.render(
            narrative=narrative,
            executive_summary=executive_summary,
            alerts=alerts,
            report_date=report_date,
            tenant_name=tenant_name,
            year="2026",
        )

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
        api_key = settings.sendgrid_api_key.get_secret_value()
        if not api_key:
            return DeliveryResult(
                success=False,
                channel="email",
                recipient=recipient,
                error_message="SENDGRID_API_KEY not configured",
            )

        try:
            from sendgrid import SendGridAPIClient
            from sendgrid.helpers.mail import (
                Attachment,
                Content,
                Disposition,
                FileContent,
                FileName,
                FileType,
                Mail,
                To,
            )

            from_email = config.get("from_email", settings.sendgrid_from_email)
            from_name = config.get("from_name", settings.sendgrid_from_name)

            message = Mail(
                from_email=(from_email, from_name),
                to_emails=recipient,
                subject=subject,
            )

            if html_body:
                message.content = [
                    Content("text/plain", body),
                    Content("text/html", html_body),
                ]
            else:
                message.content = [Content("text/plain", body)]

            # CC recipients
            cc_list = config.get("cc", [])
            for cc in cc_list:
                message.add_to(To(cc))

            sg = SendGridAPIClient(api_key)
            response = sg.send(message)

            success = response.status_code in (200, 201, 202)
            return DeliveryResult(
                success=success,
                channel="email",
                recipient=recipient,
                external_id=response.headers.get("X-Message-Id", ""),
                error_message=None if success else f"Status {response.status_code}",
            )

        except Exception as e:
            logger.error("Email delivery failed to %s: %s", recipient, str(e))
            return DeliveryResult(
                success=False,
                channel="email",
                recipient=recipient,
                error_message=str(e),
            )

    async def validate_config(self, config: dict) -> bool:
        return bool(settings.sendgrid_api_key.get_secret_value())
