"""Base class for delivery channels."""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class DeliveryResult:
    success: bool
    channel: str
    recipient: str
    external_id: str | None = None
    error_message: str | None = None


class DeliveryChannel(ABC):
    """Abstract base class for all delivery channels."""

    channel_name: str = ""

    @abstractmethod
    async def send(
        self,
        recipient: str,
        subject: str,
        body: str,
        config: dict,
        html_body: str | None = None,
        attachments: list[dict] | None = None,
    ) -> DeliveryResult:
        """Send a message through this channel.

        Args:
            recipient: Email address, phone number, or webhook URL.
            subject: Message subject/title.
            body: Plain text body.
            config: Channel-specific configuration dict.
            html_body: Optional HTML body (for email).
            attachments: Optional list of attachment dicts.

        Returns:
            DeliveryResult with success status and metadata.
        """
        ...

    @abstractmethod
    async def validate_config(self, config: dict) -> bool:
        """Validate that the channel configuration is correct."""
        ...
