from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field


class ReportConfigCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    modules: list[str]
    data_source_ids: list[str]
    language: str = "en"
    verbosity: str = "medium"
    tone: str = "professional"
    thresholds: dict = Field(default_factory=dict)
    comparison_period: str = "previous_day"


class ReportConfigResponse(BaseModel):
    id: str
    tenant_id: str
    name: str
    modules: Any
    data_source_ids: Any
    language: str
    verbosity: str
    tone: str
    thresholds: Any
    comparison_period: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class GenerateReportRequest(BaseModel):
    report_date: date | None = None


class GeneratedReportResponse(BaseModel):
    id: str
    tenant_id: str
    report_config_id: str
    report_date: date
    raw_analysis: Any
    narrative: str
    executive_summary: str | None
    alerts: Any
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class AnalysisOnlyResponse(BaseModel):
    """Response for running analysis without AI generation."""
    tenant_id: str
    report_date: date
    modules: dict[str, Any]
    cross_module_alerts: list[Any]
    data_quality: dict[str, Any]
