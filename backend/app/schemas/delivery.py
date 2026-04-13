from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class DeliveryConfigCreate(BaseModel):
    channel: str = Field(..., pattern="^(email|whatsapp|sms|slack)$")
    is_enabled: bool = True
    config: dict = Field(
        ...,
        description="Channel-specific config. "
        "Email: {recipients: [], cc: [], subject_template: ''}. "
        "WhatsApp: {phone_numbers: []}. "
        "SMS: {phone_numbers: [], max_length: 480}. "
        "Slack: {webhook_url: '', channel: ''}.",
    )


class DeliveryConfigUpdate(BaseModel):
    is_enabled: bool | None = None
    config: dict | None = None


class DeliveryConfigResponse(BaseModel):
    id: str
    tenant_id: str
    report_config_id: str
    channel: str
    is_enabled: bool
    config: Any
    retry_count: int
    created_at: datetime

    model_config = {"from_attributes": True}


class DeliveryLogResponse(BaseModel):
    id: str
    tenant_id: str
    generated_report_id: str
    delivery_config_id: str
    channel: str
    recipient: str
    status: str
    external_id: str | None
    error_message: str | None
    attempted_at: datetime
    delivered_at: datetime | None

    model_config = {"from_attributes": True}


class TestDeliveryRequest(BaseModel):
    """Send a test message to verify delivery config works."""
    pass
