"""
api/schemas/health.py

Response models for health checks, readiness probes, and lakehouse metadata.
"""
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class LivenessResponse(BaseModel):
    status: str = Field("ok", description="Process liveness state")


class ReadinessResponse(BaseModel):
    status: str = Field(..., description="'ready' or 'unhealthy'")
    ready: bool = Field(..., description="Whether the API has a valid loaded DataBundle")
    data_mode: str = Field(..., description="Active data loading mode")
    generation_id: str = Field(..., description="Active lakehouse generation identifier")
    datasets_validated: int = Field(..., description="Number of validated Gold datasets")
    is_valid: bool = Field(..., description="Whether all datasets passed schema and integrity contracts")


class DatasetMeta(BaseModel):
    name: str = Field(..., description="Name of the Gold analytical dataset")
    row_count: int = Field(..., ge=0, description="Total record count in dataset")
    col_count: int = Field(..., ge=0, description="Total column count in dataset")
    status: str = Field(..., description="'PASSED' or 'FAILED'")


class MetadataResponse(BaseModel):
    generation_id: str = Field(..., description="Active lakehouse generation identifier")
    status: str = Field(..., description="Generation commitment status: 'COMMITTED'")
    data_mode: str = Field(..., description="Active data mode: 'local', 'demo', or 's3_synced'")
    created_at: Optional[datetime] = Field(None, description="Generation publication timestamp")
    last_synced_at: Optional[datetime] = Field(None, description="Local cache synchronization timestamp")
    freshness_status: str = Field(..., description="Freshness category: 'FRESH', 'AGING', 'STALE', 'UNKNOWN'")
    freshness_age_hours: Optional[float] = Field(None, description="Age of generation in hours")
    datasets: List[DatasetMeta] = Field(..., description="Health and size matrix of all 10 Gold marts")
