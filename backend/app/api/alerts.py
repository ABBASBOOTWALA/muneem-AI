"""Alerts API - list, acknowledge, summary."""

import logging

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.database import get_db
from app.models.alert_log import AlertLog

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/alerts", tags=["alerts"])

DEV_TENANT_ID = "dev-tenant-001"


class AlertResponse:
    pass


@router.get("")
async def list_alerts(
    severity: str | None = Query(None),
    acknowledged: bool | None = Query(None),
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    """List alerts, optionally filtered."""
    query = select(AlertLog).where(AlertLog.tenant_id == DEV_TENANT_ID)

    if severity:
        query = query.where(AlertLog.severity == severity)
    if acknowledged is not None:
        query = query.where(AlertLog.is_acknowledged == acknowledged)

    query = query.order_by(AlertLog.created_at.desc()).limit(limit)
    result = await db.execute(query)
    alerts = result.scalars().all()

    return [
        {
            "id": a.id,
            "alert_type": a.alert_type,
            "severity": a.severity,
            "title": a.title,
            "description": a.description,
            "data_snapshot": a.data_snapshot,
            "is_acknowledged": a.is_acknowledged,
            "created_at": a.created_at.isoformat() if a.created_at else None,
        }
        for a in alerts
    ]


@router.post("/{alert_id}/acknowledge")
async def acknowledge_alert(alert_id: str, db: AsyncSession = Depends(get_db)):
    from datetime import datetime, timezone

    result = await db.execute(
        select(AlertLog).where(
            AlertLog.id == alert_id,
            AlertLog.tenant_id == DEV_TENANT_ID,
        )
    )
    alert = result.scalar_one_or_none()
    if not alert:
        raise NotFoundError("Alert not found")

    alert.is_acknowledged = True
    alert.acknowledged_at = datetime.now(timezone.utc)
    await db.flush()

    return {"message": "Alert acknowledged", "id": alert_id}


@router.get("/summary")
async def alert_summary(db: AsyncSession = Depends(get_db)):
    """Get alert counts by severity."""
    result = await db.execute(
        select(AlertLog.severity, func.count(AlertLog.id))
        .where(
            AlertLog.tenant_id == DEV_TENANT_ID,
            AlertLog.is_acknowledged == False,
        )
        .group_by(AlertLog.severity)
    )
    counts = {row[0]: row[1] for row in result.all()}

    return {
        "critical": counts.get("critical", 0),
        "warning": counts.get("warning", 0),
        "info": counts.get("info", 0),
        "total_unacknowledged": sum(counts.values()),
    }
