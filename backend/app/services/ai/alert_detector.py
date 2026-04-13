"""Alert detector - collects and prioritizes alerts from analysis results."""

import logging
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.alert_log import AlertLog
from app.services.analysis.base import AlertItem, FullAnalysisResult

logger = logging.getLogger(__name__)


def collect_alerts(analysis: FullAnalysisResult) -> list[AlertItem]:
    """Collect all alerts from analysis results, sorted by severity."""
    all_alerts: list[AlertItem] = []

    for module_result in analysis.modules.values():
        all_alerts.extend(module_result.alerts)

    all_alerts.extend(analysis.cross_module_alerts)

    # Sort: critical first, then warning, then info
    severity_order = {"critical": 0, "warning": 1, "info": 2}
    all_alerts.sort(key=lambda a: severity_order.get(a.severity, 3))

    return all_alerts


async def store_alerts(
    db: AsyncSession,
    tenant_id: str,
    alerts: list[AlertItem],
    report_config_id: str | None = None,
    generated_report_id: str | None = None,
) -> list[AlertLog]:
    """Persist alerts to the database."""
    alert_logs = []
    for alert in alerts:
        log = AlertLog(
            tenant_id=tenant_id,
            report_config_id=report_config_id,
            generated_report_id=generated_report_id,
            alert_type=alert.alert_type,
            severity=alert.severity,
            title=alert.title,
            description=alert.description,
            data_snapshot=alert.data,
        )
        db.add(log)
        alert_logs.append(log)

    if alert_logs:
        await db.flush()
        logger.info("Stored %d alerts for tenant %s", len(alert_logs), tenant_id)

    return alert_logs


def format_alerts_for_delivery(alerts: list[AlertItem], max_alerts: int = 10) -> str:
    """Format alerts as a readable string for delivery channels."""
    if not alerts:
        return "No alerts requiring attention."

    lines = []
    critical = [a for a in alerts if a.severity == "critical"]
    warnings = [a for a in alerts if a.severity == "warning"]
    info = [a for a in alerts if a.severity == "info"]

    if critical:
        lines.append(f"🔴 CRITICAL ({len(critical)}):")
        for a in critical[:max_alerts]:
            lines.append(f"  • {a.title}")
            lines.append(f"    {a.description}")

    if warnings:
        lines.append(f"⚠️ WARNINGS ({len(warnings)}):")
        for a in warnings[:max_alerts]:
            lines.append(f"  • {a.title}")

    if info:
        lines.append(f"ℹ️ INFO ({len(info)}):")
        for a in info[:max_alerts]:
            lines.append(f"  • {a.title}")

    return "\n".join(lines)
