import logging
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, ValidationError
from app.core.locale import get_locale_config
from app.database import get_db
from app.models.data_source import DataSource
from app.models.generated_report import GeneratedReport
from app.models.report_config import ReportConfig
from app.schemas.report import (
    AnalysisOnlyResponse,
    GenerateReportRequest,
    GeneratedReportResponse,
    ReportConfigCreate,
    ReportConfigResponse,
)
from app.models.delivery_config import DeliveryConfig
from app.services.ai.alert_detector import collect_alerts, store_alerts
from app.services.ai.report_generator import ReportGenerator
from app.services.analysis.engine import run_analysis_for_report
from app.services.delivery.dispatcher import dispatch_report

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/report-configs", tags=["reports"])

DEV_TENANT_ID = "dev-tenant-001"


@router.get("", response_model=list[ReportConfigResponse])
async def list_report_configs(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(ReportConfig)
        .where(ReportConfig.tenant_id == DEV_TENANT_ID)
        .order_by(ReportConfig.created_at.desc())
    )
    return result.scalars().all()


@router.post("", response_model=ReportConfigResponse)
async def create_report_config(body: ReportConfigCreate, db: AsyncSession = Depends(get_db)):
    # Validate data sources exist
    for ds_id in body.data_source_ids:
        result = await db.execute(
            select(DataSource).where(DataSource.id == ds_id, DataSource.tenant_id == DEV_TENANT_ID)
        )
        if not result.scalar_one_or_none():
            raise NotFoundError(f"Data source not found: {ds_id}")

    config = ReportConfig(
        tenant_id=DEV_TENANT_ID,
        name=body.name,
        modules=body.modules,
        data_source_ids=body.data_source_ids,
        language=body.language,
        verbosity=body.verbosity,
        tone=body.tone,
        thresholds=body.thresholds,
        comparison_period=body.comparison_period,
    )
    db.add(config)
    await db.flush()
    await db.refresh(config)
    return config


@router.get("/{config_id}", response_model=ReportConfigResponse)
async def get_report_config(config_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(ReportConfig).where(
            ReportConfig.id == config_id, ReportConfig.tenant_id == DEV_TENANT_ID
        )
    )
    config = result.scalar_one_or_none()
    if not config:
        raise NotFoundError("Report config not found")
    return config


@router.post("/{config_id}/analyze", response_model=AnalysisOnlyResponse)
async def run_analysis(
    config_id: str,
    body: GenerateReportRequest | None = None,
    db: AsyncSession = Depends(get_db),
):
    """Run analysis engine on the configured data sources (without AI report generation)."""
    result = await db.execute(
        select(ReportConfig).where(
            ReportConfig.id == config_id, ReportConfig.tenant_id == DEV_TENANT_ID
        )
    )
    config = result.scalar_one_or_none()
    if not config:
        raise NotFoundError("Report config not found")

    report_date = (body.report_date if body and body.report_date else date.today())
    locale = get_locale_config()

    analysis = await run_analysis_for_report(
        db=db,
        tenant_id=DEV_TENANT_ID,
        data_source_ids=config.data_source_ids,
        enabled_modules=config.modules,
        report_date=report_date,
        locale=locale,
        thresholds=config.thresholds,
    )

    return AnalysisOnlyResponse(
        tenant_id=analysis.tenant_id,
        report_date=analysis.report_date,
        modules={
            name: mod.model_dump() for name, mod in analysis.modules.items()
        },
        cross_module_alerts=[a.model_dump() for a in analysis.cross_module_alerts],
        data_quality=analysis.data_quality,
    )


