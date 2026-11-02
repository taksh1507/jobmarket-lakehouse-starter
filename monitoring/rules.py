"""
monitoring/rules.py

Deterministic alert rule definitions for the JobMarket Lakehouse.
Evaluates normalized observations and produces structured Alert candidates.
"""
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from monitoring.models import Alert, MonitoringObservation
from monitoring.severity import AlertState, CheckStatus, SeverityLevel


class AlertRule:
    """Definition of an operational condition that triggers an alert."""

    def __init__(
        self,
        rule_id: str,
        name: str,
        component: str,
        default_severity: SeverityLevel,
        impact: str,
        recommended_action: str,
        evaluator: Callable[[List[MonitoringObservation]], List[Alert]],
    ):
        self.rule_id = rule_id
        self.name = name
        self.component = component
        self.default_severity = default_severity
        self.impact = impact
        self.recommended_action = recommended_action
        self.evaluator = evaluator

    def evaluate(self, observations: List[MonitoringObservation]) -> List[Alert]:
        return self.evaluator(observations)


def _eval_gold_manifest_missing(obs: List[MonitoringObservation]) -> List[Alert]:
    alerts = []
    for o in obs:
        if o.check_id == "check_gold_manifest_exists" and o.status == CheckStatus.CRITICAL:
            alerts.append(
                Alert(
                    alert_id=Alert.generate_fingerprint("RULE_GOLD_MANIFEST_MISSING", "gold", None, "manifest"),
                    rule_id="RULE_GOLD_MANIFEST_MISSING",
                    component="gold",
                    resource_id="latest_generation.json",
                    severity=SeverityLevel.CRITICAL,
                    state=AlertState.ACTIVE,
                    description="Lakehouse Gold generation manifest is missing locally.",
                    impact="Analytics dashboard and API cannot serve validated labor market datasets.",
                    recommended_action="Run 'python scripts/sync_dashboard_gold.py' or execute the pipeline orchestrator.",
                    evidence=o.evidence,
                )
            )
    return alerts


def _eval_gold_not_committed(obs: List[MonitoringObservation]) -> List[Alert]:
    alerts = []
    for o in obs:
        if o.check_id == "check_gold_manifest_committed" and o.status == CheckStatus.CRITICAL:
            alerts.append(
                Alert(
                    alert_id=Alert.generate_fingerprint("RULE_GOLD_NOT_COMMITTED", "gold", None, o.generation_id),
                    rule_id="RULE_GOLD_NOT_COMMITTED",
                    component="gold",
                    resource_id=o.generation_id,
                    severity=SeverityLevel.HIGH,
                    state=AlertState.ACTIVE,
                    description=f"Gold generation '{o.generation_id}' is not marked COMMITTED.",
                    impact="Consumers may read uncommitted or partial analytical rollups.",
                    recommended_action="Inspect Gold pipeline execution logs and re-run Gold compilation stage.",
                    evidence=o.evidence,
                )
            )
    return alerts


def _eval_gold_marts_missing(obs: List[MonitoringObservation]) -> List[Alert]:
    alerts = []
    for o in obs:
        if o.check_id == "check_gold_marts_presence" and o.status == CheckStatus.CRITICAL:
            missing = o.evidence.get("missing", [])
            alerts.append(
                Alert(
                    alert_id=Alert.generate_fingerprint("RULE_GOLD_MART_MISSING", "gold", None, ",".join(missing)),
                    rule_id="RULE_GOLD_MART_MISSING",
                    component="gold",
                    resource_id=",".join(missing) if missing else "marts",
                    severity=SeverityLevel.CRITICAL,
                    state=AlertState.ACTIVE,
                    description=f"One or more required Gold analytical datasets are missing: {missing}",
                    impact="Dashboard pages or API queries depending on these marts will return 503 or fail validation.",
                    recommended_action="Rebuild missing Gold marts from Silver Iceberg data.",
                    evidence=o.evidence,
                )
            )
    return alerts


