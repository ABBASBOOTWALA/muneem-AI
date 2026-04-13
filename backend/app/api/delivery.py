"""Delivery configuration and management API."""

import logging

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.database import get_db
from app.models.delivery_config import DeliveryConfig
from app.models.delivery_log import DeliveryLog
from app.models.report_config import ReportConfig
from app.schemas.delivery import (
    DeliveryConfigCreate,
    DeliveryConfigResponse,
    DeliveryConfigUpdate,
    DeliveryLogResponse,
    TestDeliveryRequest,
)
from app.services.delivery.dispatcher import CHANNEL_MAP

logger = logging.getLogger(__name__)

router = APIRouter(tags=["delivery"])

DEV_TENANT_ID = "dev-tenant-001"


@router.get(
    "/report-configs/{config_id}/delivery",
    response_model=list[DeliveryConfigResponse],
)
async def list_delivery_configs(config_id: str, db: AsyncSession = Depends(get_db)):
    """List delivery configs for a report config."""
    await _verify_report_config(config_id, db)
    result = await db.execute(
        select(DeliveryConfig).where(
            DeliveryConfig.report_config_id == config_id,
            DeliveryConfig.tenant_id == DEV_TENANT_ID,
        )
    )
    return result.scalars().all()


@router.post(
    "/report-configs/{config_id}/delivery",
    response_model=DeliveryConfigResponse,
)
async def create_delivery_config(
    config_id: str,
    body: DeliveryConfigCreate,
    db: AsyncSession = Depends(get_db),
):
    """Add a delivery channel to a report config."""
    await _verify_report_config(config_id, db)

    dc = DeliveryConfig(
        tenant_id=DEV_TENANT_ID,
        report_config_id=config_id,
        channel=body.channel,
        is_enabled=body.is_enabled,
        config=body.config,
    )
    db.add(dc)
    await db.flush()
    await db.refresh(dc)
    return dc


@router.put("/delivery-configs/{dc_id}", response_model=DeliveryConfigResponse)
async def update_delivery_config(
    dc_id: str,
    body: DeliveryConfigUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update a delivery config."""
    result = await db.execute(
        select(DeliveryConfig).where(
            DeliveryConfig.id == dc_id,
            DeliveryConfig.tenant_id == DEV_TENANT_ID,
        )
    )
    dc = result.scalar_one_or_none()
    if not dc:
        raise NotFoundError("Delivery config not found")

    if body.is_enabled is not None:
        dc.is_enabled = body.is_enabled
    if body.config is not None:
        dc.config = body.config

    await db.flush()
    await db.refresh(dc)
    return dc


@router.delete("/delivery-configs/{dc_id}")
async def delete_delivery_config(dc_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(DeliveryConfig).where(
            DeliveryConfig.id == dc_id,
            DeliveryConfig.tenant_id == DEV_TENANT_ID,
        )
    )
    dc = result.scalar_one_or_none()
    if not dc:
        raise NotFoundError("Delivery config not found")
    await db.delete(dc)
    return {"message": "Delivery config deleted"}


@router.post("/delivery-configs/{dc_id}/test")
async def test_delivery(
    dc_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Send a test message through this delivery channel."""
    result = await db.execute(
        select(DeliveryConfig).where(
            DeliveryConfig.id == dc_id,
            DeliveryConfig.tenant_id == DEV_TENANT_ID,
        )
    )
    dc = result.scalar_one_or_none()
    if not dc:
        raise NotFoundError("Delivery config not found")

    channel_cls = CHANNEL_MAP.get(dc.channel)
    if not channel_cls:
        raise NotFoundError(f"Unknown channel: {dc.channel}")

    channel = channel_cls()

    # Validate config first
    is_valid = await channel.validate_config(dc.config)

    if not is_valid:
        return {
            "success": False,
            "channel": dc.channel,
            "message": f"{dc.channel} is not configured. Please set the required API keys in .env",
        }

    # Determine recipient
    from app.services.delivery.dispatcher import _get_recipients
    recipients = _get_recipients(dc.channel, dc.config)
    if not recipients:
        return {
            "success": False,
            "channel": dc.channel,
            "message": "No recipients configured",
        }

    # Send test message
    test_subject = "Test - Daily Business Report"
    test_body = (
        "This is a test message from the Daily Business Report Generator.\n\n"
        "If you received this, your delivery channel is configured correctly!\n\n"
        "Report Date: 2026-04-12\n"
        "Revenue Today: 18,850.00\n"
        "Orders: 3\n"
        "Alerts: GSTR-1 filing due tomorrow"
    )

    html_body = None
    if dc.channel == "email":
        html_body = channel.render_html(
            narrative=test_body,
            executive_summary="This is a test report delivery.",
            alerts=[{"severity": "info", "title": "Test Alert", "description": "This is a test alert."}],
            report_date="2026-04-12",
        )

    delivery_result = await channel.send(
        recipient=recipients[0],
        subject=test_subject,
        body=test_body,
        config=dc.config,
        html_body=html_body,
    )

    return {
        "success": delivery_result.success,
        "channel": dc.channel,
        "recipient": delivery_result.recipient,
        "external_id": delivery_result.external_id,
        "message": "Test sent successfully" if delivery_result.success else delivery_result.error_message,
    }


@router.get(
    "/delivery-logs",
    response_model=list[DeliveryLogResponse],
)
async def list_delivery_logs(
    report_id: str | None = Query(None),
    channel: str | None = Query(None),
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    """List delivery logs, optionally filtered by report or channel."""
    query = select(DeliveryLog).where(DeliveryLog.tenant_id == DEV_TENANT_ID)

    if report_id:
        query = query.where(DeliveryLog.generated_report_id == report_id)
    if channel:
        query = query.where(DeliveryLog.channel == channel)

    query = query.order_by(DeliveryLog.attempted_at.desc()).limit(limit)
    result = await db.execute(query)
    return result.scalars().all()


async def _verify_report_config(config_id: str, db: AsyncSession) -> ReportConfig:
    result = await db.execute(
        select(ReportConfig).where(
            ReportConfig.id == config_id,
            ReportConfig.tenant_id == DEV_TENANT_ID,
        )
    )
    config = result.scalar_one_or_none()
    if not config:
        raise NotFoundError("Report config not found")
    return config
