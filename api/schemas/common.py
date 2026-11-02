"""
api/schemas/common.py

Reusable generic response envelopes, pagination models, and error schemas.
"""
from datetime import datetime
from typing import Any, Generic, List, Optional, TypeVar
from pydantic import BaseModel, Field

T = TypeVar("T")


class PaginationMeta(BaseModel):
    generation_id: str = Field(..., description="Active lakehouse generation identifier")
    data_mode: str = Field(..., description="Data loading mode: 'local', 'demo', or 's3_synced'")
    generated_at: Optional[datetime] = Field(None, description="ISO timestamp of generation creation")
    total: int = Field(..., ge=0, description="Total matching records after filtering")
    limit: int = Field(..., ge=1, le=100, description="Maximum number of items returned")
    offset: int = Field(..., ge=0, description="Offset index of the first record")
    has_next: bool = Field(..., description="Whether additional records exist beyond current page")


class ItemMeta(BaseModel):
    generation_id: str = Field(..., description="Active lakehouse generation identifier")
    data_mode: str = Field(..., description="Data loading mode: 'local', 'demo', or 's3_synced'")
    generated_at: Optional[datetime] = Field(None, description="ISO timestamp of generation creation")


class PaginatedResponse(BaseModel, Generic[T]):
    data: List[T] = Field(..., description="List of items for the requested page")
    meta: PaginationMeta = Field(..., description="Pagination and lakehouse metadata")


class ItemResponse(BaseModel, Generic[T]):
    data: T = Field(..., description="Response payload")
    meta: ItemMeta = Field(..., description="Lakehouse metadata")


class ErrorDetail(BaseModel):
    code: str = Field(..., description="Standardized error code")
    message: str = Field(..., description="Human-readable error description")
    request_id: Optional[str] = Field(None, description="Unique trace identifier for the request")


class ErrorResponse(BaseModel):
    error: ErrorDetail = Field(..., description="Detailed error information")
