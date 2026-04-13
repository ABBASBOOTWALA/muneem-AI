"""Abstract scheduler interface."""

from abc import ABC, abstractmethod
from datetime import datetime


class Scheduler(ABC):
    @abstractmethod
    async def start(self) -> None:
        ...

    @abstractmethod
    async def shutdown(self) -> None:
        ...

    @abstractmethod
    async def add_job(
        self,
        job_id: str,
        func: callable,
        cron_expression: str,
        timezone: str,
        kwargs: dict | None = None,
    ) -> None:
        ...

    @abstractmethod
    async def remove_job(self, job_id: str) -> None:
        ...

    @abstractmethod
    async def update_job(
        self, job_id: str, cron_expression: str, timezone: str
    ) -> None:
        ...

    @abstractmethod
    async def get_next_run_time(self, job_id: str) -> datetime | None:
        ...

    @abstractmethod
    async def list_jobs(self) -> list[dict]:
        ...
