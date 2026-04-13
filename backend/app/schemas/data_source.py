from datetime import datetime

from pydantic import BaseModel, Field


class DataSourceCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    source_type: str = Field(..., pattern="^(csv_upload|xlsx_upload|google_sheet)$")


class DataSourceUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=255)
    refresh_interval_minutes: int | None = None


class GoogleSheetConnect(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    sheet_id: str = Field(..., min_length=1)
    sheet_name: str | None = None


class DataSourceResponse(BaseModel):
    id: str
    tenant_id: str
    name: str
    source_type: str
    file_path: str | None = None
    original_filename: str | None = None
    file_size_bytes: int | None = None
    sheet_id: str | None = None
    sheet_name: str | None = None
    refresh_interval_minutes: int | None = None
    last_synced_at: datetime | None = None
    row_count: int | None = None
    status: str
    error_message: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ColumnInfo(BaseModel):
    name: str
    detected_type: str
    sample_values: list[str]
    null_count: int
    unique_count: int
    total_count: int


class DataSourceColumnsResponse(BaseModel):
    data_source_id: str
    columns: list[ColumnInfo]


class DataSourcePreviewResponse(BaseModel):
    data_source_id: str
    columns: list[str]
    rows: list[dict]
    total_rows: int
