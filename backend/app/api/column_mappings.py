import logging

from fastapi import APIRouter, Depends
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.database import get_db
from app.models.column_mapping import ColumnMapping
from app.models.data_source import DataSource
from app.schemas.column_mapping import (
    AutoDetectRequest,
    AutoDetectSuggestion,
    CanonicalFieldsResponse,
    ColumnMappingBatchCreate,
    ColumnMappingResponse,
)
from app.services.data_ingestion.column_mapper import (
    auto_detect_mappings,
    get_canonical_fields,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["column-mappings"])

DEV_TENANT_ID = "dev-tenant-001"


@router.get(
    "/data-sources/{data_source_id}/mappings",
    response_model=list[ColumnMappingResponse],
)
async def list_mappings(data_source_id: str, db: AsyncSession = Depends(get_db)):
    """List all column mappings for a data source."""
    await _verify_data_source(data_source_id, db)
    result = await db.execute(
        select(ColumnMapping).where(
            ColumnMapping.data_source_id == data_source_id,
            ColumnMapping.tenant_id == DEV_TENANT_ID,
        )
    )
    return result.scalars().all()


@router.post(
    "/data-sources/{data_source_id}/mappings",
    response_model=list[ColumnMappingResponse],
)
async def create_or_update_mappings(
    data_source_id: str,
    body: ColumnMappingBatchCreate,
    db: AsyncSession = Depends(get_db),
):
    """Create or replace column mappings for a data source (batch)."""
    await _verify_data_source(data_source_id, db)

    # Delete existing mappings for this data source
    await db.execute(
        delete(ColumnMapping).where(ColumnMapping.data_source_id == data_source_id)
    )

    # Create new mappings
    new_mappings = []
    for m in body.mappings:
        mapping = ColumnMapping(
            tenant_id=DEV_TENANT_ID,
            data_source_id=data_source_id,
            source_column=m.source_column,
            mapped_field=m.mapped_field,
            data_type=m.data_type,
            module=m.module,
            transform=m.transform,
            is_required=m.is_required,
        )
        db.add(mapping)
        new_mappings.append(mapping)

    await db.flush()
    for m in new_mappings:
        await db.refresh(m)

    logger.info(
        "Saved %d mappings for data source %s", len(new_mappings), data_source_id
    )
    return new_mappings


@router.delete("/data-sources/{data_source_id}/mappings/{mapping_id}")
async def delete_mapping(
    data_source_id: str, mapping_id: str, db: AsyncSession = Depends(get_db)
):
    """Delete a specific column mapping."""
    result = await db.execute(
        select(ColumnMapping).where(
            ColumnMapping.id == mapping_id,
            ColumnMapping.data_source_id == data_source_id,
            ColumnMapping.tenant_id == DEV_TENANT_ID,
        )
    )
    mapping = result.scalar_one_or_none()
    if not mapping:
        raise NotFoundError("Column mapping not found")
    await db.delete(mapping)
    return {"message": "Mapping deleted"}


@router.post(
    "/data-sources/{data_source_id}/auto-detect-mapping",
    response_model=list[AutoDetectSuggestion],
)
async def auto_detect_mapping(
    data_source_id: str,
    body: AutoDetectRequest,
    db: AsyncSession = Depends(get_db),
):
    """AI-assisted auto-detection of column mappings for a given module."""
    from app.api.data_sources import _load_dataframe

    ds = await _verify_data_source(data_source_id, db)
    _, metadata = _load_dataframe(ds)

    suggestions = auto_detect_mappings(metadata["columns"], body.module)
    return [AutoDetectSuggestion(**s) for s in suggestions]


@router.get("/column-mappings/canonical-fields", response_model=CanonicalFieldsResponse)
async def list_canonical_fields():
    """List all canonical fields grouped by analysis module."""
    return CanonicalFieldsResponse(modules=get_canonical_fields())


async def _verify_data_source(data_source_id: str, db: AsyncSession) -> DataSource:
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