@router.post("/{config_id}/generate", response_model=GeneratedReportResponse)
async def generate_report(
    config_id: str,
    body: GenerateReportRequest | None = None,
    db: AsyncSession = Depends(get_db),
):
    """Run analysis + AI report generation. Produces full natural-language report."""
    result = await db.execute(
        select(ReportConfig).where(
            ReportConfig.id == config_id, ReportConfig.tenant_id == DEV_TENANT_ID
        )
    )
    config = result.scalar_one_or_none()
    if not config:
        raise NotFoundError("Report config not found")

    report_date = (body.report_date if body and body.report_date else date.today())
    locale = get_locale_config()

    # Step 1: Run analysis
    logger.info("Running analysis for config %s, date %s", config_id, report_date)
    analysis = await run_analysis_for_report(
        db=db,
        tenant_id=DEV_TENANT_ID,
        data_source_ids=config.data_source_ids,
        enabled_modules=config.modules,
        report_date=report_date,
        locale=locale,
        thresholds=config.thresholds,
    )

    # Step 2: Generate AI report
    logger.info("Generating AI report for config %s", config_id)
    generator = ReportGenerator(locale=locale)
    ai_result = await generator.generate(
        analysis=analysis,
        tenant_name="Your Business",
        language=config.language,
        verbosity=config.verbosity,
        tone=config.tone,
        comparison_period=config.comparison_period,
    )

    # Step 3: Collect and store alerts
    alerts = collect_alerts(analysis)
    alerts_data = [a.model_dump() for a in alerts]

    # Step 4: Save generated report
    report = GeneratedReport(
        tenant_id=DEV_TENANT_ID,
        report_config_id=config_id,
        report_date=report_date,
        raw_analysis={
            name: mod.model_dump() for name, mod in analysis.modules.items()
        },
        narrative=ai_result["narrative"],
        executive_summary=ai_result["executive_summary"],
        alerts=alerts_data,
        generation_time_ms=ai_result["generation_time_ms"],
        claude_model=ai_result["model"],
        token_usage=ai_result["token_usage"],
        status="generated",
    )
    db.add(report)
    await db.flush()
    await db.refresh(report)

    # Store alerts in alert_logs table
    await store_alerts(
        db=db,
        tenant_id=DEV_TENANT_ID,
        alerts=alerts,
        report_config_id=config_id,
        generated_report_id=report.id,
    )

    # Step 5: Dispatch to delivery channels
    dc_result = await db.execute(
        select(DeliveryConfig).where(
            DeliveryConfig.report_config_id == config_id,
            DeliveryConfig.tenant_id == DEV_TENANT_ID,
            DeliveryConfig.is_enabled == True,
        )
    )
    delivery_configs_db = dc_result.scalars().all()
    if delivery_configs_db:
        dc_dicts = [
            {"id": dc.id, "channel": dc.channel, "config": dc.config, "is_enabled": dc.is_enabled}
            for dc in delivery_configs_db
        ]
        subject = f"Daily Business Report - {report_date.isoformat()}"

        # Render HTML for email
        from app.services.delivery.email_sender import EmailSender
        email_sender = EmailSender()
        html_body = email_sender.render_html(
            narrative=ai_result["narrative"],
            executive_summary=ai_result["executive_summary"] or "",
            alerts=alerts_data,
            report_date=report_date.isoformat(),
        )

        await dispatch_report(
            db=db,
            tenant_id=DEV_TENANT_ID,
            generated_report_id=report.id,
            delivery_configs=dc_dicts,
            subject=subject,
            plain_text_body=ai_result["narrative"],
            html_body=html_body,
            executive_summary=ai_result["executive_summary"],
        )
        report.status = "delivered"
        await db.flush()

    logger.info(
        "Report generated: %s (time: %dms, tokens: %s)",
        report.id,
        ai_result["generation_time_ms"],
        ai_result.get("token_usage"),
    )
    return report


@router.get("/{config_id}/reports", response_model=list[GeneratedReportResponse])
async def list_generated_reports(
    config_id: str,
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """List generated reports for a config, newest first."""
    result = await db.execute(
        select(GeneratedReport)
        .where(
            GeneratedReport.report_config_id == config_id,
            GeneratedReport.tenant_id == DEV_TENANT_ID,
        )
        .order_by(GeneratedReport.created_at.desc())
        .limit(limit)
    )
    return result.scalars().all()


@router.get("/{config_id}/reports/{report_id}", response_model=GeneratedReportResponse)
async def get_generated_report(
    config_id: str,
    report_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get a specific generated report."""
    result = await db.execute(
        select(GeneratedReport).where(
            GeneratedReport.id == report_id,
            GeneratedReport.report_config_id == config_id,
            GeneratedReport.tenant_id == DEV_TENANT_ID,
        )
    )
    report = result.scalar_one_or_none()
    if not report:
        raise NotFoundError("Report not found")
    return report
