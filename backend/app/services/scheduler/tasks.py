"""Scheduled task definitions - the main report generation pipeline."""

import logging
from datetime import date, datetime, timezone

from sqlalchemy import select

from app.core.locale import get_locale_config
from app.database import async_session_factory
from app.models.delivery_config import DeliveryConfig
from app.models.generated_report import GeneratedReport
from app.models.report_config import ReportConfig
from app.models.scheduled_job import ScheduledJob
from app.services.ai.alert_detector import collect_alerts, store_alerts
from app.services.ai.report_generator import ReportGenerator
from app.services.analysis.engine import run_analysis_for_report
from app.services.delivery.dispatcher import dispatch_report
from app.services.delivery.email_sender import EmailSender

logger = logging.getLogger(__name__)


async def generate_and_deliver_report(
    scheduled_job_id: str,
    report_config_id: str,
    tenant_id: str,
) -> None:
    """Main scheduled task: sync data -> analyze -> generate AI report -> deliver.

    This runs outside the request lifecycle, so it creates its own DB session.
    """
    logger.info(
        "Scheduled task started: job=%s, config=%s, tenant=%s",
        scheduled_job_id, report_config_id, tenant_id,
    )

    async with async_session_factory() as db:
        try:
            # Update job status
            job_result = await db.execute(
                select(ScheduledJob).where(ScheduledJob.id == scheduled_job_id)
            )
            job = job_result.scalar_one_or_none()
            if job:
                job.last_run_at = datetime.now(timezone.utc)
                job.last_status = "running"

            # Load report config
            config_result = await db.execute(
                select(ReportConfig).where(
                    ReportConfig.id == report_config_id,
                    ReportConfig.tenant_id == tenant_id,
                )
            )
            config = config_result.scalar_one_or_none()
            if not config:
                logger.error("Report config %s not found", report_config_id)
                if job:
                    job.last_status = "failed"
                    job.error_message = "Report config not found"
                await db.commit()
                return

            report_date = date.today()
            locale = get_locale_config()

            # Step 1: Run analysis
            logger.info("Step 1: Running analysis")
            analysis = await run_analysis_for_report(
                db=db,
                tenant_id=tenant_id,
                data_source_ids=config.data_source_ids,
                enabled_modules=config.modules,
                report_date=report_date,
                locale=locale,
                thresholds=config.thresholds,
            )

            # Step 2: Generate AI report
            logger.info("Step 2: Generating AI report")
            generator = ReportGenerator(locale=locale)
            ai_result = await generator.generate(
                analysis=analysis,
                tenant_name="Your Business",
                language=config.language,
                verbosity=config.verbosity,
                tone=config.tone,
                comparison_period=config.comparison_period,
            )

            # Step 3: Collect alerts
            alerts = collect_alerts(analysis)
            alerts_data = [a.model_dump() for a in alerts]

            # Step 4: Save report
            report = GeneratedReport(
                tenant_id=tenant_id,
                report_config_id=report_config_id,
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

            # Store alerts
            await store_alerts(
                db=db,
                tenant_id=tenant_id,
                alerts=alerts,
                report_config_id=report_config_id,
                generated_report_id=report.id,
            )

            # Step 5: Deliver
            logger.info("Step 5: Dispatching deliveries")
            dc_result = await db.execute(
                select(DeliveryConfig).where(
                    DeliveryConfig.report_config_id == report_config_id,
                    DeliveryConfig.tenant_id == tenant_id,
                    DeliveryConfig.is_enabled == True,
                )
            )
            delivery_configs_db = dc_result.scalars().all()

            if delivery_configs_db:
                dc_dicts = [
                    {"id": dc.id, "channel": dc.channel, "config": dc.config, "is_enabled": True}
                    for dc in delivery_configs_db
                ]
                subject = f"Daily Business Report - {report_date.isoformat()}"

                email_sender = EmailSender()
                html_body = email_sender.render_html(
                    narrative=ai_result["narrative"],
                    executive_summary=ai_result["executive_summary"] or "",
                    alerts=alerts_data,
                    report_date=report_date.isoformat(),
                )

                await dispatch_report(
                    db=db,
                    tenant_id=tenant_id,
                    generated_report_id=report.id,
                    delivery_configs=dc_dicts,
                    subject=subject,
                    plain_text_body=ai_result["narrative"],
                    html_body=html_body,
                    executive_summary=ai_result["executive_summary"],
                )
                report.status = "delivered"

            # Update job status
            if job:
                job.last_status = "success"
                job.error_message = None

            await db.commit()
            logger.info(
                "Scheduled task completed: job=%s, report=%s",
                scheduled_job_id, report.id,
            )

        except Exception as e:
            logger.exception("Scheduled task failed: job=%s, error=%s", scheduled_job_id, str(e))
            await db.rollback()

            # Try to update job status
            try:
                async with async_session_factory() as db2:
                    job_result = await db2.execute(
                        select(ScheduledJob).where(ScheduledJob.id == scheduled_job_id)
                    )
                    job = job_result.scalar_one_or_none()
                    if job:
                        job.last_status = "failed"
                        job.error_message = str(e)[:500]
                    await db2.commit()
            except Exception:
                pass
