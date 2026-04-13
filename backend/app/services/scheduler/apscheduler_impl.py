"""APScheduler implementation for local development."""

import logging
from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.services.scheduler.base import Scheduler

logger = logging.getLogger(__name__)


class APSchedulerImpl(Scheduler):
    def __init__(self):
        self._scheduler = AsyncIOScheduler()

    async def start(self) -> None:
        if not self._scheduler.running:
            self._scheduler.start()
            logger.info("APScheduler started")

    async def shutdown(self) -> None:
        if self._scheduler.running:
            self._scheduler.shutdown(wait=False)
            logger.info("APScheduler shut down")

    async def add_job(
        self,
        job_id: str,
        func: callable,
        cron_expression: str,
        timezone: str,
        kwargs: dict | None = None,
    ) -> None:
        trigger = self._parse_cron(cron_expression, timezone)
        self._scheduler.add_job(
            func,
            trigger=trigger,
            id=job_id,
            kwargs=kwargs or {},
            replace_existing=True,
            misfire_grace_time=3600,
        )
        next_run = self._scheduler.get_job(job_id)
        logger.info(
            "Added job %s: %s (%s), next run: %s",
            job_id, cron_expression, timezone,
            next_run.next_run_time if next_run else "N/A",
        )

    async def remove_job(self, job_id: str) -> None:
        try:
            self._scheduler.remove_job(job_id)
            logger.info("Removed job %s", job_id)
        except Exception:
            logger.warning("Job %s not found for removal", job_id)

    async def update_job(
        self, job_id: str, cron_expression: str, timezone: str
    ) -> None:
        trigger = self._parse_cron(cron_expression, timezone)
        try:
            self._scheduler.reschedule_job(job_id, trigger=trigger)
            logger.info("Updated job %s: %s (%s)", job_id, cron_expression, timezone)
        except Exception:
            logger.warning("Job %s not found for update", job_id)

    async def get_next_run_time(self, job_id: str) -> datetime | None:
        job = self._scheduler.get_job(job_id)
        return job.next_run_time if job else None

    async def list_jobs(self) -> list[dict]:
        jobs = []
        for job in self._scheduler.get_jobs():
            jobs.append({
                "id": job.id,
                "next_run_time": job.next_run_time.isoformat() if job.next_run_time else None,
                "name": job.name,
            })
        return jobs

    def _parse_cron(self, cron_expression: str, timezone: str) -> CronTrigger:
        """Parse a cron expression into an APScheduler CronTrigger."""
        parts = cron_expression.strip().split()
        if len(parts) == 5:
            minute, hour, day, month, day_of_week = parts
            return CronTrigger(
                minute=minute,
                hour=hour,
                day=day,
                month=month,
                day_of_week=day_of_week,
                timezone=timezone,
            )
        elif len(parts) == 6:
            second, minute, hour, day, month, day_of_week = parts
            return CronTrigger(
                second=second,
                minute=minute,
                hour=hour,
                day=day,
                month=month,
                day_of_week=day_of_week,
                timezone=timezone,
            )
        else:
            raise ValueError(f"Invalid cron expression: {cron_expression}")


# Singleton instance
_scheduler_instance: APSchedulerImpl | None = None


def get_scheduler() -> APSchedulerImpl:
    global _scheduler_instance
    if _scheduler_instance is None:
        _scheduler_instance = APSchedulerImpl()
    return _scheduler_instance