def _eval_gold_inconsistency(obs: List[MonitoringObservation]) -> List[Alert]:
    alerts = []
    for o in obs:
        if o.check_id == "check_gold_non_negative_counts" and o.status == CheckStatus.CRITICAL:
            alerts.append(
                Alert(
                    alert_id=Alert.generate_fingerprint("RULE_GOLD_INCONSISTENCY", "gold", None, "negative_counts"),
                    rule_id="RULE_GOLD_INCONSISTENCY",
                    component="gold",
                    resource_id="negative_counts",
                    severity=SeverityLevel.HIGH,
                    state=AlertState.ACTIVE,
                    description="Gold dataset contains negative counts or invalid arithmetic invariants.",
                    impact="Metric displays and external API responses contain corrupted aggregations.",
                    recommended_action="Inspect SQL aggregation logic in jobmarket.spark.gold for invalid differences.",
                    evidence=o.evidence,
                )
            )
    return alerts


def _eval_iceberg_snapshot_missing(obs: List[MonitoringObservation]) -> List[Alert]:
    alerts = []
    for o in obs:
        if o.check_id.startswith("check_iceberg_snapshot_") and o.status == CheckStatus.CRITICAL:
            table = o.evidence.get("table", "unknown")
            alerts.append(
                Alert(
                    alert_id=Alert.generate_fingerprint("RULE_ICEBERG_SNAPSHOT_MISSING", "iceberg", None, table),
                    rule_id="RULE_ICEBERG_SNAPSHOT_MISSING",
                    component="iceberg",
                    resource_id=table,
                    severity=SeverityLevel.HIGH,
                    state=AlertState.ACTIVE,
                    description=f"Iceberg table '{table}' has no valid active current-snapshot-id.",
                    impact="Athena and PyIceberg readers cannot resolve table state.",
                    recommended_action="Commit an initial snapshot or restore previous valid table metadata JSON.",
                    evidence=o.evidence,
                )
            )
    return alerts


def _eval_iceberg_metadata_unreadable(obs: List[MonitoringObservation]) -> List[Alert]:
    alerts = []
    for o in obs:
        if o.check_id.startswith("check_iceberg_meta_") and o.status == CheckStatus.CRITICAL:
            table = o.evidence.get("table", "unknown")
            alerts.append(
                Alert(
                    alert_id=Alert.generate_fingerprint("RULE_ICEBERG_METADATA_UNREADABLE", "iceberg", None, table),
                    rule_id="RULE_ICEBERG_METADATA_UNREADABLE",
                    component="iceberg",
                    resource_id=table,
                    severity=SeverityLevel.HIGH,
                    state=AlertState.ACTIVE,
                    description=f"Iceberg metadata file for table '{table}' is corrupt or unparseable.",
                    impact="Lakehouse table queries fail completely at metadata resolution time.",
                    recommended_action="Restore metadata JSON from previous backup or rerun catalog sync.",
                    evidence=o.evidence,
                )
            )
    return alerts


def _eval_checkpoint_corrupt(obs: List[MonitoringObservation]) -> List[Alert]:
    alerts = []
    for o in obs:
        if o.check_id in ["check_checkpoint_arbeitnow_parseable", "check_checkpoint_schema_version"] and o.status == CheckStatus.CRITICAL:
            alerts.append(
                Alert(
                    alert_id=Alert.generate_fingerprint("RULE_CHECKPOINT_CORRUPT", "checkpoint", o.source, "checkpoint_file"),
                    rule_id="RULE_CHECKPOINT_CORRUPT",
                    component="checkpoint",
                    source=o.source,
                    resource_id="checkpoint_file",
                    severity=SeverityLevel.HIGH,
                    state=AlertState.ACTIVE,
                    description=f"Incremental source checkpoint for '{o.source}' is corrupt or has incompatible schema.",
                    impact="Incremental ingestion CDC cannot safely determine high watermarks.",
                    recommended_action="Repair JSON syntax or roll back checkpoint file to schema version 1.0.0.",
                    evidence=o.evidence,
                )
            )
    return alerts


