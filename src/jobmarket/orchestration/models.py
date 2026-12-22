"""
Data models and state definitions for JobMarket Lakehouse pipeline orchestration.
"""
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field


class PipelineStage(str, Enum):
    """Discrete sequential stages of the lakehouse pipeline."""
    INGESTION = "ingestion"
    BRONZE_STORAGE = "bronze_storage"
    INPUT_VALIDATION = "input_validation"
    SILVER_TRANSFORMATION = "silver_transformation"
    DATA_QUALITY = "data_quality"
    GOLD_MARTS = "gold_marts"
    CATALOG_SYNC = "catalog_sync"
    REPORTING = "reporting"


class StageStatus(str, Enum):
    """Execution status of an individual pipeline stage."""
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    SKIPPED = "skipped"
    FAILED = "failed"


class StageExecutionRecord(BaseModel):
    """Detailed audit telemetry for a single stage execution."""
    stage: PipelineStage
    status: StageStatus = StageStatus.PENDING
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    duration_seconds: float = 0.0
    records_processed: int = 0
    error_message: Optional[str] = None
    retry_count: int = 0
    metadata: Dict[str, Any] = Field(default_factory=dict)


class PipelineRunConfig(BaseModel):
    """Runtime configuration for orchestrator execution."""
    run_id: str
    sources: List[str] = Field(default_factory=list)
    storage_type: str = "local"  # "local" or "s3"
    bucket_name: Optional[str] = None
    aws_profile: str = "jobmarket"
    aws_region: str = "us-east-1"
    dry_run: bool = False
    sync_catalog: bool = False
    timeout_seconds: float = 60.0
    max_retries: int = 3
    backoff_factor: float = 1.5
    quality_score_threshold: float = 75.0
    max_records_per_source: Optional[int] = None
    max_total_records: Optional[int] = None
    boards_path: Optional[str] = None
    resume_from_stage: Optional[PipelineStage] = None


class PipelineMetricsSummary(BaseModel):
    """Consolidated KPI and data quality summary for the run."""
    total_sources_attempted: int = 0
    successful_sources: List[str] = Field(default_factory=list)
    failed_sources: List[str] = Field(default_factory=list)
    raw_records_count: int = 0
    valid_silver_records: int = 0
    quarantined_records: int = 0
    duplicate_records_prevented: int = 0
    extracted_skills_count: int = 0
    accepted_records_count: int = 0
    rejected_records_count: int = 0
    inserted_records_count: int = 0
    updated_records_count: int = 0
    unchanged_records_count: int = 0
    overall_quality_score: Optional[float] = None
    quality_gate_passed: bool = True
    execution_mode: str = "DRY_RUN"
    bronze_persistence_status: str = "PENDING"
    silver_commit_status: str = "PENDING"
    iceberg_snapshots: Dict[str, Optional[Union[int, str]]] = Field(default_factory=dict)
    gold_marts_created: List[str] = Field(default_factory=list)
    gold_publication_status: str = "PENDING"
    estimated_cost_usd: float = 0.0
    total_duration_seconds: float = 0.0
    error_category: Optional[str] = None


class PipelineRunReport(BaseModel):
    """Machine-readable audit report generated at the conclusion of every run."""
    run_id: str
    status: str = "PENDING"  # "SUCCESS", "FAILED", "PARTIAL_SUCCESS", "DRY_RUN_COMPLETED"
    started_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None
    config: PipelineRunConfig
    stages: Dict[str, StageExecutionRecord] = Field(default_factory=dict)
    metrics: PipelineMetricsSummary = Field(default_factory=PipelineMetricsSummary)
    checkpoint_path: Optional[str] = None
    error: Optional[str] = None

