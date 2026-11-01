"""Data quality models and metrics for JobMarket Lakehouse."""
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class QualitySeverity(str, Enum):
    """Data quality violation severity."""
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class QualityRuleViolation(BaseModel):
    """An individual quality violation found in a record."""
    rule_id: str
    rule_name: str
    severity: QualitySeverity
    field: Optional[str] = None
    source_job_id: Optional[str] = None
    message: str
    raw_value: Any = None


class DatasetQualityReport(BaseModel):
    """Aggregated data quality report for an ingestion or normalization run."""
    run_id: str
    source: str
    evaluated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    total_records: int = 0
    passed_records: int = 0
    failed_records: int = 0
    pass_rate: float = 100.0
    violations_by_rule: Dict[str, int] = Field(default_factory=dict)
    violations: List[QualityRuleViolation] = Field(default_factory=list)
    quality_score: float = 100.0  # Normalized score 0.0 to 100.0