def _eval_checkpoint_regressed(obs: List[MonitoringObservation]) -> List[Alert]:
    alerts = []
    for o in obs:
        if o.check_id == "check_checkpoint_future_watermark" and o.status == CheckStatus.CRITICAL:
            alerts.append(
                Alert(
                    alert_id=Alert.generate_fingerprint("RULE_CHECKPOINT_REGRESSED", "checkpoint", o.source, "watermark"),
                    rule_id="RULE_CHECKPOINT_REGRESSED",
                    component="checkpoint",
                    source=o.source,
                    resource_id="watermark",
                    severity=SeverityLevel.HIGH,
                    state=AlertState.ACTIVE,
                    description=f"Source checkpoint for '{o.source}' has a future-dated watermark timestamp.",
                    impact="Future-dated watermark will cause CDC engine to prematurely skip valid incoming job records.",
                    recommended_action="Reset watermark to current UTC time or timestamp of last verified run.",
                    evidence=o.evidence,
                )
            )
    return alerts


def _eval_pipeline_run_failed(obs: List[MonitoringObservation]) -> List[Alert]:
    alerts = []
    for o in obs:
        if o.check_id == "check_pipeline_latest_run_status" and o.status == CheckStatus.CRITICAL:
            alerts.append(
                Alert(
                    alert_id=Alert.generate_fingerprint("RULE_PIPELINE_RUN_FAILED", "pipeline", None, o.run_id),
                    rule_id="RULE_PIPELINE_RUN_FAILED",
                    component="pipeline",
                    resource_id=o.run_id,
                    severity=SeverityLevel.CRITICAL,
                    state=AlertState.ACTIVE,
                    description=f"Latest pipeline execution '{o.run_id}' failed: {o.message}",
                    impact="Downstream lakehouse datasets will not reflect newest ingestion batch.",
                    recommended_action="Inspect failed stage, review error category in run report, and resume from checkpoint.",
                    evidence=o.evidence,
                )
            )
    return alerts


def _eval_unauthorized_scheduled_run(obs: List[MonitoringObservation]) -> List[Alert]:
    alerts = []
    for o in obs:
        if o.check_id == "check_github_unauthorized_live_run" and o.status == CheckStatus.CRITICAL:
            alerts.append(
                Alert(
                    alert_id=Alert.generate_fingerprint("RULE_UNAUTHORIZED_SCHEDULED_RUN", "pipeline", None, "github_actions"),
                    rule_id="RULE_UNAUTHORIZED_SCHEDULED_RUN",
                    component="pipeline",
                    resource_id="github_actions",
                    severity=SeverityLevel.CRITICAL,
                    state=AlertState.ACTIVE,
                    description=o.message,
                    impact="Unattended live cloud ingestion executed without explicit authorization contract.",
                    recommended_action="Verify SCHEDULED_LIVE_AUTHORIZED secret is deleted and inspect GitHub Actions audit log.",
                    evidence=o.evidence,
                )
            )
    return alerts


def _eval_data_quality_below_threshold(obs: List[MonitoringObservation]) -> List[Alert]:
    alerts = []
    for o in obs:
        if o.check_id == "check_pipeline_dq_gate" and o.status == CheckStatus.CRITICAL:
            alerts.append(
                Alert(
                    alert_id=Alert.generate_fingerprint("RULE_DATA_QUALITY_BELOW_THRESHOLD", "pipeline", None, o.run_id),
                    rule_id="RULE_DATA_QUALITY_BELOW_THRESHOLD",
                    component="pipeline",
                    resource_id=o.run_id,
                    severity=SeverityLevel.HIGH,
                    state=AlertState.ACTIVE,
                    description=o.message,
                    impact="Batch failed data contract threshold (< 75.0%) and must be reviewed.",
                    recommended_action="Check silver_data_quality table and investigate provider payload drift.",
                    evidence=o.evidence,
                )
            )
    return alerts


def _eval_rejection_rate_high(obs: List[MonitoringObservation]) -> List[Alert]:
    alerts = []
    for o in obs:
        if o.check_id == "check_pipeline_rejection_rate" and o.status in [CheckStatus.WARNING, CheckStatus.CRITICAL]:
            alerts.append(
                Alert(
                    alert_id=Alert.generate_fingerprint("RULE_REJECTION_RATE_HIGH", "pipeline", None, o.run_id),
                    rule_id="RULE_REJECTION_RATE_HIGH",
                    component="pipeline",
                    resource_id=o.run_id,
                    severity=SeverityLevel.MEDIUM,
                    state=AlertState.ACTIVE,
                    description=o.message,
                    impact="High proportion of records rejected during ingestion.",
                    recommended_action="Review quarantined records in Bronze storage.",
                    evidence=o.evidence,
                )
            )
    return alerts


