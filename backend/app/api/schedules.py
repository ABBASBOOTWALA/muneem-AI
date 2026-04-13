"""Schedule CRUD API + run-now functionality."""

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.database import get_db
from app.models.report_config import ReportConfig
from app.models.scheduled_job import ScheduledJob
from app.schemas.schedule import ScheduleCreate, ScheduleResponse, ScheduleUpdate
from app.services.scheduler.apscheduler_impl import get_scheduler
from app.services.scheduler.tasks import generate_and_deliver_report

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/schedules", tags=["schedules"])

DEV_TENANT_ID = "dev-tenant-001"


@router.get("", response_model=list[ScheduleResponse])
async def list_schedules(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(ScheduledJob)
        .where(ScheduledJob.tenant_id == DEV_TENANT_ID)
        .order_by(ScheduledJob.created_at.desc())
    )
    jobs = result.scalars().all()

    # Update next_run_at from scheduler
    scheduler = get_scheduler()
    for job in jobs:
        next_run = await scheduler.get_next_run_time(job.id)
        if next_run:
            job.next_run_at = next_run

    return jobs


@router.post("", response_model=ScheduleResponse)
async def create_schedule(body: ScheduleCreate, db: AsyncSession = Depends(get_db)):
    # Verify report config exists
    rc_result = await db.execute(
        select(ReportConfig).where(
            ReportConfig.id == body.report_config_id,
            ReportConfig.tenant_id == DEV_TENANT_ID,
        )
    )
    if not rc_result.scalar_one_or_none():
        raise NotFoundError("Report config not found")

    job = ScheduledJob(
        tenant_id=DEV_TENANT_ID,
        report_config_id=body.report_config_id,
        name=body.name,
        cron_expression=body.cron_expression,
        timezone=body.timezone,
        is_enabled=body.is_enabled,
    )
    db.add(job)
    await db.flush()
    await db.refresh(job)

    # Register with scheduler
    if body.is_enabled:
        scheduler = get_scheduler()
        await scheduler.add_job(
            job_id=job.id,
            func=generate_and_deliver_report,
            cron_expression=body.cron_expression,
            timezone=body.timezone,
            kwargs={
                "scheduled_job_id": job.id,
                "report_config_id": body.report_config_id,
                "tenant_id": DEV_TENANT_ID,
            },
        )
        next_run = await scheduler.get_next_run_time(job.id)
        if next_run:
            job.next_run_at = next_run

    logger.info("Created schedule %s: %s (%s)", job.id, body.cron_expression, body.timezone)
    return job


@router.get("/{schedule_id}", response_model=ScheduleResponse)
async def get_schedule(schedule_id: str, db: AsyncSession = Depends(get_db)):
    job = await _get_job(schedule_id, db)
    scheduler = get_scheduler()
    next_run = await scheduler.get_next_run_time(job.id)
    if next_run:
        job.next_run_at = next_run
    return job


@router.put("/{schedule_id}", response_model=ScheduleResponse)
async def update_schedule(
    schedule_id: str, body: ScheduleUpdate, db: AsyncSession = Depends(get_db)
):
    job = await _get_job(schedule_id, db)
    scheduler = get_scheduler()

    if body.name is not None:
        job.name = body.name
    if body.cron_expression is not None:
        job.cron_expression = body.cron_expression
    if body.timezone is not None:
        job.timezone = body.timezone
    if body.is_enabled is not None:
        job.is_enabled = body.is_enabled

    # Update scheduler
    if job.is_enabled:
        await scheduler.add_job(
            job_id=job.id,
            func=generate_and_deliver_report,
            cron_expression=job.cron_expression,
            timezone=job.timezone,
            kwargs={
                "scheduled_job_id": job.id,
                "report_config_id": job.report_config_id,
                "tenant_id": DEV_TENANT_ID,
            },
        )
        next_run = await scheduler.get_next_run_time(job.id)
        if next_run:
            job.next_run_at = next_run
    else:
        await scheduler.remove_job(job.id)
        job.next_run_at = None

    await db.flush()
    await db.refresh(job)
    return job


@router.delete("/{schedule_id}")
async def delete_schedule(schedule_id: str, db: AsyncSession = Depends(get_db)):
    job = await _get_job(schedule_id, db)
    scheduler = get_scheduler()
    await scheduler.remove_job(job.id)
    await db.delete(job)
    return {"message": "Schedule deleted"}


@router.post("/{schedule_id}/run-now")
async def run_schedule_now(schedule_id: str, db: AsyncSession = Depends(get_db)):
    """Trigger immediate execution of a scheduled job."""
    job = await _get_job(schedule_id, db)

    # Run the task immediately (not via scheduler, but directly)
    import asyncio
    asyncio.create_task(
        generate_and_deliver_report(
            scheduled_job_id=job.id,
            report_config_id=job.report_config_id,
            tenant_id=DEV_TENANT_ID,
        )
    )

    return {"message": "Job triggered", "schedule_id": schedule_id}


async def _get_job(schedule_id: str, db: AsyncSession) -> ScheduledJob:
    result = await db.execute(
        select(ScheduledJob).where(
            ScheduledJob.id == schedule_id,
            ScheduledJob.tenant_id == DEV_TENANT_ID,
        )
    )
    job = result.scalar_one_or_none()
    if not job:
        raise NotFoundError("Schedule not found")
    return job
