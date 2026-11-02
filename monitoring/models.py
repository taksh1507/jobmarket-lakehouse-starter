"""
monitoring/models.py

Strongly-typed Pydantic models for monitoring observations, alerts,
component summaries, and persistent system health snapshots.
"""
from datetime import datetime, timezone
import hashlib
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from monitoring.severity import AlertState, CheckStatus, MonitoringMode, SeverityLevel


class MonitoringObservation(BaseModel):
    """
    Normalized atomic observation emitted by a monitoring collector.
    Represents evidence gathered at a point in time.
    """
    check_id: str = Field(..., description="Unique check identifier, e.g. 'check_gold_manifest_committed'")
    check_name: str = Field(..., description="Human-readable check title")
    component: str = Field(..., description="System subsystem: 'pipeline', 'source', 'iceberg', 'gold', 'checkpoint', 'api', 'dashboard', 'finops'")
    source: Optional[str] = Field(None, description="Ingestion source name if source-specific (e.g. 'arbeitnow')")
    environment: str = Field("local", description="Observation environment: 'local', 'cloud-readonly', or 'demo'")
    observed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="UTC timestamp of collection")
    status: CheckStatus = Field(CheckStatus.UNKNOWN, description="Evaluation status")
    severity: SeverityLevel = Field(SeverityLevel.INFO, description="Operational severity if anomalous")
    message: str = Field(..., description="Diagnostic explanation of finding")
    evidence: Dict[str, Any] = Field(default_factory=dict, description="Supporting telemetry, metadata, or diagnostic facts")
    generation_id: Optional[str] = Field(None, description="Active Lakehouse Gold generation identifier")
    run_id: Optional[str] = Field(None, description="Related pipeline run ID if applicable")
    duration_ms: Optional[float] = Field(None, description="Collection and evaluation latency in milliseconds")
    recommended_action: Optional[str] = Field(None, description="Prescriptive remediation guidance for operators")


class Alert(BaseModel):
    """
    Actionable alert record subject to deduplication, severity escalation,
    and lifecycle state management.
    """
    alert_id: str = Field(..., description="Stable deterministic fingerprint of (rule_id, component, source, resource_id)")
    rule_id: str = Field(..., description="Underlying alert rule code, e.g. 'RULE_GOLD_NOT_COMMITTED'")
    component: str = Field(..., description="Subsystem affected")
    source: Optional[str] = Field(None, description="Affected source provider if applicable")
    resource_id: Optional[str] = Field(None, description="Identifier of the specific resource, table, or file affected")
    severity: SeverityLevel = Field(SeverityLevel.MEDIUM, description="Current operational severity")
    state: AlertState = Field(AlertState.ACTIVE, description="Lifecycle state: ACTIVE, ACKNOWLEDGED, RESOLVED, UNKNOWN")
    description: str = Field(..., description="Human-readable issue summary")
    impact: str = Field(..., description="Operational or analytical consequence")
    recommended_action: str = Field(..., description="Operator runbook action")
    evidence: Dict[str, Any] = Field(default_factory=dict, description="Evidence supporting current state")
    first_seen: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_seen: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    occurrence_count: int = Field(1, ge=1, description="Number of times alert was observed across runs")
    resolution_timestamp: Optional[datetime] = Field(None, description="When alert was confirmed resolved")
    acknowledged_at: Optional[datetime] = Field(None, description="When operator acknowledged alert")
    acknowledged_by: Optional[str] = Field(None, description="Operator identity who acknowledged")

    @classmethod
    def generate_fingerprint(cls, rule_id: str, component: str, source: Optional[str], resource_id: Optional[str]) -> str:
        """
        Generate stable fingerprint without timestamp to guarantee deduplication.
        """
        raw = f"{rule_id}:{component}:{source or '*'}:{resource_id or '*'}"
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
        return f"ALT-{digest}"


class ComponentHealthSummary(BaseModel):
    """Aggregated health score and check counters across components."""
    total_checks: int = Field(0, ge=0)
    healthy_count: int = Field(0, ge=0)
    warning_count: int = Field(0, ge=0)
    critical_count: int = Field(0, ge=0)
    unknown_count: int = Field(0, ge=0)
    not_applicable_count: int = Field(0, ge=0)
    active_alerts_count: int = Field(0, ge=0)
    critical_alerts_count: int = Field(0, ge=0)
    warning_alerts_count: int = Field(0, ge=0)
    component_statuses: Dict[str, CheckStatus] = Field(default_factory=dict)


class MonitoringSnapshot(BaseModel):
    """
    Self-contained, serializable operational snapshot representing the complete
    monitoring assessment at a given point in time.
    """
    snapshot_id: str = Field(..., description="Unique snapshot identifier, e.g. 'snap_20261102_160000'")
    mode: MonitoringMode = Field(..., description="Monitoring execution mode")
    captured_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    overall_status: CheckStatus = Field(CheckStatus.UNKNOWN, description="Worst-case rolled-up system health")
    summary: ComponentHealthSummary = Field(..., description="Check status and alert totals")
    observations: List[MonitoringObservation] = Field(default_factory=list)
    active_alerts: List[Alert] = Field(default_factory=list)
    resolved_alerts: List[Alert] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Environment, git SHA, and execution parameters")