def _eval_source_freshness_warning(obs: List[MonitoringObservation]) -> List[Alert]:
    alerts = []
    for o in obs:
        if o.check_id.startswith("check_source_health_") and o.status == CheckStatus.WARNING:
            alerts.append(
                Alert(
                    alert_id=Alert.generate_fingerprint("RULE_SOURCE_FRESHNESS_WARNING", "source", o.source, o.source),
                    rule_id="RULE_SOURCE_FRESHNESS_WARNING",
                    component="source",
                    source=o.source,
                    resource_id=o.source,
                    severity=SeverityLevel.LOW,
                    state=AlertState.ACTIVE,
                    description=o.message,
                    impact=f"Source provider '{o.source}' has elevated error rate or degraded uptime.",
                    recommended_action=f"Verify upstream recruitment API health for '{o.source}'.",
                    evidence=o.evidence,
                )
            )
    return alerts


def _eval_api_readiness_failure(obs: List[MonitoringObservation]) -> List[Alert]:
    alerts = []
    for o in obs:
        if o.check_id == "check_api_readiness" and o.status == CheckStatus.CRITICAL:
            alerts.append(
                Alert(
                    alert_id=Alert.generate_fingerprint("RULE_API_READINESS_FAILURE", "api", None, "readiness_probe"),
                    rule_id="RULE_API_READINESS_FAILURE",
                    component="api",
                    resource_id="readiness_probe",
                    severity=SeverityLevel.HIGH,
                    state=AlertState.ACTIVE,
                    description="FastAPI reports Lakehouse datasets are not ready (HTTP 503).",
                    impact="External API clients and downstream dashboards receive service unavailable errors.",
                    recommended_action="Verify local Gold Parquet files exist and reload DataService.",
                    evidence=o.evidence,
                )
            )
    return alerts


def _eval_dashboard_unavailable(obs: List[MonitoringObservation]) -> List[Alert]:
    alerts = []
    for o in obs:
        if o.check_id == "check_dashboard_availability" and o.status == CheckStatus.CRITICAL:
            alerts.append(
                Alert(
                    alert_id=Alert.generate_fingerprint("RULE_DASHBOARD_UNAVAILABLE", "dashboard", None, "dashboard_process"),
                    rule_id="RULE_DASHBOARD_UNAVAILABLE",
                    component="dashboard",
                    resource_id="dashboard_process",
                    severity=SeverityLevel.HIGH,
                    state=AlertState.ACTIVE,
                    description="Streamlit analytics dashboard is expected to be running but is unreachable.",
                    impact="Business and portfolio users cannot access interactive charts.",
                    recommended_action="Restart Streamlit dashboard via 'streamlit run dashboard/app.py'.",
                    evidence=o.evidence,
                )
            )
    return alerts


def _eval_s3_growth_anomaly(obs: List[MonitoringObservation]) -> List[Alert]:
    alerts = []
    for o in obs:
        if o.check_id == "check_finops_s3_growth" and o.status == CheckStatus.WARNING:
            alerts.append(
                Alert(
                    alert_id=Alert.generate_fingerprint("RULE_S3_GROWTH_ANOMALY", "finops", None, "s3_storage"),
                    rule_id="RULE_S3_GROWTH_ANOMALY",
                    component="finops",
                    resource_id="s3_storage",
                    severity=SeverityLevel.MEDIUM,
                    state=AlertState.ACTIVE,
                    description=o.message,
                    impact="Storage footprint grew significantly above baseline, increasing potential cloud cost.",
                    recommended_action="Inspect recent raw payloads and Parquet compaction snapshots.",
                    evidence=o.evidence,
                )
            )
    return alerts


def _eval_unexpected_athena_activity(obs: List[MonitoringObservation]) -> List[Alert]:
    alerts = []
    for o in obs:
        if o.check_id == "check_finops_zero_paid_athena" and o.status == CheckStatus.CRITICAL:
            alerts.append(
                Alert(
                    alert_id=Alert.generate_fingerprint("RULE_UNEXPECTED_ATHENA_ACTIVITY", "finops", None, "athena_queries"),
                    rule_id="RULE_UNEXPECTED_ATHENA_ACTIVITY",
                    component="finops",
                    resource_id="athena_queries",
                    severity=SeverityLevel.CRITICAL,
                    state=AlertState.ACTIVE,
                    description=o.message,
                    impact="Paid Athena queries incur billable AWS data scan charges ($5.00/TB).",
                    recommended_action="Disable interactive Athena ad-hoc scans; route queries to DuckDB.",
                    evidence=o.evidence,
                )
            )
    return alerts


