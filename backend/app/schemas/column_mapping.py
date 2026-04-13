from pydantic import BaseModel, Field


class ColumnMappingCreate(BaseModel):
    source_column: str = Field(..., min_length=1, max_length=255)
    mapped_field: str = Field(..., min_length=1, max_length=100)
    data_type: str = Field(..., pattern="^(string|number|date|currency|boolean)$")
    module: str = Field(..., min_length=1, max_length=50)
    transform: str | None = None
    is_required: bool = False


class ColumnMappingBatchCreate(BaseModel):
    mappings: list[ColumnMappingCreate]


class ColumnMappingResponse(BaseModel):
    id: str
    tenant_id: str
    data_source_id: str
    source_column: str
    mapped_field: str
    data_type: str
    module: str
    transform: str | None = None
    is_required: bool

    model_config = {"from_attributes": True}


class AutoDetectRequest(BaseModel):
    module: str = Field(..., min_length=1, max_length=50)


class AutoDetectSuggestion(BaseModel):
    source_column: str
    mapped_field: str
    data_type: str
    module: str
    confidence: float
    is_required: bool


class CanonicalFieldInfo(BaseModel):
    field: str
    description: str
    data_type: str
    required: bool


class CanonicalFieldsResponse(BaseModel):
    modules: dict[str, list[CanonicalFieldInfo]]
