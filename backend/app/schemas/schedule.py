from datetime import datetime

from pydantic import BaseModel, Field


class ScheduleCreate(BaseModel):
    report_config_id: str
    name: str = Field(..., min_length=1, max_length=255)
    cron_expression: str = Field(
        ...,
        min_length=5,
        description="Cron expression (5-part: min hour day month dow). E.g. '0 8 * * *' = daily 8 AM",
    )
    timezone: str = Field(default="Asia/Kolkata")
    is_enabled: bool = True


class ScheduleUpdate(BaseModel):
    name: str | None = None
    cron_expression: str | None = None
    timezone: str | None = None
    is_enabled: bool | None = None


class ScheduleResponse(BaseModel):
    id: str
    tenant_id: str
    report_config_id: str
    name: str
    cron_expression: str
    timezone: str
    is_enabled: bool
    last_run_at: datetime | None
    next_run_at: datetime | None
    last_status: str | None
    error_message: str | None
    created_at: datetime

    model_config = {"from_attributes": True}