def _eval_monitoring_evidence_stale(obs: List[MonitoringObservation]) -> List[Alert]:
    alerts = []
    for o in obs:
        if o.check_id == "check_gold_generation_freshness" and o.status == CheckStatus.WARNING:
            # Only trigger low severity warning if age is high
            alerts.append(
                Alert(
                    alert_id=Alert.generate_fingerprint("RULE_MONITORING_EVIDENCE_STALE", "gold", None, o.generation_id),
                    rule_id="RULE_MONITORING_EVIDENCE_STALE",
                    component="gold",
                    resource_id=o.generation_id,
                    severity=SeverityLevel.LOW,
                    state=AlertState.ACTIVE,
                    description=o.message,
                    impact="Analytics data is aging. (Acceptable when scheduled ingestion is intentionally paused).",
                    recommended_action="Run an authorized controlled ingestion run if fresh live data is required.",
                    evidence=o.evidence,
                )
            )
    return alerts


def _eval_monitoring_collector_failure(obs: List[MonitoringObservation]) -> List[Alert]:
    alerts = []
    for o in obs:
        if "collector_failure" in o.check_id or (o.status == CheckStatus.WARNING and "failed" in o.message.lower()):
            alerts.append(
                Alert(
                    alert_id=Alert.generate_fingerprint("RULE_MONITORING_COLLECTOR_FAILURE", o.component, o.source, o.check_id),
                    rule_id="RULE_MONITORING_COLLECTOR_FAILURE",
                    component=o.component,
                    source=o.source,
                    resource_id=o.check_id,
                    severity=SeverityLevel.LOW,
                    state=AlertState.ACTIVE,
                    description=f"Monitoring collector experienced partial failure on check '{o.check_id}': {o.message}",
                    impact="Observability data for this subsystem may be incomplete.",
                    recommended_action="Review local permissions, paths, and collector logs.",
                    evidence=o.evidence,
                )
            )
    return alerts


def _eval_no_validated_local_generation(obs: List[MonitoringObservation]) -> List[Alert]:
    alerts = []
    for o in obs:
        if o.check_id == "check_gold_marts_presence" and o.status == CheckStatus.CRITICAL:
            missing = o.evidence.get("missing", [])
            if len(missing) == 10:
                alerts.append(
                    Alert(
                        alert_id=Alert.generate_fingerprint("RULE_NO_VALIDATED_LOCAL_GENERATION", "gold", None, "no_generation"),
                        rule_id="RULE_NO_VALIDATED_LOCAL_GENERATION",
                        component="gold",
                        resource_id="no_generation",
                        severity=SeverityLevel.CRITICAL,
                        state=AlertState.ACTIVE,
                        description="Zero validated Lakehouse Gold generations found in local environment.",
                        impact="Dashboard and API cannot start or function.",
                        recommended_action="Execute 'python scripts/sync_dashboard_gold.py' or run demo mode.",
                        evidence=o.evidence,
                    )
                )
    return alerts


