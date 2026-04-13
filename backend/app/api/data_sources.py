import logging
import uuid
from pathlib import Path

import pandas as pd
from fastapi import APIRouter, Depends, Query, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, ValidationError
from app.database import get_db
from app.models.data_source import DataSource
from app.schemas.data_source import (
    ColumnInfo,
    DataSourceColumnsResponse,
    DataSourcePreviewResponse,
    DataSourceResponse,
    DataSourceUpdate,
)
from app.services.data_ingestion.csv_parser import parse_csv
from app.services.data_ingestion.xlsx_parser import parse_xlsx

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/data-sources", tags=["data-sources"])

UPLOAD_DIR = Path("uploads")
# Placeholder tenant_id for dev (until auth is implemented)
DEV_TENANT_ID = "dev-tenant-001"


def _get_upload_dir(tenant_id: str) -> Path:
    path = UPLOAD_DIR / tenant_id
    path.mkdir(parents=True, exist_ok=True)
    return path


@router.get("", response_model=list[DataSourceResponse])
async def list_data_sources(db: AsyncSession = Depends(get_db)):
    """List all data sources for the current tenant."""
    result = await db.execute(
        select(DataSource).where(DataSource.tenant_id == DEV_TENANT_ID).order_by(
            DataSource.created_at.desc()
        )
    )
    return result.scalars().all()


@router.post("/upload", response_model=DataSourceResponse)
async def upload_file(file: UploadFile, db: AsyncSession = Depends(get_db)):
    """Upload a CSV or XLSX file as a data source."""
    if not file.filename:
        raise ValidationError("No file provided")

    ext = Path(file.filename).suffix.lower()
    if ext not in (".csv", ".xlsx", ".tsv"):
        raise ValidationError(f"Unsupported file type: {ext}. Use CSV, XLSX, or TSV.")

    # Save file
    file_id = str(uuid.uuid4())
    upload_dir = _get_upload_dir(DEV_TENANT_ID)
    file_path = upload_dir / f"{file_id}{ext}"

    content = await file.read()
    file_path.write_bytes(content)

    # Parse to get metadata
    try:
        if ext == ".csv" or ext == ".tsv":
            df, metadata = parse_csv(str(file_path))
            source_type = "csv_upload"
        else:
            df, metadata = parse_xlsx(str(file_path))
            source_type = "xlsx_upload"
    except Exception as e:
        file_path.unlink(missing_ok=True)
        raise ValidationError(f"Failed to parse file: {str(e)}")

    # Create database record
    data_source = DataSource(
        tenant_id=DEV_TENANT_ID,
        name=Path(file.filename).stem,
        source_type=source_type,
        file_path=str(file_path),
        original_filename=file.filename,
        file_size_bytes=len(content),
        row_count=metadata["row_count"],
        status="active",
    )
    db.add(data_source)
    await db.flush()
    await db.refresh(data_source)

    logger.info("Uploaded data source: %s (%s)", data_source.name, data_source.id)
    return data_source


@router.get("/{data_source_id}", response_model=DataSourceResponse)
async def get_data_source(data_source_id: str, db: AsyncSession = Depends(get_db)):
    """Get a data source by ID."""
    ds = await _get_data_source(data_source_id, db)
    return ds


@router.put("/{data_source_id}", response_model=DataSourceResponse)
async def update_data_source(
    data_source_id: str, update: DataSourceUpdate, db: AsyncSession = Depends(get_db)
):
    """Update a data source."""
    ds = await _get_data_source(data_source_id, db)
    if update.name is not None:
        ds.name = update.name
    if update.refresh_interval_minutes is not None:
        ds.refresh_interval_minutes = update.refresh_interval_minutes
    await db.flush()
    await db.refresh(ds)
    return ds


@router.delete("/{data_source_id}")
async def delete_data_source(data_source_id: str, db: AsyncSession = Depends(get_db)):
    """Delete a data source and its file."""
    ds = await _get_data_source(data_source_id, db)
    if ds.file_path:
        Path(ds.file_path).unlink(missing_ok=True)
    await db.delete(ds)
    return {"message": "Data source deleted"}


@router.get("/{data_source_id}/columns", response_model=DataSourceColumnsResponse)
async def get_columns(data_source_id: str, db: AsyncSession = Depends(get_db)):
    """Get detected columns and their types for a data source."""
    ds = await _get_data_source(data_source_id, db)
    df, metadata = _load_dataframe(ds)

    columns = [ColumnInfo(**col) for col in metadata["columns"]]
    return DataSourceColumnsResponse(data_source_id=ds.id, columns=columns)


@router.get("/{data_source_id}/preview", response_model=DataSourcePreviewResponse)
async def preview_data(
    data_source_id: str,
    rows: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    """Preview first N rows of a data source."""
    ds = await _get_data_source(data_source_id, db)
    df, metadata = _load_dataframe(ds)

    preview_df = df.head(rows)
    return DataSourcePreviewResponse(
        data_source_id=ds.id,
        columns=list(preview_df.columns),
        rows=preview_df.fillna("").to_dict(orient="records"),
        total_rows=len(df),
    )


async def _get_data_source(data_source_id: str, db: AsyncSession) -> DataSource:
    result = await db.execute(
        select(DataSource).where(
            DataSource.id == data_source_id,
            DataSource.tenant_id == DEV_TENANT_ID,
        )
    )
    ds = result.scalar_one_or_none()
    if not ds:
        raise NotFoundError("Data source not found")
    return ds


def _load_dataframe(ds: DataSource) -> tuple[pd.DataFrame, dict]:
    """Load a data source into a DataFrame."""
    if not ds.file_path:
        raise ValidationError("Data source has no file")

    if ds.source_type == "csv_upload":
        return parse_csv(ds.file_path)
    elif ds.source_type == "xlsx_upload":
        return parse_xlsx(ds.file_path, sheet_name=ds.sheet_name)
    else:
        raise ValidationError(f"Unsupported source type for direct loading: {ds.source_type}")