ALL_ALERT_RULES: List[AlertRule] = [
    AlertRule("RULE_GOLD_MANIFEST_MISSING", "Gold Manifest Missing", "gold", SeverityLevel.CRITICAL, "Loss of Gold analytics", "Sync from S3", _eval_gold_manifest_missing),
    AlertRule("RULE_GOLD_NOT_COMMITTED", "Gold Not Committed", "gold", SeverityLevel.HIGH, "Reading partial data", "Rerun Gold stage", _eval_gold_not_committed),
    AlertRule("RULE_GOLD_MART_MISSING", "Required Gold Mart Missing", "gold", SeverityLevel.CRITICAL, "Incomplete analytics", "Recompile Gold marts", _eval_gold_marts_missing),
    AlertRule("RULE_GOLD_INCONSISTENCY", "Gold Inconsistency", "gold", SeverityLevel.HIGH, "Corrupt metrics", "Fix aggregation SQL", _eval_gold_inconsistency),
    AlertRule("RULE_ICEBERG_SNAPSHOT_MISSING", "Iceberg Snapshot Missing", "iceberg", SeverityLevel.HIGH, "Unreadable Silver table", "Commit snapshot", _eval_iceberg_snapshot_missing),
    AlertRule("RULE_ICEBERG_METADATA_UNREADABLE", "Iceberg Metadata Unreadable", "iceberg", SeverityLevel.HIGH, "Table query failure", "Restore metadata JSON", _eval_iceberg_metadata_unreadable),
    AlertRule("RULE_CHECKPOINT_CORRUPT", "Source Checkpoint Corrupt", "checkpoint", SeverityLevel.HIGH, "CDC failure", "Restore valid checkpoint", _eval_checkpoint_corrupt),
    AlertRule("RULE_CHECKPOINT_REGRESSED", "Checkpoint Regressed", "checkpoint", SeverityLevel.HIGH, "Skipped records", "Correct watermark timestamp", _eval_checkpoint_regressed),
    AlertRule("RULE_PIPELINE_RUN_FAILED", "Pipeline Run Failed", "pipeline", SeverityLevel.CRITICAL, "Stale lakehouse data", "Investigate error category", _eval_pipeline_run_failed),
    AlertRule("RULE_UNAUTHORIZED_SCHEDULED_RUN", "Unauthorized Live Run", "pipeline", SeverityLevel.CRITICAL, "Unapproved live ingestion", "Disarm live secret", _eval_unauthorized_scheduled_run),
    AlertRule("RULE_DATA_QUALITY_BELOW_THRESHOLD", "DQ Below Threshold", "pipeline", SeverityLevel.HIGH, "Bad records ingested", "Inspect quarantined records", _eval_data_quality_below_threshold),
    AlertRule("RULE_REJECTION_RATE_HIGH", "Rejection Rate High", "pipeline", SeverityLevel.MEDIUM, "Data loss during ingestion", "Inspect schema drift", _eval_rejection_rate_high),
    AlertRule("RULE_SOURCE_FRESHNESS_WARNING", "Source Health Warning", "source", SeverityLevel.LOW, "Degraded provider sync", "Check provider API", _eval_source_freshness_warning),
    AlertRule("RULE_API_READINESS_FAILURE", "API Readiness Failure", "api", SeverityLevel.HIGH, "API serving failure", "Reload DataService", _eval_api_readiness_failure),
    AlertRule("RULE_DASHBOARD_UNAVAILABLE", "Dashboard Unavailable", "dashboard", SeverityLevel.HIGH, "UI unavailable", "Restart Streamlit", _eval_dashboard_unavailable),
    AlertRule("RULE_S3_GROWTH_ANOMALY", "S3 Growth Anomaly", "finops", SeverityLevel.MEDIUM, "Storage cost spike", "Inspect large objects", _eval_s3_growth_anomaly),
    AlertRule("RULE_UNEXPECTED_ATHENA_ACTIVITY", "Unexpected Athena Activity", "finops", SeverityLevel.CRITICAL, "Cost spike", "Route to DuckDB", _eval_unexpected_athena_activity),
    AlertRule("RULE_MONITORING_EVIDENCE_STALE", "Monitoring Evidence Stale", "gold", SeverityLevel.LOW, "Aging analytical data", "Run authorized ingestion", _eval_monitoring_evidence_stale),
    AlertRule("RULE_MONITORING_COLLECTOR_FAILURE", "Collector Failure", "monitoring", SeverityLevel.LOW, "Incomplete observability", "Review collector logs", _eval_monitoring_collector_failure),
    AlertRule("RULE_NO_VALIDATED_LOCAL_GENERATION", "No Local Generation", "gold", SeverityLevel.CRITICAL, "Complete app failure", "Sync or run demo mode", _eval_no_validated_local_generation),
]


def evaluate_all_rules(observations: List[MonitoringObservation]) -> List[Alert]:
    """Execute all registered alert rules against gathered observations."""
    all_alerts: List[Alert] = []
    for rule in ALL_ALERT_RULES:
        alerts = rule.evaluate(observations)
        all_alerts.extend(alerts)
    return all_alerts

